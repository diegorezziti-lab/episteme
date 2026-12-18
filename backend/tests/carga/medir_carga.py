"""Teste de carga representativo (PROMPT 005, item 13): ~25 PDFs sintéticos, > 5.500 páginas,
incluindo livros extensos, documentos sem camada de texto e páginas em duas colunas.

Executa o Episteme real (processo separado, pasta temporária), importa tudo de uma vez, como a
interface faz, e mede durante a indexação a latência de operações interativas (listar a
biblioteca, buscar, gravar estado de leitura, criar destaque, abrir PDF), a memória máxima do
processo e os tempos de importação e indexação.

    uv run python tests/carga/medir_carga.py [--saida relatorio.json] [--sem-texto-ocr]
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
import tempfile
import threading
import time
import urllib.request
import uuid
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent))
import corpus_sintetico as C  # noqa: E402
from servidor_teste import HOST, PORTA, Servidor  # noqa: E402

OP = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def req(tok, caminho, metodo="GET", corpo=None, dados=None, tipo=None, timeout=120):
    cab = {"Host": f"{HOST}:{PORTA}", "Cookie": f"episteme_sessao={tok}"}
    if metodo != "GET":
        cab["X-Episteme"] = "1"
    if corpo is not None:
        dados = json.dumps(corpo).encode()
        tipo = "application/json"
    if tipo:
        cab["Content-Type"] = tipo
    r = OP.open(urllib.request.Request(f"http://{HOST}:{PORTA}{caminho}", data=dados, method=metodo, headers=cab), timeout=timeout)
    corpo_r = r.read()
    return json.loads(corpo_r) if r.headers.get("content-type", "").startswith("application/json") else corpo_r


def corpus(pasta: Path) -> list[Path]:
    specs = (
        [("livro-extenso-%d.pdf" % i, lambda i=i: C.livro(900, semente=i)) for i in range(3)]
        + [("livro-medio-%d.pdf" % i, lambda i=i: C.livro(450, semente=10 + i)) for i in range(4)]
        + [("artigo-duas-colunas-pt-%d.pdf" % i, lambda i=i: C.duas_colunas(24, semente=20 + i)) for i in range(4)]
        + [("artigo-duas-colunas-en-%d.pdf" % i, lambda i=i: C.duas_colunas(18, semente=30 + i, ingles=True)) for i in range(3)]
        + [("relatorio-%d.pdf" % i, lambda i=i: C.livro(90, semente=40 + i)) for i in range(7)]
        + [("livro-sem-camada-de-texto-%d.pdf" % i, lambda i=i: C.sem_texto(141 + i)) for i in range(2)]
        + [("documento-digitalizado.pdf", lambda: C.digitalizado([[f"Documento digitalizado sintético página {n}", "Saúde mental e prevenção no trabalho policial."] for n in range(1, 9)]))]
    )
    arquivos = []
    for nome, f in specs:
        p = pasta / nome
        p.write_bytes(f())
        arquivos.append(p)
    return arquivos


def multipart(arquivos: list[Path]) -> tuple[bytes, str]:
    b = uuid.uuid4().hex
    partes = []
    for a in arquivos:
        partes.append(f"--{b}\r\nContent-Disposition: form-data; name=\"arquivos\"; filename=\"{a.name}\"\r\nContent-Type: application/pdf\r\n\r\n".encode() + a.read_bytes() + b"\r\n")
    partes.append(f"--{b}--\r\n".encode())
    return b"".join(partes), f"multipart/form-data; boundary={b}"


def memoria_kb(pid: int) -> tuple[int, int]:
    atual = pico = 0
    for ln in Path(f"/proc/{pid}/status").read_text().splitlines():
        if ln.startswith("VmRSS:"):
            atual = int(ln.split()[1])
        elif ln.startswith("VmHWM:"):
            pico = int(ln.split()[1])
    return atual, pico


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--saida")
    args = ap.parse_args()
    base = Path(tempfile.mkdtemp(prefix="episteme-carga-"))
    pdfs = base / "pdfs"
    pdfs.mkdir()
    t0 = time.perf_counter()
    arquivos = corpus(pdfs)
    print(f"corpus: {len(arquivos)} PDFs gerados em {time.perf_counter() - t0:.1f}s")

    srv = Servidor(base / "home")
    tok = srv.iniciar()
    pid = srv.proc.pid
    resultado: dict = {"arquivos": len(arquivos)}
    try:
        corpo, tipo = multipart(arquivos)
        t = time.perf_counter()
        r = req(tok, "/api/documentos/importar", "POST", dados=corpo, tipo=tipo, timeout=600)
        resultado["tempo_importacao_s"] = round(time.perf_counter() - t, 2)
        docs = [x for x in r["resultados"] if x["status"] == "importado"]
        resultado["paginas_importadas"] = sum(x["num_paginas"] or 0 for x in docs)
        print(f"importação: {len(docs)} documentos, {resultado['paginas_importadas']} páginas em {resultado['tempo_importacao_s']}s")
        alvo = docs[-3]["documento_id"]  # um relatório pequeno, para ler/destacar durante a indexação

        lat: dict[str, list[float]] = {k: [] for k in ("listar", "indexacao", "busca", "leitura", "destaque", "pdf", "documento")}
        erros: list[str] = []
        fim = threading.Event()
        mem_max = [0]

        def interagir():
            n = 0
            while not fim.is_set():
                ops = {
                    "listar": lambda: req(tok, "/api/documentos"),
                    "indexacao": lambda: req(tok, "/api/indexacao"),
                    "busca": lambda: req(tok, "/api/busca", "POST", {"consulta": "saúde mental"}),
                    "leitura": lambda: req(tok, f"/api/documentos/{alvo}/leitura", "PUT", {"projeto_id": None, "pagina": 1 + n % 5, "zoom": "1"}),
                    "destaque": lambda: req(tok, f"/api/documentos/{alvo}/destaques", "POST", {"pagina": 1, "cor": "amarelo", "trecho": "teste de carga", "retangulos": [[0.1, 0.1, 0.2, 0.02]]}),
                    "pdf": lambda: req(tok, f"/api/documentos/{alvo}/arquivo"),
                    "documento": lambda: req(tok, f"/api/documentos/{alvo}"),
                }
                for nome, f in ops.items():
                    if nome == "destaque" and n % 10:
                        continue
                    t = time.perf_counter()
                    try:
                        f()
                        lat[nome].append(time.perf_counter() - t)
                    except Exception as e:  # noqa: BLE001
                        erros.append(f"{nome}: {type(e).__name__}: {e}"[:200])
                mem_max[0] = max(mem_max[0], memoria_kb(pid)[0])
                n += 1
                fim.wait(0.25)

        th = threading.Thread(target=interagir, daemon=True)
        th.start()
        t = time.perf_counter()
        while True:
            ix = req(tok, "/api/indexacao")
            if not ix["pendentes"] and not ix["processando"]:
                break
            if time.perf_counter() - t > 3600:
                erros.append("indexação não terminou em 1 h")
                break
            time.sleep(1)
        resultado["tempo_indexacao_s"] = round(time.perf_counter() - t, 1)
        fim.set()
        th.join()
        _, pico = memoria_kb(pid)
        resultado["memoria_rss_max_mb_amostrada"] = round(mem_max[0] / 1024, 1)
        resultado["memoria_pico_vmhwm_mb"] = round(pico / 1024, 1)
        resultado["latencia_durante_indexacao_ms"] = {
            k: {"n": len(v), "mediana": round(statistics.median(v) * 1000), "p95": round(sorted(v)[int(len(v) * 0.95) - 1] * 1000) if len(v) > 1 else None, "max": round(max(v) * 1000)}
            for k, v in lat.items() if v
        }
        t = time.perf_counter()
        b = req(tok, "/api/busca", "POST", {"consulta": '"saúde mental"'})
        resultado["busca_apos_indexacao_ms"] = round((time.perf_counter() - t) * 1000)
        resultado["busca_apos_indexacao_paginas"] = b["total_paginas"]
        resultado["erros"] = erros[:20]
        resultado["documentos"] = [{k: d.get(k) for k in ("indexacao",)} | {"nome": d.get("nome_original")} for d in req(tok, "/api/documentos")]
    finally:
        srv.parar()
    texto = json.dumps(resultado, ensure_ascii=False, indent=1)
    print(texto[:4000])
    if args.saida:
        Path(args.saida).write_text(texto, encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
