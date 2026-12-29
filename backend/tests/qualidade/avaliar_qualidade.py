"""Comparação lexical × semântica × híbrida no corpus sintético com gabarito (PROMPT 006-C, §16).

Uso (na pasta backend, com o extra "semantica" e um modelo instalado em uma pasta):

    uv run python tests/qualidade/avaliar_qualidade.py --modelo PASTA_DO_MODELO --saida resultado.json

Roda o Episteme no próprio processo, em pasta temporária: importa o corpus, indexa texto e vetores
e executa cada consulta como estratégia de investigação (registro completo) com os três mecanismos.
Métricas por consulta: P@5, P@10, R@10, MRR (posição recíproca do primeiro relevante) e nDCG@10
(relevância binária), sobre páginas. 008: a mesma ferramenta roda na 0.4.2 e na 0.4.3 (opções que a
versão não conhece são descartadas por ela e aparecem iguais à configuração sem a opção).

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
    if not relevantes:  # controle negativo: não há o que acertar; registra-se o que foi devolvido
        return {"P@5": None, "P@10": None, "R@10": None, "MRR": None, "nDCG@10": None, "R@todos": None, "devolvidas": len(ranking)}
    import math

    dcg = sum(1 / math.log2(i + 1) for i, x in enumerate(ranking[:10], start=1) if x in relevantes)
    idcg = sum(1 / math.log2(i + 1) for i in range(1, min(10, len(relevantes)) + 1))

    def p_at(k):
        return sum(1 for x in ranking[:k] if x in relevantes) / k

    rr = 0.0
    for i, x in enumerate(ranking, start=1):
        if x in relevantes:
            rr = 1.0 / i
            break
    return {"P@5": round(p_at(5), 3), "P@10": round(p_at(10), 3),
            "R@10": round(sum(1 for x in ranking[:10] if x in relevantes) / len(relevantes), 3), "MRR": round(rr, 3),
            "nDCG@10": round(dcg / idcg, 3), "R@todos": round(sum(1 for x in ranking if x in relevantes) / len(relevantes), 3), "devolvidas": len(ranking)}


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
        pdf = gerar_pdf([linhas(p) if isinstance(p, str) else p for p in d["paginas"]])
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
        det = c.get(f"/api/execucoes/{x.json()['id']}").json()
        res = c.get(f"/api/execucoes/{x.json()['id']}/resultados?agrupar=false&limite=2000").json()["resultados"]
        return [(codigo[o["documento_id"]], o["pagina"]) for o in res], dt, res, det

    # 007: "v0.4.0" = comportamento padrão (nenhuma opção); "007" = opções explícitas da v0.4.1.
    # As opções nunca são aplicadas por padrão: aqui são escolhidas para medir o efeito.
    ocultar = {"ocultar_tipos": ["pre_textual", "referencias"]}
    configs = [
        ("lexical", "lexical", lambda q: q["lexical"], {}),
        ("lexical+ocultar", "lexical", lambda q: q["lexical"], {"filtros": ocultar}),
        ("lexical_natural", "lexical", lambda q: q["consulta"], {}),
        ("lexical_natural+funcionais", "lexical", lambda q: q["consulta"], {"filtros": {"ignorar_funcionais": True}}),
        ("lexical_natural+funcionais+ocultar", "lexical", lambda q: q["consulta"], {"filtros": {"ignorar_funcionais": True, **ocultar}}),
        ("semantico", "semantico", lambda q: q["consulta"], {"k": a.k}),
        ("semantico+ocultar", "semantico", lambda q: q["consulta"], {"k": a.k, "filtros": ocultar}),
        ("semantico+ocultar+exigir_termo", "semantico", lambda q: q["consulta"], {"k": a.k, "filtros": {**ocultar, "exigir_termo": True}}),
        ("hibrido", "hibrido", lambda q: q["lexical"], {"k": a.k}),
        ("hibrido+ocultar", "hibrido", lambda q: q["lexical"], {"k": a.k, "filtros": ocultar}),
        # 008: termos discriminativos (opção explícita; a 0.4.2 não a conhece e a descarta)
        ("semantico+ocultar+discriminativos", "semantico", lambda q: q["consulta"], {"k": a.k, "filtros": {**ocultar, "termos_discriminativos": True}}),
        ("hibrido+ocultar+discriminativos", "hibrido", lambda q: q["lexical"], {"k": a.k, "filtros": {**ocultar, "termos_discriminativos": True}}),
    ]
    por_consulta = []
    tempos: dict[str, list] = {nome: [] for nome, *_ in configs}
    for q in CONSULTAS:
        rel = {tuple(x) for x in q["relevantes"]}
        linha = {"id": q["id"], "consulta": q["consulta"], "situacao": q["situacao"], "relevantes": sorted(rel)}
        for nome, mec, expr, par in configs:
            par = dict(par)
            if mec == "hibrido":
                par["consulta_semantica"] = q["consulta"]
            rk, dt, res, det = rodar(mec, expr(q), par)
            tempos[nome].append(dt)
            m = metricas(rk, rel)
            m["top5"] = rk[:5]
            m["distratores_top10"] = sum(1 for x in rk[:10] if x[0] == "D23")
            if rel:
                m["acertos_top10"] = [x for x in rk[:10] if x in rel]
                m["faltaram_top10"] = sorted(rel - set(rk[:10]))
            pm = det.get("parametros") or {}
            if pm.get("filtragem"):
                m["ocultadas"] = pm["filtragem"].get("ocultadas")
            if pm.get("palavras_funcionais"):
                m["funcionais_ignoradas"] = pm["palavras_funcionais"].get("ignoradas")
            dg = pm.get("diagnostico") or {}
            if dg.get("similaridade"):
                m["similaridade"] = dg["similaridade"]
            if dg.get("termos_consulta"):
                m["paginas_com_termo"] = dg["termos_consulta"]["com_algum_termo"]
            if dg.get("composicao"):
                m["composicao"] = dg["composicao"]
            linha[nome] = m
        por_consulta.append(linha)

    positivas = [x for x in por_consulta if x["relevantes"]]
    negativas = [x for x in por_consulta if not x["relevantes"]]

    def media(nome, chave):
        return round(statistics.mean(x[nome][chave] for x in positivas), 3)

    resumo = {nome: {k: media(nome, k) for k in ("P@5", "P@10", "R@10", "MRR", "nDCG@10", "R@todos")} | {
        "distratores_top10_total": sum(x[nome]["distratores_top10"] for x in positivas)} for nome, *_ in configs}
    resumo_negativos = {x["id"]: {nome: {k: x[nome].get(k) for k in ("devolvidas", "similaridade", "paginas_com_termo") if k in x[nome]}
                                  for nome, *_ in configs} for x in negativas}
    from episteme import __version__

    saida = {
        "versao_episteme": __version__,
        "modelo": est["modelo"], "perfil": a.perfil, "k": a.k, "documentos": len(DOCUMENTOS),
        "paginas": sum(len(d["paginas"]) for d in DOCUMENTOS.values()), "consultas": len(CONSULTAS),
        "consultas_positivas": len(positivas), "controles_negativos": len(negativas),
        "indexacao_semantica_s": round(t_idx, 2), "segmentos": est["indice"]["segmentos_ativos"],
        "memoria_rss_mb": {"antes_do_modelo": rss0, "depois_da_indexacao": rss1},
        "tempo_consulta_ms_mediana": {k: round(statistics.median(v) * 1000, 1) for k, v in tempos.items()},
        "resumo": resumo, "resumo_negativos": resumo_negativos, "por_consulta": por_consulta,
        "aviso": "Corpus sintético pequeno: resultados mostram comportamento nas situações testadas, não validade científica geral.",
    }
    txt = json.dumps(saida, ensure_ascii=False, indent=1)
    if a.saida:
        a.saida.write_text(txt, encoding="utf-8")
    print(json.dumps({k: saida[k] for k in ("modelo", "indexacao_semantica_s", "segmentos", "memoria_rss_mb", "tempo_consulta_ms_mediana", "resumo",
                                            "resumo_negativos")},
                     ensure_ascii=False, indent=1))
    c.close()
    app.state.semantica.parar()


if __name__ == "__main__":
    main()
