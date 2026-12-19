"""Comparação lexical × semântica × híbrida no corpus sintético com gabarito (PROMPT 006-C, §16).

Uso (na pasta backend, com o extra "semantica" e um modelo instalado em uma pasta):

    uv run python tests/qualidade/avaliar_qualidade.py --modelo PASTA_DO_MODELO --saida resultado.json

Roda o Episteme no próprio processo, em pasta temporária: importa o corpus, indexa texto e vetores
e executa cada consulta como estratégia de investigação (registro completo) com os três mecanismos.
Métricas por consulta: P@5, P@10, R@10 e MRR (posição recíproca do primeiro relevante), sobre páginas.

Resultados neste corpus sintético NÃO provam validade científica geral; mostram o comportamento
dos mecanismos nas situações descritas no corpus.
"""

from __future__ import annotations

import argparse
import json
import os
import statistics
import sys
import tempfile
import time
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent))
sys.path.insert(0, str(AQUI))


def _rss_mb() -> float | None:
    try:
        for ln in Path("/proc/self/status").read_text().splitlines():
            if ln.startswith("VmRSS:"):
                return round(int(ln.split()[1]) / 1024, 1)
    except OSError:
        return None
    return None


def metricas(ranking: list[tuple[str, int]], relevantes: set[tuple[str, int]]) -> dict:
    def p_at(k):
        return sum(1 for x in ranking[:k] if x in relevantes) / k

    rr = 0.0
    for i, x in enumerate(ranking, start=1):
        if x in relevantes:
            rr = 1.0 / i
            break
    return {"P@5": round(p_at(5), 3), "P@10": round(p_at(10), 3),
            "R@10": round(sum(1 for x in ranking[:10] if x in relevantes) / len(relevantes), 3), "MRR": round(rr, 3),
            "R@todos": round(sum(1 for x in ranking if x in relevantes) / len(relevantes), 3), "devolvidas": len(ranking)}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--modelo", required=True, type=Path)
    ap.add_argument("--saida", type=Path)
    ap.add_argument("--k", type=int, default=20)
    ap.add_argument("--perfil", default="equilibrado")
    a = ap.parse_args()

    home = Path(tempfile.mkdtemp(prefix="episteme-qualidade-"))
    os.environ["EPISTEME_HOME"] = str(home)
    os.environ["EPISTEME_MODELO_SEMANTICO"] = str(a.modelo.resolve())

    from corpus_qualidade import CONSULTAS, DOCUMENTOS, linhas
    from fastapi.testclient import TestClient
    from pdf_sintetico import gerar_pdf

    from episteme.aplicacao import criar_app
    from episteme.banco import migrar
    from episteme.config import carregar

    cfg = carregar(home)
    cfg.garantir_pastas()
    migrar(cfg.banco)
    app = criar_app(cfg, "t" * 24, indexacao_automatica=False)
    c = TestClient(app, base_url="http://127.0.0.1:8765")
    c.cookies.set("episteme_sessao", "t" * 24)
    c.headers.update({"X-Episteme": "1"})

    codigo = {}
    for cod, d in DOCUMENTOS.items():
        pdf = gerar_pdf([linhas(p) for p in d["paginas"]])
        r = c.post("/api/documentos/importar", files=[("arquivos", (f"{cod}.pdf", pdf, "application/pdf"))]).json()
        codigo[r["resultados"][0]["documento_id"]] = cod
    app.state.indexador.processar_pendentes()

    sv = app.state.semantica
    rss0 = _rss_mb()
    r = c.put("/api/semantica/configuracao", json={"ativa": True, "perfil": a.perfil})
    assert r.status_code == 200, r.text
    c.post("/api/semantica/indexar", json={"tipo": "biblioteca"})
    t0 = time.perf_counter()
    sv.processar_pendentes()
    t_idx = time.perf_counter() - t0
    est = sv.estado()
    rss1 = _rss_mb()

    pid = c.post("/api/projetos", json={"titulo": "Qualidade", "tipo": "livre"}).json()["id"]
    iid = c.post(f"/api/projetos/{pid}/investigacoes", json={"titulo": "Comparação"}).json()["id"]

    def rodar(mec, expressao, parametros):
        e = c.post(f"/api/investigacoes/{iid}/estrategias", json={"nome": mec, "expressao": expressao, "mecanismo": mec,
                                                                  "parametros": parametros, "escopo": {"base": "biblioteca"}}).json()
        t = time.perf_counter()
        x = c.post(f"/api/estrategias/{e['id']}/executar")
        dt = time.perf_counter() - t
        assert x.status_code == 201, x.text
        res = c.get(f"/api/execucoes/{x.json()['id']}/resultados?agrupar=false&limite=200").json()["resultados"]
        return [(codigo[o["documento_id"]], o["pagina"]) for o in res], dt, res

    por_consulta = []
    tempos = {"lexical": [], "semantico": [], "hibrido": []}
    for q in CONSULTAS:
        rel = {tuple(x) for x in q["relevantes"]}
        linha = {"id": q["id"], "consulta": q["consulta"], "situacao": q["situacao"], "relevantes": sorted(rel)}
        for mec, expr, par in (("lexical", q["lexical"], {}), ("semantico", q["consulta"], {"k": a.k}),
                               ("hibrido", q["lexical"], {"k": a.k, "consulta_semantica": q["consulta"]})):
            rk, dt, res = rodar(mec, expr, par)
            tempos[mec].append(dt)
            m = metricas(rk, rel)
            m["top5"] = rk[:5]
            m["acertos_top10"] = [x for x in rk[:10] if x in rel]
            m["faltaram_top10"] = sorted(rel - set(rk[:10]))
            if mec == "semantico" and res:
                m["trecho_1"] = "".join(s["texto"] for s in res[0]["trecho"])[:160]
            linha[mec] = m
        por_consulta.append(linha)

    def media(mec, chave):
        return round(statistics.mean(x[mec][chave] for x in por_consulta), 3)

    resumo = {mec: {k: media(mec, k) for k in ("P@5", "P@10", "R@10", "MRR", "R@todos")} for mec in ("lexical", "semantico", "hibrido")}
    saida = {
        "modelo": est["modelo"], "perfil": a.perfil, "k": a.k, "documentos": len(DOCUMENTOS),
        "paginas": sum(len(d["paginas"]) for d in DOCUMENTOS.values()), "consultas": len(CONSULTAS),
        "indexacao_semantica_s": round(t_idx, 2), "segmentos": est["indice"]["segmentos_ativos"],
        "memoria_rss_mb": {"antes_do_modelo": rss0, "depois_da_indexacao": rss1},
        "tempo_consulta_ms_mediana": {k: round(statistics.median(v) * 1000, 1) for k, v in tempos.items()},
        "resumo": resumo, "por_consulta": por_consulta,
        "aviso": "Corpus sintético pequeno: resultados mostram comportamento nas situações testadas, não validade científica geral.",
    }
    txt = json.dumps(saida, ensure_ascii=False, indent=1)
    if a.saida:
        a.saida.write_text(txt, encoding="utf-8")
    print(json.dumps({k: saida[k] for k in ("modelo", "indexacao_semantica_s", "segmentos", "memoria_rss_mb", "tempo_consulta_ms_mediana", "resumo")},
                     ensure_ascii=False, indent=1))
    c.close()
    app.state.semantica.parar()


if __name__ == "__main__":
    main()
