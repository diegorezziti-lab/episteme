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
    amostra = "\n".join(p.texto for p in paginas if p.estado == "ok")
    idioma, detalhe = detectar_idioma(amostra)
    if idioma:
        out.append(("idioma", idioma, "heuristica_idioma", f"Páginas 1–{len(paginas)}: {detalhe}"))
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
