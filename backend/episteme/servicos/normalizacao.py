"""Normalização conservadora do texto extraído (versão ``n1``).

Três representações convivem (INT-002):

1. o PDF original, imutável (``originais/``);
2. o texto **extraído**, exatamente como o PDFium o entregou (``pagina.texto_extraido``);
3. o texto **normalizado**, usado na busca e na leitura (``pagina.texto``).

A normalização é determinística: o mesmo texto extraído, com o mesmo vocabulário do
documento, produz sempre o mesmo texto normalizado. ``normalizar(..., com_mapa=True)``
devolve, para cada caractere normalizado, a posição de origem no texto extraído, para
que uma citação literal possa ser conferida contra a fonte e não só contra a versão normalizada.

Regras (nesta ordem), documentadas em ARCHITECTURE.md e DECISIONS.md (E24):

R1. Quebras de linha ``\\r\\n`` e ``\\r`` viram ``\\n``.
R2. Unicode NFC (composição canônica; não usa NFKC, que alteraria sobrescritos, frações etc.).
R3. Ligaduras tipográficas latinas (U+FB00–U+FB06) são decompostas: ﬁ → fi, ﬂ → fl...
R4. Caracteres invisíveis removidos: hífen condicional (U+00AD), espaços de largura zero
    (U+200B–U+200D), U+2060 e U+FEFF. Caracteres de controle (exceto \\n e \\t) também.
R5. Espaços especiais (U+00A0, U+2000–U+200A, U+202F, U+205F, U+3000) e tabulação viram
    espaço comum; sequências de espaços viram um só; espaços no fim da linha são removidos.
R6. Hífen de fim de linha. O PDFium junta as duas linhas e marca o ponto com U+FFFE
    (um "não-caractere", exibido como símbolo corrompido). Hífen comum seguido de quebra de
    linha recebe o mesmo tratamento. A decisão entre **unir** (hifenização tipográfica) e
    **manter o hífen** (palavra composta) segue, em ordem:
    a) evidência do próprio documento: a forma unida aparece em outro ponto → unir; a forma
       hifenizada aparece → manter; as duas aparecem → manter e contar como ambígua;
    b) a segunda parte começa com maiúscula ou algarismo (COVID-19, Sars-CoV) → manter;
    c) a segunda parte é pronome oblíquo (encontra-se, avaliá-lo) → manter;
    d) a primeira parte é prefixo que exige hífen, com acento (pós, pré, vice, recém, além,
       aquém, bem; self, well, cross) → manter;
    e) as duas partes, com ao menos 4 letras, aparecem como palavras isoladas no documento
       (saúde-doença) → manter, como **presunção**;
    f) caso contrário → unir, contando como **presumida**.
    Nos casos sem evidência do documento (a com as duas formas, e, f), a forma NÃO escolhida
    é guardada em ``pagina.variantes`` (v0.3.0, INT-006) e indexada só para recuperação: a
    busca encontra a página pelas duas formas, e a interface avisa quando o resultado veio
    só da forma alternativa. O texto normalizado exibido não muda.
    Nada é completado ou corrigido além disso; nenhuma IA é usada.

Problemas de ordem de leitura (colunas, páginas duplas) não são reordenados aqui: o texto
segue a ordem do PDF. A paginação editorial é tratada à parte (INT-001).
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass, field

VERSAO = "n1"
MARCA_HIFEN_PDFIUM = "\ufffe"
LIGADURAS = {
    "\ufb00": "ff", "\ufb01": "fi", "\ufb02": "fl", "\ufb03": "ffi", "\ufb04": "ffl", "\ufb05": "st", "\ufb06": "st",
}
INVISIVEIS = {"\u00ad", "\u200b", "\u200c", "\u200d", "\u2060", "\ufeff"}
ESPACOS = {"\u00a0", "\u202f", "\u205f", "\u3000", "\t"} | {chr(c) for c in range(0x2000, 0x200B)}
HIFENS = {"-", "\u2010"}
PRONOMES = {
    "se", "me", "te", "lhe", "lhes", "nos", "vos", "o", "a", "os", "as", "lo", "la", "los", "las",
    "no", "na", "nas", "mo", "ma", "to", "ta", "lho", "lha",
}
# Só prefixos que raramente são uma sílaba tipográfica isolada: "sem" (sempre), "ex" (externo)
# e "pró" (próprio) ficaram de fora de propósito. A comparação considera o acento.
PREFIXOS_COM_HIFEN = {"pós", "pré", "vice", "recém", "além", "aquém", "bem", "self", "well", "cross"}
RE_PALAVRA = re.compile(r"[^\W_]+", re.UNICODE)


@dataclass
class Ajustes:
    ligaduras: int = 0
    invisiveis: int = 0
    controles: int = 0
    espacos: int = 0
    hifens_unidos: int = 0
    hifens_unidos_presumidos: int = 0
    hifens_mantidos: int = 0
    hifens_ambiguos: int = 0
    suspeitos: int = 0  # U+FFFD, uso privado e não atribuídos que restaram

    def como_dict(self) -> dict:
        return {k: v for k, v in self.__dict__.items() if v}


@dataclass
class Resultado:
    texto: str
    ajustes: Ajustes
    mapa: list[int] | None = field(default=None)
    # INT-006: forma alternativa de cada decisão de hífen sem evidência suficiente
    # (unida presumida → forma hifenizada; ambígua/mantida por presunção → forma unida).
    # Só alimenta a RECUPERAÇÃO (índice); nunca é exibida como transcrição do documento.
    variantes: list[str] = field(default_factory=list)


def dobrar(palavra: str) -> str:
    """Forma de comparação: minúsculas e sem diacríticos (como o tokenizador da busca)."""
    d = unicodedata.normalize("NFD", palavra.casefold())
    return "".join(c for c in d if unicodedata.category(c) != "Mn")


def _preparar(bruto: str) -> tuple[list[str], list[int], Ajustes]:
    """R1–R5 caractere a caractere, mantendo a posição de origem de cada caractere."""
    aj = Ajustes()
    chars: list[str] = []
    origem: list[int] = []
    texto = bruto
    i = 0
    n = len(texto)
    while i < n:
        c = texto[i]
        if c == "\r":
            chars.append("\n")
            origem.append(i)
            i += 2 if i + 1 < n and texto[i + 1] == "\n" else 1
            continue
        if c in LIGADURAS:
            aj.ligaduras += 1
            for x in LIGADURAS[c]:
                chars.append(x)
                origem.append(i)
            i += 1
            continue
        if c in INVISIVEIS:
            aj.invisiveis += 1
            i += 1
            continue
        if c in ESPACOS:
            aj.espacos += 1 if c != "\t" else 0
            chars.append(" ")
            origem.append(i)
            i += 1
            continue
        if c != "\n" and c != MARCA_HIFEN_PDFIUM and unicodedata.category(c) == "Cc":
            aj.controles += 1
            i += 1
            continue
        chars.append(c)
        origem.append(i)
        i += 1
    # R2 (NFC) por grupos: compõe letra + diacrítico combinante mantendo a origem do primeiro
    out_c: list[str] = []
    out_o: list[int] = []
    for c, o in zip(chars, origem, strict=True):
        if out_c and unicodedata.combining(c):
            comp = unicodedata.normalize("NFC", out_c[-1] + c)
            if len(comp) == 1:
                out_c[-1] = comp
                continue
        out_c.append(c)
        out_o.append(o)
    return out_c, out_o, aj


def vocabulario(textos_extraidos: Iterable[str]) -> dict[str, int]:
    """Frequência das palavras (forma dobrada) do documento, excluindo as que tocam um hífen
    de fim de linha. Formas hifenizadas no meio da linha são registradas como ``a-b``."""
    voc: dict[str, int] = {}
    for t in textos_extraidos:
        t = t.replace("\r\n", "\n").replace("\r", "\n")
        t = re.sub(r"[^\W_]+(\ufffe|[\-\u2010]\ufffe|[\-\u2010] *\n *)[^\W_]+", " ", t)
        for m in re.finditer(r"[^\W_]+(?:[\-\u2010][^\W_]+)*", t):
            palavra = dobrar(m.group(0)).replace("\u2010", "-")
            voc[palavra] = voc.get(palavra, 0) + 1
            if "-" in palavra:
                for parte in palavra.split("-"):
                    voc[parte] = voc.get(parte, 0) + 1
    return voc


def _decidir_hifen(antes: str, depois: str, voc: dict[str, int]) -> str:
    """Devolve 'unir', 'unir_presumido', 'manter', 'manter_presumido' ou 'ambiguo'."""
    a, d = dobrar(antes), dobrar(depois)
    unida, hifenizada = a + d, f"{a}-{d}"
    tem_unida, tem_hif = voc.get(unida, 0) > 0, voc.get(hifenizada, 0) > 0
    if tem_unida and tem_hif:
        return "ambiguo"
    if tem_unida:
        return "unir"
    if tem_hif:
        return "manter"
    if depois[:1].isupper() or depois[:1].isdigit():
        return "manter"
    if d in PRONOMES:
        return "manter"
    if antes.casefold() in PREFIXOS_COM_HIFEN:
        return "manter"
    if len(a) >= 4 and len(d) >= 4 and voc.get(a, 0) > 0 and voc.get(d, 0) > 0:
        return "manter_presumido"
    return "unir_presumido"


def normalizar(bruto: str, voc: dict[str, int] | None = None, com_mapa: bool = False) -> Resultado:
    voc = voc if voc is not None else vocabulario([bruto])
    chars, origem, aj = _preparar(bruto)
    texto = "".join(chars)

    # R6: hífen de fim de linha (marca do PDFium ou hífen + quebra de linha)
    padrao = re.compile(r"([^\W_]+)(\ufffe|[\-\u2010]\ufffe|[\-\u2010] *\n *)([^\W_]+)")
    partes_c: list[str] = []
    partes_o: list[int] = []
    variantes: list[str] = []
    pos = 0
    for m in padrao.finditer(texto):
        antes, depois = m.group(1), m.group(3)
        decisao = _decidir_hifen(antes, depois, voc)
        ini_sep, fim_sep = m.start(2), m.end(2)
        partes_c.extend(chars[pos:ini_sep])
        partes_o.extend(origem[pos:ini_sep])
        if decisao in ("unir", "unir_presumido"):
            aj.hifens_unidos += 1
            if decisao == "unir_presumido":
                aj.hifens_unidos_presumidos += 1
                variantes.append(f"{antes}-{depois}")
        else:
            aj.hifens_mantidos += 1
            if decisao == "ambiguo":
                aj.hifens_ambiguos += 1
            if decisao in ("ambiguo", "manter_presumido"):
                variantes.append(antes + depois)
            partes_c.append("-")
            partes_o.append(origem[ini_sep])
        pos = fim_sep
    partes_c.extend(chars[pos:])
    partes_o.extend(origem[pos:])
    # marcas U+FFFE que sobraram (sem letras dos dois lados) viram hífen visível
    chars = ["-" if c == MARCA_HIFEN_PDFIUM else c for c in partes_c]
    origem = partes_o

    # R5: espaços repetidos e espaços no fim/início de linha
    out_c: list[str] = []
    out_o: list[int] = []
    for c, o in zip(chars, origem, strict=True):
        if c == " " and (not out_c or out_c[-1] in (" ", "\n")):
            continue
        if c == "\n" and out_c and out_c[-1] == " ":
            out_c.pop()
            out_o.pop()
        out_c.append(c)
        out_o.append(o)
    while out_c and out_c[-1] in (" ", "\n"):
        out_c.pop()
        out_o.pop()
    final = "".join(out_c)
    aj.suspeitos = sum(
        1 for c in final if c == "\ufffd" or unicodedata.category(c) in ("Co", "Cs", "Cn")
    )
    return Resultado(final, aj, out_o if com_mapa else None, variantes)


def normalizar_documento(textos_extraidos: list[str]) -> list[Resultado]:
    """Normaliza todas as páginas com o vocabulário do documento inteiro (resultado final)."""
    voc = vocabulario(textos_extraidos)
    return [normalizar(t, voc) for t in textos_extraidos]


def trecho_original(bruto: str, inicio: int, fim: int, voc: dict[str, int] | None = None) -> str:
    """Trecho do texto EXTRAÍDO correspondente ao intervalo [inicio, fim) do texto normalizado.

    ``voc`` deve ser o vocabulário do documento usado na normalização final."""
    r = normalizar(bruto, voc, com_mapa=True)
    if not r.mapa or inicio >= len(r.mapa):
        return ""
    a = r.mapa[inicio]
    b = r.mapa[min(fim, len(r.mapa)) - 1] + 1
    return bruto[a:b]
