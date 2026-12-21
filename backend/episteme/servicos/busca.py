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
from functools import lru_cache

from sqlalchemy import text
from sqlalchemy.orm import Session

from episteme.servicos.erros import ErroEpisteme
from episteme.servicos.normalizacao import dobrar

INICIO, FIM = "\x02", "\x03"
OPERADORES = {"E": "AND", "AND": "AND", "OU": "OR", "OR": "OR", "NÃO": "NOT", "NAO": "NOT", "NOT": "NOT"}
RE_TOKEN = re.compile(r'"([^"]*)"?|(\S+)')
LIMITE_PAGINA = 50


@dataclass
class ConsultaFts:
    expressao: str
    termos: list[str] = field(default_factory=list)  # termos positivos, para realce no visualizador
    # termos positivos estruturados: {"tipo": "expressao"|"palavra", "texto", "palavras", "prefixo"}
    itens: list[dict] = field(default_factory=list)

    @property
    def modo(self) -> str:
        """``exata``: só expressões entre aspas; ``palavras``: só palavras; ``misto``: ambos."""
        tipos = {i["tipo"] for i in self.itens}
        if tipos == {"expressao"}:
            return "exata"
        return "palavras" if tipos == {"palavra"} else "misto"


def tokens(texto: str) -> list[str]:
    """Tokens como o FTS5 (unicode61, remove_diacritics 2) os vê: letras e algarismos,
    sem distinção de maiúsculas e acentos. Hífen, pontuação e quebra de linha separam tokens."""
    return [dobrar(t) for t in re.findall(r"[^\W_]+", texto, flags=re.UNICODE)]


_MARCAS = re.compile("[\u0300-\u036f\u1ab0-\u1aff\u1dc0-\u1dff\u20d0-\u20ff\ufe20-\ufe2f]")


def dobrar_texto(texto: str) -> str:
    """Dobra um texto inteiro de uma vez (minúsculas, sem diacríticos), como ``dobrar`` faz por
    palavra. Usado na contagem, que precisa ser rápida em milhares de páginas (SIS-002)."""
    import unicodedata  # noqa: PLC0415

    return _MARCAS.sub("", unicodedata.normalize("NFD", texto.casefold()))


_CACHE_PADROES: dict[tuple, re.Pattern] = {}


def contar_ocorrencias(texto: str, itens: list[dict]) -> dict:
    """Ocorrências por termo na página, coerentes com a modalidade de busca.

    Expressão: sequência consecutiva exata dos tokens (atravessa quebras de linha, pois o
    texto normalizado já uniu as hifenizações). Palavra: o token isolado (ou prefixo com ``*``).
    Uma palavra composta sem aspas ("bem-estar") conta como a sequência de seus tokens.
    Equivale a comparar a lista de tokens do FTS5, mas com uma expressão regular sobre o texto
    dobrado de uma vez (muito mais rápido em milhares de páginas).
    """
    dob = dobrar_texto(texto)
    por_termo = []
    for it in itens:
        cont = 0
        if any(dobrar(w) for w in it["palavras"]):
            cont = _contar(dob, it)
        por_termo.append({"texto": it["texto"], "tipo": it["tipo"], "ocorrencias": cont})
    return {"total": sum(t["ocorrencias"] for t in por_termo), "por_termo": por_termo}


def _contar(dob: str, it: dict) -> int:
    alvo = [dobrar(w) for w in it["palavras"] if dobrar(w)]
    sep = r"[\W_]+"
    ultimo = re.escape(alvo[-1]) + (r"[^\W_]*" if it.get("prefixo") else "")
    corpo = sep.join([re.escape(w) for w in alvo[:-1]] + [ultimo])
    chave = (tuple(alvo), bool(it.get("prefixo")))
    p = _CACHE_PADROES.get(chave)
    if p is None:
        p = re.compile(r"(?<![^\W_])(?=" + corpo + r"(?![^\W_]))")
        if len(_CACHE_PADROES) > 256:
            _CACHE_PADROES.clear()
        _CACHE_PADROES[chave] = p
    return sum(1 for _ in p.finditer(dob))


def _limpar_palavra(p: str) -> str:
    # Remove pontuação nas bordas; o tokenizador também a ignoraria.
    return re.sub(r"^[^\w]+|[^\w*]+$", "", p, flags=re.UNICODE)


def _aspas(t: str) -> str:
    return '"' + t.replace('"', '""') + '"'


def traduzir(consulta: str) -> ConsultaFts:
    consulta = (consulta or "").strip()
    if "(" in consulta or ")" in consulta:
        # 006-B: parênteses ativam o analisador booleano completo (sem mudar a busca simples sem parênteses)
        from episteme.servicos.consulta_booleana import analisar  # noqa: PLC0415

        return analisar(consulta)
    if not consulta:
        raise ErroEpisteme("Digite um termo para buscar.")
    if len(consulta) > 500:
        raise ErroEpisteme("Consulta longa demais (máximo de 500 caracteres).")
    partes: list[str] = []
    termos: list[str] = []
    itens: list[dict] = []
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
            item = {"tipo": "expressao", "texto": conteudo, "palavras": conteudo.split(), "prefixo": False}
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
            item = {"tipo": "palavra", "texto": palavra + ("*" if prefixo else ""), "palavras": palavras, "prefixo": prefixo}
        if negado:
            if not ultimo_era_termo:
                raise ErroEpisteme("Use NÃO depois de outro termo (por exemplo: policial NÃO militar).")
            partes.append("NOT " + termo)
        else:
            if ultimo_era_termo:
                partes.append(operador_pendente or "AND")
            partes.append(termo)
            termos.append(exib)
            itens.append(item)
        operador_pendente = None
        ultimo_era_termo = True
    if not termos:
        raise ErroEpisteme("A consulta não contém termos pesquisáveis.")
    return ConsultaFts(" ".join(partes), termos, itens)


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


def _filtro_escopo(projeto_id: str | None, documentos: list[str] | None, params: dict,
                   escopo_ids: list[str] | None = None) -> str:
    sql = ""
    if escopo_ids is not None:
        # 006-B: escopo já resolvido (investigação), sem limite de 200 documentos
        import json  # noqa: PLC0415

        sql += " AND p.documento_id IN (SELECT value FROM json_each(:esc))"
        params["esc"] = json.dumps(list(escopo_ids))
    if projeto_id:
        sql += " AND p.documento_id IN (SELECT documento_id FROM projeto_documento WHERE projeto_id = :pid)"
        params["pid"] = projeto_id
    if documentos:
        # 006-C: antes só os 200 primeiros documentos selecionados eram considerados, sem aviso
        import json  # noqa: PLC0415

        sql += " AND p.documento_id IN (SELECT value FROM json_each(:docsel))"
        params["docsel"] = json.dumps(list(documentos))
    return sql


# Mesma função de comparação, com memória: o vocabulário de um corpus se repete muito, e o realce
# de milhares de páginas (Investigação, 006-B) passava a maior parte do tempo redobrando palavras.
_dobrar_palavra = lru_cache(maxsize=200_000)(dobrar)

LIMITE_CONTAGEM = 1500  # páginas mais relevantes em que as ocorrências são contadas (SIS-002)


def _realces(texto: str, itens: list[dict]) -> list[tuple[int, int]]:
    """Intervalos [ini, fim) do texto que correspondem aos termos, pelas mesmas regras de
    ``contar_ocorrencias`` (expressão inteira realçada de uma vez)."""
    pos = [(m.start(), m.end(), _dobrar_palavra(m.group(0))) for m in re.finditer(r"[^\W_]+", texto, flags=re.UNICODE)]
    out: list[tuple[int, int]] = []
    for it in itens:
        alvo = [dobrar(p) for p in it["palavras"]]
        n = len(alvo)
        if n == 0:
            continue
        prefixo = bool(it.get("prefixo"))
        primeiro, ultimo = alvo[0], alvo[-1]
        if n == 1:  # palavra isolada: mesma regra, em compreensão (bem mais rápida em páginas longas)
            out.extend((a, b) for a, b, w in pos if (w.startswith(ultimo) if prefixo else w == ultimo))
            continue
        for i in range(len(pos) - n + 1):
            w = pos[i][2]
            if n > 1 and w != primeiro:  # descarte rápido (mesma regra, sem gerar a comparação completa)
                continue
            if all(pos[i + k][2] == alvo[k] for k in range(1, n - 1)) and (
                pos[i + n - 1][2].startswith(ultimo) if prefixo else pos[i + n - 1][2] == ultimo
            ):
                out.append((pos[i][0], pos[i + n - 1][1]))
    return sorted(set(out))


def primeiro_realce(texto: str, itens: list[dict]) -> tuple[int, int] | None:
    """O mesmo que ``_realces(texto, itens)[0]`` (ou None), mas lendo as palavras só até onde for preciso.
    Usado no trecho sugerido de cada página da Investigação (PROMPT 007 §8: era metade do custo de
    executar uma estratégia ampla, porque o texto inteiro era percorrido para usar só a primeira ocorrência)."""
    alvos = []
    for it in itens:
        a = [dobrar(p) for p in it["palavras"]]
        if a:
            alvos.append((a, bool(it.get("prefixo"))))
    if not alvos:
        return None
    maior = max(len(a) for a, _ in alvos)
    pos: list[tuple[int, int, str]] = []
    melhor: tuple[int, int] | None = None
    for m in re.finditer(r"[^\W_]+", texto, flags=re.UNICODE):
        pos.append((m.start(), m.end(), _dobrar_palavra(m.group(0))))
        j = len(pos) - 1
        for alvo, prefixo in alvos:  # ocorrências que TERMINAM na palavra j
            n = len(alvo)
            i = j - n + 1
            if i < 0:
                continue
            w = pos[j][2]
            if not (w.startswith(alvo[-1]) if prefixo else w == alvo[-1]):
                continue
            if all(pos[i + k][2] == alvo[k] for k in range(n - 1)):
                c = (pos[i][0], pos[j][1])
                if melhor is None or c < melhor:
                    melhor = c
        # nenhuma ocorrência que termine mais adiante pode começar antes de ``melhor`` quando a janela já passou
        if melhor is not None and j - maior + 1 > 0 and pos[j - maior + 1][0] > melhor[0]:
            break
    return melhor


def _realces_ate_o_primeiro_bloco(texto: str, itens: list[dict], janela: int) -> list[tuple[int, int]]:
    """Ocorrências suficientes para montar, sem diferença, o PRIMEIRO bloco de ``contexto``: lê as palavras
    só até nenhuma ocorrência posterior poder entrar nele (PROMPT 007 §8)."""
    alvos = []
    for it in itens:
        a = [dobrar(p) for p in it["palavras"]]
        if a:
            alvos.append((a, bool(it.get("prefixo"))))
    if not alvos:
        return []
    maior = max(len(a) for a, _ in alvos)
    pos: list[tuple[int, int, str]] = []
    achadas: set[tuple[int, int]] = set()
    limite: int | None = None  # início máximo de uma ocorrência que ainda entraria no primeiro bloco
    for m in re.finditer(r"[^\W_]+", texto, flags=re.UNICODE):
        pos.append((m.start(), m.end(), _dobrar_palavra(m.group(0))))
        j = len(pos) - 1
        nova = False
        for alvo, prefixo in alvos:
            n = len(alvo)
            i = j - n + 1
            if i < 0:
                continue
            w = pos[j][2]
            if not (w.startswith(alvo[-1]) if prefixo else w == alvo[-1]):
                continue
            if all(pos[i + k][2] == alvo[k] for k in range(n - 1)):
                achadas.add((pos[i][0], pos[j][1])); nova = True
        if nova:  # recalcula o fim do primeiro bloco com o que já foi achado
            rs = sorted(achadas)
            fim = min(len(texto), rs[0][1] + janela)
            for ini, f in rs[1:]:
                if max(0, ini - janela) <= fim:
                    fim = max(fim, min(len(texto), f + janela))
                else:
                    break
            limite = fim + janela
        if limite is not None and j - maior + 1 > 0 and pos[j - maior + 1][0] > limite:
            break
    return sorted(achadas)


def contexto(texto: str, itens: list[dict], janela: int = 300, so_primeiro: bool = False) -> list[list[dict]]:
    """Trechos ampliados (até ``janela`` caracteres de cada lado) de cada ocorrência, em segmentos.
    ``so_primeiro``: devolve só o primeiro bloco, idêntico ao primeiro da lista completa, lendo menos texto."""
    blocos: list[tuple[int, int]] = []
    rs = _realces_ate_o_primeiro_bloco(texto, itens, janela) if so_primeiro else _realces(texto, itens)
    for ini, fim in rs:
        a, b = max(0, ini - janela), min(len(texto), fim + janela)
        if blocos and a <= blocos[-1][1]:
            blocos[-1] = (blocos[-1][0], max(b, blocos[-1][1]))
        else:
            blocos.append((a, b))
    saida = []
    for a, b in blocos[:1 if so_primeiro else 20]:
        segs: list[dict] = []
        cursor = a
        for ini, fim in rs:
            if fim <= a or ini >= b:
                continue
            if ini > cursor:
                segs.append({"texto": texto[cursor:ini], "realce": False})
            segs.append({"texto": texto[max(ini, cursor):fim], "realce": True})
            cursor = max(cursor, fim)
        if cursor < b:
            segs.append({"texto": texto[cursor:b], "realce": False})
        if a > 0:
            segs.insert(0, {"texto": "…", "realce": False})
        if b < len(texto):
            segs.append({"texto": "…", "realce": False})
        saida.append(segs)
    return saida


def buscar(
    s: Session,
    consulta: str,
    projeto_id: str | None = None,
    documentos: list[str] | None = None,
    limite: int = LIMITE_PAGINA,
    deslocamento: int = 0,
    ordem_paginas: bool = False,
    agrupar: bool = False,
    ordenar_grupos: str = "relevancia",
    ignorar_funcionais: bool = False,
    ocultar_tipos: list[str] | None = None,
) -> dict:
    """Busca por página. Com ``agrupar``, a paginação (limite/deslocamento) conta documentos,
    ordenados pela melhor relevância de suas páginas; as páginas de cada documento vêm em ordem.
    007: ``ignorar_funcionais`` e ``ocultar_tipos`` são opções explícitas do pesquisador (ver
    ``palavras_funcionais`` e ``tipo_pagina``); a resposta diz exatamente o que cada uma fez."""
    from episteme.servicos import palavras_funcionais, tipo_pagina  # noqa: PLC0415

    original = consulta
    funcionais = palavras_funcionais.remover(consulta) if ignorar_funcionais else None
    if funcionais and funcionais["aplicado"]:
        consulta = funcionais["consulta"]
    c = traduzir(consulta)
    params: dict = {"q": c.expressao}
    escopo = _filtro_escopo(projeto_id, documentos, params)
    base = f"FROM pagina_fts JOIN pagina p ON p.id = pagina_fts.rowid WHERE pagina_fts MATCH :q{escopo}"
    try:
        todas = s.execute(
            text(
                "SELECT p.id, p.documento_id, p.numero, p.rotulo, p.origem, p.estado, bm25(pagina_fts) AS relevancia "
                f"{base} ORDER BY relevancia, p.documento_id, p.numero"
            ),
            params,
        ).all()
    except Exception as exc:  # noqa: BLE001 - expressão ainda inválida para o FTS5
        raise ErroEpisteme("Não foi possível interpretar a consulta. Revise aspas e operadores.") from exc
    ocultas: dict[str, int] = {}
    antes = len(todas)
    if ocultar_tipos:
        alvo = {t for t in ocultar_tipos if t in ("referencias", "pre_textual")}
        tipos_todas = tipo_pagina.classificar_paginas(s, [ln.id for ln in todas]) if alvo else {}
        ocultas = {t: 0 for t in alvo}
        mantidas = []
        for ln in todas:
            t = tipos_todas.get(ln.id, ("corpo", None))[0]
            if t in alvo:
                ocultas[t] += 1
            else:
                mantidas.append(ln)
        todas = mantidas

    # Ocorrências por página (mesmas regras do realce no visualizador)
    ids_contar = [ln.id for ln in todas[:LIMITE_CONTAGEM]]
    textos: dict[int, str] = {}
    for i in range(0, len(ids_contar), 500):
        lote = ids_contar[i : i + 500]
        ps = {f"i{n}": v for n, v in enumerate(lote)}
        for pid, txt in s.execute(
            text(f"SELECT id, texto FROM pagina WHERE id IN ({', '.join(':' + k for k in ps)})"), ps
        ).all():
            textos[pid] = txt or ""
    sequencia = None
    if c.modo == "palavras" and len(c.itens) >= 2 and not any(i["prefixo"] for i in c.itens):
        palavras = [p for i in c.itens for p in i["palavras"]]
        sequencia = [{"tipo": "expressao", "texto": " ".join(palavras), "palavras": palavras, "prefixo": False}]
    oc: dict[int, dict] = {}
    for pid, txt in textos.items():
        r = contar_ocorrencias(txt, c.itens)
        if sequencia:
            r["sequencia_exata"] = contar_ocorrencias(txt, sequencia)["total"]
        oc[pid] = r

    lim = max(1, min(limite, 500))
    off = max(0, deslocamento)
    if agrupar:
        grupos: dict[str, dict] = {}
        for ln in todas:
            g = grupos.setdefault(ln.documento_id, {"documento_id": ln.documento_id, "relevancia": ln.relevancia, "linhas": []})
            g["linhas"].append(ln)
        ordem = list(grupos.values())
        if ordenar_grupos != "relevancia":
            ids_g = [g["documento_id"] for g in ordem]
            tit = _titulos(s, ids_g)
            if ordenar_grupos == "titulo":
                ordem.sort(key=lambda g: (tit.get(g["documento_id"]) or "").casefold())
            elif ordenar_grupos == "ocorrencias":
                ordem.sort(key=lambda g: -sum(oc[ln.id]["total"] for ln in g["linhas"] if ln.id in oc))
            elif ordenar_grupos == "ano":
                anos = _anos(s, ids_g)
                ordem.sort(key=lambda g: (not (anos.get(g["documento_id"]) or "").isdigit(),
                                          -int(anos[g["documento_id"]]) if (anos.get(g["documento_id"]) or "").isdigit() else 0))
        visiveis = ordem[off : off + lim]
        exibidas = [ln for g in visiveis for ln in sorted(g["linhas"], key=lambda x: x.numero)[:100]]
    else:
        linhas = sorted(todas, key=lambda x: (x.documento_id, x.numero)) if ordem_paginas else list(todas)
        exibidas = linhas[off : off + lim]

    trechos: dict[int, str] = {}
    ids = [ln.id for ln in exibidas]
    for i in range(0, len(ids), 400):
        lote = ids[i : i + 400]
        ps = {"q": c.expressao} | {f"r{n}": v for n, v in enumerate(lote)}
        for rid, tr in s.execute(
            text(
                f"SELECT rowid, snippet(pagina_fts, 0, '{INICIO}', '{FIM}', '…', 24) FROM pagina_fts "
                f"WHERE pagina_fts MATCH :q AND rowid IN ({', '.join(':' + k for k in ps if k != 'q')})"
            ),
            ps,
        ).all():
            trechos[rid] = tr or ""

    titulos = _titulos(s, sorted({ln.documento_id for ln in exibidas}))
    editoriais = _editoriais(s, [(ln.documento_id, ln.numero) for ln in exibidas])
    tipos = tipo_pagina.classificar_paginas(s, [ln.id for ln in exibidas])

    def _pagina(ln) -> dict:
        o = oc.get(ln.id)
        tp = tipos.get(ln.id, ("corpo", None))
        return {
            "tipo_pagina": {"tipo": tp[0], "motivo": tp[1]},
            "pagina_editorial": editoriais.get((ln.documento_id, ln.numero)) or _editorial_rotulo(ln.rotulo),
            # INT-006: a página foi encontrada só pela forma alternativa de um hífen sem evidência
            "somente_variante": bool(o is not None and o["total"] == 0),
            "documento_id": ln.documento_id,
            "titulo": titulos.get(ln.documento_id),
            "pagina": ln.numero,
            "rotulo": ln.rotulo,
            "origem_texto": ln.origem,
            "estado_pagina": ln.estado,
            "trecho": _segmentos(trechos.get(ln.id, "")),
            "ocorrencias": o["total"] if o else None,
            "por_termo": o["por_termo"] if o else None,
            "sequencia_exata": o.get("sequencia_exata") if o else None,
        }

    total_ocorrencias = sum(o["total"] for o in oc.values())
    resposta = {
        "consulta": consulta,
        "modo": c.modo,
        "itens": [{"tipo": i["tipo"], "texto": i["texto"], "palavras": i["palavras"], "prefixo": i["prefixo"]} for i in c.itens],
        "expressao_fts": c.expressao,
        "termos": c.termos,
        "total": len(todas),
        "total_paginas": len(todas),
        "total_documentos": len({ln.documento_id for ln in todas}),
        "total_ocorrencias": total_ocorrencias,
        "contagem_parcial": len(todas) > LIMITE_CONTAGEM,
        "agrupado": agrupar,
        "cobertura": cobertura(s, projeto_id, documentos),
        "consulta_original": original,
        "palavras_funcionais": funcionais,
        "aviso_operadores": palavras_funcionais.aviso_operadores(original),
        "filtragem": {"ocultar_tipos": sorted(ocultas), "antes": antes, "depois": len(todas), "ocultadas": ocultas} if ocultar_tipos else None,
    }
    if agrupar:
        resposta["grupos"] = [
            {
                "documento_id": g["documento_id"],
                "titulo": titulos.get(g["documento_id"]),
                "paginas_encontradas": len(g["linhas"]),
                "ocorrencias": sum(oc[ln.id]["total"] for ln in g["linhas"] if ln.id in oc),
                "paginas": [_pagina(ln) for ln in sorted(g["linhas"], key=lambda x: x.numero)[:100]],
            }
            for g in visiveis
        ]
        resposta["resultados"] = []
    else:
        resposta["resultados"] = [_pagina(ln) for ln in exibidas]
    return resposta


def _editorial_rotulo(rotulo: str | None) -> dict:
    if rotulo:
        return {"inicio": rotulo, "fim": None, "origem": "declarada_arquivo", "confirmada": False}
    return {"inicio": None, "fim": None, "origem": "nao_identificada", "confirmada": False}


def _editoriais(s: Session, pares: list[tuple[str, int]]) -> dict[tuple[str, int], dict]:
    """INT-005: página editorial CADASTRADA pelo pesquisador para cada página física exibida."""
    out: dict[tuple[str, int], dict] = {}
    por_doc: dict[str, list[int]] = {}
    for did, n in pares:
        por_doc.setdefault(did, []).append(n)
    for did, nums in por_doc.items():
        for i in range(0, len(nums), 400):
            lote = nums[i : i + 400]
            ps = {"d": did} | {f"n{k}": v for k, v in enumerate(lote)}
            for f, ini, fim, sem in s.execute(
                text(f"SELECT pagina_fisica, inicio, fim, sem_numero FROM pagina_editorial WHERE documento_id = :d "
                     f"AND pagina_fisica IN ({', '.join(':' + k for k in ps if k != 'd')})"), ps
            ).all():
                origem = "sem_numero" if sem else ("ambigua" if fim else "pesquisador")
                out[(did, f)] = {"inicio": ini, "fim": fim, "origem": origem, "confirmada": not fim}
    return out


def _anos(s: Session, ids: list[str]) -> dict[str, str]:
    if not ids:
        return {}
    params = {f"i{n}": v for n, v in enumerate(ids)}
    lista = ", ".join(f":i{n}" for n in range(len(ids)))
    return dict(s.execute(text(
        "SELECT d.id, (SELECT m.ano FROM metadado_documento m WHERE m.documento_id = d.id ORDER BY m.versao DESC LIMIT 1) "
        f"FROM documento d WHERE d.id IN ({lista})"), params).all())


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


def cobertura(s: Session, projeto_id: str | None = None, documentos: list[str] | None = None,
              escopo_ids: list[str] | None = None) -> dict:
    """Quantos documentos do escopo ainda NÃO estão pesquisáveis, e quantas páginas não têm texto.

    Serve para o pesquisador não confundir "nenhum resultado" com "o termo não existe".
    """
    params: dict = {}
    escopo = _filtro_escopo(projeto_id, documentos, params, escopo_ids).replace("p.documento_id", "d.id")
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


def formatar_leitura(texto: str) -> str:
    """Formatação SÓ para leitura (UX-017): junta quebras de linha internas a um parágrafo.
    Mantém palavras e pontuação; parágrafos (linha em branco) e linhas terminadas em ponto
    final, dois-pontos, interrogação ou exclamação seguidas de maiúscula continuam separados."""
    linhas = texto.split("\n")
    out: list[str] = []
    for i, ln in enumerate(linhas):
        if i == 0:
            out.append(ln)
            continue
        ant = out[-1]
        if not ln.strip() or not ant.strip():
            out.append("\n" + ln)
        elif ant.rstrip().endswith((".", ":", "?", "!")) and ln.lstrip()[:1].isupper():
            out.append("\n" + ln)
        else:
            out.append(" " + ln.lstrip())
    return "".join(out)
