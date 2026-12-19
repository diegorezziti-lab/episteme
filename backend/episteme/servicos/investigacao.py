"""Módulo de Investigação (PROMPT 006-B): escopo documental, mecanismos de busca, execuções
registradas e modelos de protocolo.

Princípios:
- o sistema organiza e registra; não conclui, não pontua hipóteses, não classifica resultados;
- cada execução é um registro imutável (expressão, escopo resolvido, mecanismo, contagens,
  estado da indexação e assinatura do corpus naquele momento) com instantâneo das páginas;
- ausência de resultados não é ausência de evidências quando parte do corpus não é pesquisável;
- busca semântica/híbrida: só a interface ``MecanismoBusca`` está preparada; nenhum mecanismo
  além do lexical é registrado nesta etapa (nada de modelos, embeddings ou simulação).
"""

from __future__ import annotations

import hashlib
import json
import re
import time
from dataclasses import dataclass, field
from typing import Protocol

from sqlalchemy import text
from sqlalchemy.orm import Session

from episteme import __version__
from episteme.modelos import ExecucaoBusca, ResultadoExecucao
from episteme.servicos import busca
from episteme.servicos.busca import FIM, INICIO, ConsultaFts
from episteme.servicos.consulta_booleana import analisar
from episteme.servicos.erros import ErroEpisteme

LIMITE_GUARDADOS = 2000  # páginas guardadas por execução (as mais relevantes); o total é sempre registrado
LIMITE_DOCUMENTOS_REGISTRADOS = 20000

# ----------------------------------------------------------------------------- modelos de protocolo
CAMPOS_PROTOCOLO = {
    "criterios_inclusao": "Critérios de inclusão",
    "criterios_exclusao": "Critérios de exclusão",
    "fontes_consultadas": "Fontes consultadas",
    "selecao_documental": "Seleção documental (procedimento)",
    "extracao": "Extração de informações",
    "avaliacao_metodologica": "Avaliação metodológica realizada pelo pesquisador",
    "limitacoes": "Notas sobre limitações",
    "sintese_autoral": "Síntese autoral",
}

_TODOS = list(CAMPOS_PROTOCOLO)
MODELOS = {
    "narrativa": {"nome": "Revisão narrativa", "campos": ["fontes_consultadas", "selecao_documental", "limitacoes", "sintese_autoral"]},
    "integrativa": {"nome": "Revisão integrativa", "campos": _TODOS},
    "sistematica": {"nome": "Revisão sistemática", "campos": _TODOS},
    "escopo": {"nome": "Revisão de escopo", "campos": ["criterios_inclusao", "criterios_exclusao", "fontes_consultadas",
                                                        "selecao_documental", "extracao", "limitacoes", "sintese_autoral"]},
    "teorica": {"nome": "Investigação teórica e conceitual", "campos": ["fontes_consultadas", "selecao_documental",
                                                                       "limitacoes", "sintese_autoral"]},
    "documental": {"nome": "Análise documental", "campos": ["criterios_inclusao", "criterios_exclusao", "fontes_consultadas",
                                                             "selecao_documental", "extracao", "limitacoes", "sintese_autoral"]},
    "livre": {"nome": "Investigação livre", "campos": ["limitacoes", "sintese_autoral"]},
}
AVISO_MODELO = ("O modelo organiza o registro metodológico; não certifica o cumprimento de nenhuma metodologia. "
                "Campos vazios permanecem vazios: o Episteme não preenche julgamentos metodológicos.")

LISTAS_TERMOS = {
    "descritores": "Descritores",
    "palavras_chave": "Palavras-chave",
    "sinonimos": "Sinônimos",
    "relacionados": "Termos relacionados",
    "traducoes": "Traduções",
    "inclusao": "Termos de inclusão",
    "exclusao": "Termos de exclusão",
    "expressoes_exatas": "Expressões exatas",
    "combinacoes": "Combinações de termos",
}


def limpar_termos(t: dict) -> dict:
    out: dict[str, list[str]] = {}
    for k in LISTAS_TERMOS:
        v = t.get(k) or []
        if isinstance(v, str):
            v = [x for x in re.split(r"[\n;]", v)]
        out[k] = list(dict.fromkeys(str(x).strip()[:300] for x in v if str(x).strip()))[:200]
    return out


# ----------------------------------------------------------------------------- escopo documental
@dataclass
class Escopo:
    ids: list[str]
    descricao: dict


def _lista(v) -> list[str]:
    return [str(x) for x in (v or []) if str(x).strip()][:5000]


def limpar_escopo(e: dict | None) -> dict:
    e = dict(e or {})
    base = e.get("base") if e.get("base") in ("biblioteca", "projeto") else "projeto"
    return {
        "base": base,
        "colecoes": _lista(e.get("colecoes")),
        "incluir_subcolecoes": bool(e.get("incluir_subcolecoes", True)),
        "etiquetas": _lista(e.get("etiquetas")),
        "documentos": _lista(e.get("documentos")),
        "tipos": _lista(e.get("tipos")),
        "ano_inicio": (str(e.get("ano_inicio") or "").strip()[:4] or None),
        "ano_fim": (str(e.get("ano_fim") or "").strip()[:4] or None),
    }


def _subcolecoes(s: Session, ids: list[str]) -> list[str]:
    todas = set(ids)
    fronteira = list(ids)
    while fronteira:
        filhos = [r[0] for r in s.execute(text("SELECT id FROM colecao WHERE pai_id IN (SELECT value FROM json_each(:f))"),
                                          {"f": json.dumps(fronteira)}).all()]
        fronteira = [f for f in filhos if f not in todas]
        todas.update(fronteira)
    return sorted(todas)


def resolver_escopo(s: Session, projeto_id: str, e: dict) -> Escopo:
    """Interseção do universo (biblioteca inteira ou projeto) com os filtros informados.
    Documentos sem ano aprovado ficam FORA de um filtro de período e são contados à parte."""
    e = limpar_escopo(e)
    sql = "SELECT d.id FROM documento d WHERE 1=1"
    params: dict = {}
    if e["base"] == "projeto":
        sql += " AND d.id IN (SELECT documento_id FROM projeto_documento WHERE projeto_id = :pid)"
        params["pid"] = projeto_id
    if e["colecoes"]:
        cols = _subcolecoes(s, e["colecoes"]) if e["incluir_subcolecoes"] else e["colecoes"]
        sql += " AND d.id IN (SELECT documento_id FROM colecao_documento WHERE colecao_id IN (SELECT value FROM json_each(:cols)))"
        params["cols"] = json.dumps(cols)
    if e["etiquetas"]:
        sql += " AND d.id IN (SELECT documento_id FROM etiqueta_documento WHERE etiqueta_id IN (SELECT value FROM json_each(:etqs)))"
        params["etqs"] = json.dumps(e["etiquetas"])
    if e["documentos"]:
        sql += " AND d.id IN (SELECT value FROM json_each(:docs))"
        params["docs"] = json.dumps(e["documentos"])
    ids = [r[0] for r in s.execute(text(sql), params).all()]
    meta = {}
    if ids and (e["tipos"] or e["ano_inicio"] or e["ano_fim"]):
        for did, tipo, ano in s.execute(text(
            "SELECT d.id, m.tipo_documento, m.ano FROM documento d LEFT JOIN metadado_documento m ON m.documento_id = d.id "
            "AND m.versao = (SELECT MAX(versao) FROM metadado_documento WHERE documento_id = d.id) "
            "WHERE d.id IN (SELECT value FROM json_each(:ids))"), {"ids": json.dumps(ids)}).all():
            meta[did] = (tipo, ano)
    sem_tipo = sem_ano = 0
    if e["tipos"]:
        antes = ids
        ids = [d for d in ids if (meta.get(d) or (None, None))[0] in e["tipos"]]
        sem_tipo = sum(1 for d in antes if not (meta.get(d) or (None, None))[0])
    if e["ano_inicio"] or e["ano_fim"]:
        ini = int(e["ano_inicio"]) if (e["ano_inicio"] or "").isdigit() else None
        fim = int(e["ano_fim"]) if (e["ano_fim"] or "").isdigit() else None
        filtrados = []
        for d in ids:
            ano = ((meta.get(d) or (None, None))[1] or "").strip()[:4]
            if not ano.isdigit():
                sem_ano += 1
                continue
            a = int(ano)
            if (ini is None or a >= ini) and (fim is None or a <= fim):
                filtrados.append(d)
        ids = filtrados
    nomes = {}
    if e["colecoes"]:
        nomes["colecoes"] = [r[0] for r in s.execute(text("SELECT nome FROM colecao WHERE id IN (SELECT value FROM json_each(:c))"),
                                                       {"c": json.dumps(e["colecoes"])}).all()]
    if e["etiquetas"]:
        nomes["etiquetas"] = [r[0] for r in s.execute(text("SELECT nome FROM etiqueta WHERE id IN (SELECT value FROM json_each(:c))"),
                                                        {"c": json.dumps(e["etiquetas"])}).all()]
    descricao = {
        "definicao": e,
        "nomes": nomes,
        "texto": descrever_escopo(e, nomes),
        "documentos_no_escopo": len(ids),
        "excluidos_sem_ano": sem_ano,
        "excluidos_sem_tipo": sem_tipo if e["tipos"] else 0,
    }
    return Escopo(sorted(ids), descricao)


def descrever_escopo(e: dict, nomes: dict | None = None) -> str:
    nomes = nomes or {}
    partes = ["biblioteca inteira" if e["base"] == "biblioteca" else "documentos do projeto"]
    if e["colecoes"]:
        partes.append("coleções: " + ", ".join(nomes.get("colecoes") or e["colecoes"])
                      + (" (com subcoleções)" if e["incluir_subcolecoes"] else ""))
    if e["etiquetas"]:
        partes.append("etiquetas: " + ", ".join(nomes.get("etiquetas") or e["etiquetas"]))
    if e["documentos"]:
        partes.append(f"{len(e['documentos'])} documento(s) selecionado(s)")
    if e["tipos"]:
        partes.append("tipos: " + ", ".join(e["tipos"]))
    if e["ano_inicio"] or e["ano_fim"]:
        partes.append(f"período: {e['ano_inicio'] or '…'}–{e['ano_fim'] or '…'}")
    return "; ".join(partes)


def assinatura_corpus(s: Session, ids: list[str]) -> dict:
    """Identificação reprodutível do corpus consultado: SHA-256 sobre (documento, SHA-256 do
    arquivo, estado e páginas indexadas, versão das regras de normalização). Se qualquer item mudar,
    a assinatura muda; registros anteriores não são alterados."""
    linhas = s.execute(text(
        "SELECT d.id, COALESCE(d.arquivo_sha256, ''), COALESCE(i.estado, 'sem_registro'), COALESCE(i.paginas_processadas, 0), "
        " (SELECT COUNT(*) FROM pagina p WHERE p.documento_id = d.id), "
        " (SELECT COALESCE(MAX(p.normalizacao), '') FROM pagina p WHERE p.documento_id = d.id) "
        "FROM documento d LEFT JOIN indexacao i ON i.documento_id = d.id "
        "WHERE d.id IN (SELECT value FROM json_each(:ids)) ORDER BY d.id"), {"ids": json.dumps(ids)}).all()
    h = hashlib.sha256()
    paginas = 0
    for ln in linhas:
        h.update("|".join(str(x) for x in ln).encode())
        h.update(b"\n")
        paginas += ln[4] or 0
    return {"assinatura": h.hexdigest(), "documentos": len(linhas), "paginas_indexadas": paginas}


# ----------------------------------------------------------------------------- mecanismos de busca
@dataclass
class PaginaEncontrada:
    """Estrutura comum de resultado para qualquer mecanismo (lexical hoje; semântico/híbrido no futuro).
    ``pontuacao`` só é comparável dentro do mesmo mecanismo."""

    documento_id: str
    pagina: int
    pontuacao: float | None
    rotulo: str | None = None
    origem_texto: str | None = None
    estado_pagina: str | None = None
    pagina_id: int | None = None


@dataclass
class RespostaMecanismo:
    expressao_executada: str
    termos: list[dict]
    paginas: list[PaginaEncontrada] = field(default_factory=list)


class MecanismoBusca(Protocol):
    nome: str
    rotulo: str

    def preparar(self, expressao: str) -> ConsultaFts: ...

    def executar(self, s: Session, consulta: ConsultaFts, escopo_ids: list[str]) -> RespostaMecanismo: ...


class MecanismoLexical:
    """Busca lexical sobre o índice FTS5 existente (sem duplicar texto)."""

    nome = "lexical"
    rotulo = "Lexical (índice de texto completo FTS5, expressão booleana)"

    def preparar(self, expressao: str) -> ConsultaFts:
        return analisar(expressao)

    def executar(self, s: Session, consulta: ConsultaFts, escopo_ids: list[str]) -> RespostaMecanismo:
        if not escopo_ids:
            return RespostaMecanismo(consulta.expressao, consulta.itens, [])
        try:
            linhas = s.execute(text(
                "SELECT p.id, p.documento_id, p.numero, p.rotulo, p.origem, p.estado, bm25(pagina_fts) AS r "
                "FROM pagina_fts JOIN pagina p ON p.id = pagina_fts.rowid WHERE pagina_fts MATCH :q "
                "AND p.documento_id IN (SELECT value FROM json_each(:esc)) ORDER BY r, p.documento_id, p.numero"),
                {"q": consulta.expressao, "esc": json.dumps(escopo_ids)}).all()
        except Exception as exc:
            raise ErroEpisteme("O índice não aceitou a expressão. Revise aspas, parênteses e operadores.") from exc
        return RespostaMecanismo(consulta.expressao, consulta.itens, [
            PaginaEncontrada(ln.documento_id, ln.numero, ln.r, ln.rotulo, ln.origem, ln.estado, ln.id) for ln in linhas])


# Só o mecanismo lexical está registrado. Um mecanismo semântico ou híbrido futuro implementa a mesma
# interface e passa a constar aqui, com o nome gravado em cada execução.
MECANISMOS: dict[str, MecanismoBusca] = {"lexical": MecanismoLexical()}


def mecanismos_disponiveis() -> list[dict]:
    return [{"nome": m.nome, "rotulo": m.rotulo} for m in MECANISMOS.values()]


# ----------------------------------------------------------------------------- execução
def _sentenca(texto: str, ini: int, fim: int, maximo: int = 600) -> str:
    """Frase que contém a ocorrência, recortada EXATAMENTE do texto (sem reescrever nada)."""
    a = ini
    limite_a = max(0, ini - maximo // 2)
    while a > limite_a and not (texto[a - 1] in ".!?;" and (a >= len(texto) or texto[a].isspace())):
        a -= 1
    b = fim
    limite_b = min(len(texto), fim + maximo // 2)
    while b < limite_b and texto[b - 1] not in ".!?;":
        b += 1
    return re.sub(r"\s+", " ", texto[a:b]).strip()


def trecho_sugerido(texto_extraido: str | None, texto: str, itens: list[dict]) -> str | None:
    for base in (texto_extraido or "", texto or ""):
        if not base:
            continue
        r = busca._realces(base, itens)
        if r:
            return _sentenca(base, r[0][0], r[0][1])
    return None


def revisao_esquema(s: Session) -> str | None:
    try:
        return s.execute(text("SELECT version_num FROM alembic_version")).scalar()
    except Exception:  # noqa: BLE001
        return None


def executar(s: Session, investigacao_id: str, projeto_id: str, estrategia, mecanismo: str = "lexical") -> ExecucaoBusca:
    """Executa a estratégia e grava o registro imutável + instantâneo das páginas encontradas."""
    if mecanismo not in MECANISMOS:
        raise ErroEpisteme(f"Mecanismo de busca indisponível: {mecanismo}.")
    m = MECANISMOS[mecanismo]
    inicio = time.monotonic()
    consulta = m.preparar(estrategia.expressao)
    esc = resolver_escopo(s, projeto_id, estrategia.escopo or {})
    cob = busca.cobertura(s, escopo_ids=esc.ids)
    corpus = assinatura_corpus(s, esc.ids)
    resp = m.executar(s, consulta, esc.ids)
    guardar = resp.paginas[:LIMITE_GUARDADOS]

    # textos só das páginas guardadas, em lotes (nunca o corpus inteiro em memória)
    textos: dict[int, tuple[str, str | None]] = {}
    ids_pg = [p.pagina_id for p in guardar if p.pagina_id is not None]
    for i in range(0, len(ids_pg), 400):
        for pid, t, tx in s.execute(text("SELECT id, texto, texto_extraido FROM pagina WHERE id IN (SELECT value FROM json_each(:i))"),
                                    {"i": json.dumps(ids_pg[i:i + 400])}).all():
            textos[pid] = (t or "", tx)
    trechos: dict[int, str] = {}
    for i in range(0, len(ids_pg), 400):
        for rid, tr in s.execute(text(
            f"SELECT rowid, snippet(pagina_fts, 0, '{INICIO}', '{FIM}', '…', 24) FROM pagina_fts "
            "WHERE pagina_fts MATCH :q AND rowid IN (SELECT value FROM json_each(:i))"),
            {"q": consulta.expressao, "i": json.dumps(ids_pg[i:i + 400])}).all():
            trechos[rid] = tr or ""
    docs = sorted({p.documento_id for p in guardar})
    titulos = busca._titulos(s, docs)
    editoriais = busca._editoriais(s, [(p.documento_id, p.pagina) for p in guardar])
    shas = dict(s.execute(text("SELECT id, arquivo_sha256 FROM documento WHERE id IN (SELECT value FROM json_each(:d))"),
                          {"d": json.dumps(docs)}).all()) if docs else {}

    desc = dict(esc.descricao)
    desc["documentos_resolvidos"] = esc.ids[:LIMITE_DOCUMENTOS_REGISTRADOS]
    ex = ExecucaoBusca(
        investigacao_id=investigacao_id, estrategia_id=estrategia.id, estrategia_nome=estrategia.nome,
        estrategia_versao=estrategia.versao, expressao=estrategia.expressao, expressao_fts=consulta.expressao,
        mecanismo=m.nome, escopo=desc, projeto_id=projeto_id, total_paginas=len(resp.paginas),
        total_documentos=len({p.documento_id for p in resp.paginas}), resultados_guardados=len(guardar),
        truncada=len(resp.paginas) > len(guardar), cobertura=cob, corpus=corpus, versao_episteme=__version__,
        revisao_esquema=revisao_esquema(s),
    )
    s.add(ex)
    s.flush()
    for ordem, p in enumerate(guardar):
        t, tx = textos.get(p.pagina_id, ("", None))
        ctx = busca.contexto(t, consulta.itens, janela=250) if t else []
        oc = busca.contar_ocorrencias(t, consulta.itens)["total"] if t else None
        s.add(ResultadoExecucao(
            execucao_id=ex.id, ordem=ordem, documento_id=p.documento_id, arquivo_sha256=shas.get(p.documento_id),
            titulo=titulos.get(p.documento_id), pagina=p.pagina,
            pagina_editorial=editoriais.get((p.documento_id, p.pagina)) or busca._editorial_rotulo(p.rotulo),
            origem_texto=p.origem_texto, estado_pagina=p.estado_pagina, pontuacao=p.pontuacao, ocorrencias=oc,
            trecho=busca._segmentos(trechos.get(p.pagina_id, "")), contexto=ctx[0] if ctx else [],
            trecho_sugerido=trecho_sugerido(tx, t, consulta.itens),
        ))
    ex.duracao_ms = int((time.monotonic() - inicio) * 1000)
    return ex


def aviso_cobertura(cob: dict) -> str | None:
    nao = (cob.get("documentos_no_escopo") or 0) - (cob.get("documentos_indexados") or 0)
    sem = cob.get("paginas_sem_texto") or 0
    if not nao and not sem:
        return None
    partes = []
    if nao:
        partes.append(f"{nao} documento(s) do escopo ainda não pesquisável(is)")
    if sem:
        partes.append(f"{sem} página(s) sem texto pesquisável")
    return ("Parte do corpus não pôde ser pesquisada (" + "; ".join(partes) + "). A ausência de resultados "
            "não significa ausência de evidências nesses documentos.")
