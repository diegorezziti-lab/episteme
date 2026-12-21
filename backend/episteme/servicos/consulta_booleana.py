"""Expressões booleanas para a busca lexical (PROMPT 006-B, §4).

Gramática (precedência da maior para a menor: NÃO, E, OU; parênteses agrupam):

    expressao := ou
    ou        := e ( OU e )*
    e         := unario ( [E] unario )*        (E implícito entre termos vizinhos)
    unario    := NÃO unario | primario
    primario  := PALAVRA | "frase exata" | ( expressao )

Operadores só em MAIÚSCULAS: ``AND``/``E``, ``OR``/``OU``, ``NOT``/``NÃO``/``NAO``; ``-termo`` também
nega. ``termo*`` busca por prefixo. Em minúsculas, "e"/"ou" são palavras comuns.

A tradução para o FTS5 é sempre totalmente parentetizada e cada termo vai entre aspas: nada do
texto do pesquisador é interpretado como sintaxe do SQLite. O FTS5 só tem NOT binário, então
a negação precisa estar junto de algum termo positivo em um E (``a NÃO b``, ``a E NÃO (b OU c)``);
negação isolada ou dentro de OU é recusada com mensagem explicativa.

Sinônimos e traduções entram apenas quando o pesquisador os escreve na expressão (por exemplo,
``"saúde mental" OR "mental health"``). Não há expansão automática nem busca semântica.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from episteme.servicos.busca import ConsultaFts
from episteme.servicos.erros import ErroEpisteme

OPS = {"AND": "E", "E": "E", "OR": "OU", "OU": "OU", "NOT": "NAO", "NÃO": "NAO", "NAO": "NAO"}
TAMANHO_MAXIMO = 2000
PROFUNDIDADE_MAXIMA = 20


class ErroSintaxe(ErroEpisteme):
    """Erro de sintaxe com a posição (1 = primeiro caractere) para o pesquisador localizar."""

    def __init__(self, mensagem: str, posicao: int | None = None):
        self.posicao = posicao
        super().__init__(mensagem + (f" (posição {posicao})" if posicao else ""))


@dataclass
class Token:
    tipo: str  # palavra | frase | abre | fecha | op
    valor: str
    pos: int  # 1-based
    negado: bool = False  # "-termo"


@dataclass
class No:
    tipo: str  # termo | e | ou | nao
    filhos: list[No] = field(default_factory=list)
    item: dict | None = None  # para termo: {"tipo", "texto", "palavras", "prefixo"}


def _tokenizar(expr: str) -> list[Token]:
    out: list[Token] = []
    i, n = 0, len(expr)
    while i < n:
        c = expr[i]
        if c.isspace():
            i += 1
        elif c == "(":
            out.append(Token("abre", c, i + 1))
            i += 1
        elif c == ")":
            out.append(Token("fecha", c, i + 1))
            i += 1
        elif c in "\"“”":
            fim = None
            for j in range(i + 1, n):
                if expr[j] in "\"“”":
                    fim = j
                    break
            if fim is None:
                raise ErroSintaxe("Aspas abertas e não fechadas", i + 1)
            out.append(Token("frase", expr[i + 1 : fim], i + 1))
            i = fim + 1
        else:
            j = i
            while j < n and not expr[j].isspace() and expr[j] not in "()\"“”":
                j += 1
            bruto = expr[i:j]
            if bruto.upper() in OPS and bruto == bruto.upper():
                out.append(Token("op", OPS[bruto.upper()], i + 1))
            elif bruto.startswith("-") and len(bruto) > 1:
                out.append(Token("palavra", bruto[1:], i + 1, negado=True))
            else:
                out.append(Token("palavra", bruto, i + 1))
            i = j
    return out


def _termo(t: Token) -> No | None:
    if t.tipo == "frase":
        palavras = re.findall(r"\w+", t.valor, flags=re.UNICODE)
        if not palavras:
            raise ErroSintaxe("Frase entre aspas sem palavras pesquisáveis", t.pos)
        texto = " ".join(palavras)
        return No("termo", item={"tipo": "expressao", "texto": texto, "palavras": palavras, "prefixo": False})
    bruto = re.sub(r"^[^\w]+|[^\w*]+$", "", t.valor, flags=re.UNICODE)
    prefixo = bruto.endswith("*")
    palavras = re.findall(r"\w+", bruto.rstrip("*"), flags=re.UNICODE)
    if not palavras:
        return None  # pontuação solta: ignorada, como na busca simples
    texto = " ".join(palavras) + ("*" if prefixo else "")
    return No("termo", item={"tipo": "palavra", "texto": texto, "palavras": palavras, "prefixo": prefixo})


class _Analisador:
    def __init__(self, tokens: list[Token]):
        self.t = tokens
        self.i = 0
        self.prof = 0

    def _ver(self) -> Token | None:
        return self.t[self.i] if self.i < len(self.t) else None

    def analisar(self) -> No:
        if not self.t:
            raise ErroSintaxe("A expressão está vazia")
        no = self._ou()
        resto = self._ver()
        if resto is not None:
            if resto.tipo == "fecha":
                raise ErroSintaxe("Parêntese fechado sem abertura correspondente", resto.pos)
            raise ErroSintaxe(f"Trecho inesperado: {resto.valor!r}", resto.pos)
        return no

    def _ou(self) -> No:
        filhos = [self._e()]
        while (tk := self._ver()) is not None and tk.tipo == "op" and tk.valor == "OU":
            self.i += 1
            self._exigir_operando(tk, "OR")
            filhos.append(self._e())
        return filhos[0] if len(filhos) == 1 else No("ou", filhos)

    def _e(self) -> No:
        filhos = [self._unario()]
        while (tk := self._ver()) is not None and not (tk.tipo == "fecha" or (tk.tipo == "op" and tk.valor == "OU")):
            if tk.tipo == "op" and tk.valor == "E":
                self.i += 1
                self._exigir_operando(tk, "AND")
            filhos.append(self._unario())
        filhos = [f for f in filhos if f is not None]
        return filhos[0] if len(filhos) == 1 else No("e", filhos)

    def _exigir_operando(self, op: Token, nome: str) -> None:
        tk = self._ver()
        if tk is None or tk.tipo == "fecha":
            raise ErroSintaxe(f"Operador {nome} sem termo depois dele", op.pos)
        if tk.tipo == "op" and tk.valor != "NAO":
            raise ErroSintaxe(f"Dois operadores seguidos ({nome} e {self._nome(tk)})", tk.pos)

    @staticmethod
    def _nome(tk: Token) -> str:
        return {"E": "AND", "OU": "OR", "NAO": "NOT"}.get(tk.valor, tk.valor)

    def _unario(self) -> No:
        tk = self._ver()
        if tk is None:
            raise ErroSintaxe("A expressão terminou antes do esperado")
        if tk.tipo == "op":
            if tk.valor != "NAO":
                raise ErroSintaxe(f"Operador {self._nome(tk)} sem termo antes dele", tk.pos)
            self.i += 1
            prox = self._ver()
            if prox is None or prox.tipo == "fecha":
                raise ErroSintaxe("Operador NOT sem termo depois dele", tk.pos)
            if prox.tipo == "op":
                raise ErroSintaxe(f"Dois operadores seguidos (NOT e {self._nome(prox)})", prox.pos)
            return No("nao", [self._unario()])
        if tk.tipo == "abre":
            self.prof += 1
            if self.prof > PROFUNDIDADE_MAXIMA:
                raise ErroSintaxe("Parênteses aninhados demais", tk.pos)
            self.i += 1
            prox = self._ver()
            if prox is None:
                raise ErroSintaxe("Parêntese aberto e não fechado", tk.pos)
            if prox.tipo == "fecha":
                raise ErroSintaxe("Parênteses vazios", tk.pos)
            no = self._ou()
            fecha = self._ver()
            if fecha is None or fecha.tipo != "fecha":
                raise ErroSintaxe("Parêntese aberto e não fechado", tk.pos)
            self.i += 1
            self.prof -= 1
            return no
        if tk.tipo == "fecha":
            raise ErroSintaxe("Parêntese fechado sem abertura correspondente", tk.pos)
        self.i += 1
        no = _termo(tk)
        if no is None:
            # termo só de pontuação: tenta o próximo elemento
            prox = self._ver()
            if prox is None or prox.tipo in ("fecha", "op"):
                raise ErroSintaxe(f"{tk.valor!r} não contém letras ou números pesquisáveis", tk.pos)
            return self._unario()
        return No("nao", [no]) if tk.negado else no


def _fts(no: No, contexto: str = "raiz") -> str:
    if no.tipo == "termo":
        it = no.item
        corpo = '"' + " ".join(it["palavras"]).replace('"', '""') + '"'
        return corpo + ("*" if it["prefixo"] else "")
    if no.tipo == "nao":
        if contexto == "ou":
            raise ErroSintaxe("NOT não pode ser alternativa de OR: use, por exemplo, (a OR b) NOT c")
        raise ErroSintaxe("NOT precisa de um termo positivo antes (por exemplo: policial NOT militar)")
    if no.tipo == "ou":
        return "(" + " OR ".join(_fts(f, "ou") for f in no.filhos) + ")"
    positivos = [f for f in no.filhos if f.tipo != "nao"]
    negativos = [f.filhos[0] for f in no.filhos if f.tipo == "nao"]
    if not positivos:
        raise ErroSintaxe("NOT precisa de um termo positivo no mesmo grupo (por exemplo: policial NOT militar)")
    out = "(" + " AND ".join(_fts(f, "e") for f in positivos) + ")" if len(positivos) > 1 else _fts(positivos[0], "e")
    for neg in negativos:
        if neg.tipo == "nao":
            raise ErroSintaxe("Dupla negação não é permitida")
        out = f"({out} NOT {_fts(neg, 'e')})"
    return out


def _positivos(no: No, negado: bool = False) -> list[dict]:
    if no.tipo == "termo":
        return [] if negado else [no.item]
    if no.tipo == "nao":
        return _positivos(no.filhos[0], True)
    return [i for f in no.filhos for i in _positivos(f, negado)]


def _texto_canonico(no: No) -> str:
    if no.tipo == "termo":
        it = no.item
        return f'"{it["texto"]}"' if it["tipo"] == "expressao" else it["texto"]
    if no.tipo == "nao":
        return "NOT " + _texto_canonico(no.filhos[0])
    junta = " OR " if no.tipo == "ou" else " AND "
    return "(" + junta.join(_texto_canonico(f) for f in no.filhos) + ")"


def analisar(expressao: str) -> ConsultaFts:
    """Analisa a expressão do pesquisador e devolve a consulta FTS5 + termos positivos (para realce
    e contagem). Levanta ``ErroSintaxe`` com mensagem e posição compreensíveis."""
    expressao = (expressao or "").strip()
    if not expressao:
        raise ErroSintaxe("A expressão está vazia")
    if len(expressao) > TAMANHO_MAXIMO:
        raise ErroSintaxe(f"Expressão longa demais (máximo de {TAMANHO_MAXIMO} caracteres)")
    arvore = _Analisador(_tokenizar(expressao)).analisar()
    fts = _fts(arvore)
    itens = _positivos(arvore)
    vistos, unicos = set(), []
    for it in itens:
        chave = (it["tipo"], it["texto"].casefold())
        if chave not in vistos:
            vistos.add(chave)
            unicos.append(it)
    c = ConsultaFts(fts, [" ".join(i["palavras"]) for i in unicos], unicos)
    c.canonica = _texto_canonico(arvore)  # type: ignore[attr-defined]
    return c


def validar(expressao: str) -> dict:
    """Resultado de validação para a interface: nunca levanta; devolve erro e posição."""
    try:
        c = analisar(expressao)
    except ErroSintaxe as e:
        return {"valida": False, "erro": str(e), "posicao": e.posicao}
    except ErroEpisteme as e:
        return {"valida": False, "erro": str(e), "posicao": None}
    from episteme.servicos import palavras_funcionais  # noqa: PLC0415

    return {"valida": True, "erro": None, "posicao": None, "expressao_fts": c.expressao,
            "interpretacao": c.canonica, "termos": [i["texto"] for i in c.itens],  # type: ignore[attr-defined]
            # 007 (§6.1): operadores em minúsculas continuam palavras comuns (E54); o pesquisador é avisado
            "aviso_operadores": palavras_funcionais.aviso_operadores(expressao),
            "funcionais": [t for t in (i["texto"] for i in c.itens) if palavras_funcionais.eh_funcional(t)]}
