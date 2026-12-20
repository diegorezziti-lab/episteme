"""Camada de recuperação (PROMPT 006-C, §5): mecanismos de busca intercambiáveis sobre a camada
permanente (documentos, páginas e registros científicos), que nunca depende deles.

- ``lexical``: índice FTS5 existente, expressão booleana (homologado nas etapas anteriores);
- ``semantico`` e ``hibrido``: registrados por ``servicos/semantica.py`` e disponíveis só quando o
  pesquisador ativou um modelo local; indisponíveis, recusam a execução com mensagem clara e a busca
  lexical continua funcionando.

Índices (FTS5 e vetores) são reconstruíveis a partir das páginas; resultados históricos ficam
gravados nas execuções e não dependem dos índices atuais.
"""

from __future__ import annotations

import json
import math
import struct
import zlib
from dataclasses import dataclass, field
from typing import Any, Protocol

from sqlalchemy import text
from sqlalchemy.orm import Session

from episteme.servicos.consulta_booleana import analisar
from episteme.servicos.erros import ErroEpisteme


@dataclass
class PaginaEncontrada:
    """Estrutura comum de resultado de qualquer mecanismo. ``pontuacao`` só é comparável dentro da
    mesma execução e do mesmo mecanismo (bm25, similaridade de cosseno ou posição combinada)."""

    documento_id: str
    pagina: int
    pontuacao: float | None
    rotulo: str | None = None
    origem_texto: str | None = None
    estado_pagina: str | None = None
    pagina_id: int | None = None
    trecho: str | None = None  # trecho literal recuperado (segmento semântico); None no lexical
    segmento: dict | None = None  # início/fim no texto da página, página final, id do segmento
    origens: list[str] = field(default_factory=list)  # híbrido: mecanismos que encontraram a página


@dataclass
class RespostaMecanismo:
    expressao_executada: str
    termos: list[dict]
    paginas: list[PaginaEncontrada] = field(default_factory=list)
    limite_operacional: str | None = None  # ex.: semântico devolve os k trechos mais próximos


@dataclass
class ConsultaPreparada:
    expressao: str  # gravada em execucao_busca.expressao_fts
    itens: list[dict]  # termos para realce (vazio na semântica)
    fts: str | None  # expressão FTS5 para montar trechos com realce (lexical/híbrido)
    parametros: dict = field(default_factory=dict)  # gravados em execucao_busca.parametros


class MecanismoBusca(Protocol):
    nome: str
    rotulo: str

    def disponibilidade(self, ctx: Any) -> tuple[bool, str | None]: ...

    def preparar(self, expressao: str, ctx: Any, parametros: dict) -> ConsultaPreparada: ...

    def executar(self, s: Session, consulta: ConsultaPreparada, escopo_ids: list[str], ctx: Any) -> RespostaMecanismo: ...


class MecanismoLexical:
    """Busca lexical sobre o índice FTS5 existente (sem duplicar texto)."""

    nome = "lexical"
    rotulo = "Lexical (índice de texto completo FTS5, expressão booleana)"

    def disponibilidade(self, ctx: Any) -> tuple[bool, str | None]:
        return True, None

    def preparar(self, expressao: str, ctx: Any = None, parametros: dict | None = None) -> ConsultaPreparada:
        c = analisar(expressao)
        return ConsultaPreparada(c.expressao, c.itens, c.expressao, {})

    def executar(self, s: Session, consulta: ConsultaPreparada, escopo_ids: list[str], ctx: Any = None) -> RespostaMecanismo:
        if not escopo_ids:
            return RespostaMecanismo(consulta.expressao, consulta.itens, [])
        try:
            linhas = s.execute(text(
                "SELECT p.id, p.documento_id, p.numero, p.rotulo, p.origem, p.estado, bm25(pagina_fts) AS r "
                "FROM pagina_fts JOIN pagina p ON p.id = pagina_fts.rowid WHERE pagina_fts MATCH :q "
                "AND p.documento_id IN (SELECT value FROM json_each(:esc)) ORDER BY r, p.documento_id, p.numero"),
                {"q": consulta.fts, "esc": json.dumps(escopo_ids)}).all()
        except Exception as exc:
            raise ErroEpisteme("O índice não aceitou a expressão. Revise aspas, parênteses e operadores.") from exc
        return RespostaMecanismo(consulta.expressao, consulta.itens, [
            PaginaEncontrada(ln.documento_id, ln.numero, ln.r, ln.rotulo, ln.origem, ln.estado, ln.id, origens=["lexical"])
            for ln in linhas])


MECANISMOS: dict[str, MecanismoBusca] = {"lexical": MecanismoLexical()}


def registrar(m: MecanismoBusca) -> None:
    MECANISMOS[m.nome] = m


def obter(nome: str) -> MecanismoBusca:
    if nome not in MECANISMOS:
        raise ErroEpisteme(f"Mecanismo de busca desconhecido: {nome}.")
    return MECANISMOS[nome]


def mecanismos_disponiveis(ctx: Any = None) -> list[dict]:
    out = []
    for m in MECANISMOS.values():
        ok, motivo = m.disponibilidade(ctx)
        out.append({"nome": m.nome, "rotulo": m.rotulo, "disponivel": ok, "motivo": motivo})
    return out


# ----------------------------------------------------------------------------- armazenamento compacto
# Todas as páginas encontradas de uma execução, sem copiar texto, compactadas com zlib.
# Versão 1 (006-C): (índice do documento, página, pontuação), 12 bytes por página.
# Versão 2 (006-D, prefixo b"EPC2"): acrescenta, por página, os mecanismos que a encontraram, o
# segmento semântico (posição no texto, página final, similaridade) e a impressão do texto da página
# no momento da execução (8 bytes do SHA-256). 37 bytes por página antes da compactação.
_REG = struct.Struct("<IIf")
_REG2 = struct.Struct("<IIfBIIIfQ")
_MAGICA2 = b"EPC2"
_BITS = {"lexical": 1, "semantico": 2}
_SEM_SEG = 0xFFFFFFFF


def compactar(paginas: list[PaginaEncontrada], impressoes: dict[int, str] | None = None) -> tuple[bytes, list[str]]:
    docs: dict[str, int] = {}
    partes = []
    imp = impressoes or {}
    for p in paginas:
        i = docs.setdefault(p.documento_id, len(docs))
        bits = 0
        for o in p.origens or []:
            bits |= _BITS.get(o, 0)
        seg = p.segmento or {}
        h = imp.get(p.pagina_id) if p.pagina_id is not None else None
        partes.append(_REG2.pack(
            i, p.pagina, float(p.pontuacao) if p.pontuacao is not None else float("nan"), bits,
            int(seg["inicio"]) if seg.get("inicio") is not None else _SEM_SEG,
            int(seg.get("fim_na_pagina_final", seg.get("fim"))) if seg.get("inicio") is not None else _SEM_SEG,
            int(seg.get("pagina_fim") or p.pagina) if seg.get("inicio") is not None else _SEM_SEG,
            float(seg["similaridade"]) if seg.get("similaridade") is not None else float("nan"),
            int(h, 16) if h else 0))
    return _MAGICA2 + zlib.compress(b"".join(partes), 6), list(docs)


def descompactar(blob: bytes, documentos: list[str]) -> list[tuple[str, int, float | None]]:
    if blob[:4] == _MAGICA2:
        return [(documentos[r[0]], r[1], None if math.isnan(r[2]) else r[2]) for r in _REG2.iter_unpack(zlib.decompress(blob[4:]))]
    out = []
    for i, pg, sc in _REG.iter_unpack(zlib.decompress(blob)):
        out.append((documentos[i], pg, None if math.isnan(sc) else sc))
    return out


def descompactar_detalhes(blob: bytes | None, documentos: list[str]) -> dict[tuple[str, int], dict]:
    """Por página (só no formato 2): posição na execução, mecanismos, segmento semântico e impressão
    do texto da página no momento da execução. Formato 1 devolve dicionário vazio."""
    if not blob or blob[:4] != _MAGICA2:
        return {}
    out = {}
    for pos, (i, pg, _sc, bits, ini, fim, pf, sim, h) in enumerate(_REG2.iter_unpack(zlib.decompress(blob[4:])), start=1):
        seg = None
        if ini != _SEM_SEG:
            seg = {"inicio": ini, "fim_na_pagina_final": fim, "pagina_fim": pf, "similaridade": None if math.isnan(sim) else round(sim, 4)}
        out[(documentos[i], pg)] = {"posicao": pos, "origens": [n for n, b in _BITS.items() if bits & b],
                                    "segmento": seg, "impressao_pagina": f"{h:016x}" if h else None}
    return out
