"""Referências e chamadas de citação no padrão ABNT (NBR 6023 e NBR 10520), SÓ com metadados aprovados.

- Usa exclusivamente a versão atual dos metadados aprovados pelo pesquisador; sugestões
  (arquivo, Crossref) nunca entram numa referência.
- Nada é completado: um elemento ausente é omitido e listado em ``pendencias``; a referência
  fica marcada como incompleta. Não se usa "[S. l.]" ou "[s. n.]", porque isso afirmaria que a
  fonte não traz o dado, e o programa só sabe que o metadado não foi preenchido.
- A chamada de citação usa a página EDITORIAL apenas quando confirmada; caso contrário
  informa a pendência e a página física, sem presumir.
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from episteme.modelos import Documento, MetadadoDocumento
from episteme.servicos import autores as A

Segmento = dict  # {"texto": str, "negrito": bool}


def metadados_aprovados(s: Session, did: str) -> MetadadoDocumento | None:
    return s.execute(
        select(MetadadoDocumento).where(MetadadoDocumento.documento_id == did)
        .order_by(MetadadoDocumento.versao.desc()).limit(1)
    ).scalar_one_or_none()


def _autoria(m: MetadadoDocumento) -> tuple[str | None, list[str]]:
    nomes = list(m.autores or [])
    if not nomes:
        if m.emissor:
            return m.emissor.upper(), []
        return None, ["autoria"]
    formas = [A.abnt(n) for n in nomes]
    if len(formas) > 3:
        return f"{formas[0]} et al.", []
    return "; ".join(formas), []


def _ponto(t: str) -> str:
    t = t.rstrip()
    return t if t.endswith((".", "?", "!")) else t + "."


def referencia(s: Session, did: str | None) -> dict:
    """{"segmentos": [...], "texto": str, "completa": bool, "pendencias": [...], "documento_id": ...}"""
    if not did:
        return {"documento_id": None, "segmentos": [], "texto": "", "completa": False, "pendencias": ["documento"]}
    doc = s.get(Documento, did)
    m = metadados_aprovados(s, did) if doc else None
    if doc is None or m is None:
        nome = doc.arquivo.nome_original if doc and doc.arquivo else "documento"
        return {"documento_id": did, "segmentos": [{"texto": f"[Sem metadados aprovados: {nome}]", "negrito": False}],
                "texto": f"[Sem metadados aprovados: {nome}]", "completa": False, "pendencias": ["metadados aprovados"]}
    pend: list[str] = []
    segs: list[Segmento] = []

    def add(texto: str, negrito: bool = False) -> None:
        segs.append({"texto": texto, "negrito": negrito})

    autoria, falta = _autoria(m)
    pend += falta
    if autoria:
        add(_ponto(autoria) + " ")
    tipo = m.tipo_documento or ""
    if not m.titulo:
        pend.append("título")
    ano = (m.ano or (m.data_publicacao or "")[:4] or "").strip()
    if not ano:
        pend.append("ano")
    local_editora = ""
    if m.local_publicacao and m.editora:
        local_editora = f"{m.local_publicacao}: {m.editora}"
    elif m.editora:
        local_editora = m.editora
        pend.append("local de publicação")
    elif m.local_publicacao:
        local_editora = m.local_publicacao
        pend.append("editora")

    if tipo == "artigo":
        if m.titulo:
            add(_ponto(m.titulo) + " ")
        if m.periodico:
            add(m.periodico, True)
        else:
            pend.append("periódico")
        partes = []
        if m.volume:
            partes.append(f"v. {m.volume}")
        if m.numero:
            partes.append(f"n. {m.numero}")
        if m.paginas:
            partes.append(f"p. {m.paginas}")
        else:
            pend.append("páginas do artigo")
        if ano:
            partes.append(ano)
        add((", " if m.periodico and partes else "") + ", ".join(partes) + ".")
        if m.doi:
            add(f" DOI: {m.doi}.")
    elif tipo == "capitulo":
        if m.titulo:
            add(_ponto(m.titulo) + " ")
        add("In: ")
        if m.periodico:
            add(m.periodico, True)
            add(". ")
        else:
            pend.append("título da obra (campo periódico/obra)")
        cauda = ", ".join(x for x in (local_editora, ano) if x)
        if cauda:
            add(cauda + ". ")
        if m.paginas:
            add(f"p. {m.paginas}.")
        else:
            pend.append("páginas do capítulo")
    elif tipo == "tese_dissertacao":
        if m.titulo:
            add(m.titulo, True)
            add(". ")
        if ano:
            add(ano + ". ")
        pend.append("grau, instituição e local de defesa (campos ainda não cadastrados)")
    else:  # livro, norma, relatório, documento institucional, outro
        if m.titulo:
            add(m.titulo, True)
            add(". ")
        if m.edicao:
            add(_ponto(m.edicao if "ed" in m.edicao.lower() else f"{m.edicao}. ed") + " ")
        if tipo in ("norma",) and m.numero_norma:
            add(f"{m.numero_norma}. ")
        cauda = ", ".join(x for x in (local_editora, ano) if x)
        if cauda:
            add(cauda + ".")
        elif tipo == "livro":
            pend.append("local e editora")
        if m.numero_paginas and tipo == "livro":
            add(f" {m.numero_paginas} p.")
    if m.url and not m.doi:
        add(f" Disponível em: {m.url}.")
        if not m.data_disponibilizacao:
            pend.append("data de acesso")
    texto = "".join(x["texto"] for x in segs).strip()
    return {"documento_id": did, "segmentos": segs, "texto": texto, "completa": not pend, "pendencias": pend}


def chamada(s: Session, did: str | None, pagina_editorial: str | None, origem_editorial: str | None,
            pagina_fisica: int | None) -> dict:
    """Chamada autor-data (SOBRENOME, ano, p. X). Só usa página editorial confirmada."""
    pend: list[str] = []
    m = metadados_aprovados(s, did) if did else None
    if m is None:
        return {"texto": "(sem metadados aprovados)", "pendencias": ["metadados aprovados"]}
    if m.autores:
        e = A.estruturar(m.autores[0])
        nome = (e["sobrenome"] or e["original"]).upper() if not e["institucional"] else e["original"].upper()
        if len(m.autores) == 2:
            e2 = A.estruturar(m.autores[1])
            nome += "; " + (e2["sobrenome"] or e2["original"]).upper()
        elif len(m.autores) > 2:
            nome += " et al."
    elif m.emissor:
        nome = m.emissor.upper()
    else:
        nome, _ = "[autoria não informada]", pend.append("autoria")
    ano = (m.ano or (m.data_publicacao or "")[:4] or "").strip()
    if not ano:
        pend.append("ano")
        ano = "[ano não informado]"
    if pagina_editorial and origem_editorial in ("pesquisador_trecho", "paginacao_confirmada"):
        pag = f", p. {pagina_editorial}"
    elif origem_editorial == "sem_numero":
        pag = ""
        pend.append(f"página sem numeração editorial (página física {pagina_fisica})")
    else:
        pag = ", p. [página editorial não confirmada]"
        motivo = {"ambigua": f"página física {pagina_fisica} contém as páginas {pagina_editorial}",
                  "declarada_arquivo": f"rótulo {pagina_editorial} declarado pelo PDF, não conferido"}.get(
            origem_editorial or "", f"página física {pagina_fisica}")
        pend.append(f"confirmar a página editorial ({motivo})")
    return {"texto": f"({nome}, {ano}{pag})", "pendencias": pend}
