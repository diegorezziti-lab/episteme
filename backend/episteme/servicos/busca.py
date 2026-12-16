"""Busca textual (FTS5) sobre o texto extraído das páginas.

A consulta do pesquisador é traduzida para a sintaxe FTS5 por um analisador próprio: todo termo
vai entre aspas, de modo que caracteres especiais nunca são interpretados como sintaxe do SQLite.

Sintaxe aceita (documentada na interface):
- palavras soltas: todas precisam aparecer na página (E implícito);
- "frase exata" entre aspas;
- OU / OR entre termos; NÃO / NAO / NOT antes de um termo (ou ``-termo``) para excluir;
- E / AND explícito (opcional);
- ``termo*`` para prefixo.
Maiúsculas/minúsculas e acentos são ignorados (tokenizador unicode61 remove_diacritics 2).
Não há busca semântica.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from sqlalchemy import text
from sqlalchemy.orm import Session

from episteme.servicos.erros import ErroEpisteme

INICIO, FIM = "\x02", "\x03"
OPERADORES = {"E": "AND", "AND": "AND", "OU": "OR", "OR": "OR", "NÃO": "NOT", "NAO": "NOT", "NOT": "NOT"}
RE_TOKEN = re.compile(r'"([^"]*)"?|(\S+)')
LIMITE_PAGINA = 50


@dataclass
class ConsultaFts:
    expressao: str
    termos: list[str] = field(default_factory=list)  # termos positivos, para realce no visualizador


def _limpar_palavra(p: str) -> str:
    # Remove pontuação nas bordas; o tokenizador também a ignoraria.
    return re.sub(r"^[^\w]+|[^\w*]+$", "", p, flags=re.UNICODE)


def _aspas(t: str) -> str:
    return '"' + t.replace('"', '""') + '"'


def traduzir(consulta: str) -> ConsultaFts:
    consulta = (consulta or "").strip()
    if not consulta:
        raise ErroEpisteme("Digite um termo para buscar.")
    if len(consulta) > 500:
        raise ErroEpisteme("Consulta longa demais (máximo de 500 caracteres).")
    partes: list[str] = []
    termos: list[str] = []
    ultimo_era_termo = False
    negar_proximo = False
    operador_pendente: str | None = None
    for m in RE_TOKEN.finditer(consulta):
        frase, palavra = m.group(1), m.group(2)
        if frase is None and palavra is not None and palavra.upper() in OPERADORES and palavra == palavra.upper():
            op = OPERADORES[palavra.upper()]
            if op == "NOT":
                negar_proximo = True
            else:
                operador_pendente = op
            continue
        negado = negar_proximo
        negar_proximo = False
        if frase is not None:
            conteudo = " ".join(re.findall(r"\w+", frase, flags=re.UNICODE))
            if not conteudo:
                continue
            termo = _aspas(conteudo)
            exib = conteudo
        else:
            if palavra.startswith("-") and len(palavra) > 1:
                negado = True
                palavra = palavra[1:]
            palavra = _limpar_palavra(palavra)
            prefixo = palavra.endswith("*")
            palavra = palavra.rstrip("*")
            palavras = re.findall(r"\w+", palavra, flags=re.UNICODE)
            if not palavras:
                continue
            # "auto-estima" vira a frase "auto estima", como o tokenizador a indexa
            termo = _aspas(" ".join(palavras)) + ("*" if prefixo else "")
            exib = " ".join(palavras)
        if negado:
            if not ultimo_era_termo:
                raise ErroEpisteme("Use NÃO depois de outro termo (por exemplo: policial NÃO militar).")
            partes.append("NOT " + termo)
        else:
            if ultimo_era_termo:
                partes.append(operador_pendente or "AND")
            partes.append(termo)
            termos.append(exib)
        operador_pendente = None
        ultimo_era_termo = True
    if not termos:
        raise ErroEpisteme("A consulta não contém termos pesquisáveis.")
    return ConsultaFts(" ".join(partes), termos)


def _segmentos(trecho: str) -> list[dict]:
    """Converte o trecho com marcadores em segmentos {texto, realce}; nada de HTML."""
    out: list[dict] = []
    realce = False
    for parte in re.split(f"({INICIO}|{FIM})", trecho):
        if parte == INICIO:
            realce = True
        elif parte == FIM:
            realce = False
        elif parte:
            out.append({"texto": parte, "realce": realce})
    return out


def _filtro_escopo(projeto_id: str | None, documentos: list[str] | None, params: dict) -> str:
    sql = ""
    if projeto_id:
        sql += " AND p.documento_id IN (SELECT documento_id FROM projeto_documento WHERE projeto_id = :pid)"
        params["pid"] = projeto_id
    if documentos:
        nomes = []
        for i, d in enumerate(documentos[:200]):
            params[f"d{i}"] = d
            nomes.append(f":d{i}")
        sql += f" AND p.documento_id IN ({', '.join(nomes)})"
    return sql


def buscar(
    s: Session,
    consulta: str,
    projeto_id: str | None = None,
    documentos: list[str] | None = None,
    limite: int = LIMITE_PAGINA,
    deslocamento: int = 0,
    ordem_paginas: bool = False,
) -> dict:
    c = traduzir(consulta)
    params: dict = {"q": c.expressao, "lim": max(1, min(limite, 500)), "off": max(0, deslocamento)}
    escopo = _filtro_escopo(projeto_id, documentos, params)
    base = f"FROM pagina_fts JOIN pagina p ON p.id = pagina_fts.rowid WHERE pagina_fts MATCH :q{escopo}"
    try:
        total = s.execute(text(f"SELECT count(*) {base}"), params).scalar_one()
        linhas = s.execute(
            text(
                "SELECT p.documento_id, p.numero, p.rotulo, p.origem, p.estado, "
                f"snippet(pagina_fts, 0, '{INICIO}', '{FIM}', '…', 24) AS trecho, bm25(pagina_fts) AS relevancia "
                f"{base} ORDER BY {'p.documento_id, p.numero' if ordem_paginas else 'relevancia, p.documento_id, p.numero'} "
                "LIMIT :lim OFFSET :off"
            ),
            params,
        ).all()
    except Exception as exc:  # noqa: BLE001 - expressão ainda inválida para o FTS5
        raise ErroEpisteme("Não foi possível interpretar a consulta. Revise aspas e operadores.") from exc

    ids = sorted({ln.documento_id for ln in linhas})
    titulos = _titulos(s, ids)
    resultados = [
        {
            "documento_id": ln.documento_id,
            "titulo": titulos.get(ln.documento_id),
            "pagina": ln.numero,
            "rotulo": ln.rotulo,
            "origem_texto": ln.origem,
            "estado_pagina": ln.estado,
            "trecho": _segmentos(ln.trecho or ""),
        }
        for ln in linhas
    ]
    return {
        "consulta": consulta,
        "expressao_fts": c.expressao,
        "termos": c.termos,
        "total": total,
        "resultados": resultados,
        "cobertura": cobertura(s, projeto_id, documentos),
    }


def _titulos(s: Session, ids: list[str]) -> dict[str, str]:
    if not ids:
        return {}
    params = {f"i{n}": v for n, v in enumerate(ids)}
    lista = ", ".join(f":i{n}" for n in range(len(ids)))
    linhas = s.execute(
        text(
            "SELECT d.id, "
            " (SELECT m.titulo FROM metadado_documento m WHERE m.documento_id = d.id ORDER BY m.versao DESC LIMIT 1) AS titulo, "
            " a.nome_original "
            f"FROM documento d LEFT JOIN arquivo_original a ON a.sha256 = d.arquivo_sha256 WHERE d.id IN ({lista})"
        ),
        params,
    ).all()
    return {ln.id: ln.titulo or ln.nome_original for ln in linhas}


def cobertura(s: Session, projeto_id: str | None = None, documentos: list[str] | None = None) -> dict:
    """Quantos documentos do escopo ainda NÃO estão pesquisáveis, e quantas páginas não têm texto.

    Serve para o pesquisador não confundir "nenhum resultado" com "o termo não existe".
    """
    params: dict = {}
    escopo = _filtro_escopo(projeto_id, documentos, params).replace("p.documento_id", "d.id")
    linhas = s.execute(
        text(
            "SELECT d.id, COALESCE(i.estado, 'sem_registro') AS estado, i.paginas_processadas, i.total_paginas, "
            " i.paginas_sem_texto, i.paginas_problema "
            f"FROM documento d LEFT JOIN indexacao i ON i.documento_id = d.id WHERE 1=1{escopo}"
        ),
        params,
    ).all()
    nao = [ln for ln in linhas if ln.estado != "concluido"]
    titulos = _titulos(s, [ln.id for ln in nao][:50])
    return {
        "documentos_no_escopo": len(linhas),
        "documentos_indexados": len(linhas) - len(nao),
        "nao_indexados": [
            {
                "documento_id": ln.id,
                "titulo": titulos.get(ln.id),
                "estado": ln.estado,
                "paginas_processadas": ln.paginas_processadas or 0,
                "total_paginas": ln.total_paginas,
            }
            for ln in nao[:50]
        ],
        "paginas_sem_texto": sum((ln.paginas_sem_texto or 0) for ln in linhas),
        "paginas_com_problema": sum((ln.paginas_problema or 0) for ln in linhas),
    }
