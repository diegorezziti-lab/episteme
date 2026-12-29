"""Representação legível e ÚNICA do registro histórico de uma execução de estratégia (PROMPT 008 §4).

Usada pela exportação (DOCX e Markdown), pelo comparador e pela interface. Lê só o que foi gravado na
própria execução (``ExecucaoBusca``): nunca a estratégia atual, a configuração atual nem o corpus atual.
Campos que a versão que gravou a execução não registrava aparecem como ``NAO_REGISTRADO``.
"""
from __future__ import annotations

from datetime import UTC, datetime

NAO_REGISTRADO = "não registrado nesta execução"
NAO_SE_APLICA = "não se aplica a este mecanismo"
# 2 = a partir da 0.4.3: opções de recuperação sempre gravadas (inclusive desligadas), consulta lexical efetiva.
REGISTRO_VERSAO = 2

ROTULO_MECANISMO = {"lexical": "Lexical (palavras escritas)", "semantico": "Semântica (modelo local)",
                    "hibrido": "Híbrida (lexical + semântica, fusão RRF)"}
ROTULO_TIPO = {"referencias": "prováveis listas de referências", "pre_textual": "prováveis páginas pré-textuais"}
ROTULO_OCULTADA = {"referencias": "prováveis listas de referências", "pre_textual": "prováveis páginas pré-textuais",
                   "sem_termo": "só semânticas sem termo da consulta",
                   "sem_termo_discriminativo": "só semânticas sem termo discriminativo", "abaixo_similaridade": "só semânticas abaixo da similaridade mínima"}
AVISO = ("Contagens, similaridades e composição descrevem o que o mecanismo devolveu nas condições registradas; "
         "não certificam relevância nem qualidade das evidências.")


def _versao(v: str | None) -> tuple[int, ...]:
    try:
        return tuple(int(x) for x in (v or "0").split(".")[:3])
    except ValueError:
        return (0,)


def _data(d: datetime | None) -> str:
    if not d:
        return NAO_REGISTRADO
    if d.tzinfo is None:  # o SQLite devolve sem fuso o que foi gravado em UTC (modelos.agora)
        d = d.replace(tzinfo=UTC)
    local = d.astimezone()
    off = local.strftime("%z")
    return f"{local:%d/%m/%Y %H:%M:%S} (UTC{off[:3]}:{off[3:]})"


def _num(v) -> str:
    if v is None:
        return NAO_REGISTRADO
    if isinstance(v, float):
        return f"{v:.3f}".replace(".", ",")
    return f"{v:,}".replace(",", ".") if isinstance(v, int) else str(v)


def opcoes(x) -> dict:
    """Opções de recuperação efetivamente usadas, com o estado conhecido de cada uma.
    ``conhecido`` é falso quando a versão que gravou não registrava as opções (ou não as tinha)."""
    p = x.parametros or {}
    if "filtros" in p:
        f = p.get("filtros") or {}
        return {"conhecido": True, "filtros": f, "origem": "registrado na execução"}
    v = _versao(x.versao_episteme)
    if v >= (0, 4, 1):
        # 0.4.1–0.4.2 gravavam as opções só quando havia alguma ativa: a ausência significa "nenhuma".
        return {"conhecido": True, "filtros": {}, "origem": f"versão {x.versao_episteme} só gravava opções ativas; nenhuma estava ativa"}
    return {"conhecido": False, "filtros": {}, "origem": f"opções de recuperação não existiam na versão {x.versao_episteme}"}


def _opcoes_linhas(x) -> list[tuple[str, str]]:
    o = opcoes(x)
    p = x.parametros or {}
    if not o["conhecido"]:
        return [("Opções de recuperação", o["origem"])]
    f = o["filtros"]
    lex = x.mecanismo in ("lexical", "hibrido")
    sem = x.mecanismo in ("semantico", "hibrido")
    pf = p.get("palavras_funcionais") or {}
    if not lex:
        funcionais = NAO_SE_APLICA
    elif not f.get("ignorar_funcionais"):
        funcionais = "desligada"
    elif pf.get("aplicado"):
        funcionais = "ligada; ignoradas: " + ", ".join(pf.get("ignoradas") or [])
    else:
        funcionais = f"ligada; nada retirado ({pf.get('motivo') or 'motivo não registrado'})"
    tipos = sorted(f.get("ocultar_tipos") or [], key=lambda t: list(ROTULO_TIPO).index(t) if t in ROTULO_TIPO else 99)
    linhas = [
        ("Origem desta informação", o["origem"]),
        ("Ignorar palavras funcionais", funcionais),
        ("Ocultar tipos de página", "; ".join(ROTULO_TIPO.get(t, t) for t in tipos) if tipos else "desligado"),
        ("Exigir termo da consulta nas páginas só semânticas", ("ligado" if f.get("exigir_termo") else "desligado") if sem else NAO_SE_APLICA),
        ("Similaridade mínima nas páginas só semânticas",
         (_num(f["similaridade_minima"]) if f.get("similaridade_minima") is not None else "sem limiar") if sem else NAO_SE_APLICA),
    ]
    if f.get("termos_discriminativos"):
        linhas.append(("Exigir termo discriminativo nas páginas só semânticas", "ligado"))
    if tipos:
        linhas.append(("Versão da heurística de tipo de página", str(p.get("heuristica_tipo_pagina") or NAO_REGISTRADO)))
    fl = p.get("filtragem")
    if fl and (tipos or f.get("exigir_termo") or f.get("similaridade_minima") is not None or f.get("termos_discriminativos")):
        oc = fl.get("ocultadas") or {}
        linhas.append(("Páginas antes das opções", _num(fl.get("antes"))))
        linhas.append(("Páginas depois das opções", _num(fl.get("depois"))))
        linhas.append(("Ocultadas, por motivo (na ordem em que as opções são aplicadas)",
                       "; ".join(f"{ROTULO_OCULTADA.get(k, k)}: {v}" for k, v in oc.items()) or "nenhuma"))
    return linhas


def secoes(x) -> list[tuple[str, list[tuple[str, str]]]]:
    """Seções (título, [(rótulo, valor)]) do registro da execução, só com dados gravados nela."""
    p = x.parametros or {}
    esc = x.escopo or {}
    corp = x.corpus or {}
    cob = x.cobertura or {}
    reg2 = (p.get("registro") or 0) >= REGISTRO_VERSAO
    lex = x.mecanismo in ("lexical", "hibrido")
    sem = x.mecanismo in ("semantico", "hibrido")
    pf = p.get("palavras_funcionais") or {}
    if not lex:
        consulta_lex = NAO_SE_APLICA
    elif p.get("consulta_lexical"):
        consulta_lex = p["consulta_lexical"]
    elif pf.get("aplicado"):
        consulta_lex = pf.get("consulta") or NAO_REGISTRADO
    elif opcoes(x)["conhecido"]:
        consulta_lex = x.expressao + " (igual à expressão original)"
    else:
        consulta_lex = x.expressao + " (versão sem remoção de palavras)"
    ident = [
        ("Identificador da execução", x.id),
        ("Estratégia", f"{x.estrategia_nome} (versão {x.estrategia_versao}"
                       + (f"; identificador {x.estrategia_id}" if x.estrategia_id else "; estratégia excluída depois") + ")"),
        ("Executada em", _data(x.criado_em)),
        ("Tempo registrado da execução", f"{x.duracao_ms} ms (medição da própria execução, não é teste de desempenho)"
         if x.duracao_ms else NAO_REGISTRADO),
        ("Versão do Episteme", x.versao_episteme or NAO_REGISTRADO),
        ("Revisão do esquema do banco", x.revisao_esquema or NAO_REGISTRADO),
    ]
    consulta = [
        ("Expressão original do pesquisador", x.expressao),
        ("Consulta lexical efetivamente executada", consulta_lex),
        ("Expressão interna (FTS5)", (x.expressao_fts or NAO_REGISTRADO) if lex else NAO_SE_APLICA),
        ("Consulta semântica", (p.get("consulta_semantica") or NAO_REGISTRADO) if sem else NAO_SE_APLICA),
    ]
    nao_idx = (cob.get("documentos_no_escopo") or 0) - (cob.get("documentos_indexados") or 0) if cob else None
    cs = p.get("cobertura_semantica") or {}
    corpus = [
        ("Escopo", esc.get("texto") or NAO_REGISTRADO),
        ("Documentos no escopo", _num(esc.get("documentos_no_escopo") if esc.get("documentos_no_escopo") is not None else corp.get("documentos"))),
        ("Assinatura do corpus", corp.get("assinatura") or NAO_REGISTRADO),
        ("Páginas indexadas no corpus", _num(corp.get("paginas_indexadas"))),
        ("Cobertura textual", (f"{cob.get('documentos_indexados')} de {cob.get('documentos_no_escopo')} documento(s) pesquisável(is); "
                               f"{cob.get('paginas_sem_texto') or 0} página(s) sem texto pesquisável") if cob else NAO_REGISTRADO),
        ("Cobertura semântica", (f"{cs.get('documentos_indexados')} de {cs.get('documentos_no_escopo')} documento(s) indexado(s)"
                                 + (f"; {cs['trechos_divergentes_ignorados']} trecho(s) ignorado(s) por texto alterado"
                                    if cs.get("trechos_divergentes_ignorados") else "")) if cs else (NAO_REGISTRADO if sem else NAO_SE_APLICA)),
    ]
    if nao_idx:
        corpus.append(("Aviso de cobertura", f"{nao_idx} documento(s) do escopo não pesquisável(is) na data da execução; "
                                             "a ausência de resultados nesses documentos não significa ausência de evidências."))
    fus = p.get("fusao") or {}
    seg = p.get("segmentacao") or {}
    mec = [("Mecanismo", ROTULO_MECANISMO.get(x.mecanismo, x.mecanismo))]
    if sem:
        mec += [
            ("k (trechos semânticos candidatos, antes de agrupar por página)", _num(p.get("k"))),
            ("Fusão", (f"{fus.get('metodo')}, constante {fus.get('k')} (constante da fusão; não é o k)" if fus else
                       (NAO_REGISTRADO if x.mecanismo == "hibrido" else NAO_SE_APLICA))),
            ("Modelo", (f"{p.get('modelo')} — {p.get('repositorio') or 'repositório não registrado'}, revisão {p.get('revisao_modelo') or '—'}"
                        if p.get("modelo") else NAO_REGISTRADO)),
            ("Vetores", (f"{p.get('dimensao') or '?'} dimensões, quantização {p.get('quantizacao') or 'não registrada'}, "
                         f"similaridade {p.get('similaridade') or 'não registrada'}") if p.get("modelo") else NAO_REGISTRADO),
            ("Segmentação", (f"versão {seg.get('versao', '?')}; alvo {seg.get('palavras_alvo', '?')} palavras, máximo {seg.get('palavras_max', '?')}, "
              f"sobreposição {seg.get('sobreposicao', '?')}")
             if seg else NAO_REGISTRADO),
            ("Perfil de desempenho e processador", f"{p.get('perfil') or NAO_REGISTRADO}; {p.get('processador') or NAO_REGISTRADO}"),
        ]
    mec.append(("Limite operacional", p.get("limite_operacional") or NAO_REGISTRADO))
    diag = p.get("diagnostico") or {}
    dl: list[tuple[str, str]] = []
    if sem:
        comp = diag.get("composicao")
        if x.mecanismo == "hibrido":
            dl.append(("Composição da híbrida (antes das opções)",
                       f"{comp.get('ambos')} pelos dois mecanismos; {comp.get('so_lexical')} só pela lexical; {comp.get('so_semantico')} só pela semântica"
                       if comp else NAO_REGISTRADO))
        si = diag.get("similaridade")
        dl.append(("Similaridade (cosseno) nas páginas com trecho semântico",
                   f"{si.get('paginas')} página(s): máxima {_num(si.get('maxima'))}, mediana {_num(si.get('mediana'))}, mínima {_num(si.get('minima'))}"
                   if si else NAO_REGISTRADO))
        tc = diag.get("termos_consulta")
        dl.append(("Termos da consulta nas páginas semânticas",
                   ("; ".join(f"{t['termo']}: {t['paginas']}" for t in tc.get("por_termo") or []) or "nenhum termo de conteúdo")
                   + f" (com ao menos um termo: {tc.get('com_algum_termo')} de {tc.get('paginas_semanticas')})" if tc else NAO_REGISTRADO))
        if diag.get("aviso_termos"):
            dl.append(("Aviso", diag["aviso_termos"]))
    resultados = [
        ("Páginas encontradas", _num(x.total_paginas)),
        ("Documentos", _num(x.total_documentos)),
        ("Páginas com trecho detalhado guardado", _num(x.resultados_guardados)
         + ("" if x.truncada else " (todas as páginas encontradas ficam acessíveis; as demais são montadas ao abrir)")),
    ]
    if x.truncada:
        resultados.append(("Registro parcial", "sim: execução anterior à 006-C; só as páginas mais bem pontuadas foram guardadas"))
    out = [("Identificação", ident), ("Consulta", consulta), ("Escopo, corpus e cobertura", corpus),
           ("Mecanismo e parâmetros", mec), ("Opções de recuperação", _opcoes_linhas(x))]
    if dl:
        out.append(("Diagnóstico registrado", dl))
    out.append(("Resultados", resultados))
    if not reg2 and _versao(x.versao_episteme) < (0, 4, 3):
        out.append(("Observação", [("Registro", f"gravado pela versão {x.versao_episteme}; campos introduzidos depois aparecem como "
                                               f"“{NAO_REGISTRADO}”. Nada foi recalculado com o corpus atual.")]))
    return out


# campos que não fazem sentido comparar (sempre diferem) ou já aparecem no cabeçalho do comparador
_NAO_COMPARAVEIS = {"Identificador da execução", "Executada em", "Tempo registrado da execução", "Origem desta informação",
                    "Páginas encontradas", "Documentos", "Páginas com trecho detalhado guardado", "Registro"}
GRUPO_CORPUS = "Escopo, corpus e cobertura"


def diferencas(xa, xb) -> list[dict]:
    """Diferenças rótulo a rótulo entre dois registros (com o grupo: configuração × corpus/cobertura × resultado)."""
    def plano(x):
        d = {}
        for titulo, linhas in secoes(x):
            for rot, val in linhas:
                if rot not in _NAO_COMPARAVEIS:
                    d[(titulo, rot)] = val
        return d
    a, b = plano(xa), plano(xb)
    out = []
    for chave in list(a) + [k for k in b if k not in a]:
        va, vb = a.get(chave, "—"), b.get(chave, "—")
        if va != vb:
            titulo, rot = chave
            tipo = ("corpus" if titulo == GRUPO_CORPUS else "diagnostico" if titulo in ("Diagnóstico registrado", "Resultados", "Observação")
                    else "configuracao")
            out.append({"grupo": titulo, "tipo": tipo, "campo": rot, "a": va, "b": vb,
                        "indisponivel": NAO_REGISTRADO in (va, vb)})
    return out


def resumo_linha(x) -> list[str]:
    """Linha curta para a tabela-resumo do histórico (detalhes vêm depois, por execução)."""
    o = opcoes(x)
    f = o["filtros"]
    if not o["conhecido"]:
        ops = "—"
    else:
        partes = []
        if f.get("ignorar_funcionais"):
            partes.append("palavras funcionais")
        for t in sorted(f.get("ocultar_tipos") or []):
            partes.append("oculta " + {"referencias": "referências", "pre_textual": "pré-textuais"}.get(t, t))
        if f.get("exigir_termo"):
            partes.append("exige termo")
        if f.get("termos_discriminativos"):
            partes.append("exige termo discriminativo")
        if f.get("similaridade_minima") is not None:
            partes.append(f"sim. ≥ {_num(f['similaridade_minima'])}")
        ops = "; ".join(partes) or "nenhuma"
    fl = (x.parametros or {}).get("filtragem") or {}
    res = f"{x.total_paginas} pág. / {x.total_documentos} doc."
    if fl.get("antes") is not None and fl.get("depois") is not None and fl["antes"] != fl["depois"]:
        res = f"{fl['antes']} → {res}"
    return [_data(x.criado_em).split(" (")[0], f"{x.estrategia_nome} v{x.estrategia_versao}", ROTULO_MECANISMO.get(x.mecanismo, x.mecanismo).split(" (")[0],
            ops, res, (x.corpus or {}).get("assinatura", "")[:12] or "—"]


CABECALHO_RESUMO = ["Data", "Estratégia", "Mecanismo", "Opções", "Resultados", "Corpus"]
