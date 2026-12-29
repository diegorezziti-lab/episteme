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
from dataclasses import dataclass

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from episteme import __version__
from episteme.modelos import ExecucaoBusca, ResultadoExecucao, agora
from episteme.servicos import busca, recuperacao
from episteme.servicos.busca import FIM, INICIO
from episteme.servicos.consulta_booleana import analisar
from episteme.servicos.erros import ErroEpisteme

LIMITE_INSTANTANEO = 2000  # páginas com trecho/contexto gravados na execução; TODAS ficam acessíveis (006-C)
LIMITE_GUARDADOS = LIMITE_INSTANTANEO  # nome usado na 006-B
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
# A interface e os mecanismos ficam na camada de recuperação (servicos/recuperacao.py, 006-C).
PaginaEncontrada = recuperacao.PaginaEncontrada
RespostaMecanismo = recuperacao.RespostaMecanismo
MecanismoBusca = recuperacao.MecanismoBusca
MecanismoLexical = recuperacao.MecanismoLexical
MECANISMOS = recuperacao.MECANISMOS


def mecanismos_disponiveis(ctx=None) -> list[dict]:
    return recuperacao.mecanismos_disponiveis(ctx)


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
        r = busca.primeiro_realce(base, itens)
        if r:
            return _sentenca(base, r[0], r[1])
    return None


def revisao_esquema(s: Session) -> str | None:
    try:
        return s.execute(text("SELECT version_num FROM alembic_version")).scalar()
    except Exception:  # noqa: BLE001
        return None


def impressoes_documentos(s: Session, ids: list[str]) -> dict[str, str]:
    """Identificação de cada documento no momento (arquivo, indexação, número de páginas, regras de
    normalização e páginas de OCR). Se for igual depois, o texto das páginas é o mesmo."""
    out: dict[str, str] = {}
    for i in range(0, len(ids), 900):
        for ln in s.execute(text(
            "SELECT d.id, COALESCE(d.arquivo_sha256, ''), COALESCE(i.estado, 'sem_registro'), COALESCE(i.paginas_processadas, 0), "
            " (SELECT COUNT(*) FROM pagina p WHERE p.documento_id = d.id), "
            " (SELECT COALESCE(MAX(p.normalizacao), '') FROM pagina p WHERE p.documento_id = d.id), "
            " (SELECT COUNT(*) FROM pagina p WHERE p.documento_id = d.id AND p.origem = 'ocr') "
            "FROM documento d LEFT JOIN indexacao i ON i.documento_id = d.id WHERE d.id IN (SELECT value FROM json_each(:ids))"),
                {"ids": json.dumps(ids[i:i + 900])}).all():
            out[ln[0]] = hashlib.sha256("|".join(str(x) for x in ln[1:]).encode()).hexdigest()[:16]
    return out


def impressoes_paginas(s: Session, pagina_ids: list[int]) -> dict[int, str]:
    """Impressão (16 hex do SHA-256) do texto atual de cada página, lida da coluna mantida pelo banco."""
    out: dict[int, str] = {}
    for i in range(0, len(pagina_ids), 5000):
        for pid, h in s.execute(text("SELECT id, impressao FROM pagina WHERE id IN (SELECT value FROM json_each(:i))"),
                                {"i": json.dumps(pagina_ids[i:i + 5000])}).all():
            if h:
                out[pid] = h
    return out


def _segs_segmento(texto: str, seg: dict | None, janela: int = 250) -> list[dict]:
    """Contexto ao redor de um segmento recuperado, com o próprio segmento marcado."""
    if not seg or seg.get("inicio") is None:
        return []
    a, b = int(seg["inicio"]), int(seg.get("fim") or seg["inicio"])
    x, y = max(0, a - janela), min(len(texto), b + janela)
    out = []
    if x > 0:
        out.append({"texto": "…", "realce": False})
    if a > x:
        out.append({"texto": texto[x:a], "realce": False})
    out.append({"texto": texto[a:b], "realce": True})
    if y > b:
        out.append({"texto": texto[b:y], "realce": False})
    if y < len(texto):
        out.append({"texto": "…", "realce": False})
    return out


def detalhar_paginas(s: Session, consulta_fts: str | None, itens: list[dict], paginas: list[PaginaEncontrada]) -> list[dict]:
    """Trecho, contexto, trecho sugerido, páginas editoriais e título das páginas indicadas, lidos
    em lotes só dessas páginas (nunca o corpus inteiro em memória)."""
    textos: dict[int, tuple[str, str | None]] = {}
    ids_pg = [p.pagina_id for p in paginas if p.pagina_id is not None]
    for i in range(0, len(ids_pg), 400):
        for pid, t, tx in s.execute(text("SELECT id, texto, texto_extraido FROM pagina WHERE id IN (SELECT value FROM json_each(:i))"),
                                    {"i": json.dumps(ids_pg[i:i + 400])}).all():
            textos[pid] = (t or "", tx)
    trechos: dict[int, str] = {}
    sem_trecho = [p.pagina_id for p in paginas if p.trecho is None and p.pagina_id is not None]
    if consulta_fts and sem_trecho:
        for i in range(0, len(sem_trecho), 400):
            for rid, tr in s.execute(text(
                f"SELECT rowid, snippet(pagina_fts, 0, '{INICIO}', '{FIM}', '…', 24) FROM pagina_fts "
                "WHERE pagina_fts MATCH :q AND rowid IN (SELECT value FROM json_each(:i))"),
                {"q": consulta_fts, "i": json.dumps(sem_trecho[i:i + 400])}).all():
                trechos[rid] = tr or ""
    docs = sorted({p.documento_id for p in paginas})
    titulos = busca._titulos(s, docs)
    editoriais = busca._editoriais(s, [(p.documento_id, p.pagina) for p in paginas])
    shas = dict(s.execute(text("SELECT id, arquivo_sha256 FROM documento WHERE id IN (SELECT value FROM json_each(:d))"),
                          {"d": json.dumps(docs)}).all()) if docs else {}
    out = []
    for p in paginas:
        t, tx = textos.get(p.pagina_id, ("", None))
        if p.trecho is not None:
            trecho = [{"texto": p.trecho, "realce": False}]
            ctx = _segs_segmento(t, p.segmento)
            sugerido = p.trecho
            oc = None
        else:
            trecho = busca._segmentos(trechos.get(p.pagina_id, ""))
            c = busca.contexto(t, itens, janela=250, so_primeiro=True) if t and itens else []
            ctx = c[0] if c else []
            sugerido = trecho_sugerido(tx, t, itens) if itens else None
            oc = busca.contar_ocorrencias(t, itens)["total"] if t and itens else None
        out.append({
            "documento_id": p.documento_id, "arquivo_sha256": shas.get(p.documento_id), "titulo": titulos.get(p.documento_id),
            "pagina": p.pagina, "pagina_editorial": editoriais.get((p.documento_id, p.pagina)) or busca._editorial_rotulo(p.rotulo),
            "origem_texto": p.origem_texto, "estado_pagina": p.estado_pagina, "pontuacao": p.pontuacao, "ocorrencias": oc,
            "trecho": trecho, "contexto": ctx, "trecho_sugerido": sugerido,
        })
    return out


def executar(s: Session, investigacao_id: str, projeto_id: str, estrategia, mecanismo: str | None = None, ctx=None) -> ExecucaoBusca:
    """Executa a estratégia e grava o registro imutável: TODAS as páginas encontradas (compactas) e o
    instantâneo detalhado das ``LIMITE_INSTANTANEO`` mais bem posicionadas."""
    nome = mecanismo or getattr(estrategia, "mecanismo", None) or "lexical"
    m = recuperacao.obter(nome)
    ok, motivo = m.disponibilidade(ctx)
    if not ok:
        raise ErroEpisteme(f"{m.rotulo}: indisponível ({motivo}). A busca lexical continua disponível.")
    from episteme.servicos import filtros_recuperacao as fr  # noqa: PLC0415
    from episteme.servicos import palavras_funcionais  # noqa: PLC0415
    from episteme.servicos import registro_execucao  # noqa: PLC0415

    inicio = time.monotonic()
    par_est = dict(getattr(estrategia, "parametros", None) or {})
    filtros = fr.limpar(par_est.pop("filtros", None))
    expressao = estrategia.expressao
    funcionais = None
    if filtros.get("ignorar_funcionais") and m.nome in ("lexical", "hibrido"):
        # 007 (§6.1): opção explícita; só consultas naturais; frases, operadores e negações preservados
        funcionais = palavras_funcionais.remover(expressao)
        if funcionais["aplicado"]:
            if m.nome == "hibrido" and not par_est.get("consulta_semantica"):
                par_est["consulta_semantica"] = expressao
            expressao = funcionais["consulta"]
    consulta = m.preparar(expressao, ctx, par_est)
    esc = resolver_escopo(s, projeto_id, estrategia.escopo or {})
    cob = busca.cobertura(s, escopo_ids=esc.ids)
    corpus = assinatura_corpus(s, esc.ids)
    resp = m.executar(s, consulta, esc.ids, ctx)
    diagnostico = fr.diagnostico(s, resp.paginas, consulta.parametros.get("consulta_semantica")) if m.nome != "lexical" else None
    resp.paginas, filtragem = fr.aplicar(s, resp.paginas, filtros, consulta.parametros.get("consulta_semantica"))
    guardar = resp.paginas[:LIMITE_INSTANTANEO]
    detalhes = detalhar_paginas(s, consulta.fts, consulta.itens, guardar)
    imp_pag = impressoes_paginas(s, [p.pagina_id for p in resp.paginas if p.pagina_id is not None])
    blob, docs_resultado = recuperacao.compactar(resp.paginas, imp_pag)

    desc = dict(esc.descricao)
    desc["documentos_resolvidos"] = esc.ids[:LIMITE_DOCUMENTOS_REGISTRADOS]
    parametros = dict(consulta.parametros or {})
    if resp.limite_operacional:
        parametros["limite_operacional"] = resp.limite_operacional
    # 008 (§4): opções SEMPRE gravadas, inclusive vazias (desligadas), e a consulta lexical efetiva
    parametros["registro"] = registro_execucao.REGISTRO_VERSAO
    parametros["filtros"] = filtros
    parametros["filtragem"] = filtragem  # 007: o que cada filtro escolhido ocultou (contagens exatas)
    if m.nome in ("lexical", "hibrido"):
        parametros["consulta_lexical"] = expressao
    if filtros.get("ocultar_tipos"):
        from episteme.servicos import tipo_pagina  # noqa: PLC0415
        parametros["heuristica_tipo_pagina"] = tipo_pagina.VERSAO_REGRAS
    if funcionais is not None:
        parametros["palavras_funcionais"] = funcionais
    if diagnostico:
        parametros["diagnostico"] = diagnostico
    ex = ExecucaoBusca(
        investigacao_id=investigacao_id, estrategia_id=estrategia.id, estrategia_nome=estrategia.nome,
        estrategia_versao=estrategia.versao, expressao=estrategia.expressao, expressao_fts=consulta.expressao,
        mecanismo=m.nome, escopo=desc, projeto_id=projeto_id, total_paginas=len(resp.paginas),
        total_documentos=len({p.documento_id for p in resp.paginas}), resultados_guardados=len(guardar),
        truncada=False,  # 006-C: todas as páginas ficam acessíveis (paginas_compactadas)
        cobertura=cob, corpus=corpus, versao_episteme=__version__, revisao_esquema=revisao_esquema(s),
        paginas_compactadas=blob, documentos_resultado=docs_resultado,
        impressoes=impressoes_documentos(s, docs_resultado), parametros=parametros,
    )
    s.add(ex)
    s.flush()
    for ordem, (p, d) in enumerate(zip(guardar, detalhes, strict=True)):
        s.add(ResultadoExecucao(
            execucao_id=ex.id, ordem=ordem, documento_id=d["documento_id"], arquivo_sha256=d["arquivo_sha256"], titulo=d["titulo"],
            pagina=d["pagina"], pagina_editorial=d["pagina_editorial"], origem_texto=d["origem_texto"], estado_pagina=d["estado_pagina"],
            pontuacao=d["pontuacao"], ocorrencias=d["ocorrencias"], trecho=d["trecho"], contexto=d["contexto"],
            trecho_sugerido=d["trecho_sugerido"],
            recuperacao={"origens": p.origens, "segmento": p.segmento} if (p.segmento or p.origens != ["lexical"]) else None,
            impressao_pagina=imp_pag.get(p.pagina_id),
        ))
    ex.duracao_ms = int((time.monotonic() - inicio) * 1000)
    return ex


# parâmetros de estratégia aceitos (o resto é descartado) e os que uma reexecução reaproveita
PARAMETROS_ESTRATEGIA = {"consulta_semantica": 2000, "k": None, "filtros": None}
PARAMETROS_REEXECUCAO = {"consulta_semantica", "k", "filtros"}


def limpar_parametros(p: dict | None) -> dict:
    out: dict = {}
    for k, v in (p or {}).items():
        if k == "consulta_semantica" and isinstance(v, str) and v.strip():
            out[k] = v.strip()[:2000]
        elif k == "k" and isinstance(v, int) and not isinstance(v, bool) and 1 <= v <= 2000:
            out[k] = v
        elif k == "filtros":
            from episteme.servicos import filtros_recuperacao as fr  # noqa: PLC0415

            f = fr.limpar(v)
            if f:
                out[k] = f
    return out


def entradas(s: Session, x: ExecucaoBusca) -> list[tuple[str, int, float | None]]:
    """Todas as páginas da execução, na ordem original. Execuções da 006-B (sem a lista compacta)
    só têm as páginas do instantâneo; ``x.truncada`` indica isso."""
    if x.paginas_compactadas is not None:
        return recuperacao.descompactar(x.paginas_compactadas, x.documentos_resultado or [])
    return [(d, p, sc) for d, p, sc in s.execute(text(
        "SELECT documento_id, pagina, pontuacao FROM resultado_execucao WHERE execucao_id = :x ORDER BY ordem"), {"x": x.id}).all()]


def montar_fora_do_instantaneo(s: Session, x: ExecucaoBusca, chaves: list[tuple[str, int, float | None]]) -> list[dict]:
    """Detalhes de páginas da execução que ficaram fora do instantâneo, montados AGORA a partir do
    texto atual e marcados como tal. Com a lista compacta versão 2 (006-D), cada página traz os
    mecanismos que a encontraram, o segmento semântico (refeito do texto atual só se a página não
    mudou) e a comparação página a página com o texto da execução."""
    if not chaves:
        return []
    detalhes_exec = recuperacao.descompactar_detalhes(x.paginas_compactadas, x.documentos_resultado or [])
    linhas = {}
    for i in range(0, len(chaves), 400):
        lote = chaves[i:i + 400]
        for ln in s.execute(text(
            "SELECT p.id, p.documento_id, p.numero, p.rotulo, p.origem, p.estado, p.texto, p.impressao FROM pagina p "
            "JOIN json_each(:k) j ON p.documento_id = json_extract(j.value, '$[0]') AND p.numero = json_extract(j.value, '$[1]')"),
                {"k": json.dumps([[d, pg] for d, pg, _ in lote])}).all():
            linhas[(ln.documento_id, ln.numero)] = ln
    itens = []
    fts = None
    if x.mecanismo in ("lexical", "hibrido"):
        try:
            c = analisar(x.expressao)
            itens, fts = c.itens, c.expressao
        except ErroEpisteme:
            pass
    paginas = []
    comparacao: dict[tuple[str, int], bool | None] = {}
    for d, pg, sc in chaves:
        ln = linhas.get((d, pg))
        info = detalhes_exec.get((d, pg)) or {}
        antes = info.get("impressao_pagina")
        igual = (ln is not None and ln.impressao == antes) if (antes and ln is not None and ln.impressao) else None
        comparacao[(d, pg)] = igual
        trecho = seg = None
        sg = info.get("segmento")
        if sg and igual and ln is not None:
            # trecho semântico refeito do texto atual, idêntico ao da execução (mesma impressão da página)
            pf = sg["pagina_fim"]
            texto_pf = ln.texto if pf == pg else (linhas.get((d, pf)).texto if linhas.get((d, pf)) else None)
            if pf != pg and texto_pf is None:
                texto_pf = s.execute(text("SELECT texto FROM pagina WHERE documento_id = :d AND numero = :n"), {"d": d, "n": pf}).scalar()
            if pf == pg or texto_pf is not None:
                from episteme.servicos.semantica import texto_segmento  # noqa: PLC0415 (sem numpy)

                trecho = texto_segmento({pg: ln.texto, pf: texto_pf}, pg, sg["inicio"], pf, sg["fim_na_pagina_final"])
                seg = {"inicio": sg["inicio"], "fim": sg["fim_na_pagina_final"] if pf == pg else len(ln.texto or ""),
                       "pagina_fim": pf, "fim_na_pagina_final": sg["fim_na_pagina_final"], "similaridade": sg["similaridade"]}
        paginas.append(PaginaEncontrada(d, pg, sc, ln.rotulo if ln else None, ln.origem if ln else None,
                                        ln.estado if ln else "removida", ln.id if ln else None, trecho=trecho, segmento=seg,
                                        origens=info.get("origens") or []))
    det = detalhar_paginas(s, fts, itens, paginas)
    atuais = impressoes_documentos(s, sorted({d for d, _, _ in chaves}))
    for item, p in zip(det, paginas, strict=True):
        chave = (item["documento_id"], item["pagina"])
        info = detalhes_exec.get(chave) or {}
        item["instantaneo"] = False
        item["trecho_recuperado_agora"] = True
        if comparacao.get(chave) is not None:
            item["texto_igual_ao_da_execucao"] = comparacao[chave]
            item["comparacao_texto"] = "página"
        else:  # execução da 006-C (lista compacta versão 1): só a comparação por documento
            antes = (x.impressoes or {}).get(item["documento_id"])
            item["texto_igual_ao_da_execucao"] = (antes == atuais.get(item["documento_id"])) if antes else None
            item["comparacao_texto"] = "documento" if antes else None
        item["posicao_na_execucao"] = info.get("posicao")
        if info:
            item["recuperacao"] = {"origens": info.get("origens"), "segmento": p.segmento or info.get("segmento")}
            if info.get("segmento") and p.trecho is None:
                item["aviso_trecho"] = ("O trecho semântico da execução não pôde ser refeito: o texto desta página mudou depois "
                                        "da execução. O trecho mostrado é o lexical atual, quando existe.")
    return det


def preservar_resultado(s: Session, x: ExecucaoBusca, documento_id: str, pagina: int) -> ResultadoExecucao:
    """Preserva, no momento em que o pesquisador seleciona (classifica ou vincula), o trecho de uma
    página que ficou fora do instantâneo. O registro é marcado como preservado DEPOIS da execução,
    com a comparação do texto; nada substitui o que a execução gravou."""
    existente = s.execute(select(ResultadoExecucao).where(
        ResultadoExecucao.execucao_id == x.id, ResultadoExecucao.documento_id == documento_id,
        ResultadoExecucao.pagina == pagina)).scalar_one_or_none()
    if existente is not None:
        return existente
    chave = next(((d, p, sc) for d, p, sc in entradas(s, x) if d == documento_id and p == pagina), None)
    if chave is None:
        raise ErroEpisteme("Essa página não está entre os resultados da execução.")
    o = montar_fora_do_instantaneo(s, x, [chave])[0]
    r = ResultadoExecucao(
        execucao_id=x.id, ordem=(o.get("posicao_na_execucao") or 0) - 1, documento_id=documento_id, arquivo_sha256=o["arquivo_sha256"],
        titulo=o["titulo"], pagina=pagina, pagina_editorial=o["pagina_editorial"], origem_texto=o["origem_texto"],
        estado_pagina=o["estado_pagina"], pontuacao=o["pontuacao"], ocorrencias=o["ocorrencias"], trecho=o["trecho"],
        contexto=o["contexto"], trecho_sugerido=o["trecho_sugerido"], recuperacao=o.get("recuperacao"),
        impressao_pagina=s.execute(text("SELECT impressao FROM pagina WHERE documento_id = :d AND numero = :n"),
                                   {"d": documento_id, "n": pagina}).scalar(),
        preservado_apos_execucao=True, preservado_em=agora(), texto_igual_ao_da_execucao=o.get("texto_igual_ao_da_execucao"),
    )
    s.add(r)
    s.flush()
    return r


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
