"""Sugestões de metadados extraídas do próprio arquivo (nenhuma consulta externa).

Toda sugestão registra a ORIGEM (dicionário de informações do PDF, texto de uma página
específica ou heurística de idioma) e fica ``pendente`` até o pesquisador aceitá-la ou rejeitá-la.
Aceitar cria uma NOVA versão dos metadados aprovados; um campo já preenchido só é substituído
com confirmação explícita. Campos que não puderam ser identificados simplesmente não recebem
sugestão: nada é presumido.
"""

from __future__ import annotations

import json
import re
import unicodedata

from sqlalchemy import select
from sqlalchemy.orm import Session

from episteme.modelos import CAMPOS_METADADO, Documento, MetadadoDocumento, MetadadoSugerido, Pagina, agora
from episteme.servicos import auditoria, extracao
from episteme.servicos.erros import ConfirmacaoNecessaria, ErroEpisteme, NaoEncontrado

PAGINAS_ANALISADAS = 3

RE_DOI = re.compile(r"\b(10\.\d{4,9}/[^\s\"<>]+)", re.IGNORECASE)
RE_ISBN = re.compile(r"ISBN(?:-1[03])?\s*:?\s*((?:97[89][\s-]?)?(?:\d[\s-]?){9}[\dXx])")
RE_ANO_DIREITOS = re.compile(r"(?:©|\(c\)|copyright)\s*(?:©\s*)?((?:19|20)\d{2})\b", re.IGNORECASE)

# ---- Cabeçalho bibliográfico (BIB-006/007/008). Sempre linha a linha, com a linha como origem.
_NUM = r"[0-9A-Za-z][0-9A-Za-z\-–/]{0,9}"
_PAG = r"[A-Za-z]?\d+\s*[-–]\s*[A-Za-z]?\d+|e\d{3,7}|\d+"
RE_CITACAO_APA = re.compile(  # Periódico, 12(3), 45–67
    rf"^(?P<periodico>[A-Z][^,\n]{{3,150}}?),\s*(?P<vol>\d{{1,4}})\s*\((?P<num>{_NUM})\)\s*,\s*(?P<pag>{_PAG})\b"
)
RE_CITACAO_VANCOUVER = re.compile(  # Periódico. 2020;12(3):45-67
    rf"^(?P<periodico>[A-Z][^;\n]{{3,150}}?)[.,]?\s+(?P<ano>(?:19|20)\d{{2}})(?:\s+\w{{3,9}}(?:\s+\d{{1,2}})?)?\s*;\s*(?P<vol>\d{{1,4}})\s*(?:\((?P<num>{_NUM})\))?\s*:\s*(?P<pag>{_PAG})\b"
)
RE_CITACAO_VOL = re.compile(  # Periódico, Vol. 12, No. 3, pp. 45-67  |  Revista X, v. 12, n. 3, p. 45-67
    rf"^(?P<periodico>[A-Z][^\n]{{3,150}}?)[,.]?\s+(?:Vol\.?|Volume|v\.)\s*(?P<vol>\d{{1,4}})\s*[,;]?\s*"
    rf"(?:(?:No\.?|Issue|n\.|nº|N\.?º?)\s*(?P<num>{_NUM}))?\s*[,;]?\s*(?:(?:pp?\.)\s*(?P<pag>{_PAG}))?",
    re.IGNORECASE,
)
_DATA = r"\d{1,2}\s+[A-Za-zçÇ]{3,10}\.?\s+\d{4}|[A-Za-z]{3,10}\.?\s+\d{1,2},\s*\d{4}|\d{4}-\d{2}-\d{2}|\d{1,2}/\d{1,2}/\d{4}|[A-Za-z]{3,10}\s+\d{4}"
RE_DATA_PUBLICACAO = re.compile(
    rf"(?P<rotulo>Published online|First published(?: online)?|Version of record online|Published|Publicado em|Publicado|Available online)\s*[:\-]?\s*(?:on\s+)?(?P<data>{_DATA})",
    re.IGNORECASE,
)
RE_DATA_REPOSITORIO = re.compile(
    rf"(?P<rotulo>This version posted|Posted(?: online)?|Deposited(?: on)?|Submitted to arXiv|Depositado em)\s*[:\-]?\s*(?:on\s+)?(?P<data>{_DATA})",
    re.IGNORECASE,
)
RE_DATAS_IGNORADAS = re.compile(r"\b(Received|Accepted|Revised|Recebido|Aceito)\b", re.IGNORECASE)
VERSOES = [
    (re.compile(r"\bversion of record\b", re.IGNORECASE), "versao_editorial"),
    (re.compile(r"\b(author'?s? accepted manuscript|accepted manuscript|AAM)\b"), "manuscrito_aceito"),
    (re.compile(r"\b(HHS Public Access|Author manuscript|NIH-PA Author Manuscript)\b", re.IGNORECASE), "manuscrito_aceito"),
    (re.compile(r"\b(this (article|paper|manuscript) is a preprint|preprint (not|has not been) (peer[- ]reviewed|certified)|medRxiv preprint|bioRxiv preprint|SSRN preprint|PsyArXiv|arXiv:\d{4}\.\d{4,5})", re.IGNORECASE), "preprint"),
    (re.compile(r"\b(submitted manuscript|original manuscript|author'?s? original)\b", re.IGNORECASE), "manuscrito_autor"),
]
RE_ISSN = re.compile(r"\b(?:e-?ISSN|ISSN|Online ISSN|Print ISSN)\s*:?\s*(\d{4}-\d{3}[\dXx])")
RE_PMID = re.compile(r"\bPMID\s*:?\s*(\d{5,9})\b")
RE_PMCID = re.compile(r"\b(PMC\d{5,9})\b")
RE_ARXIV = re.compile(r"\barXiv\s*:\s*(\d{4}\.\d{4,5}(?:v\d+)?)", re.IGNORECASE)
EDITORAS = (
    "Elsevier", "Springer", "Wiley", "Taylor & Francis", "Taylor and Francis", "SAGE", "Oxford University Press",
    "Cambridge University Press", "Emerald", "Frontiers", "MDPI", "BMJ", "American Psychological Association",
    "Routledge", "De Gruyter", "IEEE", "PLOS", "Hogrefe", "Nature", "Lippincott", "Karger", "Thieme", "SciELO",
)
RE_PUBLICADO_POR = re.compile(r"\bPublished by\s+([A-Z][A-Za-z&.,\- ]{2,80}?)(?:\.\s|\.$|,\s+on behalf|$)")

TITULOS_INVALIDOS = re.compile(
    r"^(microsoft (word|powerpoint)|untitled|sem t[ií]tulo|documento\d*|document\d*)\b|\.(docx?|pdf|odt|rtf|tex)$",
    re.IGNORECASE,
)

PALAVRAS_IDIOMA = {
    "português": {"de", "que", "não", "para", "com", "uma", "os", "das", "dos", "como", "mais", "pela", "pelo", "são", "também", "entre", "sobre"},
    "inglês": {"the", "of", "and", "to", "in", "is", "that", "for", "with", "as", "are", "this", "be", "by", "from", "which"},
    "espanhol": {"el", "la", "los", "las", "del", "que", "y", "en", "por", "con", "una", "para", "es", "como", "más", "también"},
}


# ---------------- validação ----------------
def isbn_valido(isbn: str) -> bool:
    d = re.sub(r"[\s-]", "", isbn).upper()
    if len(d) == 10 and re.fullmatch(r"\d{9}[\dX]", d):
        total = sum((10 - i) * (10 if c == "X" else int(c)) for i, c in enumerate(d))
        return total % 11 == 0
    if len(d) == 13 and d.isdigit():
        total = sum(int(c) * (1 if i % 2 == 0 else 3) for i, c in enumerate(d))
        return total % 10 == 0
    return False


def limpar_doi(doi: str) -> str:
    return doi.rstrip(".,;:)]}'\"").strip()


def titulo_plausivel(titulo: str) -> bool:
    t = titulo.strip()
    return len(t) >= 4 and not TITULOS_INVALIDOS.search(t)


def detectar_idioma(texto: str) -> tuple[str | None, str]:
    """Contagem de palavras funcionais. Só sugere com amostra suficiente e margem clara."""
    palavras = re.findall(r"[^\W\d_]+", texto.lower())
    if len(palavras) < 40:
        return None, "amostra insuficiente"
    pontos = {idioma: sum(1 for p in palavras if p in lista) for idioma, lista in PALAVRAS_IDIOMA.items()}
    ordem = sorted(pontos.items(), key=lambda x: -x[1])
    (melhor, a), (_, b) = ordem[0], ordem[1]
    if a < 8 or a < 1.5 * max(b, 1):
        return None, "resultado inconclusivo"
    return melhor, f"{a} palavras funcionais em {len(palavras)} analisadas"


# ---------------- geração ----------------
def _sugestoes_info(info: dict[str, str]) -> list[tuple[str, object, str, str]]:
    out: list[tuple[str, object, str, str]] = []
    titulo = unicodedata.normalize("NFC", info.get("Title", "") or "").strip()
    if titulo and titulo_plausivel(titulo):
        out.append(("titulo", titulo[:2000], "info_pdf", "Dicionário de informações do PDF (campo Title)"))
    autor = unicodedata.normalize("NFC", info.get("Author", "") or "").strip()
    if autor and len(autor) >= 3:
        autores = [a.strip() for a in autor.split(";") if a.strip()]
        out.append(("autores", autores, "info_pdf", "Dicionário de informações do PDF (campo Author), sem reformatação"))
    return out


def _sugestoes_texto(paginas: list[Pagina]) -> list[tuple[str, object, str, str]]:
    out: list[tuple[str, object, str, str]] = []
    vistos: set[tuple[str, str]] = set()
    for pg in paginas:
        if pg.estado == "sem_texto":
            continue
        texto = pg.texto
        local = f"Texto extraído da página {pg.numero}" + (f" (rótulo {pg.rotulo})" if pg.rotulo else "")
        for m in RE_DOI.finditer(texto):
            doi = limpar_doi(m.group(1))
            if ("doi", doi.lower()) not in vistos:
                vistos.add(("doi", doi.lower()))
                out.append(("doi", doi, "texto_pdf", local))
        for m in RE_ISBN.finditer(texto):
            isbn = re.sub(r"\s", "", m.group(1))
            if isbn_valido(isbn) and ("isbn", isbn) not in vistos:
                vistos.add(("isbn", isbn))
                out.append(("isbn", isbn, "texto_pdf", local + "; dígito verificador conferido"))
        for m in RE_ANO_DIREITOS.finditer(texto):
            ano = m.group(1)
            if ("ano", ano) not in vistos:
                vistos.add(("ano", ano))
                out.append(("ano", ano, "texto_pdf", local + " (ano junto a ©/copyright; confira se é o ano da publicação)"))
    out += _sugestoes_cabecalho(paginas)
    amostra = "\n".join(p.texto for p in paginas if p.estado == "ok")
    idioma, detalhe = detectar_idioma(amostra)
    if idioma:
        out.append(("idioma", idioma, "heuristica_idioma", f"Páginas 1–{len(paginas)}: {detalhe}"))
    return out


def issn_valido(issn: str) -> bool:
    d = issn.replace("-", "").upper()
    if not re.fullmatch(r"\d{7}[\dX]", d):
        return False
    total = sum(int(c) * (8 - i) for i, c in enumerate(d[:7]))
    verif = (11 - total % 11) % 11
    return d[7] == ("X" if verif == 10 else str(verif))


def _linha(texto: str, ini: int) -> str:
    a = texto.rfind("\n", 0, ini) + 1
    b = texto.find("\n", ini)
    return texto[a : b if b >= 0 else len(texto)].strip()


def _sugestoes_cabecalho(paginas: list[Pagina]) -> list[tuple[str, object, str, str]]:
    """Periódico, volume, número, páginas, datas rotuladas, versão documental, ISSN, editora e
    outros identificadores, a partir de padrões explícitos do cabeçalho. Só o que está escrito:
    o ano nunca é tirado do DOI, e datas de recebimento/aceite não viram data de publicação."""
    out: list[tuple[str, object, str, str]] = []
    vistos: set[tuple[str, str]] = set()

    def add(campo: str, valor, local: str, linha: str, nota: str = "") -> None:
        chave = (campo, json.dumps(valor, ensure_ascii=False).casefold())
        if chave in vistos or valor in (None, ""):
            return
        vistos.add(chave)
        detalhe = f'{local}, linha: "{linha[:150]}"' + (f" ({nota})" if nota else "")
        out.append((campo, valor, "texto_pdf", detalhe))

    ids: list[str] = []
    for pg in paginas:
        if pg.estado == "sem_texto":
            continue
        texto = pg.texto or ""
        local = f"Página {pg.numero}"
        for linha in texto.split("\n"):
            ln = linha.strip()
            if not ln or len(ln) > 300:
                continue
            for padrao in (RE_CITACAO_APA, RE_CITACAO_VANCOUVER, RE_CITACAO_VOL):
                m = padrao.search(ln)
                if not m:
                    continue
                per = m.group("periodico").strip(" .,;")
                if len(per.split()) > 15 or RE_DOI.search(per):
                    continue
                add("periodico", per, local, ln)
                add("volume", m.group("vol"), local, ln)
                if m.group("num"):
                    add("numero", m.group("num"), local, ln)
                if m.group("pag"):
                    add("paginas", re.sub(r"\s*[-–]\s*", "–", m.group("pag")), local, ln, "paginação editorial do artigo")
                if "ano" in m.groupdict() and m.group("ano"):
                    add("ano", m.group("ano"), local, ln, "ano da referência no cabeçalho")
                break
        for m in RE_DATA_PUBLICACAO.finditer(texto):
            ln = _linha(texto, m.start())
            add("data_publicacao", m.group("data").strip(), local, ln, f"rótulo '{m.group('rotulo')}'")
            ano = re.search(r"(19|20)\d{2}", m.group("data"))
            if ano:
                add("ano", ano.group(0), local, ln, f"ano da data rotulada '{m.group('rotulo')}'")
        for m in RE_DATA_REPOSITORIO.finditer(texto):
            ln = _linha(texto, m.start())
            add("data_disponibilizacao", m.group("data").strip(), local, ln,
                f"rótulo '{m.group('rotulo')}': disponibilização em repositório, não é a data de publicação")
        for padrao, versao in VERSOES:
            m = padrao.search(texto)
            if m:
                add("versao_documental", versao, local, _linha(texto, m.start()), f"expressão '{m.group(0)}'")
        for m in RE_ISSN.finditer(texto):
            if issn_valido(m.group(1)):
                add("issn", m.group(1).upper(), local, _linha(texto, m.start()), "dígito verificador conferido")
        m = RE_PUBLICADO_POR.search(texto)
        if m:
            add("editora", m.group(1).strip(" .,"), local, _linha(texto, m.start()), "expressão 'Published by'")
        else:
            for ed in EDITORAS:
                mm = re.search(rf"©\s*(?:19|20)\d{{2}}[^\n]{{0,40}}\b({re.escape(ed)}[A-Za-z .&]{{0,30}}?)(?:\.|,|$|\s+All)", texto, re.M)
                if mm:
                    add("editora", mm.group(1).strip(" .,"), local, _linha(texto, mm.start()), "nome junto a ©")
                    break
        for rx, rot in ((RE_PMID, "PMID"), (RE_PMCID, "PMCID"), (RE_ARXIV, "arXiv")):
            for m in rx.finditer(texto):
                v = f"{rot} {m.group(1)}"
                if v not in ids:
                    ids.append(v)
    if ids:
        add("outros_identificadores", "; ".join(ids), "Páginas iniciais", "; ".join(ids))
    return out


def gerar(s: Session, cfg, documento_id: str) -> int:
    """Gera sugestões novas para o documento. Não repete sugestões já registradas (qualquer estado)
    nem sugere o valor que já está aprovado."""
    from episteme.servicos.armazenamento import caminho_original  # noqa: PLC0415

    doc = s.get(Documento, documento_id)
    if doc is None or doc.arquivo_sha256 is None:
        return 0
    candidatas: list[tuple[str, object, str, str]] = []
    caminho = caminho_original(cfg, doc.arquivo_sha256)
    if caminho.exists():
        try:
            candidatas += _sugestoes_info(extracao.metadados_info(caminho))
        except Exception:  # noqa: BLE001 - dicionário malformado: sem sugestão
            pass
    paginas = s.execute(
        select(Pagina).where(Pagina.documento_id == documento_id).order_by(Pagina.numero).limit(PAGINAS_ANALISADAS)
    ).scalars().all()
    candidatas += _sugestoes_texto(list(paginas))

    existentes = {
        (m.campo, m.valor) for m in s.execute(select(MetadadoSugerido).where(MetadadoSugerido.documento_id == documento_id)).scalars()
    }
    atual = metadados_atuais(s, documento_id)
    novas = 0
    for campo, valor, origem, detalhe in candidatas:
        v = json.dumps(valor, ensure_ascii=False)
        if (campo, v) in existentes:
            continue
        if atual is not None and _igual(getattr(atual, campo), valor):
            continue
        s.add(MetadadoSugerido(documento_id=documento_id, campo=campo, valor=v, origem=origem, detalhe=detalhe[:300]))
        existentes.add((campo, v))
        novas += 1
    return novas


def _igual(a, b) -> bool:
    if isinstance(a, str) and isinstance(b, str):
        return a.strip().casefold() == b.strip().casefold()
    return a == b


def metadados_atuais(s: Session, did: str) -> MetadadoDocumento | None:
    return s.execute(
        select(MetadadoDocumento)
        .where(MetadadoDocumento.documento_id == did)
        .order_by(MetadadoDocumento.versao.desc())
        .limit(1)
    ).scalar_one_or_none()


# ---------------- decisão do pesquisador ----------------
def decidir(s: Session, sugestao_id: str, aceitar: bool, substituir: bool = False) -> MetadadoSugerido:
    sug = s.get(MetadadoSugerido, sugestao_id)
    if sug is None:
        raise NaoEncontrado("Sugestão não encontrada.")
    if sug.estado != "pendente":
        raise ErroEpisteme("Esta sugestão já foi decidida.")
    if not aceitar:
        sug.estado = "rejeitada"
        sug.decidido_em = agora()
        auditoria.registrar(s, "sugestao_rejeitada", "documento", sug.documento_id, sug.campo)
        s.commit()
        return sug
    if sug.campo not in CAMPOS_METADADO:
        raise ErroEpisteme("Campo de metadado inválido.")
    valor = json.loads(sug.valor)
    atual = metadados_atuais(s, sug.documento_id)
    valor_atual = getattr(atual, sug.campo) if atual else None
    if valor_atual not in (None, "", []) and not _igual(valor_atual, valor) and not substituir:
        raise ConfirmacaoNecessaria(
            "O campo já tem um valor aprovado. Confirme para substituí-lo (o valor anterior fica no histórico)."
        )
    dados = {c: (getattr(atual, c) if atual else None) for c in CAMPOS_METADADO}
    dados[sug.campo] = valor
    versao = (atual.versao + 1) if atual else 1
    s.add(MetadadoDocumento(documento_id=sug.documento_id, versao=versao, origem="sugestao_aceita", **dados))
    sug.estado = "aceita"
    sug.decidido_em = agora()
    auditoria.registrar(s, "sugestao_aceita", "documento", sug.documento_id, f"{sug.campo}; versão {versao}")
    s.commit()
    return sug


def decidir_lote(s: Session, documento_id: str, ids: list[str], aceitar: bool, substituir: bool, simular: bool) -> dict:
    """Aceita (ou rejeita) várias sugestões de uma vez, gerando UMA nova versão dos metadados.

    Antes de gravar, informa os conflitos: campos já aprovados com valor diferente. Sem
    ``substituir``, conflitos impedem a operação (nada é gravado). Duas sugestões para o mesmo
    campo não podem ser aceitas juntas.
    """
    sugs = []
    for sid in dict.fromkeys(ids):
        sug = s.get(MetadadoSugerido, sid)
        if sug is None or sug.documento_id != documento_id:
            raise NaoEncontrado("Sugestão não encontrada neste documento.")
        if sug.estado != "pendente":
            raise ErroEpisteme("Uma das sugestões selecionadas já foi decidida.")
        sugs.append(sug)
    if not sugs:
        raise ErroEpisteme("Selecione ao menos uma sugestão.")
    if not aceitar:
        if not simular:
            for sug in sugs:
                sug.estado, sug.decidido_em = "rejeitada", agora()
            auditoria.registrar(s, "sugestoes_rejeitadas", "documento", documento_id, f"{len(sugs)} sugestões")
            s.commit()
        return {"aplicadas": 0 if simular else len(sugs), "conflitos": [], "versao": None, "simulacao": simular}
    campos = [g.campo for g in sugs]
    repetidos = sorted({c for c in campos if campos.count(c) > 1})
    if repetidos:
        raise ErroEpisteme("Selecione no máximo uma sugestão por campo: " + ", ".join(repetidos) + ".")
    atual = metadados_atuais(s, documento_id)
    conflitos = []
    for sug in sugs:
        if sug.campo not in CAMPOS_METADADO:
            raise ErroEpisteme("Campo de metadado inválido.")
        valor = json.loads(sug.valor)
        va = getattr(atual, sug.campo) if atual else None
        if va not in (None, "", []) and not _igual(va, valor):
            conflitos.append({"sugestao_id": sug.id, "campo": sug.campo, "aprovado": va, "sugerido": valor})
    if simular or (conflitos and not substituir):
        return {"aplicadas": 0, "conflitos": conflitos, "versao": None, "simulacao": True}
    dados = {c: (getattr(atual, c) if atual else None) for c in CAMPOS_METADADO}
    for sug in sugs:
        dados[sug.campo] = json.loads(sug.valor)
    versao = (atual.versao + 1) if atual else 1
    s.add(MetadadoDocumento(documento_id=documento_id, versao=versao, origem="sugestao_aceita", **dados))
    for sug in sugs:
        sug.estado, sug.decidido_em = "aceita", agora()
    auditoria.registrar(
        s, "sugestoes_aceitas", "documento", documento_id, f"{len(sugs)} campos ({', '.join(campos)}); versão {versao}"[:300]
    )
    s.commit()
    return {"aplicadas": len(sugs), "conflitos": conflitos, "versao": versao, "simulacao": False}
