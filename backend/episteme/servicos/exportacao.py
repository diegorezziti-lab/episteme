"""Exportação para DOCX (Word), XLSX (Excel) e Markdown, sem dependências externas.

Os arquivos são montados diretamente no formato Office Open XML (ZIP + XML), com o mínimo
necessário para abrir no Word e no Excel. O conteúdo é representado como blocos:

- ``("titulo", texto)``, ``("secao", texto)``, ``("subsecao", texto)``;
- ``("paragrafo", segmentos)`` — segmentos ``{"texto", "negrito", "italico"}``;
- ``("citacao", texto)`` — citação direta recuada (ABNT: citação longa, recuo de 4 cm, fonte menor);
- ``("nota", texto)`` — metadado de rastreabilidade (origem, verificação), em fonte menor;
- ``("rotulo", texto)`` — rótulo da natureza do conteúdo (ex.: "Conteúdo autoral do pesquisador");
- ``("alerta", texto)`` — pendência de integridade (ex.: citação não verificada), em destaque.

Citações diretas seguem a NBR 10520:2023 (``citacao_abnt``): até três linhas no parágrafo,
entre aspas duplas; mais de três linhas, recuadas 4 cm, fonte menor, espaço simples, sem aspas.
"""

from __future__ import annotations

import io
import re
import zipfile
from datetime import UTC, datetime
from xml.sax.saxutils import escape

_INVALIDOS_XML = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]")


def _x(t: object) -> str:
    return escape(_INVALIDOS_XML.sub("", str(t if t is not None else "")))


def cabecalho_anexo(nome: str, extensao: str) -> dict:
    """Content-Disposition seguro: nome ASCII de reserva + nome UTF-8 (RFC 6266/5987)."""
    from urllib.parse import quote  # noqa: PLC0415
    import unicodedata  # noqa: PLC0415

    limpo = "".join(c if c.isalnum() or c in "-_ " else "_" for c in nome)[:80].strip() or "exportacao"
    ascii_ = unicodedata.normalize("NFKD", limpo).encode("ascii", "ignore").decode() or "exportacao"
    return {"Content-Disposition": f'attachment; filename="{ascii_}.{extensao}"; filename*=UTF-8\'\'{quote(limpo)}.{extensao}'}


def _seg(texto: str, negrito: bool = False, italico: bool = False) -> dict:
    return {"texto": texto, "negrito": negrito, "italico": italico}


def p(*segs) -> tuple:
    return ("paragrafo", [s if isinstance(s, dict) else _seg(str(s)) for s in segs])


def citacao_abnt(trecho: str, chamada: str, formato: str | None = None) -> list[tuple]:
    """Blocos de uma citação direta: curta entre aspas no parágrafo; longa recuada e sem aspas.
    Na faixa limítrofe sem decisão do pesquisador, acrescenta a nota "a confirmar" (E80)."""
    from episteme.servicos.abnt import formato_citacao  # noqa: PLC0415

    trecho = (trecho or "").strip()
    cauda = f" {chamada}." if chamada else ""
    f = formato_citacao(trecho, formato)
    blocos = [("citacao", trecho + cauda)] if f["longa"] else [("paragrafo", [_seg(f"“{trecho}”{cauda}")])]
    if f["limitrofe"]:
        blocos.append(("nota", "Formato da citação: " + f["descricao"] + "."))
    return blocos


# ======================================================================
# Markdown
# ======================================================================
def _md_esc(t: str) -> str:
    return re.sub(r"([\\`*_\[\]<>#|])", r"\\\1", t)


def markdown(blocos: list[tuple]) -> str:
    linhas: list[str] = []
    for tipo, conteudo in blocos:
        if tipo == "titulo":
            linhas += [f"# {_md_esc(conteudo)}", ""]
        elif tipo == "secao":
            linhas += [f"## {_md_esc(conteudo)}", ""]
        elif tipo == "subsecao":
            linhas += [f"### {_md_esc(conteudo)}", ""]
        elif tipo == "subsubsecao":
            linhas += [f"#### {_md_esc(conteudo)}", ""]
        elif tipo == "campos":  # 008: pares rótulo/valor (detalhe de um registro)
            for rot, val in conteudo:
                linhas.append(f"- **{_md_esc(str(rot))}:** " + _md_esc(str(val)).replace("\n", "<br>"))
            linhas.append("")
        elif tipo == "grade":  # 008: tabela de verdade (no DOCX vira tabela do Word)
            cab, linhas_t = conteudo
            linhas.append("| " + " | ".join(_md_esc(str(c)) for c in cab) + " |")
            linhas.append("|" + "---|" * len(cab))
            for ln in linhas_t:
                linhas.append("| " + " | ".join(_md_esc(str(c)).replace("\n", "<br>") for c in ln) + " |")
            linhas.append("")
        elif tipo == "paragrafo":
            partes = []
            for s in conteudo:
                t = _md_esc(s["texto"])
                if s.get("negrito") and t.strip():
                    t = f"**{t}**"
                if s.get("italico") and t.strip():
                    t = f"*{t}*"
                partes.append(t)
            linhas += ["".join(partes), ""]
        elif tipo == "citacao":
            linhas += ["\n".join("> " + _md_esc(x) for x in str(conteudo).splitlines() or [""]), ""]
        elif tipo == "nota":
            linhas += [f"_{_md_esc(conteudo)}_", ""]
        elif tipo == "rotulo":
            linhas += [f"**[{_md_esc(conteudo)}]**", ""]
        elif tipo == "alerta":
            linhas += [f"> **⚠ {_md_esc(conteudo)}**", ""]
        elif tipo == "tabela":
            cab, linhas_t = conteudo
            linhas.append("| " + " | ".join(_md_esc(str(c)) for c in cab) + " |")
            linhas.append("|" + "---|" * len(cab))
            for ln in linhas_t:
                linhas.append("| " + " | ".join(_md_esc(str(c)).replace("\n", "<br>") for c in ln) + " |")
            linhas.append("")
    return "\n".join(linhas).rstrip() + "\n"


# ======================================================================
# DOCX
# ======================================================================
_CT_DOCX = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
<Default Extension="xml" ContentType="application/xml"/>
<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>
<Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/>
</Types>"""
_RELS = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="{alvo}"/>
<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/>
</Relationships>"""
_DOC_RELS = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>
</Relationships>"""
_ESTILOS_DOCX = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
<w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman" w:cs="Times New Roman"/><w:sz w:val="24"/><w:lang w:val="pt-BR"/></w:rPr></w:rPrDefault>
<w:pPrDefault><w:pPr><w:spacing w:after="120" w:line="360" w:lineRule="auto"/><w:jc w:val="both"/></w:pPr></w:pPrDefault></w:docDefaults>
<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/></w:style>
<w:style w:type="paragraph" w:styleId="Title"><w:name w:val="Title"/><w:basedOn w:val="Normal"/><w:pPr><w:jc w:val="left"/><w:spacing w:after="240"/></w:pPr><w:rPr><w:b/><w:sz w:val="32"/></w:rPr></w:style>
<w:style w:type="paragraph" w:styleId="Heading1"><w:name w:val="heading 1"/><w:basedOn w:val="Normal"/><w:pPr><w:keepNext/><w:jc w:val="left"/><w:spacing w:before="240" w:after="120"/><w:outlineLvl w:val="0"/></w:pPr><w:rPr><w:b/><w:sz w:val="26"/></w:rPr></w:style>
<w:style w:type="paragraph" w:styleId="Heading2"><w:name w:val="heading 2"/><w:basedOn w:val="Normal"/><w:pPr><w:keepNext/><w:jc w:val="left"/><w:spacing w:before="200" w:after="80"/><w:outlineLvl w:val="1"/></w:pPr><w:rPr><w:b/><w:sz w:val="24"/></w:rPr></w:style>
<w:style w:type="paragraph" w:styleId="Heading3"><w:name w:val="heading 3"/><w:basedOn w:val="Normal"/><w:pPr><w:keepNext/><w:jc w:val="left"/><w:spacing w:before="160" w:after="60"/><w:outlineLvl w:val="2"/></w:pPr><w:rPr><w:b/><w:i/><w:sz w:val="22"/></w:rPr></w:style>
<w:style w:type="paragraph" w:styleId="Celula"><w:name w:val="Célula de tabela"/><w:basedOn w:val="Normal"/><w:pPr><w:spacing w:after="0" w:line="240" w:lineRule="auto"/><w:jc w:val="left"/></w:pPr><w:rPr><w:sz w:val="18"/></w:rPr></w:style>
<w:style w:type="paragraph" w:styleId="CitacaoLonga"><w:name w:val="Citação longa (ABNT)"/><w:basedOn w:val="Normal"/><w:pPr><w:ind w:left="2268"/><w:spacing w:line="240" w:lineRule="auto" w:after="120"/></w:pPr><w:rPr><w:sz w:val="20"/></w:rPr></w:style>
<w:style w:type="paragraph" w:styleId="Alerta"><w:name w:val="Pendência de integridade"/><w:basedOn w:val="Normal"/><w:pPr><w:jc w:val="left"/><w:pBdr><w:left w:val="single" w:sz="18" w:space="6" w:color="B42318"/></w:pBdr><w:spacing w:line="240" w:lineRule="auto" w:after="120"/></w:pPr><w:rPr><w:b/><w:color w:val="B42318"/><w:sz w:val="20"/></w:rPr></w:style>
<w:style w:type="paragraph" w:styleId="NotaRastreio"><w:name w:val="Nota de rastreabilidade"/><w:basedOn w:val="Normal"/><w:pPr><w:jc w:val="left"/><w:spacing w:line="240" w:lineRule="auto" w:after="120"/></w:pPr><w:rPr><w:color w:val="595959"/><w:sz w:val="18"/></w:rPr></w:style>
</w:styles>"""


def _core(titulo: str) -> str:
    agora = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
        'xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:dcterms="http://purl.org/dc/terms/" '
        'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">'
        f"<dc:title>{_x(titulo)}</dc:title><dc:creator>Episteme</dc:creator>"
        f'<dcterms:created xsi:type="dcterms:W3CDTF">{agora}</dcterms:created></cp:coreProperties>'
    )


def _run(seg: dict) -> str:
    props = ("<w:b/>" if seg.get("negrito") else "") + ("<w:i/>" if seg.get("italico") else "")
    rpr = f"<w:rPr>{props}</w:rPr>" if props else ""
    partes = str(seg["texto"]).split("\n")
    out = []
    for i, parte in enumerate(partes):
        if i:
            out.append("<w:br/>")
        out.append(f'<w:t xml:space="preserve">{_x(parte)}</w:t>')
    return f"<w:r>{rpr}{''.join(out)}</w:r>"


def _par(segs: list[dict], estilo: str | None = None) -> str:
    ppr = f'<w:pPr><w:pStyle w:val="{estilo}"/></w:pPr>' if estilo else ""
    return f"<w:p>{ppr}{''.join(_run(s) for s in segs)}</w:p>"


_LARGURA_UTIL = 9071  # A4 com margens ABNT (3 cm + 2 cm), em twips


def _tabela_docx(cab: list[str] | None, linhas: list[list[dict]], larguras: list[int] | None = None) -> str:
    """Tabela real do Word (bordas simples, cabeçalho repetido em cada página, linhas que podem quebrar)."""
    n = len(cab) if cab else (len(linhas[0]) if linhas else 1)
    larg = larguras or [_LARGURA_UTIL // n] * n
    borda = "".join(f'<w:{b} w:val="single" w:sz="4" w:space="0" w:color="999999"/>' for b in ("top", "left", "bottom", "right", "insideH", "insideV"))
    out = [f'<w:tbl><w:tblPr><w:tblW w:w="{sum(larg)}" w:type="dxa"/><w:tblBorders>{borda}</w:tblBorders>'
           '<w:tblLayout w:type="fixed"/><w:tblCellMar><w:left w:w="60" w:type="dxa"/><w:right w:w="60" w:type="dxa"/></w:tblCellMar>'
           '</w:tblPr><w:tblGrid>' + "".join(f'<w:gridCol w:w="{w}"/>' for w in larg) + "</w:tblGrid>"]

    def linha(celulas: list[dict], cabecalho: bool = False) -> str:
        trpr = "<w:trPr><w:tblHeader/></w:trPr>" if cabecalho else ""
        cs = "".join(f'<w:tc><w:tcPr><w:tcW w:w="{larg[i] if i < len(larg) else larg[-1]}" w:type="dxa"/>'
                     + ('<w:shd w:val="clear" w:color="auto" w:fill="E7E6E6"/>' if cabecalho else "") + "</w:tcPr>"
                     + _par([c], "Celula") + "</w:tc>" for i, c in enumerate(celulas))
        return f"<w:tr>{trpr}{cs}</w:tr>"
    if cab:
        out.append(linha([_seg(c, negrito=True) for c in cab], True))
    for ln in linhas:
        out.append(linha(ln))
    out.append("</w:tbl>")
    return "".join(out) + _par([_seg("")])


def docx(blocos: list[tuple], titulo: str = "Episteme") -> bytes:
    corpo: list[str] = []
    for tipo, conteudo in blocos:
        if tipo == "titulo":
            corpo.append(_par([_seg(conteudo)], "Title"))
        elif tipo == "secao":
            corpo.append(_par([_seg(conteudo)], "Heading1"))
        elif tipo == "subsecao":
            corpo.append(_par([_seg(conteudo)], "Heading2"))
        elif tipo == "subsubsecao":
            corpo.append(_par([_seg(conteudo)], "Heading3"))
        elif tipo == "campos":
            corpo.append(_tabela_docx(None, [[_seg(str(r), negrito=True), _seg(str(v))] for r, v in conteudo], [2800, 6271]))
        elif tipo == "grade":
            cab, linhas_t = conteudo
            corpo.append(_tabela_docx([str(c) for c in cab], [[_seg(str(c)) for c in ln] for ln in linhas_t]))
        elif tipo == "paragrafo":
            corpo.append(_par(conteudo))
        elif tipo == "citacao":
            corpo.append(_par([_seg(conteudo)], "CitacaoLonga"))
        elif tipo == "nota":
            corpo.append(_par([_seg(conteudo)], "NotaRastreio"))
        elif tipo == "rotulo":
            corpo.append(_par([_seg(f"[{conteudo}]", negrito=True)], "NotaRastreio"))
        elif tipo == "alerta":
            corpo.append(_par([_seg(conteudo)], "Alerta"))
        elif tipo == "tabela":
            cab, linhas = conteudo
            for ln in linhas:
                corpo.append(_par([_seg("; ".join(f"{c}: {v}" for c, v in zip(cab, ln, strict=False) if str(v).strip()))]))
    documento = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>'
        + "".join(corpo)
        + '<w:sectPr><w:pgSz w:w="11906" w:h="16838"/>'
        '<w:pgMar w:top="1701" w:right="1134" w:bottom="1134" w:left="1701" w:header="709" w:footer="709" w:gutter="0"/>'
        "</w:sectPr></w:body></w:document>"
    )
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", _CT_DOCX)
        z.writestr("_rels/.rels", _RELS.format(alvo="word/document.xml"))
        z.writestr("word/_rels/document.xml.rels", _DOC_RELS)
        z.writestr("word/document.xml", documento)
        z.writestr("word/styles.xml", _ESTILOS_DOCX)
        z.writestr("docProps/core.xml", _core(titulo))
    return buf.getvalue()


# ======================================================================
# XLSX
# ======================================================================
def _coluna(n: int) -> str:
    s = ""
    n += 1
    while n:
        n, r = divmod(n - 1, 26)
        s = chr(65 + r) + s
    return s


def _nome_aba(nome: str, usados: set[str]) -> str:
    base = re.sub(r"[\[\]:*?/\\]", " ", nome).strip()[:31] or "Planilha"
    n, i = base, 2
    while n.casefold() in usados:
        sufixo = f" ({i})"
        n = base[: 31 - len(sufixo)] + sufixo
        i += 1
    usados.add(n.casefold())
    return n


_LARG_MIN, _LARG_MAX, _LARG_TEXTO_LONGO = 10, 60, 100
ALTURA_MAXIMA = 409  # pontos: limite de altura de linha do Excel
LIMITE_CELULA = 32767  # caracteres: limite de uma célula do Excel
_LINHA_PT = 15


def _capacidade(largura: int) -> int:
    """Caracteres por linha visual numa coluna de ``largura`` (unidade do Excel = largura do “0”).
    Conservador: quebra por palavra e letras maiúsculas ocupam mais que a média."""
    return max(1, int(largura * 0.9) - 2)


def _linhas_visuais(v, largura: int) -> int:
    w = _capacidade(largura)
    return sum(max(1, -(-len(parte) // w)) for parte in str(v).split("\n"))


def _larguras(cab: list, linhas: list[list], ncol: int) -> list[int]:
    """Largura de cada coluna pelo conteúdo (em caracteres), entre 10 e 60. Colunas com texto longo
    que não caberia na altura máxima da linha com 60 ganham até 100 (007, §7)."""
    out = []
    for c in range(ncol):
        maior = len(str(cab[c])) + 2 if c < len(cab) else 0
        mais_longo = 0
        for ln in linhas[:2000]:
            if c < len(ln) and ln[c] is not None:
                t = str(ln[c])
                maior = max(maior, max((len(x) for x in t.split("\n")), default=0) + 2)
                mais_longo = max(mais_longo, len(t))
        w = max(_LARG_MIN, min(_LARG_MAX, maior))
        if w == _LARG_MAX and mais_longo and _linhas_visuais("x" * mais_longo, w) * _LINHA_PT > ALTURA_MAXIMA - 3:
            w = _LARG_TEXTO_LONGO
        out.append(w)
    return out


def _altura(linhas: list[list], larguras: list[int], minimo: int = 1) -> int:
    """Altura estimada da linha (pontos) para mostrar o texto quebrado, até 409 (limite do Excel)."""
    return min(ALTURA_MAXIMA, _altura_necessaria(linhas, larguras, minimo))


def _altura_necessaria(linhas: list[list], larguras: list[int], minimo: int = 1) -> int:
    n = minimo
    for ln in linhas:
        for c, v in enumerate(ln):
            if v is None or c >= len(larguras):
                continue
            n = max(n, _linhas_visuais(v, larguras[c]))
    return _LINHA_PT * n + 3


def _alerta(v) -> bool:
    t = str(v or "")
    return t.startswith(("SEM SUPORTE", "[RASCUNHO", "NÃO VERIFICADA", "BLOQUEADA"))


_INICIO_FORMULA = set("=+-@\t\r")


def xlsx(abas: list[tuple[str, list[str], list[list]]], titulo: str = "Episteme") -> bytes:
    """``abas``: [(nome, cabeçalho, linhas)]. Valores numéricos viram números; o resto, texto.

    007 (§7): todas as células levam estilo explícito (quebra de texto, alinhamento ao topo, borda);
    cabeçalho em negrito, fixo e com filtro; larguras pelo conteúdo (até 100 em colunas de texto
    longo); altura de cada linha estimada para mostrar o texto quebrado, até o limite do Excel (409
    pontos). Nada é cortado em silêncio: texto acima do limite de caracteres da célula é marcado na
    própria célula, e células que não cabem na altura máxima são listadas na aba "Notas da exportação".
    """
    usados: set[str] = set()
    nomes = [_nome_aba(n, usados) for n, _, _ in abas]
    estilos = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        '<fonts count="3"><font><sz val="11"/><name val="Calibri"/><family val="2"/></font>'
        '<font><b/><sz val="11"/><name val="Calibri"/><family val="2"/></font>'
        '<font><b/><color rgb="FFB42318"/><sz val="11"/><name val="Calibri"/><family val="2"/></font></fonts>'
        '<fills count="4"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill>'
        '<fill><patternFill patternType="solid"><fgColor rgb="FFE8ECF2"/><bgColor indexed="64"/></patternFill></fill>'
        '<fill><patternFill patternType="solid"><fgColor rgb="FFFFF4E5"/><bgColor indexed="64"/></patternFill></fill></fills>'
        '<borders count="2"><border><left/><right/><top/><bottom/><diagonal/></border>'
        '<border><left style="thin"><color rgb="FFC8CDD5"/></left><right style="thin"><color rgb="FFC8CDD5"/></right>'
        '<top style="thin"><color rgb="FFC8CDD5"/></top><bottom style="thin"><color rgb="FFC8CDD5"/></bottom><diagonal/></border></borders>'
        '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
        '<cellXfs count="6">'
        '<xf numFmtId="0" fontId="0" fillId="0" borderId="1" xfId="0" applyBorder="1" applyAlignment="1">'
        '<alignment horizontal="left" vertical="top" wrapText="1"/></xf>'
        '<xf numFmtId="0" fontId="1" fillId="2" borderId="1" xfId="0" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1">'
        '<alignment horizontal="left" vertical="top" wrapText="1"/></xf>'
        '<xf numFmtId="0" fontId="2" fillId="3" borderId="1" xfId="0" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1">'
        '<alignment horizontal="left" vertical="top" wrapText="1"/></xf>'
        # 008: cópias dos 3 estilos com quotePrefix (texto que começa como fórmula continua texto ao editar)
        '<xf numFmtId="0" fontId="0" fillId="0" borderId="1" xfId="0" applyBorder="1" applyAlignment="1" quotePrefix="1">'
        '<alignment horizontal="left" vertical="top" wrapText="1"/></xf>'
        '<xf numFmtId="0" fontId="1" fillId="2" borderId="1" xfId="0" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1" quotePrefix="1">'
        '<alignment horizontal="left" vertical="top" wrapText="1"/></xf>'
        '<xf numFmtId="0" fontId="2" fillId="3" borderId="1" xfId="0" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1" quotePrefix="1">'
        '<alignment horizontal="left" vertical="top" wrapText="1"/></xf>'
        '</cellXfs><cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles>'
        "</styleSheet>"
    )
    notas: list[list] = []  # 007: o que não coube na planilha fica dito, nunca omitido em silêncio
    cab_notas = ["Aba", "Célula", "Caracteres", "Situação"]

    def celula(ref: str, v, estilo: int, aba: str) -> str:
        if isinstance(v, bool) or v is None:
            v = "" if v is None else ("sim" if v else "não")
        if isinstance(v, (int, float)):
            return f'<c r="{ref}" s="{estilo}"><v>{v}</v></c>'
        t = _INVALIDOS_XML.sub("", str(v))
        if len(t) > LIMITE_CELULA:
            aviso = (f" […] [TEXTO CORTADO NA PLANILHA: {len(t)} caracteres; o Excel aceita {LIMITE_CELULA} por célula. "
                     "Texto integral na exportação Markdown ou DOCX.]")
            notas.append([aba, ref, len(t), "texto cortado no limite de caracteres da célula do Excel (marcado no fim da célula)"])
            t = t[: LIMITE_CELULA - len(aviso)] + aviso
        # 008: texto nunca vira fórmula. Célula inlineStr não é avaliada; quotePrefix mantém o texto ao editar/colar.
        if t[:1] in _INICIO_FORMULA:
            estilo += 3
        return f'<c r="{ref}" s="{estilo}" t="inlineStr"><is><t xml:space="preserve">{escape(t)}</t></is></c>'

    def folha(nome_aba: str, cab: list, linhas: list[list], verificar: bool) -> str:
        ncol = max([len(cab)] + [len(ln) for ln in linhas]) if (cab or linhas) else 1
        larguras = _larguras(cab, linhas, ncol)
        cols = "".join(f'<col min="{c + 1}" max="{c + 1}" width="{w}" customWidth="1"/>' for c, w in enumerate(larguras))
        rows = [f'<row r="1" ht="{_altura([cab], larguras, minimo=2)}" customHeight="1">'
                f'{"".join(celula(f"{_coluna(c)}1", v, 1, nome_aba) for c, v in enumerate(cab))}</row>']
        for r, ln in enumerate(linhas, start=2):
            if verificar and _altura_necessaria([ln], larguras) > ALTURA_MAXIMA:
                for c, v in enumerate(ln):
                    if v is not None and c < len(larguras) and _linhas_visuais(v, larguras[c]) * _LINHA_PT + 3 > ALTURA_MAXIMA:
                        notas.append([nome_aba, f"{_coluna(c)}{r}", len(str(v)),
                                      "texto completo na célula, mas maior que a altura máxima de linha do Excel (409 pontos): "
                                      "leia-o na barra de fórmulas ou aumente a largura da coluna"])
            rows.append(f'<row r="{r}" ht="{_altura([ln], larguras)}" customHeight="1">'
                        + "".join(celula(f"{_coluna(c)}{r}", v, 2 if _alerta(v) else 0, nome_aba) for c, v in enumerate(ln))
                        + "</row>")
        # cabeçalho fixo; primeira coluna também fixa quando há várias colunas
        if ncol > 2:
            painel = '<pane xSplit="1" ySplit="1" topLeftCell="B2" activePane="bottomRight" state="frozen"/>'
        else:
            painel = '<pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/>'
        fim = f"{_coluna(ncol - 1)}{max(1, len(linhas) + 1)}"
        return (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
            f'<sheetViews><sheetView workbookViewId="0">{painel}</sheetView></sheetViews>'
            '<sheetFormatPr defaultRowHeight="15"/>'
            f"<cols>{cols}</cols><sheetData>{''.join(rows)}</sheetData>"
            + (f'<autoFilter ref="A1:{fim}"/>' if cab else "")
            + '<pageMargins left="0.4" right="0.4" top="0.6" bottom="0.6" header="0.3" footer="0.3"/>'
            '<pageSetup orientation="landscape" paperSize="9"/></worksheet>'
        )

    todas = list(abas)
    folhas = [folha(nomes[i], cab, linhas, True) for i, (_, cab, linhas) in enumerate(abas)]
    if notas:
        nomes.append(_nome_aba("Notas da exportação", usados))
        todas.append(("Notas da exportação", cab_notas, notas))
        folhas.append(folha(nomes[-1], cab_notas, notas, False))
    n = len(folhas)
    ct = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
        '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
        '<Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/>'
        + "".join(
            f'<Override PartName="/xl/worksheets/sheet{i + 1}.xml" '
            'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
            for i in range(n)
        )
        + "</Types>"
    )
    # o filtro automático vem acompanhado do nome definido _FilterDatabase, como o Excel grava
    definidos = "".join(
        f'<definedName name="_xlnm._FilterDatabase" localSheetId="{i}" hidden="1">'
        f'{_x(_ref_aba(nomes[i]))}!$A$1:${_coluna(max([len(cab)] + [len(ln) for ln in linhas]) - 1)}${max(1, len(linhas) + 1)}</definedName>'
        for i, (_, cab, linhas) in enumerate(todas) if cab
    )
    wb = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets>'
        + "".join(f'<sheet name="{_x(nm)}" sheetId="{i + 1}" r:id="rId{i + 1}"/>' for i, nm in enumerate(nomes))
        + "</sheets>" + (f"<definedNames>{definidos}</definedNames>" if definidos else "") + "</workbook>"
    )
    wb_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        + "".join(
            f'<Relationship Id="rId{i + 1}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" '
            f'Target="worksheets/sheet{i + 1}.xml"/>'
            for i in range(n)
        )
        + f'<Relationship Id="rId{n + 1}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
        "</Relationships>"
    )
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", ct)
        z.writestr("_rels/.rels", _RELS.format(alvo="xl/workbook.xml"))
        z.writestr("xl/workbook.xml", wb)
        z.writestr("xl/_rels/workbook.xml.rels", wb_rels)
        z.writestr("xl/styles.xml", estilos)
        z.writestr("docProps/core.xml", _core(titulo))
        for i, f in enumerate(folhas):
            z.writestr(f"xl/worksheets/sheet{i + 1}.xml", f)
    return buf.getvalue()


def _ref_aba(nome: str) -> str:
    """Nome de aba como referência de fórmula: entre apóstrofos, com apóstrofo dobrado."""
    return "'" + nome.replace("'", "''") + "'"
