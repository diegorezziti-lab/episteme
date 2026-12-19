"""Medição do módulo de Investigação (PROMPT 006-B, §13) sobre um corpus sintético de milhares de
páginas: tempo e memória de execução de estratégias booleanas, leitura dos resultados guardados,
comparação, reexecução e exportação. Usa o índice FTS5 existente (sem duplicar o texto).

    uv run python tests/carga/medir_investigacao.py [--saida relatorio.json]
"""

from __future__ import annotations

import argparse
import json
import resource
import sys
import tempfile
import time
import tracemalloc
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent))
import corpus_sintetico as C
from conftest import Estado, _cliente

from episteme.banco import migrar
from episteme.config import carregar

ESTRATEGIAS = {
    "homologacao": '("saúde mental" OR "mental health") AND (policial OR police)',
    "negacao": "policial AND (estresse OR trauma) NOT militar",
    "frase": '"estresse ocupacional"',
    "prefixo": "psicol* AND resili*",
}


def _medir(fn):
    tracemalloc.start()
    t = time.perf_counter()
    r = fn()
    dur = time.perf_counter() - t
    _, pico = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    return r, round(dur, 3), round(pico / 1e6, 1)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--saida")
    args = ap.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        import os

        os.environ["EPISTEME_HOME"] = str(Path(tmp) / "home")
        cfg = carregar(Path(tmp) / "home")
        cfg.garantir_pastas()
        migrar(cfg.banco)
        c = _cliente(cfg, Estado())
        arquivos = ([(f"livro-{i}.pdf", C.livro(900, semente=i)) for i in range(3)]
                    + [(f"livro-medio-{i}.pdf", C.livro(450, semente=10 + i)) for i in range(4)]
                    + [(f"artigo-en-{i}.pdf", C.duas_colunas(18, semente=30 + i, ingles=True)) for i in range(3)]
                    + [(f"relatorio-{i}.pdf", C.livro(90, semente=40 + i)) for i in range(7)]
                    + [("sem-texto.pdf", C.sem_texto(141))])
        pid = c.post("/api/projetos", json={"titulo": "Carga", "tipo": "livre"}).json()["id"]
        t0 = time.perf_counter()
        for nome, b in arquivos:
            r = c.post("/api/documentos/importar", files=[("arquivos", (nome, b, "application/pdf"))], data={"projeto_id": pid})
            assert r.status_code == 200, r.text
        c.app.state.indexador.processar_pendentes()
        preparo = round(time.perf_counter() - t0, 1)
        paginas = sum(d["num_paginas"] or 0 for d in c.get("/api/documentos").json())
        iid = c.post(f"/api/projetos/{pid}/investigacoes", json={"titulo": "Carga"}).json()["id"]
        rel = {"documentos": len(arquivos), "paginas": paginas, "importacao_e_indexacao_s": preparo, "estrategias": {}}
        execs = {}
        for nome, expr in ESTRATEGIAS.items():
            e = c.post(f"/api/investigacoes/{iid}/estrategias", json={"nome": nome, "expressao": expr}).json()
            x, dur, pico = _medir(lambda e=e: c.post(f"/api/estrategias/{e['id']}/executar").json())
            execs[nome] = x
            _, dur_res, pico_res = _medir(lambda x=x: c.get(f"/api/execucoes/{x['id']}/resultados?agrupar=true&limite=50").json())
            rel["estrategias"][nome] = {"expressao": expr, "paginas_encontradas": x["total_paginas"], "documentos": x["total_documentos"],
                                        "guardadas": x["resultados_guardados"], "truncada": x["truncada"], "execucao_s": dur,
                                        "pico_python_mb": pico, "leitura_resultados_s": dur_res, "pico_leitura_mb": pico_res}
        a, b = execs["homologacao"]["id"], execs["negacao"]["id"]
        _, rel["comparacao_s"], _ = _medir(lambda: c.get(f"/api/investigacoes/{iid}/comparar?a={a}&b={b}").json())
        _, rel["reexecucao_s"], _ = _medir(lambda: c.post(f"/api/execucoes/{a}/reexecutar").json())
        for r in c.get(f"/api/execucoes/{a}/resultados?limite=20").json()["resultados"]:
            c.put(f"/api/investigacoes/{iid}/classificacoes", json={"documento_id": r["documento_id"], "pagina": r["pagina"], "classe": "relevante"})
        md, rel["exportacao_md_s"], _ = _medir(lambda: c.get(f"/api/investigacoes/{iid}/exportar?formato=md"))
        assert md.status_code == 200
        dx, rel["exportacao_docx_s"], _ = _medir(lambda: c.get(f"/api/investigacoes/{iid}/exportar?formato=docx"))
        assert dx.status_code == 200
        rel["tamanho_banco_mb"] = round(cfg.banco.stat().st_size / 1e6, 1)
        rel["rss_max_processo_mb"] = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1)
        c.close()
        c.app.state.engine.dispose()
    texto = json.dumps(rel, ensure_ascii=False, indent=2)
    print(texto)
    if args.saida:
        Path(args.saida).write_text(texto, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
