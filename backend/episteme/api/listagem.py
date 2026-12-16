"""Montagem em lote da listagem de documentos (evita uma consulta por documento) e filtros."""

from __future__ import annotations

import re
import unicodedata
from collections import defaultdict

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from episteme.api import esquemas as E
from episteme.modelos import (
    ColecaoDocumento,
    Documento,
    EtiquetaDocumento,
    Indexacao,
    MetadadoDocumento,
    MetadadoSugerido,
    ProjetoDocumento,
)

TIPOS_SEM_AUTOR = ("norma", "documento_institucional", "relatorio")


def campos_faltantes(m: E.MetadadosSaida) -> list[str]:
    """Campos essenciais ausentes. Critério simples e documentado (ver DECISIONS E15)."""
    faltam = []
    if not m.titulo:
        faltam.append("titulo")
    if not m.autores and not (m.tipo_documento in TIPOS_SEM_AUTOR and m.emissor):
        faltam.append("autores")
    if not m.ano and not m.data_publicacao:
        faltam.append("ano")
    if not m.tipo_documento:
        faltam.append("tipo_documento")
    return faltam


def _doi_norm(v: str | None) -> str | None:
    if not v:
        return None
    v = v.strip().lower()
    v = re.sub(r"^(https?://(dx\.)?doi\.org/|doi:\s*)", "", v)
    return v or None


def _isbn_norm(v: str | None) -> str | None:
    if not v:
        return None
    d = re.sub(r"[^0-9Xx]", "", v).upper()
    return d or None


def documentos_saida(s: Session, docs: list[Documento]) -> list[E.DocumentoSaida]:
    if not docs:
        return []
    ids = [d.id for d in docs]
    # Metadados atuais (maior versão) de todos os documentos de uma vez.
    sub = (
        select(MetadadoDocumento.documento_id, func.max(MetadadoDocumento.versao).label("v"))
        .group_by(MetadadoDocumento.documento_id)
        .subquery()
    )
    metas = {
        m.documento_id: m
        for m in s.execute(
            select(MetadadoDocumento).join(
                sub, (sub.c.documento_id == MetadadoDocumento.documento_id) & (sub.c.v == MetadadoDocumento.versao)
            )
        ).scalars()
    }
    projetos, colecoes, etiquetas = defaultdict(list), defaultdict(list), defaultdict(list)
    for pid, did in s.execute(select(ProjetoDocumento.projeto_id, ProjetoDocumento.documento_id)):
        projetos[did].append(pid)
    for cid, did in s.execute(select(ColecaoDocumento.colecao_id, ColecaoDocumento.documento_id)):
        colecoes[did].append(cid)
    for eid, did in s.execute(select(EtiquetaDocumento.etiqueta_id, EtiquetaDocumento.documento_id)):
        etiquetas[did].append(eid)
    indexacoes = {i.documento_id: i for i in s.execute(select(Indexacao)).scalars()}
    pendentes = dict(
        s.execute(
            select(MetadadoSugerido.documento_id, func.count())
            .where(MetadadoSugerido.estado == "pendente")
            .group_by(MetadadoSugerido.documento_id)
        ).all()
    )
    # Possíveis duplicatas: mesmo DOI ou ISBN APROVADO em documentos diferentes (nunca une nem apaga).
    por_chave: dict[str, set[str]] = defaultdict(set)
    for did, m in metas.items():
        if (k := _doi_norm(m.doi)) is not None:
            por_chave["doi:" + k].add(did)
        if (k := _isbn_norm(m.isbn)) is not None:
            por_chave["isbn:" + k].add(did)
    duplicatas: dict[str, set[str]] = defaultdict(set)
    for grupo in por_chave.values():
        if len(grupo) > 1:
            for did in grupo:
                duplicatas[did] |= grupo - {did}

    saida = []
    for d in docs:
        m = metas.get(d.id)
        meta = E.MetadadosSaida.model_validate(m) if m else E.MetadadosSaida()
        a = d.arquivo
        ix = indexacoes.get(d.id)
        saida.append(
            E.DocumentoSaida(
                id=d.id,
                criado_em=d.criado_em,
                nome_original=a.nome_original if a else None,
                sha256=a.sha256 if a else None,
                tamanho=a.tamanho if a else None,
                num_paginas=a.num_paginas if a else None,
                metadados=meta,
                projetos=projetos.get(d.id, []),
                colecoes=colecoes.get(d.id, []),
                etiquetas=etiquetas.get(d.id, []),
                indexacao=(
                    {
                        "estado": ix.estado,
                        "paginas_processadas": ix.paginas_processadas,
                        "total_paginas": ix.total_paginas,
                        "paginas_sem_texto": ix.paginas_sem_texto,
                        "paginas_problema": ix.paginas_problema,
                        "mensagem": ix.mensagem,
                        "extrator": ix.extrator,
                    }
                    if ix
                    else None
                ),
                campos_faltantes=campos_faltantes(meta),
                sugestoes_pendentes=pendentes.get(d.id, 0),
                possiveis_duplicatas=sorted(duplicatas.get(d.id, set())),
            )
        )
    return saida


def _norm(t: str | None) -> str:
    t = unicodedata.normalize("NFKD", t or "")
    return "".join(c for c in t if not unicodedata.combining(c)).casefold().strip()


def filtrar_ordenar(
    itens: list[E.DocumentoSaida],
    autor: str | None = None,
    ano: str | None = None,
    tipo: str | None = None,
    incompletos: bool = False,
    ordem: str = "recentes",
) -> list[E.DocumentoSaida]:
    if autor:
        alvo = _norm(autor)
        itens = [d for d in itens if any(alvo in _norm(a) for a in (d.metadados.autores or []))]
    if ano:
        itens = [d for d in itens if (d.metadados.ano or "").strip() == ano.strip()]
    if tipo:
        itens = [d for d in itens if d.metadados.tipo_documento == tipo]
    if incompletos:
        itens = [d for d in itens if d.campos_faltantes]

    def titulo(d):
        return _norm(d.metadados.titulo or d.nome_original)

    if ordem == "titulo":
        itens.sort(key=titulo)
    elif ordem == "autor":
        itens.sort(key=lambda d: (not d.metadados.autores, _norm((d.metadados.autores or [""])[0]), titulo(d)))
    elif ordem == "ano":
        itens.sort(key=lambda d: (not d.metadados.ano, -(int(d.metadados.ano) if (d.metadados.ano or "").isdigit() else 0), titulo(d)))
    elif ordem == "antigos":
        itens.sort(key=lambda d: d.criado_em)
    # "recentes": já vem ordenado por data de importação decrescente
    return itens
