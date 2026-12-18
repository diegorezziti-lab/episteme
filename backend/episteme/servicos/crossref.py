"""Consulta pontual ao Crossref por DOI (BIB-008), iniciada explicitamente pelo pesquisador.

- Envia somente o DOI, no caminho da URL ``https://api.crossref.org/works/{doi}``. Nenhum PDF,
  texto, anotação, projeto ou identificação do pesquisador é transmitido (o User-Agent é genérico).
- O resultado vira SUGESTÕES com origem ``crossref``, sujeitas à aprovação humana.
- O registro do DOI descreve a versão registrada da obra, não necessariamente o arquivo importado
  (que pode ser um preprint ou manuscrito). Divergências com os dados do arquivo são sinalizadas.
- Sem conexão, o Episteme continua funcionando; nada é alterado.
"""

from __future__ import annotations

import difflib
import json
import re
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from episteme import __version__
from episteme.modelos import MetadadoSugerido
from episteme.servicos import auditoria, autores
from episteme.servicos.erros import ErroEpisteme
from episteme.servicos.normalizacao import dobrar
from episteme.servicos.sugestoes import metadados_atuais

URL_BASE = "https://api.crossref.org/works/"
RE_DOI_VALIDO = re.compile(r"^10\.\d{4,9}/\S{1,300}$")
TIPOS = {
    "journal-article": "artigo", "book": "livro", "monograph": "livro", "edited-book": "livro",
    "book-chapter": "capitulo", "dissertation": "tese_dissertacao", "report": "relatorio",
}


def _abrir(url: str, timeout: float):  # isolado para os testes substituírem
    req = urllib.request.Request(url, headers={"User-Agent": f"Episteme/{__version__} (consulta pontual por DOI)",
                                               "Accept": "application/json"})
    return urllib.request.urlopen(req, timeout=timeout)  # noqa: S310 - URL fixa https do Crossref


def consultar(doi: str, timeout: float = 15.0) -> dict:
    doi = doi.strip()
    if doi.lower().startswith(("https://doi.org/", "http://doi.org/", "doi:")):
        doi = re.sub(r"^(https?://doi\.org/|doi:)", "", doi, flags=re.IGNORECASE).strip()
    if not RE_DOI_VALIDO.match(doi):
        raise ErroEpisteme("DOI inválido. Use o formato 10.xxxx/yyyy.")
    url = URL_BASE + urllib.parse.quote(doi, safe="/")
    try:
        with _abrir(url, timeout) as r:
            dados = json.loads(r.read(2_000_000).decode("utf-8"))
    except urllib.error.HTTPError as e:
        if e.code == 404:
            raise ErroEpisteme("DOI não encontrado no Crossref. Nada foi alterado.", 404) from e
        raise ErroEpisteme(f"O Crossref respondeu com erro ({e.code}). Nada foi alterado.", 502) from e
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as e:
        raise ErroEpisteme("Não foi possível consultar o Crossref (sem conexão ou serviço indisponível). "
                           "Nada foi alterado; o Episteme continua funcionando sem a consulta.", 502) from e
    msg = dados.get("message") if isinstance(dados, dict) else None
    if not isinstance(msg, dict):
        raise ErroEpisteme("Resposta do Crossref em formato inesperado. Nada foi alterado.", 502)
    return msg


def _data(msg: dict, chave: str) -> tuple[str | None, str | None]:
    partes = ((msg.get(chave) or {}).get("date-parts") or [[None]])[0]
    if not partes or partes[0] is None:
        return None, None
    ano = str(partes[0])
    completa = "-".join(f"{p:02d}" if i else str(p) for i, p in enumerate(partes) if p is not None)
    return ano, completa


def converter(msg: dict) -> list[tuple[str, object, str]]:
    """(campo, valor, campo de origem no Crossref)."""
    out: list[tuple[str, object, str]] = []
    titulo = " ".join(msg.get("title") or []).strip()
    if titulo:
        out.append(("titulo", titulo, "title"))
    autores = []
    for a in msg.get("author") or []:
        fam, giv = (a.get("family") or "").strip(), (a.get("given") or "").strip()
        nome = f"{fam}, {giv}" if fam and giv else (fam or giv or (a.get("name") or "").strip())
        if nome:
            autores.append(nome)
    if autores:
        out.append(("autores", autores, "author"))
    per = " ".join((msg.get("container-title") or [])[:1]).strip()
    if per:
        out.append(("periodico", per, "container-title"))
    for campo, chave in (("volume", "volume"), ("numero", "issue"), ("paginas", "page"), ("editora", "publisher")):
        v = str(msg.get(chave) or "").strip()
        if v:
            out.append((campo, v.replace("-", "–") if campo == "paginas" else v, chave))
    issn = ", ".join(msg.get("ISSN") or [])
    if issn:
        out.append(("issn", issn, "ISSN"))
    for chave in ("published-print", "published-online", "issued"):
        ano, completa = _data(msg, chave)
        if ano:
            out.append(("ano", ano, chave))
            if completa and len(completa) >= 7:
                out.append(("data_publicacao", completa, chave))
            break
    if msg.get("DOI"):
        out.append(("doi", msg["DOI"], "DOI"))
    tipo = TIPOS.get(msg.get("type", ""))
    if tipo:
        out.append(("tipo_documento", tipo, "type"))
    if msg.get("type") == "posted-content" and msg.get("subtype") == "preprint":
        out.append(("versao_documental", "preprint", "type/subtype"))
    return out


def _parecidos(a: str, b: str) -> bool:
    na = re.sub(r"[^\w ]", "", dobrar(a))
    nb = re.sub(r"[^\w ]", "", dobrar(b))
    return difflib.SequenceMatcher(None, na, nb).ratio() >= 0.85


def gerar_sugestoes(s: Session, documento_id: str, doi: str, msg: dict) -> dict:
    """Registra os dados do Crossref como sugestões e devolve as divergências encontradas."""
    hoje = datetime.now().strftime("%d/%m/%Y")
    campos = converter(msg)
    atual = metadados_atuais(s, documento_id)
    sugeridos_arquivo = {
        m.campo: json.loads(m.valor)
        for m in s.execute(
            select(MetadadoSugerido).where(MetadadoSugerido.documento_id == documento_id, MetadadoSugerido.origem != "crossref")
        ).scalars()
    }
    divergencias = []
    for campo, valor, _ in campos:
        referencia = (getattr(atual, campo) if atual else None) or sugeridos_arquivo.get(campo)
        if not referencia:
            continue
        if campo == "titulo" and not _parecidos(str(referencia), str(valor)):
            divergencias.append({"campo": campo, "arquivo_ou_aprovado": referencia, "crossref": valor})
        elif campo == "ano" and str(referencia).strip() != str(valor):
            divergencias.append({"campo": campo, "arquivo_ou_aprovado": referencia, "crossref": valor})
        elif campo == "autores" and isinstance(referencia, list):
            # BIB-013: "John M. Violanti" × "Violanti, John M." é só diferença de apresentação
            cmp = autores.comparar_listas(referencia, valor)
            if cmp["classe"] not in ("identica", "apresentacao"):
                divergencias.append({"campo": campo, "arquivo_ou_aprovado": referencia, "crossref": valor,
                                     "classe": cmp["classe"], "descricao": cmp["descricao"]})
    existentes = {
        (m.campo, m.valor) for m in s.execute(select(MetadadoSugerido).where(MetadadoSugerido.documento_id == documento_id)).scalars()
    }
    novas = 0
    for campo, valor, chave in campos:
        v = json.dumps(valor, ensure_ascii=False)
        if (campo, v) in existentes:
            continue
        if atual is not None and getattr(atual, campo) == valor:
            continue
        nota = " Atenção: diverge dos dados do arquivo." if any(d["campo"] == campo for d in divergencias) else ""
        s.add(MetadadoSugerido(
            documento_id=documento_id, campo=campo, valor=v, origem="crossref",
            detalhe=f"Crossref (api.crossref.org), consulta pelo DOI {doi} em {hoje}; campo '{chave}'.{nota}"[:300],
        ))
        existentes.add((campo, v))
        novas += 1
    auditoria.registrar(s, "consulta_crossref", "documento", documento_id, f"DOI {doi}; {novas} sugestões")
    s.commit()
    return {"doi": doi, "novas": novas, "divergencias": divergencias, "servico": "api.crossref.org", "data": hoje}
