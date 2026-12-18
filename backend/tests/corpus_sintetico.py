"""Corpus sintético para testes de carga, OCR e layout (nenhum documento real).

Gera PDFs determinísticos:
- ``livro``: muitas páginas de texto corrido em português, com hifenização de fim de linha;
- ``duas_colunas``: páginas em duas colunas, em português ou inglês;
- ``digitalizado``: páginas só com imagem (sem camada de texto), feitas renderizando um PDF de
  texto e embutindo o bitmap como imagem — servem para testar OCR e a pesquisabilidade.
"""

from __future__ import annotations

import random
import zlib

from pdf_sintetico import _escapar

PALAVRAS_PT = (
    "atenção psicológica profissional segurança pública saúde mental estresse ocupacional programa "
    "acompanhamento avaliação instrumento entrevista policial militar prevenção sofrimento psíquico "
    "intervenção grupo institucional pesquisa qualitativa análise conteúdo categoria resultado método "
    "participante amostra critério validade confiabilidade questionário escala trabalho organização "
    "comunicação liderança apoio social enfrentamento resiliência bem-estar autocuidado vigilância "
    "treinamento formação desempenho trauma exposição evento crítico afastamento retorno adaptação"
).split()
PALAVRAS_EN = (
    "psychological support program police officers occupational stress mental health assessment "
    "intervention prevention study participants method results analysis qualitative interview "
    "reliability validity questionnaire scale organization leadership social support coping "
    "resilience well-being self-care training performance trauma exposure critical incident"
).split()


def _frases(rng: random.Random, palavras, n: int) -> str:
    out = []
    for _ in range(n):
        k = rng.randint(8, 18)
        f = " ".join(rng.choice(palavras) for _ in range(k))
        out.append(f[0].upper() + f[1:] + ".")
    return " ".join(out)


def quebrar_linhas(texto: str, largura: int, hifenizar: bool = True) -> list[str]:
    """Quebra em linhas; palavras longas no fim da linha são hifenizadas na metade."""
    linhas, atual = [], ""
    for p in texto.split():
        if len(atual) + 1 + len(p) <= largura:
            atual = f"{atual} {p}".strip()
            continue
        resto = largura - len(atual) - 2
        if hifenizar and "-" not in p and len(p) >= 8 and resto >= 4:
            corte = min(resto, len(p) - 4)
            linhas.append(f"{atual} {p[:corte]}-".strip())
            atual = p[corte:]
        else:
            linhas.append(atual)
            atual = p
    if atual:
        linhas.append(atual)
    return linhas


def _pdf(conteudos: list[bytes], imagens: list[tuple[int, int, bytes] | None] | None = None,
         titulo: str | None = None) -> bytes:
    """Monta um PDF com um fluxo de conteúdo por página e, opcionalmente, uma imagem por página
    (largura, altura, pixels em tons de cinza)."""
    objetos: list[bytes] = [b"", b""]
    fonte = 3
    objetos.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>")
    filhos = []
    for i, fluxo in enumerate(conteudos):
        recursos = b"/Font << /F1 %d 0 R >>" % fonte
        img = imagens[i] if imagens else None
        if img is not None:
            w, h, px = img
            dados = zlib.compress(px, 6)
            objetos.append(
                b"<< /Type /XObject /Subtype /Image /Width %d /Height %d /ColorSpace /DeviceGray "
                b"/BitsPerComponent 8 /Filter /FlateDecode /Length %d >>\nstream\n" % (w, h, len(dados))
                + dados + b"\nendstream"
            )
            recursos += b" /XObject << /Im1 %d 0 R >>" % len(objetos)
        objetos.append(b"<< /Length %d >>\nstream\n" % len(fluxo) + fluxo + b"\nendstream")
        conteudo = len(objetos)
        objetos.append(
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << " + recursos
            + b" >> /Contents %d 0 R >>" % conteudo
        )
        filhos.append(len(objetos))
    objetos[0] = b"<< /Type /Catalog /Pages 2 0 R >>"
    objetos[1] = b"<< /Type /Pages /Kids [%s] /Count %d >>" % (b" ".join(b"%d 0 R" % f for f in filhos), len(filhos))
    info = None
    if titulo:
        objetos.append(b"<< /Title (" + _escapar(titulo) + b") >>")
        info = len(objetos)
    saida = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offs = []
    for i, obj in enumerate(objetos, start=1):
        offs.append(len(saida))
        saida += b"%d 0 obj\n" % i + obj + b"\nendobj\n"
    xref = len(saida)
    saida += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objetos) + 1)
    for o in offs:
        saida += b"%010d 00000 n \n" % o
    trailer = b"<< /Size %d /Root 1 0 R" % (len(objetos) + 1) + (b" /Info %d 0 R" % info if info else b"")
    saida += b"trailer\n" + trailer + b" >>\nstartxref\n%d\n%%%%EOF\n" % xref
    return bytes(saida)


def _fluxo_coluna(linhas: list[str], x: int, y: int = 790, tamanho: int = 10, entrelinha: int = 13) -> bytes:
    partes = [b"BT /F1 %d Tf %d %d Td %d TL" % (tamanho, x, y, entrelinha)]
    for ln in linhas:
        partes.append(b"(" + _escapar(ln) + b") Tj T*")
    partes.append(b"ET")
    return b"\n".join(partes)


def livro(paginas: int, semente: int = 1, titulo: str | None = None, ingles: bool = False) -> bytes:
    rng = random.Random(semente)
    pal = PALAVRAS_EN if ingles else PALAVRAS_PT
    fluxos = []
    for n in range(paginas):
        linhas = quebrar_linhas(_frases(rng, pal, 30), 88)[:56]
        fluxos.append(_fluxo_coluna([f"Página sintética {n + 1}", *linhas], 60))
    return _pdf(fluxos, titulo=titulo)


def duas_colunas(paginas: int, semente: int = 2, ingles: bool = False, titulo: str | None = None) -> bytes:
    rng = random.Random(semente)
    pal = PALAVRAS_EN if ingles else PALAVRAS_PT
    fluxos = []
    for _ in range(paginas):
        esq = quebrar_linhas(_frases(rng, pal, 14), 44)[:55]
        dir_ = quebrar_linhas(_frases(rng, pal, 14), 44)[:55]
        fluxos.append(_fluxo_coluna(esq, 50) + b"\n" + _fluxo_coluna(dir_, 310))
    return _pdf(fluxos, titulo=titulo)


def digitalizado(linhas_por_pagina: list[list[str]], dpi: int = 150) -> bytes:
    """PDF só com imagens: cada página é o bitmap de uma página de texto (sem camada de texto)."""
    import pypdfium2 as pdfium  # noqa: PLC0415

    fonte = _pdf([_fluxo_coluna(ls, 60, 780, 14, 20) for ls in linhas_por_pagina])
    pdf = pdfium.PdfDocument(fonte)
    imagens, fluxos = [], []
    try:
        for i in range(len(pdf)):
            pg = pdf[i]
            bmp = pg.render(scale=dpi / 72, grayscale=True)
            w, h = bmp.width, bmp.height
            buf = bytes(bmp.buffer)
            stride = bmp.stride
            px = b"".join(buf[r * stride : r * stride + w] for r in range(h))
            imagens.append((w, h, px))
            fluxos.append(b"q 595 0 0 842 0 0 cm /Im1 Do Q")
            bmp.close()
            pg.close()
    finally:
        pdf.close()
    return _pdf(fluxos, imagens)


def sem_texto(paginas: int) -> bytes:
    """Páginas só com desenho vetorial (nenhum caractere): documento não pesquisável."""
    return _pdf([b"0.8 g 60 60 475 722 re f" for _ in range(paginas)])
