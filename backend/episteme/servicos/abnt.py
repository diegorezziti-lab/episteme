"""Referências e chamadas de citação no padrão ABNT (NBR 6023 e NBR 10520), SÓ com metadados aprovados.

- Usa exclusivamente a versão atual dos metadados aprovados pelo pesquisador; sugestões
  (arquivo, Crossref) nunca entram numa referência.
- Nada é completado: um elemento ausente é omitido e listado em ``pendencias``; a referência
  fica marcada como incompleta. Não se usa "[S. l.]" ou "[s. n.]", porque isso afirmaria que a
  fonte não traz o dado, e o programa só sabe que o metadado não foi preenchido.
- A chamada de citação usa a página EDITORIAL apenas quando confirmada; caso contrário
  informa a pendência e a página física, sem presumir.
- Chamada autor-data conforme a NBR 10520:2023: sobrenome em maiúsculas e minúsculas, dentro
  ou fora dos parênteses — ex.: (Silva, 2020, p. 45). Citação direta de até três linhas fica no
  texto, entre aspas duplas; com mais de três linhas, em parágrafo recuado (4 cm), sem aspas.
  Como o número de linhas depende da diagramação final (fonte, corpo, margens), a 006-D (E80)
  substituiu o limite único de 240 caracteres por um procedimento transparente: até
  ``LIMITE_SEGURO_CURTA`` caracteres a citação é curta em qualquer formatação usual; a partir de
  ``LIMITE_SEGURO_LONGA`` é longa; entre os dois é LIMÍTROFE e a decisão é do pesquisador (enquanto
  não decidir, usa-se a estimativa de ``LIMITE_CITACAO_CURTA`` e o item é marcado "a confirmar").
  A escolha do pesquisador, quando registrada na fonte, sempre prevalece.
- Responsáveis pela obra (organizador, editor) entram como "(org.)"/"(ed.)" quando não há autor.
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from episteme.modelos import Documento, MetadadoDocumento
from episteme.servicos import autores as A

Segmento = dict  # {"texto": str, "negrito": bool}
LIMITE_CITACAO_CURTA = 240  # estimativa para a faixa limítrofe: A4, margens 3 cm/2 cm (16 cm), Times 12 ≈ 80–95 caracteres/linha
# Faixa segura (006-D, E80): 200 caracteres cabem em 3 linhas mesmo com ~67 caracteres/linha (fontes
# largas, corpo 12); 320 caracteres passam de 3 linhas mesmo com ~106 caracteres/linha.
LIMITE_SEGURO_CURTA = 200
LIMITE_SEGURO_LONGA = 320
_PARTICULAS = {"de", "da", "do", "das", "dos", "e", "di", "del", "van", "von", "der", "la", "le"}


def formato_citacao(trecho: str, escolha: str | None = None) -> dict:
    """Curta ou longa (NBR 10520:2023: até três linhas no texto, entre aspas; mais de três, em
    parágrafo recuado, sem aspas), com o critério usado. ``escolha`` é a decisão do pesquisador."""
    n = len(" ".join((trecho or "").split()))
    if escolha in ("curta", "longa"):
        return {"longa": escolha == "longa", "criterio": "pesquisador", "limitrofe": False, "caracteres": n,
                "descricao": f"citação {escolha} por decisão do pesquisador"}
    if n <= LIMITE_SEGURO_CURTA:
        return {"longa": False, "criterio": "automatico", "limitrofe": False, "caracteres": n,
                "descricao": f"citação curta: {n} caracteres cabem em até três linhas em qualquer formatação usual"}
    if n >= LIMITE_SEGURO_LONGA:
        return {"longa": True, "criterio": "automatico", "limitrofe": False, "caracteres": n,
                "descricao": f"citação longa: {n} caracteres passam de três linhas em qualquer formatação usual"}
    longa = n > LIMITE_CITACAO_CURTA
    return {"longa": longa, "criterio": "estimativa", "limitrofe": True, "caracteres": n,
            "descricao": (f"formato a confirmar pelo pesquisador: {n} caracteres podem ocupar três linhas ou mais, conforme a "
                          f"fonte e as margens do trabalho; apresentada provisoriamente como {'longa' if longa else 'curta'}")}


def citacao_longa(trecho: str, escolha: str | None = None) -> bool:
    return formato_citacao(trecho, escolha)["longa"]


def _caixa_mista(nome: str) -> str:
    """Sobrenome em maiúsculas e minúsculas (NBR 10520:2023). Só converte o que está TODO em
    maiúsculas (ex.: "SILVA" → "Silva"); grafias mistas registradas (McDonald, D'Ávila) são mantidas."""
    if not nome or not nome.isupper():
        return nome
    partes = []
    for i, w in enumerate(nome.split(" ")):
        lw = w.lower()
        partes.append(lw if i and lw in _PARTICULAS else "-".join(x[:1].upper() + x[1:] for x in lw.split("-")))
    return " ".join(partes)


def _nome_chamada(nome: str) -> str:
    e = A.estruturar(nome)
    if e["institucional"]:
        return e["original"]
    return _caixa_mista(e["sobrenome"] or e["original"])


def metadados_aprovados(s: Session, did: str) -> MetadadoDocumento | None:
    return s.execute(
        select(MetadadoDocumento).where(MetadadoDocumento.documento_id == did)
        .order_by(MetadadoDocumento.versao.desc()).limit(1)
    ).scalar_one_or_none()


def _responsaveis(m: MetadadoDocumento) -> tuple[list[str], str]:
    """Quem responde pela autoria na entrada: autores; na falta, organizadores (org.) ou editores (ed.)."""
    if m.autores:
        return list(m.autores), ""
    if getattr(m, "organizadores", None):
        return list(m.organizadores), " (org.)"
    if getattr(m, "editores", None):
        return list(m.editores), " (ed.)"
    return [], ""


def _autoria(m: MetadadoDocumento) -> tuple[str | None, list[str]]:
    nomes, papel = _responsaveis(m)
    if not nomes:
        if m.emissor:
            return m.emissor.upper(), []
        return None, ["autoria"]
    formas = [A.abnt(n) for n in nomes]
    if len(formas) > 3:
        return f"{formas[0]} et al.{papel}", []
    return "; ".join(formas) + papel, []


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
    """Chamada autor-data (Sobrenome, ano, p. X), NBR 10520:2023. Só usa página editorial confirmada."""
    pend: list[str] = []
    m = metadados_aprovados(s, did) if did else None
    if m is None:
        return {"texto": "(sem metadados aprovados)", "pendencias": ["metadados aprovados"]}
    nomes, _papel = _responsaveis(m)
    if nomes:
        nome = _nome_chamada(nomes[0])
        if len(nomes) == 2:
            nome += "; " + _nome_chamada(nomes[1])
        elif len(nomes) == 3:
            nome += "; " + _nome_chamada(nomes[1]) + "; " + _nome_chamada(nomes[2])
        elif len(nomes) > 3:
            nome += " et al."
    elif m.emissor:
        nome = m.emissor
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
