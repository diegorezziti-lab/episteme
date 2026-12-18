"""Paginação física × editorial (INT-001).

- **Página física**: posição no arquivo (1 = primeira página do PDF). É a usada na navegação.
- **Rótulo declarado pelo arquivo**: ``/PageLabels`` do PDF, quando existe. É preservado como
  veio e exibido como informação NÃO conferida: o PDF pode declarar um rótulo por página física
  mesmo quando a página física contém duas páginas da publicação.
- **Paginação editorial cadastrada**: informada pelo pesquisador (por página ou por regra),
  única considerada confirmada. Pode ser um intervalo (``108``–``109``) ou "sem numeração"
  (capa, preliminares).
- Sem cadastro e sem rótulo: **não identificada**. Nada é inferido.

Destaques: o pesquisador pode indicar a página editorial de um destaque específico. Se não
indicar, a localização é derivada apenas da paginação CONFIRMADA da página física: se ela
for uma única página, é essa; se for um intervalo, a localização é ambígua e o sistema só
sugere (pela posição na página) sem gravar; sem paginação confirmada, é desconhecida.
Nada é gravado nos destaques existentes sem ação do pesquisador.
"""

from __future__ import annotations

import re

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from episteme.modelos import Destaque, Documento, Pagina, PaginaEditorial
from episteme.servicos.erros import ErroEpisteme

RE_ROTULO = re.compile(r"^[0-9A-Za-z][0-9A-Za-z.\-]{0,19}$")
ROMANOS = [(1000, "m"), (900, "cm"), (500, "d"), (400, "cd"), (100, "c"), (90, "xc"),
           (50, "l"), (40, "xl"), (10, "x"), (9, "ix"), (5, "v"), (4, "iv"), (1, "i")]


def romano(n: int) -> str:
    out = ""
    for v, s in ROMANOS:
        while n >= v:
            out += s
            n -= v
    return out


def de_romano(s: str) -> int | None:
    s = s.lower()
    if not s or any(c not in "mdclxvi" for c in s):
        return None
    valores = {"m": 1000, "d": 500, "c": 100, "l": 50, "x": 10, "v": 5, "i": 1}
    total = 0
    for i, c in enumerate(s):
        v = valores[c]
        total += -v if i + 1 < len(s) and valores[s[i + 1]] > v else v
    return total if romano(total) == s else None


def validar_rotulo(r: str | None) -> str | None:
    if r is None:
        return None
    r = r.strip()
    if not r:
        return None
    if not RE_ROTULO.match(r):
        raise ErroEpisteme("Use apenas números, letras, ponto ou hífen na página editorial (ex.: 108, xii, A-3).")
    return r


def total_paginas(s: Session, did: str) -> int:
    d = s.get(Documento, did)
    if d is None or d.arquivo is None:
        return 0
    return d.arquivo.num_paginas or 0


def mapa(s: Session, did: str) -> dict[int, dict]:
    """Situação de cada página física do documento."""
    total = total_paginas(s, did)
    rotulos = dict(s.execute(select(Pagina.numero, Pagina.rotulo).where(Pagina.documento_id == did)).all())
    cadastro = {r.pagina_fisica: r for r in s.execute(select(PaginaEditorial).where(PaginaEditorial.documento_id == did)).scalars()}
    out: dict[int, dict] = {}
    for n in range(1, total + 1):
        reg = cadastro.get(n)
        item = {"pagina_fisica": n, "rotulo_declarado": rotulos.get(n), "inicio": None, "fim": None,
                "sem_numero": False, "origem": "nao_identificada", "confirmada": False}
        if reg is not None:
            item.update(inicio=reg.inicio, fim=reg.fim, sem_numero=reg.sem_numero, origem="pesquisador", confirmada=True)
        elif rotulos.get(n):
            item.update(inicio=rotulos[n], origem="declarada_arquivo")
        out[n] = item
    return out


def _gravar(s: Session, did: str, fisica: int, inicio: str | None, fim: str | None, sem_numero: bool) -> None:
    reg = s.scalar(select(PaginaEditorial).where(PaginaEditorial.documento_id == did, PaginaEditorial.pagina_fisica == fisica))
    if reg is None:
        reg = PaginaEditorial(documento_id=did, pagina_fisica=fisica)
        s.add(reg)
    reg.inicio, reg.fim, reg.sem_numero = inicio, (fim if fim != inicio else None), sem_numero


def definir(s: Session, did: str, fisica: int, inicio: str | None, fim: str | None, sem_numero: bool) -> None:
    total = total_paginas(s, did)
    if not 1 <= fisica <= max(total, 1):
        raise ErroEpisteme("Página física inexistente no documento.")
    inicio, fim = validar_rotulo(inicio), validar_rotulo(fim)
    if sem_numero:
        inicio = fim = None
    elif inicio is None:
        raise ErroEpisteme("Informe a página editorial ou marque 'sem numeração'.")
    _gravar(s, did, fisica, inicio, fim, sem_numero)


def remover(s: Session, did: str, fisica: int | None = None) -> int:
    q = delete(PaginaEditorial).where(PaginaEditorial.documento_id == did)
    if fisica is not None:
        q = q.where(PaginaEditorial.pagina_fisica == fisica)
    return s.execute(q).rowcount or 0


def aplicar_regra(
    s: Session, did: str, de: int, ate: int, tipo: str, inicio: str | None = None, por_pagina: int = 1,
) -> int:
    """Cadastra um intervalo de páginas físicas de uma vez.

    ``tipo``: ``sequencia`` (a partir de ``inicio``, arábico ou romano, ``por_pagina`` páginas
    editoriais por página física), ``sem_numero`` (capa, preliminares) ou ``rotulos_do_arquivo``
    (confirma os rótulos declarados pelo PDF nesse intervalo, sem alterá-los).
    """
    total = total_paginas(s, did)
    if not (1 <= de <= ate <= total):
        raise ErroEpisteme(f"Intervalo de páginas físicas inválido (o documento tem {total}).")
    n = 0
    if tipo == "sem_numero":
        for f in range(de, ate + 1):
            _gravar(s, did, f, None, None, True)
            n += 1
    elif tipo == "rotulos_do_arquivo":
        rotulos = dict(s.execute(select(Pagina.numero, Pagina.rotulo).where(Pagina.documento_id == did)).all())
        for f in range(de, ate + 1):
            if rotulos.get(f):
                _gravar(s, did, f, rotulos[f], None, False)
                n += 1
    elif tipo == "sequencia":
        if por_pagina not in (1, 2, 3, 4):
            raise ErroEpisteme("Use de 1 a 4 páginas editoriais por página física.")
        inicio = validar_rotulo(inicio)
        if inicio is None:
            raise ErroEpisteme("Informe a página editorial inicial.")
        if inicio.isdigit():
            atual, estilo = int(inicio), "arabico"
        elif (v := de_romano(inicio)) is not None:
            atual, estilo = v, ("romano_maiusculo" if inicio.isupper() else "romano")
        else:
            raise ErroEpisteme("A sequência precisa começar por um número arábico ou romano.")

        def fmt(k: int) -> str:
            if estilo == "arabico":
                return str(k)
            r = romano(k)
            return r.upper() if estilo == "romano_maiusculo" else r

        for f in range(de, ate + 1):
            ini, fim = atual, atual + por_pagina - 1
            _gravar(s, did, f, fmt(ini), fmt(fim) if fim != ini else None, False)
            atual = fim + 1
            n += 1
    else:
        raise ErroEpisteme("Tipo de regra inválido.")
    return n


def local_editorial(h: Destaque, situacao: dict | None) -> dict:
    """Localização editorial de um destaque, com a origem da informação."""
    if h.pagina_editorial_inicio:
        return {"inicio": h.pagina_editorial_inicio, "fim": h.pagina_editorial_fim, "origem": "destaque", "sugestao": None}
    if situacao and situacao["confirmada"]:
        if situacao["sem_numero"]:
            return {"inicio": None, "fim": None, "origem": "sem_numero", "sugestao": None}
        if not situacao["fim"]:
            return {"inicio": situacao["inicio"], "fim": None, "origem": "paginacao_confirmada", "sugestao": None}
        # Intervalo: ambíguo. Sugere pela posição horizontal apenas quando são duas páginas.
        sugestao = None
        try:
            ini_n, fim_n = int(situacao["inicio"]), int(situacao["fim"])
        except (TypeError, ValueError):
            ini_n = fim_n = None
        if ini_n is not None and fim_n == ini_n + 1 and h.retangulos:
            xs = [r[0] + r[2] / 2 for r in h.retangulos]
            if all(x < 0.5 for x in xs):
                sugestao = {"inicio": str(ini_n), "motivo": "o destaque está na metade esquerda da página física"}
            elif all(x >= 0.5 for x in xs):
                sugestao = {"inicio": str(fim_n), "motivo": "o destaque está na metade direita da página física"}
        return {"inicio": situacao["inicio"], "fim": situacao["fim"], "origem": "ambigua", "sugestao": sugestao}
    return {"inicio": None, "fim": None, "origem": "desconhecida", "sugestao": None,
            "rotulo_declarado": situacao["rotulo_declarado"] if situacao else None}
