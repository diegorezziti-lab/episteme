"""Exportação para DOCX (Word), XLSX (Excel) e Markdown, sem dependências externas.

Os arquivos são montados diretamente no formato Office Open XML (ZIP + XML), com o mínimo
necessário para abrir no Word e no Excel. O conteúdo é representado como blocos:

- ``("titulo", texto)``, ``("secao", texto)``, ``("subsecao", texto)``;
- ``("paragrafo", segmentos)`` — segmentos ``{"texto", "negrito", "italico"}``;
- ``("citacao", texto)`` — citação direta recuada (ABNT: citação longa, recuo de 4 cm, fonte menor);
- ``("nota", texto)`` — metadado de rastreabilidade (origem, verificação), em fonte menor;
- ``("rotulo", texto)`` — rótulo da natureza do conteúdo (ex.: "Conteúdo autoral do pesquisador").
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
<w:style w:type="paragraph" w:styleId="CitacaoLonga"><w:name w:val="Citação longa (ABNT)"/><w:basedOn w:val="Normal"/><w:pPr><w:ind w:left="2268"/><w:spacing w:line="240" w:lineRule="auto" w:after="120"/></w:pPr><w:rPr><w:sz w:val="20"/></w:rPr></w:style>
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


def docx(blocos: list[tuple], titulo: str = "Episteme") -> bytes:
    corpo: list[str] = []
    for tipo, conteudo in blocos:
        if tipo == "titulo":
            corpo.append(_par([_seg(conteudo)], "Title"))
        elif tipo == "secao":
            corpo.append(_par([_seg(conteudo)], "Heading1"))
        elif tipo == "subsecao":
            corpo.append(_par([_seg(conteudo)], "Heading2"))
        elif tipo == "paragrafo":
            corpo.append(_par(conteudo))
        elif tipo == "citacao":
            corpo.append(_par([_seg(conteudo)], "CitacaoLonga"))
        elif tipo == "nota":
            corpo.append(_par([_seg(conteudo)], "NotaRastreio"))
        elif tipo == "rotulo":
            corpo.append(_par([_seg(f"[{conteudo}]", negrito=True)], "NotaRastreio"))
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


def xlsx(abas: list[tuple[str, list[str], list[list]]], titulo: str = "Episteme") -> bytes:
    """``abas``: [(nome, cabeçalho, linhas)]. Valores numéricos viram números; o resto, texto."""
    usados: set[str] = set()
    nomes = [_nome_aba(n, usados) for n, _, _ in abas]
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
            for i in range(len(abas))
        )
        + "</Types>"
    )
    wb = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets>'
        + "".join(f'<sheet name="{_x(n)}" sheetId="{i + 1}" r:id="rId{i + 1}"/>' for i, n in enumerate(nomes))
        + "</sheets></workbook>"
    )
    wb_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        + "".join(
            f'<Relationship Id="rId{i + 1}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" '
            f'Target="worksheets/sheet{i + 1}.xml"/>'
            for i in range(len(abas))
        )
        + f'<Relationship Id="rId{len(abas) + 1}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
        "</Relationships>"
    )
    estilos = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        '<fonts count="2"><font><sz val="11"/><name val="Calibri"/></font><font><b/><sz val="11"/><name val="Calibri"/></font></fonts>'
        '<fills count="2"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill></fills>'
        '<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>'
        '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
        '<cellXfs count="2"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0" applyAlignment="1"><alignment vertical="top" wrapText="1"/></xf>'
        '<xf numFmtId="0" fontId="1" fillId="0" borderId="0" xfId="0" applyFont="1" applyAlignment="1"><alignment vertical="top" wrapText="1"/></xf></cellXfs>'
        "</styleSheet>"
    )

    def celula(ref: str, v, estilo: int) -> str:
        if isinstance(v, bool) or v is None:
            v = "" if v is None else ("sim" if v else "não")
        if isinstance(v, (int, float)):
            return f'<c r="{ref}" s="{estilo}"><v>{v}</v></c>'
        t = str(v)[:32000]
        return f'<c r="{ref}" s="{estilo}" t="inlineStr"><is><t xml:space="preserve">{_x(t)}</t></is></c>'

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", ct)
        z.writestr("_rels/.rels", _RELS.format(alvo="xl/workbook.xml"))
        z.writestr("xl/workbook.xml", wb)
        z.writestr("xl/_rels/workbook.xml.rels", wb_rels)
        z.writestr("xl/styles.xml", estilos)
        z.writestr("docProps/core.xml", _core(titulo))
        for i, (_, cab, linhas) in enumerate(abas):
            ncol = max([len(cab)] + [len(ln) for ln in linhas]) if (cab or linhas) else 1
            cols = "".join(f'<col min="{c + 1}" max="{c + 1}" width="{40 if c else 30}" customWidth="1"/>' for c in range(ncol))
            rows = [f'<row r="1">{"".join(celula(f"{_coluna(c)}1", v, 1) for c, v in enumerate(cab))}</row>']
            for r, ln in enumerate(linhas, start=2):
                rows.append(f'<row r="{r}">{"".join(celula(f"{_coluna(c)}{r}", v, 0) for c, v in enumerate(ln))}</row>')
            folha = (
                '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
                '<sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews>'
                f"<cols>{cols}</cols><sheetData>{''.join(rows)}</sheetData></worksheet>"
            )
            z.writestr(f"xl/worksheets/sheet{i + 1}.xml", folha)
    return buf.getvalue()
