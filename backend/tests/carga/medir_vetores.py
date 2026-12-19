"""Tempo e memória da busca vetorial exata (int8, memmap) para volumes grandes, com vetores
aleatórios (PROMPT 006-C, §§9 e 15: estimativas de 100 mil a 500 mil páginas).

Uso: uv run python tests/carga/medir_vetores.py --segmentos 100000 500000 1000000 2000000
Não envolve modelo: mede só o armazenamento e a busca do índice.
"""

from __future__ import annotations

import argparse
import json
import statistics
import tempfile
import time
from pathlib import Path

import numpy as np

from episteme.servicos.semantica import IndiceVetorial


def rss():
    d = {}
    for ln in Path("/proc/self/status").read_text().splitlines():
        if ln.startswith(("VmRSS:", "VmHWM:")):
            d[ln.split(":")[0]] = round(int(ln.split()[1]) / 1024, 1)
    return d


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--segmentos", type=int, nargs="+", default=[100_000, 500_000])
    ap.add_argument("--por-documento", type=int, default=400)
    a = ap.parse_args()
    rng = np.random.default_rng(1)
    out = []
    for n in a.segmentos:
        pasta = Path(tempfile.mkdtemp(prefix="vetores-"))
        ix = IndiceVetorial(pasta, "bench", 384, "r")
        ndoc = n // a.por_documento
        t = time.perf_counter()
        for i in range(0, n, 200_000):
            m = min(200_000, n - i)
            v = rng.standard_normal((m, 384), dtype=np.float32)
            v /= np.linalg.norm(v, axis=1, keepdims=True)
            q = np.clip(np.rint(v * 127), -127, 127).astype(np.int8)
            with open(ix.arq_vetores, "ab") as f:
                f.write(q.tobytes())
            linhas = [(i + j, f"d{(i + j) // a.por_documento:07d}", j, 1, 0, 1, 10, "x", 1) for j in range(m)]
            ix.con.executemany("INSERT INTO segmento VALUES (?,?,?,?,?,?,?,?,?)", linhas)
        ix.con.executemany("INSERT INTO documento (documento_id, impressao, estado) VALUES (?, 'x', 'concluido')",
                           [(f"d{k:07d}",) for k in range(ndoc)])
        criar = time.perf_counter() - t
        todos = [f"d{k:07d}" for k in range(ndoc)]
        parte = todos[: max(1, ndoc // 10)]
        consulta = rng.standard_normal(384).astype(np.float32)
        consulta /= np.linalg.norm(consulta)
        t = time.perf_counter()
        ix._mapa()
        mapa = time.perf_counter() - t
        r0 = rss()
        tempos = {"biblioteca": [], "10%": []}
        for _ in range(3):
            for nome, esc in (("biblioteca", todos), ("10%", parte)):
                t = time.perf_counter()
                ix.buscar(consulta, esc, 200)
                tempos[nome].append(time.perf_counter() - t)
        r1 = rss()
        est = ix.estatisticas()
        out.append({"segmentos": n, "documentos": ndoc, "criacao_s": round(criar, 1), "carga_mapa_s": round(mapa, 2),
                    "busca_ms_mediana": {k: round(statistics.median(v) * 1000) for k, v in tempos.items()},
                    "disco_mb": round((est["bytes_vetores"] + est["bytes_metadados"]) / 1e6, 1), "bytes_por_segmento": est["bytes_por_segmento"],
                    "rss_mb": {"apos_mapa": r0["VmRSS"], "apos_buscas": r1["VmRSS"], "pico": r1["VmHWM"]}})
        print(json.dumps(out[-1]), flush=True)
        ix.fechar()
        for p in pasta.iterdir():
            p.unlink()
        pasta.rmdir()


if __name__ == "__main__":
    main()
