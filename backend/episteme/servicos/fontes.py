"""Fontes documentais rastreáveis e conferência textual automática (FIC-003, FIC-004, EVI-002).

Uma ``FonteDocumental`` liga um conteúdo do pesquisador (trecho de fichamento, célula de
matriz, definição de conceito, evidência de argumento) a um ponto do documento: SHA-256 do
arquivo, página física, página editorial COM A ORIGEM da informação, trecho e origem do texto.

Página editorial (INT-005): nunca é presumida.
- ``pesquisador_trecho``: confirmada pelo pesquisador para ESTE trecho;
- ``paginacao_confirmada``: a página física tem uma única página editorial cadastrada;
- ``sem_numero``: página cadastrada como sem numeração;
- ``ambigua``: a página física tem duas ou mais páginas editoriais (ex.: 108–109) e o
  pesquisador ainda não indicou qual; o valor guardado é o intervalo, não uma página;
- ``declarada_arquivo``: rótulo declarado pelo PDF, não conferido;
- ``nao_identificada``.

Conferência automática (sem IA), do mais estrito ao mais tolerante:
1. ``localizada``: o trecho aparece literalmente (espaços colapsados) no texto EXTRAÍDO da página;
2. ``localizada_normalizada``: só aparece no texto normalizado (ligaduras, hífen de fim de linha...);
3. ``ambigua``: só aparece ignorando maiúsculas, acentos, pontuação, espaços ou hifenização,
   ou atravessa a quebra de página, ou aparece em outra página que não a informada;
4. ``ocr``: a página é de OCR; o detalhe informa se o trecho foi encontrado no texto reconhecido;
5. ``nao_localizada``.
Localizar não é garantia: a conferência HUMANA do original continua necessária e é
registrada à parte (``conferido_em``).
"""

from __future__ import annotations

import re
import unicodedata

from sqlalchemy import select
from sqlalchemy.orm import Session

from episteme.modelos import Destaque, Documento, FonteDocumental, Pagina, PaginaEditorial, agora
from episteme.servicos.erros import ErroEpisteme, NaoEncontrado

ORIGENS_EDITORIAL = (
    "pesquisador_trecho", "paginacao_confirmada", "sem_numero", "ambigua", "declarada_arquivo", "nao_identificada",
)
_ESPACOS = re.compile(r"\s+")


def colapsar(t: str) -> str:
    return _ESPACOS.sub(" ", (t or "").replace("\ufffe", "-\n")).strip()


def dobrar_estrito(t: str) -> str:
    """Só letras e algarismos, sem acentos e em minúsculas (ignora pontuação, espaços e hífens)."""
    d = unicodedata.normalize("NFD", (t or "").casefold())
    return "".join(c for c in d if c.isalnum() and unicodedata.category(c) != "Mn")


def editorial_da_pagina(s: Session, did: str, fisica: int | None) -> tuple[str | None, str]:
    if fisica is None:
        return None, "nao_identificada"
    reg = s.scalar(select(PaginaEditorial).where(PaginaEditorial.documento_id == did, PaginaEditorial.pagina_fisica == fisica))
    if reg is not None:
        if reg.sem_numero:
            return None, "sem_numero"
        if reg.fim:
            return f"{reg.inicio}–{reg.fim}", "ambigua"
        return reg.inicio, "paginacao_confirmada"
    rotulo = s.scalar(select(Pagina.rotulo).where(Pagina.documento_id == did, Pagina.numero == fisica))
    if rotulo:
        return rotulo, "declarada_arquivo"
    return None, "nao_identificada"


def criar_fonte(
    s: Session,
    documento_id: str | None,
    pagina: int | None,
    trecho: str,
    pagina_editorial: str | None = None,
    destaque_id: str | None = None,
    origem_texto: str | None = None,
) -> FonteDocumental:
    doc = None
    if destaque_id:
        h = s.get(Destaque, destaque_id)
        if h is None:
            raise NaoEncontrado("Destaque não encontrado.")
        documento_id = h.documento_id
        pagina = h.pagina
        trecho = trecho or h.trecho
        if not pagina_editorial and h.pagina_editorial_inicio:
            pagina_editorial = h.pagina_editorial_inicio + (f"–{h.pagina_editorial_fim}" if h.pagina_editorial_fim else "")
    if documento_id:
        doc = s.get(Documento, documento_id)
        if doc is None:
            raise NaoEncontrado("Documento não encontrado.")
        total = doc.arquivo.num_paginas if doc.arquivo else None
        if pagina is not None and (pagina < 1 or (total and pagina > total)):
            raise ErroEpisteme("Página física inexistente no documento.")
    elif pagina is not None:
        raise ErroEpisteme("Informe o documento da página.")
    if pagina_editorial:
        pagina_editorial = pagina_editorial.strip()[:40]
        origem_ed = "pesquisador_trecho"
    elif doc is not None:
        pagina_editorial, origem_ed = editorial_da_pagina(s, doc.id, pagina)
    else:
        origem_ed = "nao_identificada"
    if origem_texto is None:
        origem_texto = "manual"
        if doc is not None and pagina is not None:
            o = s.scalar(select(Pagina.origem).where(Pagina.documento_id == doc.id, Pagina.numero == pagina))
            origem_texto = "ocr" if o == "ocr" else "camada_texto"
    f = FonteDocumental(
        documento_id=doc.id if doc else None,
        arquivo_sha256=doc.arquivo_sha256 if doc else None,
        pagina=pagina,
        pagina_editorial=pagina_editorial,
        pagina_editorial_origem=origem_ed,
        trecho=(trecho or "").strip(),
        origem_texto=origem_texto,
        destaque_id=destaque_id,
    )
    s.add(f)
    s.flush()
    verificar(s, f)
    return f


def confirmar_editorial(s: Session, f: FonteDocumental, pagina_editorial: str | None) -> None:
    if pagina_editorial and pagina_editorial.strip():
        f.pagina_editorial, f.pagina_editorial_origem = pagina_editorial.strip()[:40], "pesquisador_trecho"
    elif f.documento_id:
        f.pagina_editorial, f.pagina_editorial_origem = editorial_da_pagina(s, f.documento_id, f.pagina)
    else:
        f.pagina_editorial, f.pagina_editorial_origem = None, "nao_identificada"


def _nivel(trecho: str, bruto: str, normalizado: str) -> str | None:
    t = colapsar(trecho)
    if t and t in colapsar(bruto):
        return "literal"
    if t and t in colapsar(normalizado):
        return "normalizado"
    d = dobrar_estrito(trecho)
    if d and (d in dobrar_estrito(normalizado) or d in dobrar_estrito(bruto)):
        return "tolerante"
    return None


def verificar(s: Session, f: FonteDocumental) -> FonteDocumental:
    f.verificado_em = agora()
    if not f.trecho.strip():
        f.verificacao, f.verificacao_detalhe = "nao_verificada", "Sem trecho do documento para conferir."
        return f
    if not f.documento_id or f.pagina is None:
        f.verificacao, f.verificacao_detalhe = "nao_verificada", "Sem documento e página para conferir."
        return f
    doc = s.get(Documento, f.documento_id)
    if doc is None or doc.arquivo_sha256 != f.arquivo_sha256:
        f.verificacao = "nao_verificada"
        f.verificacao_detalhe = "O arquivo do documento não é mais o mesmo do momento do registro."
        return f
    paginas = {
        p.numero: p for p in s.execute(
            select(Pagina).where(Pagina.documento_id == f.documento_id, Pagina.numero.in_([f.pagina, f.pagina + 1]))
        ).scalars()
    }
    pg = paginas.get(f.pagina)
    if pg is None:
        f.verificacao, f.verificacao_detalhe = "nao_verificada", "A página ainda não foi indexada; conferência impossível."
        return f
    nivel = _nivel(f.trecho, pg.texto_extraido or "", pg.texto)
    if pg.origem == "ocr":
        f.verificacao = "ocr"
        f.verificacao_detalhe = (
            "Página reconhecida por OCR: " + ("o trecho foi encontrado no texto reconhecido" if nivel else
            "o trecho NÃO foi encontrado no texto reconhecido") + ". O OCR pode conter erros: confira no original."
        )
        return f
    if nivel == "literal":
        f.verificacao, f.verificacao_detalhe = "localizada", "Encontrado literalmente no texto extraído da página."
        return f
    if nivel == "normalizado":
        f.verificacao = "localizada_normalizada"
        f.verificacao_detalhe = (
            "Encontrado só no texto normalizado (ligaduras, espaços especiais ou hífen de fim de linha). "
            "Confira a forma literal no original."
        )
        return f
    if nivel == "tolerante":
        f.verificacao = "ambigua"
        f.verificacao_detalhe = (
            "Encontrado só ignorando maiúsculas/minúsculas, acentos, pontuação, espaços ou hifenização. "
            "A transcrição pode diferir do original."
        )
        return f
    seguinte = paginas.get(f.pagina + 1)
    if seguinte is not None and _nivel(
        f.trecho, (pg.texto_extraido or "") + "\n" + (seguinte.texto_extraido or ""), pg.texto + "\n" + seguinte.texto
    ):
        f.verificacao = "ambigua"
        f.verificacao_detalhe = f"O trecho atravessa a quebra entre as páginas físicas {f.pagina} e {f.pagina + 1}."
        return f
    d = dobrar_estrito(f.trecho)
    outras = [
        n for n, txt in s.execute(
            select(Pagina.numero, Pagina.texto).where(Pagina.documento_id == f.documento_id, Pagina.numero != f.pagina)
        ).all() if d and d in dobrar_estrito(txt)
    ]
    if outras:
        f.verificacao = "ambigua"
        lista = ", ".join(str(n) for n in outras[:10])
        f.verificacao_detalhe = f"Não encontrado na página {f.pagina}, mas encontrado na(s) página(s) física(s) {lista}."
        return f
    f.verificacao = "nao_localizada"
    f.verificacao_detalhe = (
        "Não encontrado no texto da página nem do documento. Pode ser transcrição diferente, texto em imagem "
        "ou ordem de leitura do PDF (colunas). Confira no original."
    )
    return f


def registrar_conferencia(f: FonteDocumental, conferida: bool, nota: str | None) -> None:
    f.conferido_em = agora() if conferida else None
    f.conferencia_nota = (nota or "").strip() or None


def fonte_saida(f: FonteDocumental | None, titulos: dict[str, str] | None = None) -> dict | None:
    if f is None:
        return None
    return {
        "id": f.id,
        "documento_id": f.documento_id,
        "documento_titulo": (titulos or {}).get(f.documento_id or ""),
        "arquivo_sha256": f.arquivo_sha256,
        "pagina": f.pagina,
        "pagina_editorial": f.pagina_editorial,
        "pagina_editorial_origem": f.pagina_editorial_origem,
        "trecho": f.trecho,
        "origem_texto": f.origem_texto,
        "destaque_id": f.destaque_id,
        "verificacao": f.verificacao,
        "verificacao_detalhe": f.verificacao_detalhe,
        "verificado_em": f.verificado_em,
        "conferido_em": f.conferido_em,
        "conferencia_nota": f.conferencia_nota,
    }


def copiar_fonte(s: Session, f: FonteDocumental | None) -> FonteDocumental | None:
    """Cópia independente (reutilização em outro projeto): editar a cópia não altera a original."""
    if f is None:
        return None
    n = FonteDocumental(**{c: getattr(f, c) for c in (
        "documento_id", "arquivo_sha256", "pagina", "pagina_editorial", "pagina_editorial_origem", "trecho",
        "origem_texto", "destaque_id", "verificacao", "verificacao_detalhe", "verificado_em", "conferido_em",
        "conferencia_nota",
    )})
    s.add(n)
    s.flush()
    return n
