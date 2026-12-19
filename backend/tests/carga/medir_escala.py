"""Medição de escala (PROMPT 006-C, §3 e §15): acervo sintético de N páginas (artigos e livros),
servidor real em processo separado, pasta temporária. Mede importação/extração, indexação textual,
espaço em disco, memória em repouso e pico, latência das operações que crescem com o acervo
(listar biblioteca, busca simples, cobertura, investigação, backup) e responsividade durante a
indexação. Com ``--semantica PASTA_MODELO`` mede também a indexação semântica e as consultas
semântica e híbrida (o modelo precisa estar instalado localmente; nada é baixado).

    uv run python tests/carga/medir_escala.py --paginas 25000 [--saida rel.json] [--manter PASTA]
"""

from __future__ import annotations

import argparse
import json
import os
import random
import shutil
import statistics
import sys
import tempfile
import threading
import time
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent))
sys.path.insert(0, str(AQUI))
import corpus_sintetico as C
from medir_carga import memoria_kb, multipart, req
from servidor_teste import Servidor

CONSULTAS = {
    "palavra_comum": "policial",
    "frase": '"saúde mental"',
    "booleana": '("saúde mental" OR "mental health") AND (policial OR police)',
    "rara": "inexistentezzz",
}


def gerar(pasta: Path, paginas: int) -> list[Path]:
    """~60% das páginas em livros de 300 páginas, o resto em artigos de 12 a 30 páginas."""
    rng = random.Random(7)
    arquivos, total, i = [], 0, 0
    alvo_livros = int(paginas * 0.6)
    while total < alvo_livros:
        n = min(300, alvo_livros - total)
        p = pasta / f"livro-{i:04d}.pdf"
        p.write_bytes(C.livro(n, semente=1000 + i, ingles=(i % 4 == 3)))
        arquivos.append(p)
        total += n
        i += 1
    while total < paginas:
        n = min(rng.randint(12, 30), paginas - total)
        p = pasta / f"artigo-{i:04d}.pdf"
        p.write_bytes(C.duas_colunas(n, semente=1000 + i, ingles=(i % 3 == 2)) if i % 5 == 0 else C.livro(n, semente=1000 + i, ingles=(i % 3 == 2)))
        arquivos.append(p)
        total += n
        i += 1
    return arquivos


def tamanho(p: Path) -> int:
    return sum(f.stat().st_size for f in p.rglob("*") if f.is_file()) if p.exists() else 0


def cronometrar(f, n=3):
    ts = []
    r = None
    for _ in range(n):
        t = time.perf_counter()
        r = f()
        ts.append(time.perf_counter() - t)
    return r, round(statistics.median(ts) * 1000)


CONSULTAS_SEMANTICAS = {
    "estresse_policial": "estresse ocupacional e saúde mental de policiais",
    "coping_en": "coping strategies after critical incidents",
    "avaliacao": "avaliação psicológica e validade dos instrumentos",
}


def medir_semantica(srv, tok, R, args, lat) -> str:
    """Indexação semântica da biblioteca inteira, com interrupção e retomada no meio, e consultas."""
    S: dict = {"perfil": args.perfil, "intervalo_interacao_s": args.intervalo_interacao}
    pid = srv.proc.pid
    req(tok, "/api/semantica/configuracao", "PUT", {"ativa": True, "perfil": args.perfil})
    S["memoria_antes_mb"] = round(memoria_kb(pid)[0] / 1024, 1)
    r = req(tok, "/api/semantica/indexar", "POST", {"tipo": "biblioteca"})
    S["documentos_pedidos"] = r["enfileirados"]
    lat_i: dict[str, list[float]] = {"listar": [], "busca_lexical": [], "documento": []}
    docs = req(tok, "/api/documentos")
    alvo = docs[0]["id"]
    fim = threading.Event()
    mem = [0]
    tok_atual = [tok]

    def interagir():
        while not fim.is_set():
            for nome, f in (("listar", lambda: req(tok_atual[0], "/api/documentos")),
                            ("busca_lexical", lambda: req(tok_atual[0], "/api/busca", "POST", {"consulta": "saúde mental"})),
                            ("documento", lambda: req(tok_atual[0], f"/api/documentos/{alvo}"))):
                t0 = time.perf_counter()
                try:
                    f()
                    lat_i[nome].append(time.perf_counter() - t0)
                except Exception:
                    pass
            try:
                mem[0] = max(mem[0], memoria_kb(srv.proc.pid)[0])
            except Exception:
                pass
            fim.wait(args.intervalo_interacao)

    th = threading.Thread(target=interagir, daemon=True)
    th.start()
    t = time.perf_counter()
    interrompido = False
    while True:
        e = req(tok_atual[0], "/api/semantica")
        concl = (e["indice"] or {}).get("documentos", {}).get("concluido", 0)
        if not interrompido and concl >= S["documentos_pedidos"] * 0.3:
            # interrupção no meio: encerra o programa e abre de novo
            antes = e["indice"]["segmentos_ativos"]
            t_int = time.perf_counter()
            srv.parar()
            tok_atual[0] = srv.iniciar()
            t_reab = time.perf_counter()
            while True:
                e2 = req(tok_atual[0], "/api/semantica")
                if e2["atual"] or (e2["indice"] and e2["indice"]["segmentos_ativos"] > antes):
                    break
                time.sleep(0.2)
            S["interrupcao"] = {"documentos_concluidos_antes": concl, "segmentos_antes": antes,
                                "reinicio_programa_s": round(t_reab - t_int, 1), "ate_retomar_indexacao_s": round(time.perf_counter() - t_reab, 1),
                                "fila_apos_reinicio": e2["indice"]["fila"]}
            interrompido = True
            continue
        if e["indice"] and e["indice"]["fila"] == 0 and not e["atual"]:
            break
        time.sleep(2)
    S["indexacao_semantica_s"] = round(time.perf_counter() - t, 1)
    fim.set()
    th.join()
    tok = tok_atual[0]
    pid = srv.proc.pid
    e = req(tok, "/api/semantica")
    ix = e["indice"]
    S["documentos"] = ix["documentos"]
    S["segmentos"] = ix["segmentos_ativos"]
    S["segmentos_inativos"] = ix["segmentos_inativos"]
    S["trechos_por_s"] = round(ix["segmentos_ativos"] / S["indexacao_semantica_s"], 1)
    S["disco_indice_mb"] = round((ix["bytes_vetores"] + ix["bytes_metadados"]) / 1e6, 1)
    S["bytes_por_segmento"] = ix["bytes_por_segmento"]
    S["memoria_rss_max_durante_mb"] = round(mem[0] / 1024, 1)
    S["latencia_durante_indexacao_ms"] = {k: {"n": len(v), "mediana": round(statistics.median(v) * 1000), "max": round(max(v) * 1000)}
                                          for k, v in lat_i.items() if v}
    S["memoria_repouso_modelo_carregado_mb"] = round(memoria_kb(pid)[0] / 1024, 1)
    projetos = req(tok, "/api/projetos")
    inv = req(tok, f"/api/projetos/{projetos[0]['id']}/investigacoes", "POST", {"titulo": "Escala semântica"})
    for nome, q in CONSULTAS_SEMANTICAS.items():
        for mec, expr, par in (("semantico", q, {"k": 200}), ("hibrido", CONSULTAS["booleana"], {"k": 200, "consulta_semantica": q})):
            est = req(tok, f"/api/investigacoes/{inv['id']}/estrategias", "POST",
                      {"nome": nome, "expressao": expr, "mecanismo": mec, "parametros": par, "escopo": {"base": "biblioteca"}})
            ts = []
            for _ in range(3):
                t = time.perf_counter()
                x = req(tok, f"/api/estrategias/{est['id']}/executar", "POST", timeout=1800)
                ts.append(time.perf_counter() - t)
            lat[f"{mec}_{nome}"] = round(statistics.median(ts) * 1000)
            S.setdefault("totais", {})[f"{mec}_{nome}"] = {"paginas": x["total_paginas"], "documentos": x["total_documentos"]}
    S["memoria_apos_consultas_mb"] = round(memoria_kb(pid)[0] / 1024, 1)
    S["memoria_pico_vmhwm_mb"] = round(memoria_kb(pid)[1] / 1024, 1)
    req(tok, "/api/semantica/descarregar", "POST")
    time.sleep(1)
    S["memoria_apos_descarregar_mb"] = round(memoria_kb(pid)[0] / 1024, 1)
    R["semantica"] = S
    print(json.dumps(S, ensure_ascii=False), flush=True)
    return tok


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--paginas", type=int, default=5000)
    ap.add_argument("--saida")
    ap.add_argument("--manter", help="pasta onde guardar a pasta de dados para medições posteriores")
    ap.add_argument("--reusar", help="pasta de dados já indexada (pula geração, importação e indexação)")
    ap.add_argument("--semantica", help="pasta do modelo de embeddings instalado (mede a indexação semântica)")
    ap.add_argument("--perfil", default="equilibrado")
    ap.add_argument("--intervalo-interacao", type=float, default=1.0,
                    help="segundos entre as rodadas de ações simuladas durante a indexação semântica")
    args = ap.parse_args()
    base = Path(tempfile.mkdtemp(prefix="episteme-escala-"))
    home = Path(args.reusar) if args.reusar else base / "home"
    R: dict = {"paginas_alvo": args.paginas}
    if not args.reusar:
        pdfs = base / "pdfs"
        pdfs.mkdir()
        t = time.perf_counter()
        arquivos = gerar(pdfs, args.paginas)
        R["geracao_corpus_s"] = round(time.perf_counter() - t, 1)
        R["arquivos"] = len(arquivos)
        print(f"corpus: {len(arquivos)} PDFs em {R['geracao_corpus_s']} s", flush=True)
    if args.reusar:  # a cópia guardada aponta para a pasta de dados original: corrige para a cópia
        arq = home / "configuracao.json"
        if arq.exists():
            conf = json.loads(arq.read_text(encoding="utf-8"))
            conf["pasta_dados"] = str(home / "dados")
            arq.write_text(json.dumps(conf, ensure_ascii=False, indent=2), encoding="utf-8")
    env_extra = {}
    if args.semantica:
        env_extra["EPISTEME_MODELO_SEMANTICO"] = args.semantica
    for k, v in env_extra.items():
        os.environ[k] = v
    srv = Servidor(home)
    tok = srv.iniciar()
    pid = srv.proc.pid
    R["memoria_inicial_mb"] = round(memoria_kb(pid)[0] / 1024, 1)
    try:
        if not args.reusar:
            pid_proj = req(tok, "/api/projetos", "POST", {"titulo": "Escala", "tipo": "livre"})["id"]
            t = time.perf_counter()
            for i in range(0, len(arquivos), 50):
                corpo, tipo = multipart(arquivos[i:i + 50])
                req(tok, "/api/documentos/importar", "POST", dados=corpo, tipo=tipo, timeout=1800)
            R["importacao_s"] = round(time.perf_counter() - t, 1)
            print(f"importação: {R['importacao_s']} s", flush=True)
            docs = req(tok, "/api/documentos")
            for d in docs[: len(docs) // 2]:
                req(tok, f"/api/projetos/{pid_proj}/documentos/{d['id']}", "PUT")
            lat: dict[str, list[float]] = {"listar": [], "busca": [], "documento": []}
            fim = threading.Event()
            mem_max = [0]
            alvo = docs[0]["id"]

            def interagir():
                while not fim.is_set():
                    for nome, f in (("listar", lambda: req(tok, "/api/documentos")),
                                    ("busca", lambda: req(tok, "/api/busca", "POST", {"consulta": "saúde mental"})),
                                    ("documento", lambda: req(tok, f"/api/documentos/{alvo}"))):
                        t0 = time.perf_counter()
                        try:
                            f()
                            lat[nome].append(time.perf_counter() - t0)
                        except Exception:
                            pass
                    mem_max[0] = max(mem_max[0], memoria_kb(pid)[0])
                    fim.wait(1.0)

            th = threading.Thread(target=interagir, daemon=True)
            th.start()
            t = time.perf_counter()
            while True:
                ix = req(tok, "/api/indexacao")
                if not ix["pendentes"] and not ix["processando"]:
                    break
                time.sleep(2)
            R["indexacao_textual_s"] = round(time.perf_counter() - t, 1)
            fim.set()
            th.join()
            R["memoria_rss_max_durante_indexacao_mb"] = round(mem_max[0] / 1024, 1)
            R["latencia_durante_indexacao_ms"] = {k: {"n": len(v), "mediana": round(statistics.median(v) * 1000), "max": round(max(v) * 1000)}
                                                   for k, v in lat.items() if v}
            print(f"indexação: {R['indexacao_textual_s']} s", flush=True)
        docs = req(tok, "/api/documentos")
        R["documentos"] = len(docs)
        R["paginas"] = sum(d.get("num_paginas") or 0 for d in docs)
        dados = home / "dados" if (home / "dados").exists() else home
        R["disco_mb"] = {"banco": round(sum(f.stat().st_size for f in dados.glob("episteme.db*")) / 1e6, 1),
                         "originais": round(tamanho(dados / "originais") / 1e6, 1), "total": round(tamanho(dados) / 1e6, 1)}
        R["memoria_repouso_mb"] = round(memoria_kb(pid)[0] / 1024, 1)
        lat = {}
        _, lat["listar_biblioteca"] = cronometrar(lambda: req(tok, "/api/documentos"))
        projetos = req(tok, "/api/projetos")
        if projetos:
            _, lat["listar_projeto"] = cronometrar(lambda: req(tok, f"/api/documentos?projeto_id={projetos[0]['id']}"))
        _, lat["indexacao_resumo"] = cronometrar(lambda: req(tok, "/api/indexacao"))
        for nome, q in CONSULTAS.items():
            r, lat[f"busca_{nome}"] = cronometrar(lambda q=q: req(tok, "/api/busca", "POST", {"consulta": q, "escopo": "biblioteca"}))
            R.setdefault("busca_totais", {})[nome] = {"paginas": r["total_paginas"], "documentos": r["total_documentos"]}
            _, lat[f"busca_{nome}_agrupada"] = cronometrar(lambda q=q: req(tok, "/api/busca", "POST", {"consulta": q, "escopo": "biblioteca", "agrupar": True}))
            _, lat[f"busca_{nome}_pagina_20"] = cronometrar(lambda q=q: req(tok, "/api/busca", "POST", {"consulta": q, "escopo": "biblioteca", "deslocamento": 950}))
        if projetos:
            pj = projetos[0]["id"]
            inv = req(tok, f"/api/projetos/{pj}/investigacoes", "POST", {"titulo": "Escala"})
            for nome, q in CONSULTAS.items():
                e = req(tok, f"/api/investigacoes/{inv['id']}/estrategias", "POST", {"nome": nome, "expressao": q, "escopo": {"base": "biblioteca"}})
                t = time.perf_counter()
                x = req(tok, f"/api/estrategias/{e['id']}/executar", "POST", timeout=1800)
                lat[f"investigacao_{nome}"] = round((time.perf_counter() - t) * 1000)
                t = time.perf_counter()
                req(tok, f"/api/execucoes/{x['id']}/resultados?agrupar=true&limite=20")
                lat[f"investigacao_{nome}_resultados"] = round((time.perf_counter() - t) * 1000)
                R.setdefault("investigacao_totais", {})[nome] = {k: x.get(k) for k in ("total_paginas", "resultados_guardados", "truncada")}
        if args.semantica:
            tok = medir_semantica(srv, tok, R, args, lat)
            pid = srv.proc.pid
        t = time.perf_counter()
        b = req(tok, "/api/backups", "POST", timeout=3600)
        lat["backup"] = round((time.perf_counter() - t) * 1000)
        R["backup_mb"] = round((b.get("tamanho") or 0) / 1e6, 1)
        R["latencias_ms"] = lat
        R["memoria_apos_consultas_mb"] = round(memoria_kb(pid)[0] / 1024, 1)
        R["memoria_pico_vmhwm_mb"] = round(memoria_kb(pid)[1] / 1024, 1)
    finally:
        srv.parar()
        if args.manter and not args.reusar:
            destino = Path(args.manter)
            if destino.exists():
                shutil.rmtree(destino)
            shutil.copytree(home, destino)
        if not args.reusar:
            shutil.rmtree(base, ignore_errors=True)
    texto = json.dumps(R, ensure_ascii=False, indent=1)
    print(texto)
    if args.saida:
        Path(args.saida).write_text(texto, encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
