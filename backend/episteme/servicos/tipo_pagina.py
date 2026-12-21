"""Identificação CONSERVADORA do tipo provável de uma página (PROMPT 007, §6.2).

Serve para o pesquisador, se quiser, ocultar ou deixar por último páginas que provavelmente não são
corpo do texto: listas de referências e páginas pré-textuais (ficha catalográfica, sumário,
agradecimentos, dedicatória, listas de figuras/tabelas/siglas). Nada é removido do índice: a
identificação é calculada na hora, a partir do texto já extraído, por regras simples e documentadas
(sem segundo modelo de IA), e só tem efeito quando o pesquisador escolhe um filtro.

Regras (escolhidas para errar para o lado de "corpo"):

- referências: título de seção (REFERÊNCIAS, BIBLIOGRAFIA, REFERENCES…) seguido de ao menos 2
  entradas no formato "SOBRENOME, X." / "Sobrenome, X."; OU ao menos 4 linhas iniciadas por entrada
  de referência e que representem ao menos 20% das linhas da página, com ao menos 3 anos (19xx/20xx);
- pré-textual: só nas primeiras 15 páginas físicas e com marcador explícito (ficha catalográfica,
  "Dados Internacionais de Catalogação", ISBN junto de "direitos reservados", título SUMÁRIO/ÍNDICE/
  CONTENTS com ao menos 4 linhas terminadas em número de página, AGRADECIMENTOS, DEDICATÓRIA, LISTA DE…);
- todo o resto: "corpo" (texto não identificado como referências nem pré-textual).

Limitações declaradas: cabeçalhos/rodapés repetidos e metadados de publicação (ISSN, "Recebido em")
dividem a página com o texto do artigo e não são classificados como tipo de página; páginas de
referências sem nenhuma entrada no formato SOBRENOME, X. (ex.: estilo numérico [1]) continuam "corpo".
"""

from __future__ import annotations

import re

TIPOS = {
    "referencias": "provável lista de referências",
    "pre_textual": "provável página pré-textual",
    "corpo": "corpo do texto (não identificado como referências nem pré-textual)",
}
VERSAO_REGRAS = 1

_TITULO_REF = re.compile(r"^\s*(\d+(\.\d+)*\s*)?(REFER[ÊE]NCIAS(\s+BIBLIOGR[ÁA]FICAS)?|BIBLIOGRAFIA|REFERENCES|BIBLIOGRAPHY|OBRAS\s+CITADAS"
                         r"|Refer[êe]ncias(\s+bibliogr[áa]ficas)?|Bibliografia|References|Bibliography)\s*$")
# "SILVA, A." / "SILVA, Ana" / "Silva, A." / "SOUZA-LIMA, J." / "D'ÁVILA, M."
_ENTRADA = re.compile(r"^\s*[A-ZÀ-Ý][A-ZÀ-Ý'’\-]+(\s+[A-ZÀ-Ý][A-ZÀ-Ý'’\-]+)?,\s+[A-ZÀ-Ý]"
                      r"|^\s*[A-ZÀ-Ý][a-zà-ÿ'’\-]+(\s+[A-ZÀ-Ý][a-zà-ÿ'’\-]+)?,\s+[A-ZÀ-Ý]\.")
_ANO = re.compile(r"\b(1[89]\d\d|20\d\d)\b")
_CATALOGO = re.compile(r"ficha\s+catalogr[áa]fica|dados\s+internacionais\s+de\s+cataloga[çc][ãa]o|catalogação\s+na\s+(publica[çc][ãa]o|fonte)",
                       re.IGNORECASE)
_DIREITOS = re.compile(r"todos\s+os\s+direitos\s+reservados|all\s+rights\s+reserved", re.IGNORECASE)
_ISBN = re.compile(r"\bISBN\b")
_TITULO_SUMARIO = re.compile(r"^\s*(SUM[ÁA]RIO|[ÍI]NDICE|CONTENTS|TABLE\s+OF\s+CONTENTS|Sum[áa]rio|Contents)\s*$")
_LINHA_SUMARIO = re.compile(r"(\.{3,}|…{2,}|\s{3,})\s*\d{1,4}\s*$|\s\d{1,4}\s*$")
_TITULO_PRE = re.compile(r"^\s*(AGRADECIMENTOS?|DEDICAT[ÓO]RIA|EP[ÍI]GRAFE|ACKNOWLEDG(E)?MENTS?|LISTA\s+DE\s+(FIGURAS|TABELAS|QUADROS|"
                         r"ILUSTRA[ÇC][ÕO]ES|ABREVIATURAS|SIGLAS|GR[ÁA]FICOS))\s*$")
LIMITE_PRE_TEXTUAL = 15


def classificar(texto: str | None, numero: int) -> tuple[str, str | None]:
    """(tipo, motivo). ``motivo`` explica a regra que identificou o tipo; None para "corpo"."""
    linhas = [ln for ln in (texto or "").splitlines() if ln.strip()]
    if not linhas:
        return "corpo", None
    entradas = sum(1 for ln in linhas if _ENTRADA.match(ln))
    anos = len(_ANO.findall(texto or ""))
    for i, ln in enumerate(linhas):
        if _TITULO_REF.match(ln) and sum(1 for x in linhas[i + 1:] if _ENTRADA.match(x)) >= 2:
            return "referencias", f"título “{ln.strip()}” seguido de entradas de referência"
    if entradas >= 4 and entradas / len(linhas) >= 0.2 and anos >= 3:
        return "referencias", f"{entradas} de {len(linhas)} linhas começam como entrada de referência (SOBRENOME, X.)"
    if numero <= LIMITE_PRE_TEXTUAL:
        if _CATALOGO.search(texto or ""):
            return "pre_textual", "ficha catalográfica"
        if _ISBN.search(texto or "") and _DIREITOS.search(texto or ""):
            return "pre_textual", "página de créditos (ISBN e direitos reservados)"
        for i, ln in enumerate(linhas):
            if _TITULO_SUMARIO.match(ln) and sum(1 for x in linhas[i + 1:] if _LINHA_SUMARIO.search(x)) >= 4:
                return "pre_textual", "sumário"
            if _TITULO_PRE.match(ln) and i <= 2:
                return "pre_textual", f"título “{ln.strip()}”"
    return "corpo", None


_CACHE: dict[tuple[int, str | None], tuple[str, str | None]] = {}
_CACHE_MAX = 200_000  # só o resultado (tipo, motivo) fica em memória, não o texto


def _cache(pagina_id: int, impressao: str | None, numero: int, texto: str) -> tuple[str, str | None]:
    if impressao is None:  # sem identificação do texto: não há como invalidar, calcula sempre
        return classificar(texto, numero)
    ch = (pagina_id, impressao)
    r = _CACHE.get(ch)
    if r is None:
        if len(_CACHE) >= _CACHE_MAX:
            _CACHE.clear()
        r = _CACHE[ch] = classificar(texto, numero)
    return r


def classificar_paginas(s, ids: list[int]) -> dict[int, tuple[str, str | None]]:
    """Tipo provável de cada página (por id), lendo o texto atual. Cache em memória por
    (id, impressão do texto): reindexar a página invalida a entrada."""
    from sqlalchemy import text as sql

    out: dict[int, tuple[str, str | None]] = {}
    ids = [i for i in dict.fromkeys(ids) if i is not None]
    for i in range(0, len(ids), 500):
        lote = ids[i:i + 500]
        ps = {f"i{n}": v for n, v in enumerate(lote)}
        for pid, numero, imp, txt in s.execute(sql(
                f"SELECT id, numero, impressao, texto FROM pagina WHERE id IN ({', '.join(':' + k for k in ps)})"), ps).all():
            out[pid] = _cache(pid, imp, numero, txt or "")
    return out


def classificar_pares(s, pares: list[tuple[str, int]]) -> dict[tuple[str, int], tuple[str, str | None]]:
    """Como ``classificar_paginas``, por (documento, página física)."""
    import json

    from sqlalchemy import text as sql

    pares = list(dict.fromkeys(pares))
    ids: dict[int, tuple[str, int]] = {}
    for i in range(0, len(pares), 400):
        for pid, did, num in s.execute(sql(
                "SELECT p.id, p.documento_id, p.numero FROM pagina p JOIN json_each(:k) j "
                "ON p.documento_id = json_extract(j.value, '$[0]') AND p.numero = json_extract(j.value, '$[1]')"),
                {"k": json.dumps([list(x) for x in pares[i:i + 400]])}).all():
            ids[pid] = (did, num)
    return {ids[pid]: t for pid, t in classificar_paginas(s, list(ids)).items()}
