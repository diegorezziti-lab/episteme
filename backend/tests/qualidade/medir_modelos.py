"""Velocidade e memória dos modelos candidatos na CPU, com trechos do tamanho real da segmentação
(PROMPT 006-C, §7). Uso: uv run python tests/qualidade/medir_modelos.py PASTA_MODELO [--threads 4] [--lote 16]"""

from __future__ import annotations

import argparse
import json
import random
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from corpus_sintetico import _frases

from episteme.servicos.semantica import Codificador, segmentar


def rss_mb():
    for ln in Path("/proc/self/status").read_text().splitlines():
        if ln.startswith(("VmRSS:", "VmHWM:")):
            yield ln.split(":")[0], round(int(ln.split()[1]) / 1024, 1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pasta", type=Path)
    ap.add_argument("--threads", type=int, default=4)
    ap.add_argument("--lote", type=int, default=16)
    ap.add_argument("--n", type=int, default=320)
    a = ap.parse_args()
    import corpus_sintetico as cs

    rng = random.Random(7)
    paginas = [(i + 1, _frases(rng, cs.PALAVRAS_PT if i % 3 else cs.PALAVRAS_EN, 26)) for i in range(120)]
    segs, _ = segmentar(paginas)
    textos = [s.texto for s in segs][: a.n]
    m0 = dict(rss_mb())
    t = time.perf_counter()
    cod = Codificador(a.pasta, a.threads)
    carga = time.perf_counter() - t
    m1 = dict(rss_mb())
    ntok = [len(e.ids) for e in cod.tok.encode_batch([(cod.manifesto.get("prefixo_passagem") or "") + x for x in textos])]
    truncados = sum(1 for x in textos if len(cod.tok.encode(x).ids) >= int(cod.manifesto["max_tokens"]))
    cod.codificar(textos[:4], "passagem")
    t = time.perf_counter()
    for i in range(0, len(textos), a.lote):
        cod.codificar(textos[i:i + a.lote], "passagem")
    dt = time.perf_counter() - t
    q = []
    for x in ["estresse ocupacional em policiais", "coping strategies after critical incidents", "avaliação psicológica de candidatos"] * 5:
        t = time.perf_counter()
        cod.codificar([x], "consulta")
        q.append(time.perf_counter() - t)
    m2 = dict(rss_mb())
    print(json.dumps({"modelo": cod.manifesto["id"], "threads": a.threads, "lote": a.lote, "trechos": len(textos),
                      "palavras_por_trecho_media": round(sum(len(x.split()) for x in textos) / len(textos), 1),
                      "tokens_por_trecho_media": round(sum(ntok) / len(ntok), 1), "trechos_truncados": truncados,
                      "carga_modelo_s": round(carga, 2), "trechos_por_s": round(len(textos) / dt, 1),
                      "consulta_ms_mediana": round(sorted(q)[len(q) // 2] * 1000, 1),
                      "rss_mb": {"antes": m0["VmRSS"], "modelo_carregado": m1["VmRSS"], "depois": m2["VmRSS"], "pico": m2["VmHWM"]}},
                     ensure_ascii=False))


if __name__ == "__main__":
    main()
