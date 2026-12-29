"""Filtros explícitos e diagnósticos de recuperação (PROMPT 007, §6).

Nada aqui é aplicado por padrão. Cada filtro é escolhido pelo pesquisador, gravado nos parâmetros da
execução (Investigação) ou devolvido na resposta (Busca), com a contagem exata do que ocultou. Os
diagnósticos (distribuição de similaridade, presença dos termos da consulta, composição da híbrida)
só descrevem o resultado: não removem nada nem estabelecem limiar universal.

Filtros:
- ``ignorar_funcionais``: retira palavras funcionais de consultas naturais (ver ``palavras_funcionais``);
- ``ocultar_tipos``: oculta páginas identificadas como prováveis referências e/ou pré-textuais
  (ver ``tipo_pagina``); o índice não muda;
- ``exigir_termo``: entre as páginas encontradas SÓ pela parte semântica, mantém as que contêm ao
  menos uma palavra de conteúdo da consulta;
- ``similaridade_minima``: entre as páginas encontradas SÓ pela parte semântica, mantém as de
  similaridade igual ou maior que o valor escolhido pelo pesquisador (sem valor padrão);
- ``termos_discriminativos`` (008, §6.2): entre as páginas encontradas SÓ pela parte semântica, mantém
  as que contêm ao menos um termo DISCRIMINATIVO da consulta: termo de conteúdo presente em no máximo
  ``LIMITE_DISCRIMINATIVO`` das páginas com texto da biblioteca (frequência documental; IDF = ln(N/df)).
  Palavras muito comuns no acervo ("desenvolvimento", "policiais" num acervo de segurança pública) não
  bastam. Se a consulta não tiver termo discriminativo, a opção NÃO oculta nada e o diagnóstico diz.
  Atenção declarada: oculta resultados em outro idioma (a página traduzida não contém os termos).

O diagnóstico mostra sempre, para cada termo de conteúdo, em quantas páginas da biblioteca ele aparece
e se seria discriminativo; isso nunca exclui nada sozinho.
"""

from __future__ import annotations

import math
import re
import statistics

from sqlalchemy import text
from sqlalchemy.orm import Session

from episteme.servicos import busca, palavras_funcionais, tipo_pagina
from episteme.servicos.recuperacao import PaginaEncontrada

TIPOS_OCULTAVEIS = ("referencias", "pre_textual")
ROTULOS_FILTRO = {
    "ignorar_funcionais": "palavras funcionais ignoradas",
    "ocultar_tipos": "páginas de tipo oculto",
    "exigir_termo": "só semânticas com ao menos um termo da consulta",
    "similaridade_minima": "similaridade mínima nas semânticas",
    "termos_discriminativos": "só semânticas com ao menos um termo discriminativo da consulta",
}
LIMITE_DISCRIMINATIVO = 0.05  # termo em no máximo 5% das páginas com texto da biblioteca


def limpar(f: dict | None) -> dict:
    out: dict = {}
    f = f if isinstance(f, dict) else {}
    if f.get("ignorar_funcionais") is True:
        out["ignorar_funcionais"] = True
    tipos = [t for t in (f.get("ocultar_tipos") or []) if t in TIPOS_OCULTAVEIS] if isinstance(f.get("ocultar_tipos"), list) else []
    if tipos:
        out["ocultar_tipos"] = sorted(set(tipos))
    if f.get("exigir_termo") is True:
        out["exigir_termo"] = True
    if f.get("termos_discriminativos") is True:
        out["termos_discriminativos"] = True
    v = f.get("similaridade_minima")
    if isinstance(v, (int, float)) and not isinstance(v, bool) and 0 < float(v) < 1:
        out["similaridade_minima"] = round(float(v), 4)
    return out


def descrever(f: dict) -> list[str]:
    d = []
    if f.get("ignorar_funcionais"):
        d.append("palavras funcionais ignoradas na consulta natural")
    if f.get("ocultar_tipos"):
        d.append("ocultas: " + " e ".join(tipo_pagina.TIPOS[t].replace("provável ", "prováveis ").replace("lista de referências", "listas de referências")
                                           .replace("página pré-textual", "páginas pré-textuais") for t in f["ocultar_tipos"]))
    if f.get("exigir_termo"):
        d.append("páginas só semânticas precisam conter ao menos um termo da consulta")
    if f.get("termos_discriminativos"):
        d.append(f"páginas só semânticas precisam conter um termo discriminativo da consulta (presente em até "
                 f"{LIMITE_DISCRIMINATIVO:.0%} das páginas da biblioteca)")
    if f.get("similaridade_minima") is not None:
        d.append(f"páginas só semânticas com similaridade ≥ {f['similaridade_minima']}")
    return d


def termos_de_conteudo(consulta: str) -> list[str]:
    vistos: list[str] = []
    for p in re.findall(r"[^\W_]+", consulta or "", flags=re.UNICODE):
        d = busca.dobrar(p)
        if len(d) >= 2 and not palavras_funcionais.eh_funcional(p) and d not in vistos:
            vistos.append(d)
    return vistos


def _textos(s: Session, ids: list[int]) -> dict[int, str]:
    out: dict[int, str] = {}
    ids = [i for i in dict.fromkeys(ids) if i is not None]
    for i in range(0, len(ids), 500):
        lote = ids[i:i + 500]
        ps = {f"i{n}": v for n, v in enumerate(lote)}
        for pid, txt in s.execute(text(f"SELECT id, texto FROM pagina WHERE id IN ({', '.join(':' + k for k in ps)})"), ps).all():
            out[pid] = txt or ""
    return out


def frequencia_corpus(s: Session, termos: list[str]) -> tuple[int, dict[str, int]]:
    """(N, {termo: df}): páginas com texto na biblioteca e em quantas cada termo aparece (índice FTS5)."""
    n = s.execute(text("SELECT COUNT(*) FROM pagina WHERE COALESCE(texto, '') <> ''")).scalar() or 0
    df: dict[str, int] = {}
    for t in termos:
        try:
            df[t] = s.execute(text("SELECT COUNT(*) FROM pagina_fts WHERE pagina_fts MATCH :q"), {"q": '"' + t.replace('"', "") + '"'}).scalar() or 0
        except Exception:  # noqa: BLE001  termo que o FTS5 não aceita: sem frequência
            df[t] = 0
    return n, df


def discriminativos(n: int, df: dict[str, int]) -> list[str]:
    return [t for t, v in df.items() if n and v / n <= LIMITE_DISCRIMINATIVO]


def _tokens_pagina(txt: str) -> set[str]:
    return set(re.findall(r"[^\W_]+", busca.dobrar_texto(txt), flags=re.UNICODE))


def diagnostico(s: Session, paginas: list[PaginaEncontrada], consulta_semantica: str | None) -> dict:
    """Descrição do resultado: composição por mecanismo, distribuição da similaridade (só páginas
    com trecho semântico) e em quantas páginas semânticas aparece cada palavra de conteúdo da consulta."""
    comp = {"so_lexical": 0, "so_semantico": 0, "ambos": 0}
    for p in paginas:
        o = set(p.origens or ["lexical"])
        comp["ambos" if o == {"lexical", "semantico"} else "so_semantico" if o == {"semantico"} else "so_lexical"] += 1
    sims = [p.segmento["similaridade"] for p in paginas if p.segmento and p.segmento.get("similaridade") is not None]
    out: dict = {"composicao": comp}
    if sims:
        out["similaridade"] = {"paginas": len(sims), "maxima": round(max(sims), 4), "mediana": round(statistics.median(sims), 4),
                               "minima": round(min(sims), 4)}
    termos = termos_de_conteudo(consulta_semantica or "")
    sem = [p for p in paginas if "semantico" in (p.origens or [])]
    if termos and sem:
        txt = _textos(s, [p.pagina_id for p in sem])
        toks = {p.pagina_id: _tokens_pagina(txt.get(p.pagina_id, "")) for p in sem}
        com_algum = sum(1 for t in toks.values() if any(x in t for x in termos))
        n, df = frequencia_corpus(s, termos)
        disc = discriminativos(n, df)
        out["termos_consulta"] = {"paginas_semanticas": len(sem), "com_algum_termo": com_algum,
                                  "com_termo_discriminativo": sum(1 for t in toks.values() if any(x in t for x in disc)),
                                  "paginas_biblioteca": n, "limite_discriminativo": LIMITE_DISCRIMINATIVO,
                                  "por_termo": [{"termo": x, "paginas": sum(1 for t in toks.values() if x in t),
                                                 "paginas_biblioteca": df[x], "idf": round(math.log(n / df[x]), 3) if n and df[x] else None,
                                                 "discriminativo": x in disc} for x in termos]}
        if com_algum == 0:
            out["aviso_termos"] = ("Nenhuma das páginas trazidas pela parte semântica contém palavras da consulta. Isso pode indicar "
                                   "que o corpus não trata do assunto (a busca semântica sempre devolve os trechos mais próximos, "
                                   "mesmo quando pouco relevantes) ou que os documentos usam outros termos. Confira os trechos.")
    return out


def aplicar(s: Session, paginas: list[PaginaEncontrada], filtros: dict, consulta_semantica: str | None) -> tuple[list[PaginaEncontrada], dict]:
    """Aplica os filtros escolhidos, na ordem: tipo de página, termo da consulta, similaridade mínima.
    Devolve as páginas mantidas (ordem preservada) e o relatório com o que cada filtro ocultou."""
    rel = {"filtros": filtros, "descricao": descrever(filtros), "antes": len(paginas), "ocultadas": {}}
    if not any(k in filtros for k in ("ocultar_tipos", "exigir_termo", "similaridade_minima", "termos_discriminativos")):
        rel["depois"] = len(paginas)
        return paginas, rel
    manter = list(paginas)
    if filtros.get("ocultar_tipos"):
        tipos = tipo_pagina.classificar_paginas(s, [p.pagina_id for p in manter])
        alvo = set(filtros["ocultar_tipos"])
        cont = {t: 0 for t in alvo}
        novo = []
        for p in manter:
            t = tipos.get(p.pagina_id, ("corpo", None))[0]
            if t in alvo:
                cont[t] += 1
            else:
                novo.append(p)
        manter = novo
        rel["ocultadas"].update(cont)
    so_sem = [p for p in manter if (p.origens or []) == ["semantico"]]
    if filtros.get("exigir_termo") and so_sem:
        termos = termos_de_conteudo(consulta_semantica or "")
        txt = _textos(s, [p.pagina_id for p in so_sem])
        fora = {id(p) for p in so_sem if termos and not any(x in _tokens_pagina(txt.get(p.pagina_id, "")) for x in termos)}
        manter = [p for p in manter if id(p) not in fora]
        rel["ocultadas"]["sem_termo"] = len(fora)
    if filtros.get("termos_discriminativos"):
        so_sem = [p for p in manter if (p.origens or []) == ["semantico"]]
        termos = termos_de_conteudo(consulta_semantica or "")
        n, df = frequencia_corpus(s, termos)
        disc = discriminativos(n, df)
        rel["termos_discriminativos"] = disc
        if not disc:
            rel["aviso_discriminativos"] = ("A consulta não tem termo discriminativo (todos aparecem em mais de "
                                            f"{LIMITE_DISCRIMINATIVO:.0%} das páginas da biblioteca): a opção não ocultou nada.")
        elif so_sem:
            txt = _textos(s, [p.pagina_id for p in so_sem])
            fora = {id(p) for p in so_sem if not any(x in _tokens_pagina(txt.get(p.pagina_id, "")) for x in disc)}
            manter = [p for p in manter if id(p) not in fora]
            rel["ocultadas"]["sem_termo_discriminativo"] = len(fora)
        else:
            rel["ocultadas"]["sem_termo_discriminativo"] = 0
    if filtros.get("similaridade_minima") is not None:
        lim = filtros["similaridade_minima"]
        fora = {id(p) for p in manter if (p.origens or []) == ["semantico"] and p.segmento
                and (p.segmento.get("similaridade") or 0) < lim}
        manter = [p for p in manter if id(p) not in fora]
        rel["ocultadas"]["abaixo_similaridade"] = len(fora)
    rel["depois"] = len(manter)
    return manter, rel
