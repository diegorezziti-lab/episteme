"""Busca rápida na tela "Busca no texto" com os mecanismos semântico e híbrido (006-D, E79).

Reutiliza os mesmos mecanismos da Investigação (``recuperacao.MECANISMOS``), sem criar
investigação nem registro histórico: é uma consulta exploratória. A busca lexical continua sendo a
padrão e é atendida por ``busca.buscar`` (inalterada). Aqui só se monta a resposta no mesmo
formato da tela (páginas ou grupos por documento, paginação, cobertura), acrescentando por página
o mecanismo que a encontrou e, para trechos semânticos, a similaridade (ordem, não confiabilidade).
"""

from __future__ import annotations

import json
from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import Session

from episteme.servicos import busca, recuperacao
from episteme.servicos.erros import ErroEpisteme

AVISO = ("Busca semântica: devolve os trechos mais próximos da consulta segundo o modelo local, mesmo quando pouco "
         "relevantes. Similaridade indica apenas a ordem de proximidade; não representa confiabilidade científica, "
         "qualidade metodológica nem sustentação de uma afirmação. Confira sempre o trecho e a página original.")


def escopo_documentos(s: Session, projeto_id: str | None, documentos: list[str] | None) -> list[str]:
    if documentos:
        return list(dict.fromkeys(documentos))
    if projeto_id:
        return [r[0] for r in s.execute(text("SELECT documento_id FROM projeto_documento WHERE projeto_id = :p ORDER BY documento_id"),
                                        {"p": projeto_id})]
    return [r[0] for r in s.execute(text("SELECT id FROM documento ORDER BY id"))]


def buscar(s: Session, consulta: str, mecanismo: str, ctx: Any, *, projeto_id: str | None = None,
           documentos: list[str] | None = None, k: int | None = None, limite: int = 50, deslocamento: int = 0,
           agrupar: bool = False, ordenar_grupos: str = "relevancia", filtros: dict | None = None,
           ordem_paginas: bool = False) -> dict:
    from episteme.servicos import filtros_recuperacao as fr  # noqa: PLC0415
    from episteme.servicos import palavras_funcionais, tipo_pagina  # noqa: PLC0415

    mec = recuperacao.obter(mecanismo)
    ok, motivo = mec.disponibilidade(ctx)
    if not ok:
        raise ErroEpisteme(f"{mec.rotulo}: indisponível ({motivo}). A busca lexical continua disponível.", status=409)
    filtros = fr.limpar(filtros)
    original = consulta
    funcionais = None
    parametros: dict = {"consulta_semantica": consulta} if mecanismo == "semantico" else {}
    if mecanismo == "hibrido" and filtros.get("ignorar_funcionais"):
        funcionais = palavras_funcionais.remover(consulta)
        if funcionais["aplicado"]:
            parametros["consulta_semantica"] = consulta  # a parte semântica recebe a frase natural inteira
            consulta = funcionais["consulta"]
    if k is not None:
        parametros["k"] = k
    prep = mec.preparar(consulta, ctx, parametros)
    ids = escopo_documentos(s, projeto_id, documentos)
    resp = mec.executar(s, prep, ids, ctx)
    diagnostico = fr.diagnostico(s, resp.paginas, prep.parametros.get("consulta_semantica"))
    paginas, filtragem = fr.aplicar(s, resp.paginas, filtros, prep.parametros.get("consulta_semantica"))

    # trecho lexical (com realce) para as páginas sem trecho semântico (só na híbrida)
    expressao_fts = prep.fts
    lim = max(1, min(limite, 500))
    off = max(0, deslocamento)
    if agrupar:
        grupos: dict[str, dict] = {}
        for p in paginas:
            grupos.setdefault(p.documento_id, {"documento_id": p.documento_id, "paginas": []})["paginas"].append(p)
        ordem = list(grupos.values())
        if ordenar_grupos in ("titulo", "ano"):
            tit = busca._titulos(s, [g["documento_id"] for g in ordem])
            anos = busca._anos(s, [g["documento_id"] for g in ordem]) if ordenar_grupos == "ano" else {}
            if ordenar_grupos == "titulo":
                ordem.sort(key=lambda g: (tit.get(g["documento_id"]) or "").casefold())
            else:
                ordem.sort(key=lambda g: (not (anos.get(g["documento_id"]) or "").isdigit(),
                                          -int(anos[g["documento_id"]]) if (anos.get(g["documento_id"]) or "").isdigit() else 0))
        visiveis = ordem[off:off + lim]
        exibidas = [p for g in visiveis for p in sorted(g["paginas"], key=lambda x: x.pagina)[:100]]
    else:
        visiveis = []
        # 008 (§5.3): ordenação real também na semântica/híbrida (a posição por relevância continua informada)
        base = sorted(paginas, key=lambda x: (x.documento_id, x.pagina)) if ordem_paginas else paginas
        exibidas = base[off:off + lim]

    snippets: dict[int, str] = {}
    sem_trecho = [p.pagina_id for p in exibidas if p.trecho is None and p.pagina_id is not None]
    if sem_trecho and expressao_fts:
        for i in range(0, len(sem_trecho), 400):
            lote = sem_trecho[i:i + 400]
            for rid, tr in s.execute(text(
                    f"SELECT rowid, snippet(pagina_fts, 0, '{busca.INICIO}', '{busca.FIM}', '…', 24) FROM pagina_fts "
                    "WHERE pagina_fts MATCH :q AND rowid IN (SELECT value FROM json_each(:ids))"),
                    {"q": expressao_fts, "ids": json.dumps(lote)}).all():
                snippets[rid] = tr or ""
    titulos = busca._titulos(s, sorted({p.documento_id for p in exibidas}))
    tipos = tipo_pagina.classificar_paginas(s, [p.pagina_id for p in exibidas])
    editoriais = busca._editoriais(s, [(p.documento_id, p.pagina) for p in exibidas])
    posicao = {(p.documento_id, p.pagina): i + 1 for i, p in enumerate(paginas)}

    def _pagina(p) -> dict:
        seg = p.segmento or {}
        tp = tipos.get(p.pagina_id, ("corpo", None))
        return {
            "tipo_pagina": {"tipo": tp[0], "motivo": tp[1]},
            "pagina_editorial": editoriais.get((p.documento_id, p.pagina)) or busca._editorial_rotulo(p.rotulo),
            "somente_variante": False,
            "documento_id": p.documento_id,
            "titulo": titulos.get(p.documento_id),
            "pagina": p.pagina,
            "rotulo": p.rotulo,
            "origem_texto": p.origem_texto,
            "estado_pagina": p.estado_pagina,
            "trecho": [{"texto": p.trecho, "realce": False}] if p.trecho is not None
            else busca._segmentos(snippets.get(p.pagina_id, "")),
            "trecho_semantico": p.trecho is not None,
            "ocorrencias": None, "por_termo": None, "sequencia_exata": None,
            "posicao": posicao[(p.documento_id, p.pagina)],
            "origens": p.origens or [mecanismo],
            "similaridade": seg.get("similaridade"),
            "continua_na_pagina": seg.get("pagina_fim") if seg.get("pagina_fim") not in (None, p.pagina) else None,
        }

    par = prep.parametros
    resposta = {
        "consulta": original, "consulta_lexical": consulta if mecanismo == "hibrido" else None, "mecanismo": mecanismo, "rotulo_mecanismo": mec.rotulo, "modo": "mecanismo",
        "itens": [{"tipo": i["tipo"], "texto": i["texto"], "palavras": i["palavras"], "prefixo": i["prefixo"]} for i in prep.itens],
        "expressao_fts": expressao_fts, "termos": [], "total": len(paginas), "total_paginas": len(paginas),
        "total_documentos": len({p.documento_id for p in paginas}), "total_ocorrencias": None, "contagem_parcial": False,
        "agrupado": agrupar, "ordem": "pagina" if ordem_paginas and not agrupar else "relevancia", "cobertura": busca.cobertura(s, projeto_id, documentos),
        "cobertura_semantica": par.get("cobertura_semantica"), "limite_operacional": resp.limite_operacional,
        "parametros": {k: par.get(k) for k in ("k", "modelo", "revisao_modelo", "fusao", "consulta_semantica", "processador")},
        "aviso": AVISO,
        "diagnostico": diagnostico, "filtragem": filtragem if filtros else None, "palavras_funcionais": funcionais,
        "aviso_operadores": palavras_funcionais.aviso_operadores(original) if mecanismo == "hibrido" else None,
    }
    if agrupar:
        resposta["grupos"] = [{"documento_id": g["documento_id"], "titulo": titulos.get(g["documento_id"]),
                               "paginas_encontradas": len(g["paginas"]), "ocorrencias": None,
                               "paginas": [_pagina(p) for p in sorted(g["paginas"], key=lambda x: x.pagina)[:100]]} for g in visiveis]
        resposta["resultados"] = []
    else:
        resposta["resultados"] = [_pagina(p) for p in exibidas]
    return resposta
