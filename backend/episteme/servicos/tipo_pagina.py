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

Versão 2 das regras (PROMPT 008, §6.1):

- entradas também no estilo autor-data em linha ("Silva, A. B., & Souza, C. (2019).") e numérico
  ("[12] Silva AB," / "12. Silva AB,"), e linhas com DOI;
- cabeçalhos e rodapés repetidos (linhas iguais, a menos dos números, no topo ou no pé das páginas
  vizinhas do mesmo documento) são desconsiderados antes de contar linhas;
- página MISTA: texto do corpo seguido do título de referências e de entradas (ou entradas no topo,
  continuando a lista anterior, seguidas de texto). Fica com o tipo "mista", que NÃO é ocultado pelo
  filtro de referências (tem texto do corpo); o motivo diz o que foi visto;
- continuação: página sem título, mas com entradas de referência, logo depois de uma página de
  referências ou mista do mesmo documento, é "referencias" com o motivo "continuação da página N".

Limitações declaradas: metadados de publicação (ISSN, "Recebido em") dividem a página com o texto do
artigo e não são classificados; listas sem nenhum dos formatos de entrada acima continuam "corpo";
a continuação só olha a página anterior imediata.
"""

from __future__ import annotations

import re

TIPOS = {
    "referencias": "provável lista de referências",
    "pre_textual": "provável página pré-textual",
    "mista": "provável página mista (corpo do texto e parte de uma lista de referências)",
    "corpo": "corpo do texto (não identificado como referências nem pré-textual)",
}
VERSAO_REGRAS = 2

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


# 008: estilo autor-data em linha e numérico; DOI
_APA = re.compile(r"[A-ZÀ-Ý][a-zà-ÿ'’\-]+,\s+(?:[A-ZÀ-Ý]\.\s*){1,3}(?:,\s*(?:&|and|e)?\s*|\s*\((?:19|20)\d\d[a-z]?\)|\s*&)")
_NUMERICA = re.compile(r"^\s*(\[\d{1,3}\]|\d{1,3}\.)\s+[A-ZÀ-Ý][A-Za-zà-ÿ'’\-]+,?\s+[A-Z]{1,3}[,.\s]")
_DOI = re.compile(r"\bdoi\b|doi\.org/|\b10\.\d{4,9}/", re.IGNORECASE)
_ANO_PAREN = re.compile(r"\((?:19|20)\d\d[a-z]?\)")


def _entrada(ln: str) -> bool:
    return bool(_ENTRADA.match(ln) or _NUMERICA.match(ln) or _APA.match(ln.lstrip()))


def _sinais(ln: str) -> int:
    """Quantos indícios de referência a linha tem (entrada no início, entrada em linha, DOI)."""
    return int(_entrada(ln)) + len(_APA.findall(ln)) // 2 + int(bool(_DOI.search(ln)))


def _chave_linha(ln: str) -> str:
    return re.sub(r"\d+", "#", ln.strip().casefold())


def remover_repetidas(linhas: list[str], vizinhas: list[str | None]) -> tuple[list[str], int]:
    """Tira do topo e do pé (até 2 linhas de cada lado) as linhas que se repetem, a menos dos números,
    no topo ou no pé de uma página vizinha (cabeçalho/rodapé corrido)."""
    topo: set[str] = set()
    pe: set[str] = set()
    for v in vizinhas:
        if v:
            ls = [x for x in v.splitlines() if x.strip()]
            topo.update(_chave_linha(x) for x in ls[:3])
            pe.update(_chave_linha(x) for x in ls[-3:])
    if not topo:
        return linhas, 0
    # cabeçalho se compara com o topo das vizinhas; rodapé, com o pé (texto corrido não se confunde)
    ini, fim = 0, len(linhas)
    while ini < min(2, fim) and _chave_linha(linhas[ini]) in topo and len(linhas[ini]) <= 120:
        ini += 1
    while fim > ini and len(linhas) - fim < 2 and _chave_linha(linhas[fim - 1]) in pe and len(linhas[fim - 1]) <= 120:
        fim -= 1
    return linhas[ini:fim], ini + len(linhas) - fim


def _prosa(ln: str) -> bool:
    return len(ln.strip()) >= 40 and not _sinais(ln) and not _ANO.search(ln)


def _densa(linhas: list[str], texto: str) -> tuple[bool, int]:
    # mesmas condições da 0.4.3 inicial, avaliadas da mais barata para a mais cara (sem anos, nada a contar)
    if len(_ANO.findall(texto)) < 3:
        return False, 0
    entradas = sum(1 for ln in linhas if _entrada(ln))
    if entradas >= 4 and entradas / len(linhas) >= 0.2:
        return True, entradas
    # entradas quebradas em várias linhas (colunas): densidade de indícios + anos entre parênteses ou DOI
    if len(_ANO_PAREN.findall(texto)) >= 3 or len(_DOI.findall(texto)) >= 2:
        sinais = sum(_sinais(ln) for ln in linhas)
        if sinais >= 5 and sinais / len(linhas) >= 0.15:
            return True, entradas
    return False, entradas


def candidata(texto: str, numero: int) -> bool:
    """Página que PODE não ser corpo: só para ela as vizinhas são lidas. Sem título de referências, com
    menos de 2 entradas, menos de 2 anos entre parênteses ou DOI e fora das primeiras páginas, o resultado
    é "corpo" com ou sem as vizinhas (mesmas regras de ``classificar``)."""
    if numero <= LIMITE_PRE_TEXTUAL:
        return True
    n = 0
    for _ in _ANO_PAREN.finditer(texto):
        n += 1
        if n >= 2:
            return True
    if "10." in texto or "doi" in texto.lower():  # pré-teste barato antes da expressão do DOI
        for _ in _DOI.finditer(texto):
            n += 1
            if n >= 2:
                return True
    n = 0
    for ln in texto.splitlines():
        if _TITULO_REF.match(ln):
            return True
        if ln.strip() and _entrada(ln):
            n += 1
            if n >= 2:
                return True
    return False


def classificar(texto: str | None, numero: int, anterior: str | None = None, seguinte: str | None = None,
                tipo_anterior: str | None = None) -> tuple[str, str | None]:
    """(tipo, motivo). ``motivo`` explica a regra que identificou o tipo; None para "corpo".
    ``anterior``/``seguinte``: texto das páginas vizinhas do mesmo documento (cabeçalhos/rodapés);
    ``tipo_anterior``: tipo da página anterior (continuação de lista)."""
    brutas = [ln for ln in (texto or "").splitlines() if ln.strip()]
    if not brutas:
        return "corpo", None
    linhas, repetidas = remover_repetidas(brutas, [anterior, seguinte])
    if not linhas:
        return "corpo", None
    txt = "\n".join(linhas)
    obs = f" ({repetidas} linha(s) de cabeçalho/rodapé repetido desconsiderada(s))" if repetidas else ""
    for i, ln in enumerate(linhas):
        if _TITULO_REF.match(ln) and sum(1 for x in linhas[i + 1:] if _entrada(x)) >= 2:
            prosa_antes = sum(1 for x in linhas[:i] if _prosa(x))
            if prosa_antes >= 3 and prosa_antes >= 0.25 * len(linhas):
                return "mista", f"{prosa_antes} linha(s) de texto antes do título “{ln.strip()}” e das entradas de referência{obs}"
            return "referencias", f"título “{ln.strip()}” seguido de entradas de referência{obs}"
    densa, entradas = _densa(linhas, txt)
    if densa:
        return "referencias", f"{entradas} de {len(linhas)} linhas começam como entrada de referência{obs}" if entradas >= 4 else \
            f"indícios de referência em {sum(1 for x in linhas if _sinais(x))} de {len(linhas)} linhas, com anos e DOI{obs}"
    if tipo_anterior in ("referencias", "mista"):
        # continuação: entradas no começo da página, logo depois de uma página de referências
        topo = linhas[: max(4, len(linhas) // 2)]
        ent_topo = sum(1 for x in topo if _entrada(x))
        if ent_topo >= 2 and len(_ANO.findall("\n".join(topo))) >= 2:
            depois = linhas[len(topo):]
            prosa_depois = sum(1 for x in depois if _prosa(x))
            ent_depois = sum(1 for x in depois if _entrada(x))
            if prosa_depois >= 3 and ent_depois == 0:
                return "mista", f"entradas de referência no topo, continuando a página {numero - 1}, seguidas de {prosa_depois} linha(s) de texto{obs}"
            return "referencias", f"continuação da lista de referências da página {numero - 1} ({ent_topo} entrada(s) no topo){obs}"
    if numero <= LIMITE_PRE_TEXTUAL:
        if _CATALOGO.search(txt):
            return "pre_textual", "ficha catalográfica"
        if _ISBN.search(txt) and _DIREITOS.search(txt):
            return "pre_textual", "página de créditos (ISBN e direitos reservados)"
        for i, ln in enumerate(linhas):
            if _TITULO_SUMARIO.match(ln) and sum(1 for x in linhas[i + 1:] if _LINHA_SUMARIO.search(x)) >= 4:
                return "pre_textual", "sumário"
            if _TITULO_PRE.match(ln) and i <= 2:
                return "pre_textual", f"título “{ln.strip()}”"
    return "corpo", None


_CACHE: dict[tuple, tuple[str, str | None]] = {}
_CACHE_MAX = 200_000  # só o resultado (tipo, motivo) fica em memória, não o texto


_CANDIDATA: dict[tuple[int, str], bool] = {}


def classificar_paginas(s, ids: list[int]) -> dict[int, tuple[str, str | None]]:
    """Tipo provável de cada página (por id), lendo o texto atual dela e, só para as candidatas, das
    vizinhas (cabeçalhos, continuação). Cache em memória por (id, impressões da página e das vizinhas,
    versão das regras): reindexar qualquer uma invalida a entrada. Com o cache cheio, o texto não é lido."""
    import json

    from sqlalchemy import text as sql

    def guardar(ch, r):
        if len(_CACHE) >= _CACHE_MAX:
            _CACHE.clear()
            _CANDIDATA.clear()
        _CACHE[ch] = r

    out: dict[int, tuple[str, str | None]] = {}
    ids = [i for i in dict.fromkeys(ids) if i is not None]
    for i in range(0, len(ids), 500):
        lote = ids[i:i + 500]
        meta = s.execute(sql("SELECT p.id, p.documento_id, p.numero, p.impressao FROM pagina p "
                             "WHERE p.id IN (SELECT value FROM json_each(:ids))"), {"ids": json.dumps(lote)}).all()
        faltam, cand = [], []
        for pid, d, n, imp in meta:
            c = _CANDIDATA.get((pid, imp)) if imp is not None else None
            if c is False:
                out[pid] = ("corpo", None)  # sem indício nenhum: corpo, qualquer que seja a vizinha
            elif c is True:
                cand.append((pid, d, n, imp, None))  # texto só será lido se faltar no cache
            else:
                faltam.append((pid, d, n, imp))
        if faltam:
            textos = dict(s.execute(sql("SELECT p.id, p.texto FROM pagina p WHERE p.id IN (SELECT value FROM json_each(:ids))"),
                                    {"ids": json.dumps([x[0] for x in faltam])}).all())
            for pid, d, n, imp in faltam:
                txt = textos.get(pid) or ""
                c = candidata(txt, n)
                if imp is not None:
                    _CANDIDATA[(pid, imp)] = c
                if c:
                    cand.append((pid, d, n, imp, txt))
                else:
                    out[pid] = ("corpo", None)
        if not cand:
            continue
        # vizinhas (anterior, a anterior a ela e a seguinte) só das páginas candidatas: primeiro só as
        # impressões (chave do cache); o texto delas só é lido para as páginas que faltam no cache
        imp_viz: dict[tuple[str, int], str | None] = {(d, n): imp for _, d, n, imp, _ in cand}
        chaves = {(d, n + k) for _, d, n, _, _ in cand for k in (-2, -1, 1)} - set(imp_viz)
        sql_viz = ("SELECT p.documento_id, p.numero, p.impressao{} FROM pagina p JOIN json_each(:k) j "
                   "ON p.documento_id = json_extract(j.value, '$[0]') AND p.numero = json_extract(j.value, '$[1]')")
        if chaves:
            for d, n, imp in s.execute(sql(sql_viz.format("")), {"k": json.dumps([list(x) for x in chaves])}).all():
                imp_viz[(d, n)] = imp
        pend = []
        for pid, d, n, imp, txt in cand:
            ch = (pid, imp, imp_viz.get((d, n - 1)), imp_viz.get((d, n - 2)), imp_viz.get((d, n + 1)), VERSAO_REGRAS)
            r = _CACHE.get(ch) if imp is not None else None
            if r is None:
                pend.append((pid, d, n, imp, txt, ch))
            else:
                out[pid] = r
        if not pend:
            continue
        sem_texto = [x[0] for x in pend if x[4] is None]
        if sem_texto:
            textos = dict(s.execute(sql("SELECT p.id, p.texto FROM pagina p WHERE p.id IN (SELECT value FROM json_each(:ids))"),
                                    {"ids": json.dumps(sem_texto)}).all())
            pend = [(pid, d, n, imp, txt if txt is not None else (textos.get(pid) or ""), ch) for pid, d, n, imp, txt, ch in pend]
        viz: dict[tuple[str, int], str] = {(d, n): t for _, d, n, _, t, _ in pend}
        faltam_viz = {(d, n + k) for _, d, n, _, _, _ in pend for k in (-2, -1, 1)} - set(viz)
        for _, d, n, _, t in cand:
            if t is not None and (d, n) in faltam_viz:
                viz[(d, n)] = t
                faltam_viz.discard((d, n))
        if faltam_viz:
            for d, n, _imp, t in s.execute(sql(sql_viz.format(", p.texto")), {"k": json.dumps([list(x) for x in faltam_viz])}).all():
                viz[(d, n)] = t or ""
        for pid, d, n, imp, txt, ch in pend:
            ant, ant2, seg = viz.get((d, n - 1)), viz.get((d, n - 2)), viz.get((d, n + 1))
            tipo_ant = classificar(ant, n - 1, ant2, txt)[0] if ant is not None else None
            r = classificar(txt, n, ant, seg, tipo_ant)
            if imp is not None:
                guardar(ch, r)
            out[pid] = r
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
