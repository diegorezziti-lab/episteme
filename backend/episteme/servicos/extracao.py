"""Extração de texto por página com PDFium (pypdfium2).

Regras de integridade:
- O texto extraído é DERIVADO do original e marcado com a origem ``camada_texto``.
- Página sem nenhum caractere visível na camada textual (típico de página digitalizada ou em branco)
  não recebe texto inventado: fica vazia e marcada ``sem_texto``.
- Página cujo texto parece corrompido (caracteres de substituição ou de controle em
  excesso) é marcada ``problema``. O texto é mantido como veio, para conferência.
- A numeração editorial (rótulo de página) só é registrada quando o próprio PDF a declara.

O PDFium não é seguro para uso concorrente entre threads: toda chamada passa por
``TRAVA_PDFIUM``. A trava é obtida por página, para não bloquear importações durante
a indexação de um livro inteiro.
"""

from __future__ import annotations

import threading
import unicodedata
from collections.abc import Iterator
from dataclasses import dataclass
from importlib.metadata import version
from pathlib import Path

import pypdfium2 as pdfium

from episteme.servicos import normalizacao

TRAVA_PDFIUM = threading.RLock()
EXTRATOR = f"pypdfium2 {version('pypdfium2')}"
MINIMO_CARACTERES = 1  # nenhum caractere visível = página sem camada de texto


@dataclass
class PaginaExtraida:
    numero: int  # página física, começando em 1
    rotulo: str | None
    texto: str  # normalizado (provisório: vocabulário só da página; o final usa o documento)
    estado: str  # ok | sem_texto | problema
    texto_extraido: str = ""  # exatamente como o PDFium entregou
    ajustes: dict | None = None


def normalizar_texto(texto: str) -> str:
    """Normalização conservadora (ver ``servicos/normalizacao.py``), com vocabulário da própria página."""
    return normalizacao.normalizar(texto).texto


def avaliar(texto: str) -> str:
    visiveis = [c for c in texto if not c.isspace()]
    if len(visiveis) < MINIMO_CARACTERES:
        return "sem_texto"
    suspeitos = sum(
        1
        for c in visiveis
        if c == "\ufffd" or unicodedata.category(c) in ("Cc", "Co", "Cs", "Cn")
    )
    if suspeitos / len(visiveis) > 0.10:
        return "problema"
    return "ok"


def _rotulo(pdf: pdfium.PdfDocument, indice: int) -> str | None:
    try:
        r = pdf.get_page_label(indice)
    except Exception:  # noqa: BLE001 - rótulos são opcionais e às vezes malformados
        return None
    r = (r or "").strip()
    return r[:40] or None


def contar_paginas(caminho: Path) -> int:
    with TRAVA_PDFIUM:
        pdf = pdfium.PdfDocument(str(caminho))
        try:
            return len(pdf)
        finally:
            pdf.close()


def extrair_paginas(caminho: Path, inicio: int = 1) -> Iterator[PaginaExtraida]:
    """Gera as páginas a partir de ``inicio`` (1-based), uma de cada vez.

    Apenas uma página fica na memória por vez; o documento permanece aberto durante a iteração.
    """
    with TRAVA_PDFIUM:
        pdf = pdfium.PdfDocument(str(caminho))
        total = len(pdf)
    try:
        for indice in range(max(0, inicio - 1), total):
            with TRAVA_PDFIUM:
                pagina = pdf[indice]
                try:
                    tp = pagina.get_textpage()
                    try:
                        texto = tp.get_text_range()
                    finally:
                        tp.close()
                finally:
                    pagina.close()
                rotulo = _rotulo(pdf, indice)
            r = normalizacao.normalizar(texto)
            estado = avaliar(r.texto)
            yield PaginaExtraida(indice + 1, rotulo, r.texto, estado, texto, r.ajustes.como_dict())
    finally:
        with TRAVA_PDFIUM:
            pdf.close()


def metadados_info(caminho: Path) -> dict[str, str]:
    """Dicionário de informações do PDF (Title, Author...), sem interpretação."""
    with TRAVA_PDFIUM:
        pdf = pdfium.PdfDocument(str(caminho))
        try:
            return {k: (v or "").strip() for k, v in pdf.get_metadata_dict().items()}
        finally:
            pdf.close()


def sumario(caminho: Path, limite: int = 500) -> list[dict]:
    """Sumário (marcadores) declarado no PDF: título, nível e página física."""
    itens: list[dict] = []
    with TRAVA_PDFIUM:
        pdf = pdfium.PdfDocument(str(caminho))
        try:
            for item in pdf.get_toc(max_depth=6):
                if len(itens) >= limite:
                    break
                destino = None
                try:
                    d = item.get_dest()
                    destino = d.get_index() if d is not None else None
                except Exception:  # noqa: BLE001 - destino ausente ou externo
                    destino = None
                itens.append(
                    {
                        "titulo": (item.get_title() or "").strip()[:300],
                        "nivel": item.level,
                        "pagina": destino + 1 if destino is not None and destino >= 0 else None,
                    }
                )
        except Exception:  # noqa: BLE001 - sumários malformados são ignorados
            pass
        finally:
            pdf.close()
    return itens
