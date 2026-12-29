"""Medições de desempenho da v0.4.3 (PROMPT 008, §7) sobre um acervo já indexado (derivado de medir_007.py).

008: estratégias medidas 10 vezes; opções com classificação de tipo de página (regras v2 leem as
páginas vizinhas); exportação do histórico (DOCX e Markdown) e da matriz; abertura a frio × consulta
a quente; memória por processo (principal × auxiliar do modelo) e somada.

Reaproveita uma pasta de dados guardada por ``medir_escala.py --manter`` (texto e, se houver, índice
semântico), copiada para uma pasta temporária: a pasta original não é alterada. Roda o servidor real
em processo separado e repete cada operação N vezes, registrando mediana, p95 e máximo, e a memória
(processo principal + processo auxiliar do modelo).

Serve tanto para o código atual quanto para outra versão (antes/depois): execute este arquivo com o
Python do ambiente da versão a medir e ``--backend`` apontando para a pasta ``backend`` dela. Operações
que não existem na versão medida são registradas como "indisponível".

    uv run python tests/carga/medir_007.py --dados /tmp/escala/home25k --modelo PASTA --saida rel.json
"""

from __future__ import annotations

import argparse
import json
import math
import os
import shutil
import statistics
import sys
import tempfile
import time
import urllib.error
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("--dados", required=True, help="pasta de dados guardada (não é alterada)")
ap.add_argument("--backend", default=str(Path(__file__).resolve().parents[2]), help="pasta backend da versão a medir")
ap.add_argument("--modelo", help="pasta do modelo semântico instalado (opcional)")
ap.add_argument("--repeticoes", type=int, default=10)
ap.add_argument("--saida")
args = ap.parse_args()
sys.path.insert(0, str(Path(args.backend) / "tests"))
sys.path.insert(0, str(Path(args.backend) / "tests" / "carga"))
from medir_carga import memoria_kb, req  # noqa: E402
from servidor_teste import Servidor  # noqa: E402


def memoria_total_kb(pid: int) -> tuple[int, int]:
    """RSS e pico do processo e de todos os descendentes (o modelo roda em processo auxiliar)."""
    pids, fila = [], [pid]
    while fila:
        p = fila.pop()
        pids.append(p)
        try:
            for t in Path(f"/proc/{p}/task").iterdir():
                fila += [int(x) for x in (t / "children").read_text().split()]
        except OSError:
            pass
    atual = pico = 0
    for p in pids:
        try:
            a, b = memoria_kb(p)
            atual, pico = atual + a, pico + b
        except OSError:
            pass
    return atual, pico


def por_processo(pid: int) -> dict:
    out, fila = {}, [(pid, "principal")]
    while fila:
        p, nome = fila.pop()
        try:
            out[f"{nome} ({p})"] = round(memoria_kb(p)[0] / 1024, 1)
            for t in Path(f"/proc/{p}/task").iterdir():
                fila += [(int(x), "auxiliar") for x in (t / "children").read_text().split()]
        except OSError:
            pass
    return out


def estat(ts: list[float]) -> dict:
    ts = sorted(ts)
    p95 = ts[min(len(ts) - 1, math.ceil(0.95 * len(ts)) - 1)]
    return {"n": len(ts), "mediana_ms": round(statistics.median(ts) * 1000), "p95_ms": round(p95 * 1000), "max_ms": round(ts[-1] * 1000)}


def medir(nome, f, n=None):
    ts, r = [], None
    try:
        for _ in range(n or args.repeticoes):
            t = time.perf_counter()
            r = f()
            ts.append(time.perf_counter() - t)
    except urllib.error.HTTPError as e:
        R["latencias"][nome] = {"indisponivel": f"HTTP {e.code}"}
        return None
    R["latencias"][nome] = estat(ts)
    print(nome, R["latencias"][nome], flush=True)
    return r


base = Path(tempfile.mkdtemp(prefix="episteme-008-"))
home = base / "home"
shutil.copytree(args.dados, home, ignore=shutil.ignore_patterns("backups"))
arq = home / "configuracao.json"
conf = json.loads(arq.read_text(encoding="utf-8"))
conf["pasta_dados"] = str(home / "dados")
arq.write_text(json.dumps(conf, ensure_ascii=False, indent=2), encoding="utf-8")
if args.modelo:
    os.environ["EPISTEME_MODELO_SEMANTICO"] = args.modelo
R: dict = {"backend": args.backend, "repeticoes": args.repeticoes, "latencias": {}}
srv = Servidor(home)
t = time.perf_counter()
tok = srv.iniciar()
R["abertura_s"] = round(time.perf_counter() - t, 2)
pid = srv.proc.pid
try:
    R["versao"] = req(tok, "/api/sistema/estado").get("versao")
    R["memoria_inicial_mb"] = round(memoria_total_kb(pid)[0] / 1024, 1)
    docs = req(tok, "/api/documentos")
    R["documentos"] = len(docs)
    R["paginas"] = sum(d.get("num_paginas") or 0 for d in docs)
    projetos = req(tok, "/api/projetos")
    medir("listar_biblioteca", lambda: req(tok, "/api/documentos"))
    medir("listar_projeto", lambda: req(tok, f"/api/documentos?projeto_id={projetos[0]['id']}"))
    consultas = {"palavra_comum": "policial", "frase": '"saúde mental"',
                 "booleana": '("saúde mental" OR "mental health") AND (policial OR police)', "natural": "saúde mental dos policiais"}
    for nome, q in consultas.items():
        r = medir(f"busca_lexical_{nome}", lambda q=q: req(tok, "/api/busca", "POST", {"consulta": q, "escopo": "biblioteca"}))
        if r:
            R.setdefault("totais", {})[f"busca_lexical_{nome}"] = r["total_paginas"]
    medir("busca_lexical_natural_sem_funcionais", lambda: req(tok, "/api/busca", "POST", {"consulta": consultas["natural"], "escopo": "biblioteca",
                                                                                            "ignorar_funcionais": True}))
    r = medir("busca_lexical_palavra_comum_ocultar_tipos", lambda: req(tok, "/api/busca", "POST", {
        "consulta": "policial", "escopo": "biblioteca", "ocultar_tipos": ["referencias", "pre_textual"]}), n=5)
    if r and r.get("filtragem"):
        R.setdefault("totais", {})["ocultar_tipos_palavra_comum"] = r["filtragem"]
    medir("busca_lexical_agrupada", lambda: req(tok, "/api/busca", "POST", {"consulta": "policial", "escopo": "biblioteca", "agrupar": True}))
    inv = req(tok, f"/api/projetos/{projetos[0]['id']}/investigacoes", "POST", {"titulo": "Medição 008"})
    xs = {}
    for nome in ("palavra_comum", "booleana", "frase"):
        e = req(tok, f"/api/investigacoes/{inv['id']}/estrategias", "POST", {"nome": nome, "expressao": consultas[nome], "escopo": {"base": "biblioteca"}})
        xs[nome] = medir(f"estrategia_lexical_{nome}", lambda e=e: req(tok, f"/api/estrategias/{e['id']}/executar", "POST", timeout=1800))
    e = req(tok, f"/api/investigacoes/{inv['id']}/estrategias", "POST", {"nome": "com opções", "expressao": consultas["palavra_comum"], "escopo": {"base": "biblioteca"},
                                                                       "parametros": {"filtros": {"ocultar_tipos": ["referencias", "pre_textual"]}}})
    r = medir("estrategia_lexical_palavra_comum_ocultar_tipos", lambda: req(tok, f"/api/estrategias/{e['id']}/executar", "POST", timeout=1800))
    if r:
        R.setdefault("totais", {})["estrategia_ocultar_tipos"] = (r.get("parametros") or {}).get("filtragem")
    x = xs["palavra_comum"]
    medir("resultados_agrupados_pagina_1", lambda: req(tok, f"/api/execucoes/{x['id']}/resultados?agrupar=true&limite=25"))
    medir("resultados_globais_pagina_50", lambda: req(tok, f"/api/execucoes/{x['id']}/resultados?agrupar=false&limite=100&deslocamento=5000"))
    a, b = xs["palavra_comum"]["id"], xs["booleana"]["id"]
    medir("comparar_contagens", lambda: req(tok, f"/api/investigacoes/{inv['id']}/comparar?a={a}&b={b}&listas=false"), n=5)
    medir("comparar_grupo_pagina_1", lambda: req(tok, f"/api/investigacoes/{inv['id']}/comparar/grupo?a={a}&b={b}&grupo=so_a&limite=20"), n=5)
    medir("exportar_investigacao_md", lambda: req(tok, f"/api/investigacoes/{inv['id']}/exportar?formato=md", timeout=600), n=5)
    medir("exportar_investigacao_docx", lambda: req(tok, f"/api/investigacoes/{inv['id']}/exportar?formato=docx", timeout=600), n=5)
    R["memoria_apos_exportar_mb"] = round(memoria_total_kb(pid)[0] / 1024, 1)
    medir("comparar_com_listas", lambda: req(tok, f"/api/investigacoes/{inv['id']}/comparar?a={a}&b={b}", timeout=600), n=3)
    sem = req(tok, "/api/semantica")
    R["semantica_disponivel"] = sem.get("disponivel")
    if sem.get("disponivel"):
        R["semantica_indice"] = {k: (sem.get("indice") or {}).get(k) for k in ("segmentos_ativos", "documentos")}
        q = "estresse ocupacional e saúde mental de policiais"
        t = time.perf_counter()
        req(tok, "/api/busca", "POST", {"consulta": q, "mecanismo": "semantico", "escopo": "biblioteca"}, timeout=600)
        R["semantica_primeira_consulta_com_carga_ms"] = round((time.perf_counter() - t) * 1000)
        medir("busca_semantica", lambda: req(tok, "/api/busca", "POST", {"consulta": q, "mecanismo": "semantico", "escopo": "biblioteca"}))
        medir("busca_semantica_filtros", lambda: req(tok, "/api/busca", "POST", {"consulta": q, "mecanismo": "semantico", "escopo": "biblioteca",
                                                                                  "exigir_termo": True, "ocultar_tipos": ["referencias"]}))
        medir("busca_hibrida", lambda: req(tok, "/api/busca", "POST", {"consulta": consultas["booleana"], "mecanismo": "hibrido", "escopo": "biblioteca"}))
        neg = medir("busca_semantica_controle_negativo", lambda: req(tok, "/api/busca", "POST", {
            "consulta": "Fotossíntese e desenvolvimento radicular de plantas tropicais", "mecanismo": "semantico", "escopo": "biblioteca"}), n=3)
        if neg and neg.get("diagnostico"):
            R["controle_negativo"] = {"total": neg["total"], "diagnostico": neg["diagnostico"]}
        for mec, expr, par in (("semantico", q, {"k": 200}), ("hibrido", consultas["booleana"], {"k": 200, "consulta_semantica": q})):
            e = req(tok, f"/api/investigacoes/{inv['id']}/estrategias", "POST",
                    {"nome": mec, "expressao": expr, "mecanismo": mec, "parametros": par, "escopo": {"base": "biblioteca"}})
            medir(f"estrategia_{mec}", lambda e=e: req(tok, f"/api/estrategias/{e['id']}/executar", "POST", timeout=1800))
        R["memoria_por_processo_mb"] = por_processo(pid)
    R["memoria_final_mb"], pico = (round(v / 1024, 1) for v in memoria_total_kb(pid))
    R["memoria_pico_soma_processos_mb"] = pico
    t = time.perf_counter()
    bk = req(tok, "/api/backups", "POST", timeout=3600)
    R["backup_s"] = round(time.perf_counter() - t, 1)
    R["backup_mb"] = round((bk.get("tamanho") or 0) / 1e6, 1)
finally:
    srv.parar()
    dados = home / "dados"
    R["disco_mb"] = {"banco": round(sum(f.stat().st_size for f in dados.glob("episteme.db*")) / 1e6, 1),
                     "indices": round(sum(f.stat().st_size for f in (dados / "indices").rglob("*") if f.is_file()) / 1e6, 1)}
    shutil.rmtree(base, ignore_errors=True)
texto = json.dumps(R, ensure_ascii=False, indent=1)
print(texto)
if args.saida:
    Path(args.saida).write_text(texto, encoding="utf-8")
