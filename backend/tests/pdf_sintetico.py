"""Gerador mínimo de PDFs sintéticos para testes (sem dependências).

Produz PDFs válidos com texto em Helvetica/WinAnsi (suporta acentos do português).
Usado somente para testes e para o corpus sintético de demonstração.
"""

from __future__ import annotations

from pathlib import Path


def _escapar(texto: str) -> bytes:
    b = texto.encode("cp1252")
    return b.replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(b")", b"\\)")


def gerar_pdf(
    paginas: list[list[str]],
    titulo_info: str | None = None,
    autor_info: str | None = None,
    rotulos: str | None = None,
    sumario: list[tuple[str, int]] | None = None,
) -> bytes:
    """``paginas``: lista de páginas; cada página é uma lista de linhas de texto.

    ``rotulos``: corpo de um dicionário /PageLabels (ex.: ``"/Nums [0 << /S /r >> 2 << /S /D >>]"``).
    ``sumario``: marcadores (título, índice da página começando em 0).
    """
    objetos: list[bytes] = []

    def add(conteudo: bytes) -> int:
        objetos.append(conteudo)
        return len(objetos)

    catalogo = add(b"")  # 1, preenchido depois
    paginas_obj = add(b"")  # 2
    fonte = add(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>")
    filhos = []
    for linhas in paginas:
        partes = [b"BT /F1 12 Tf 72 770 Td 16 TL"]
        for i, linha in enumerate(linhas):
            partes.append(b"(" + _escapar(linha) + b") Tj T*")
        partes.append(b"ET")
        fluxo = b"\n".join(partes)
        conteudo = add(b"<< /Length %d >>\nstream\n" % len(fluxo) + fluxo + b"\nendstream")
        pagina = add(
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
            b"/Resources << /Font << /F1 %d 0 R >> >> /Contents %d 0 R >>" % (fonte, conteudo)
        )
        filhos.append(pagina)
    extra_cat = b""
    if rotulos:
        extra_cat += b" /PageLabels << " + rotulos.encode("ascii") + b" >>"
    if sumario:
        raiz_sum = add(b"")
        itens = [add(b"") for _ in sumario]
        for k, (tit, idx) in enumerate(sumario):
            d = b"<< /Title (" + _escapar(tit) + b") /Parent %d 0 R /Dest [%d 0 R /Fit]" % (raiz_sum, filhos[idx])
            if k > 0:
                d += b" /Prev %d 0 R" % itens[k - 1]
            if k < len(itens) - 1:
                d += b" /Next %d 0 R" % itens[k + 1]
            objetos[itens[k] - 1] = d + b" >>"
        objetos[raiz_sum - 1] = b"<< /Type /Outlines /First %d 0 R /Last %d 0 R /Count %d >>" % (
            itens[0], itens[-1], len(itens)
        )
        extra_cat += b" /Outlines %d 0 R" % raiz_sum
    objetos[catalogo - 1] = b"<< /Type /Catalog /Pages 2 0 R" + extra_cat + b" >>"
    objetos[paginas_obj - 1] = b"<< /Type /Pages /Kids [%s] /Count %d >>" % (
        b" ".join(b"%d 0 R" % f for f in filhos),
        len(filhos),
    )
    info = None
    if titulo_info or autor_info:
        corpo = b""
        if titulo_info:
            corpo += b" /Title (" + _escapar(titulo_info) + b")"
        if autor_info:
            corpo += b" /Author (" + _escapar(autor_info) + b")"
        info = add(b"<<" + corpo + b" >>")

    saida = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = []
    for i, obj in enumerate(objetos, start=1):
        offsets.append(len(saida))
        saida += b"%d 0 obj\n" % i + obj + b"\nendobj\n"
    xref = len(saida)
    saida += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objetos) + 1)
    for off in offsets:
        saida += b"%010d 00000 n \n" % off
    trailer = b"<< /Size %d /Root 1 0 R" % (len(objetos) + 1)
    if info:
        trailer += b" /Info %d 0 R" % info
    saida += b"trailer\n" + trailer + b" >>\nstartxref\n%d\n%%%%EOF\n" % xref
    return bytes(saida)


def salvar(caminho: Path, paginas: list[list[str]]) -> Path:
    caminho.write_bytes(gerar_pdf(paginas))
    return caminho
