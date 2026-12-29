"""Palavras funcionais em consultas naturais (PROMPT 007, §6.1).

Na busca lexical por palavras, cada palavra digitada precisa estar na página. Em uma consulta escrita
como frase natural ("saúde mental dos policiais"), artigos, preposições e conjunções ("de", "o",
"para", "dos") também passam a ser exigidos e entram nas contagens de ocorrências, que são por termo.

Este módulo oferece um tratamento OPCIONAL e EXPLÍCITO: o pesquisador marca "ignorar palavras
funcionais" e recebe a lista exata do que foi retirado. Regras conservadoras:

- só se aplica a consultas naturais: com operadores em maiúsculas (E/OU/NÃO, AND/OR/NOT),
  parênteses ou termos negados ("-termo"), a expressão é preservada como está;
- frases entre aspas nunca são alteradas (a sequência exata é do pesquisador);
- termos com prefixo ("de*") são preservados;
- negações ("não", "not", "sem") NÃO são palavras funcionais aqui: mudam o sentido;
- se tudo fosse retirado, a consulta é preservada.

A lista é fixa, curta e documentada (português e inglês), não é aprendida nem depende de modelo.
"""

from __future__ import annotations

import re
import unicodedata

PALAVRAS_FUNCIONAIS: frozenset[str] = frozenset("""
a o as os um uma uns umas
de da do das dos d em no na nos nas num numa
ao aos à às pelo pela pelos pelas por para pra
com e ou que se sobre entre como
the of and or in on for to an with by at from as
""".split())

OPERADORES = {"AND", "OR", "NOT", "E", "OU", "NÃO", "NAO"}
_RE = re.compile(r'"[^"]*"|“[^”]*”|\S+')


def _dobrar(p: str) -> str:
    return unicodedata.normalize("NFC", p).casefold()


def eh_funcional(palavra: str) -> bool:
    return _dobrar(re.sub(r"^[^\w]+|[^\w]+$", "", palavra)) in PALAVRAS_FUNCIONAIS


def consulta_natural(consulta: str) -> bool:
    """Sem operadores em maiúsculas, parênteses nem negação com hífen."""
    if "(" in consulta or ")" in consulta:
        return False
    for t in _RE.findall(consulta):
        if t[0] in "\"“":
            continue
        if t in OPERADORES or (t.startswith("-") and len(t) > 1):
            return False
    return True


def _funcionais_em_frase(t: str) -> list[str]:
    return [p for p in re.findall(r"[^\W_]+", t[1:-1] if len(t) > 1 else "", flags=re.UNICODE) if eh_funcional(p)]


def remover(consulta: str) -> dict:
    """Devolve ``{"consulta", "ignoradas", "aplicado", "motivo", "situacao", "preservadas"}``; nunca altera
    frases entre aspas.

    008 (§5.4): ``situacao`` distingue ``removidas`` (alguma retirada), ``preservadas_sintaxe`` (há
    palavras funcionais, mas dentro de frases entre aspas, com prefixo ou numa expressão com operadores) e
    ``nenhuma`` (não há palavra funcional). ``preservadas`` lista cada uma com o motivo."""
    consulta = (consulta or "").strip()
    tokens = _RE.findall(consulta)
    preservadas: list[dict] = []
    for t in tokens:
        if t[0] in "\"“":
            preservadas += [{"palavra": p, "motivo": "dentro de frase entre aspas"} for p in _funcionais_em_frase(t)]
    if not consulta_natural(consulta):
        for t in tokens:
            if t[0] not in "\"“" and t not in OPERADORES and eh_funcional(t.lstrip("-(").rstrip(")")):
                preservadas.append({"palavra": t.strip("()-"), "motivo": "expressão com operadores, parênteses ou negação"})
        return {"consulta": consulta, "ignoradas": [], "aplicado": False, "preservadas": preservadas,
                "situacao": "preservadas_sintaxe" if preservadas else "nenhuma",
                "motivo": "expressão com operadores, parênteses ou negação: preservada como escrita"
                          + ("" if preservadas else "; não há palavra funcional nela")}
    manter, ignoradas = [], []
    for t in tokens:
        if t[0] not in "\"“" and not t.endswith("*") and eh_funcional(t):
            ignoradas.append(t)
        else:
            if t[0] not in "\"“" and t.endswith("*") and eh_funcional(t[:-1]):
                preservadas.append({"palavra": t, "motivo": "termo com prefixo (*)"})
            manter.append(t)
    if not ignoradas:
        if preservadas:
            return {"consulta": consulta, "ignoradas": [], "aplicado": False, "preservadas": preservadas, "situacao": "preservadas_sintaxe",
                    "motivo": "palavras funcionais só dentro de frases entre aspas ou com prefixo: preservadas pela sintaxe"}
        return {"consulta": consulta, "ignoradas": [], "aplicado": False, "preservadas": [], "situacao": "nenhuma",
                "motivo": "nenhuma palavra funcional na consulta"}
    if not manter:
        return {"consulta": consulta, "ignoradas": [], "aplicado": False, "situacao": "preservadas_sintaxe",
                "preservadas": [{"palavra": p, "motivo": "a consulta só tem palavras funcionais"} for p in ignoradas],
                "motivo": "a consulta só tem palavras funcionais: preservada como escrita"}
    return {"consulta": " ".join(manter), "ignoradas": ignoradas, "aplicado": True, "motivo": None,
            "situacao": "removidas", "preservadas": preservadas}


def operadores_minusculos(consulta: str) -> list[str]:
    """Palavras que parecem operadores escritas em minúsculas (fora de aspas). Avaliação da 007:
    continuam sendo palavras comuns (decisão E54 mantida), mas o pesquisador é avisado."""
    vistos = []
    for t in _RE.findall(consulta or ""):
        if t[0] in "\"“":
            continue
        if t != t.upper() and t.upper() in OPERADORES and t not in vistos:
            vistos.append(t)
    return vistos


def aviso_operadores(consulta: str) -> str | None:
    ops = operadores_minusculos(consulta)
    if not ops:
        return None
    lista = ", ".join(f"“{o}”" for o in ops)
    return (f"{lista} em minúsculas foi tratado como palavra comum (a página precisa contê-la). "
            "Para usar como operador, escreva em maiúsculas: E/AND, OU/OR, NÃO/NOT.")
