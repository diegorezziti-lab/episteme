"""Fontes documentais rastreáveis e conferência textual automática (FIC-003, FIC-004, EVI-002).

Uma ``FonteDocumental`` liga um conteúdo do pesquisador (trecho de fichamento, célula de
matriz, definição de conceito, evidência de argumento) a um ponto do documento: SHA-256 do
arquivo, página física, página editorial COM A ORIGEM da informação, trecho e origem do texto.

Página editorial (INT-005): nunca é presumida.
- ``pesquisador_trecho``: confirmada pelo pesquisador para ESTE trecho;
- ``paginacao_confirmada``: a página física tem uma única página editorial cadastrada;
- ``sem_numero``: página cadastrada como sem numeração;
- ``ambigua``: a página física tem duas ou mais páginas editoriais (ex.: 108–109) e o
  pesquisador ainda não indicou qual; o valor guardado é o intervalo, não uma página;
- ``declarada_arquivo``: rótulo declarado pelo PDF, não conferido;
- ``nao_identificada``.

Conferência automática (sem IA), do mais estrito ao mais tolerante:
1. ``localizada``: o trecho aparece literalmente (espaços colapsados) no texto EXTRAÍDO da página;
2. ``localizada_normalizada``: só aparece no texto normalizado (ligaduras, hífen de fim de linha...);
3. ``ambigua``: só aparece ignorando maiúsculas, acentos, pontuação, espaços ou hifenização,
   ou atravessa a quebra de página, ou aparece em outra página que não a informada;
4. ``ocr``: a página é de OCR; o detalhe informa se o trecho foi encontrado no texto reconhecido;
5. ``nao_localizada``.
Localizar não é garantia: a conferência HUMANA do original continua necessária e é
registrada à parte (``conferido_em``).
"""

from __future__ import annotations

import re
import unicodedata

from sqlalchemy import select
from sqlalchemy.orm import Session

from episteme.modelos import Destaque, Documento, FonteDocumental, Pagina, PaginaEditorial, agora
from episteme.servicos import abnt
from episteme.servicos.erros import ErroEpisteme, NaoEncontrado

ORIGENS_EDITORIAL = (
    "pesquisador_trecho", "paginacao_confirmada", "sem_numero", "ambigua", "declarada_arquivo", "nao_identificada",
)
_ESPACOS = re.compile(r"\s+")
OCR_NAO_ENCONTRADO = "o trecho NÃO foi encontrado no texto reconhecido"


def colapsar(t: str) -> str:
    return _ESPACOS.sub(" ", (t or "").replace("\ufffe", "-\n")).strip()


def dobrar_estrito(t: str) -> str:
    """Só letras e algarismos, sem acentos e em minúsculas (ignora pontuação, espaços e hífens)."""
    d = unicodedata.normalize("NFD", (t or "").casefold())
    return "".join(c for c in d if c.isalnum() and unicodedata.category(c) != "Mn")


def editorial_da_pagina(s: Session, did: str, fisica: int | None) -> tuple[str | None, str]:
    if fisica is None:
        return None, "nao_identificada"
    reg = s.scalar(select(PaginaEditorial).where(PaginaEditorial.documento_id == did, PaginaEditorial.pagina_fisica == fisica))
    if reg is not None:
        if reg.sem_numero:
            return None, "sem_numero"
        if reg.fim:
            return f"{reg.inicio}–{reg.fim}", "ambigua"
        return reg.inicio, "paginacao_confirmada"
    rotulo = s.scalar(select(Pagina.rotulo).where(Pagina.documento_id == did, Pagina.numero == fisica))
    if rotulo:
        return rotulo, "declarada_arquivo"
    return None, "nao_identificada"


def criar_fonte(
    s: Session,
    documento_id: str | None,
    pagina: int | None,
    trecho: str,
    pagina_editorial: str | None = None,
    destaque_id: str | None = None,
    origem_texto: str | None = None,
) -> FonteDocumental:
    doc = None
    if destaque_id:
        h = s.get(Destaque, destaque_id)
        if h is None:
            raise NaoEncontrado("Destaque não encontrado.")
        documento_id = h.documento_id
        pagina = h.pagina
        trecho = trecho or h.trecho
        if not pagina_editorial and h.pagina_editorial_inicio:
            pagina_editorial = h.pagina_editorial_inicio + (f"–{h.pagina_editorial_fim}" if h.pagina_editorial_fim else "")
    if documento_id:
        doc = s.get(Documento, documento_id)
        if doc is None:
            raise NaoEncontrado("Documento não encontrado.")
        total = doc.arquivo.num_paginas if doc.arquivo else None
        if pagina is not None and (pagina < 1 or (total and pagina > total)):
            raise ErroEpisteme("Página física inexistente no documento.")
    elif pagina is not None:
        raise ErroEpisteme("Informe o documento da página.")
    if pagina_editorial:
        pagina_editorial = pagina_editorial.strip()[:40]
        origem_ed = "pesquisador_trecho"
    elif doc is not None:
        pagina_editorial, origem_ed = editorial_da_pagina(s, doc.id, pagina)
    else:
        origem_ed = "nao_identificada"
    if origem_texto is None:
        origem_texto = "manual"
        if doc is not None and pagina is not None:
            o = s.scalar(select(Pagina.origem).where(Pagina.documento_id == doc.id, Pagina.numero == pagina))
            origem_texto = "ocr" if o == "ocr" else "camada_texto"
    f = FonteDocumental(
        documento_id=doc.id if doc else None,
        arquivo_sha256=doc.arquivo_sha256 if doc else None,
        pagina=pagina,
        pagina_editorial=pagina_editorial,
        pagina_editorial_origem=origem_ed,
        trecho=(trecho or "").strip(),
        origem_texto=origem_texto,
        destaque_id=destaque_id,
    )
    s.add(f)
    s.flush()
    verificar(s, f)
    return f


def confirmar_editorial(s: Session, f: FonteDocumental, pagina_editorial: str | None) -> None:
    if pagina_editorial and pagina_editorial.strip():
        f.pagina_editorial, f.pagina_editorial_origem = pagina_editorial.strip()[:40], "pesquisador_trecho"
    elif f.documento_id:
        f.pagina_editorial, f.pagina_editorial_origem = editorial_da_pagina(s, f.documento_id, f.pagina)
    else:
        f.pagina_editorial, f.pagina_editorial_origem = None, "nao_identificada"


def _nivel(trecho: str, bruto: str, normalizado: str) -> str | None:
    t = colapsar(trecho)
    if t and t in colapsar(bruto):
        return "literal"
    if t and t in colapsar(normalizado):
        return "normalizado"
    d = dobrar_estrito(trecho)
    if d and (d in dobrar_estrito(normalizado) or d in dobrar_estrito(bruto)):
        return "tolerante"
    return None


def verificar(s: Session, f: FonteDocumental) -> FonteDocumental:
    f.verificado_em = agora()
    if not f.trecho.strip():
        f.verificacao, f.verificacao_detalhe = "nao_verificada", "Sem trecho do documento para conferir."
        return f
    if not f.documento_id or f.pagina is None:
        f.verificacao, f.verificacao_detalhe = "nao_verificada", "Sem documento e página para conferir."
        return f
    doc = s.get(Documento, f.documento_id)
    if doc is None or doc.arquivo_sha256 != f.arquivo_sha256:
        f.verificacao = "nao_verificada"
        f.verificacao_detalhe = "O arquivo do documento não é mais o mesmo do momento do registro."
        return f
    paginas = {
        p.numero: p for p in s.execute(
            select(Pagina).where(Pagina.documento_id == f.documento_id, Pagina.numero.in_([f.pagina, f.pagina + 1]))
        ).scalars()
    }
    pg = paginas.get(f.pagina)
    if pg is None:
        f.verificacao, f.verificacao_detalhe = "nao_verificada", "A página ainda não foi indexada; conferência impossível."
        return f
    if pg.origem != "ocr" and (pg.estado == "sem_texto" or not (pg.texto or "").strip()):
        # Sem camada de texto (ex.: livro digitalizado): a conferência automática não se aplica; a
        # conferência humana do original é a alternativa legítima (sem justificativa).
        f.verificacao = "nao_verificada"
        f.verificacao_detalhe = "A página não tem camada de texto; a conferência automática é impossível. Confira no original."
        return f
    nivel = _nivel(f.trecho, pg.texto_extraido or "", pg.texto)
    if pg.origem == "ocr":
        f.verificacao = "ocr"
        f.verificacao_detalhe = (
            "Página reconhecida por OCR: " + ("o trecho foi encontrado no texto reconhecido" if nivel else
            OCR_NAO_ENCONTRADO) + ". O OCR pode conter erros: confira no original."
        )
        return f
    if nivel == "literal":
        f.verificacao, f.verificacao_detalhe = "localizada", "Encontrado literalmente no texto extraído da página."
        return f
    if nivel == "normalizado":
        f.verificacao = "localizada_normalizada"
        f.verificacao_detalhe = (
            "Encontrado só no texto normalizado (ligaduras, espaços especiais ou hífen de fim de linha). "
            "Confira a forma literal no original."
        )
        return f
    if nivel == "tolerante":
        f.verificacao = "ambigua"
        f.verificacao_detalhe = (
            "Encontrado só ignorando maiúsculas/minúsculas, acentos, pontuação, espaços ou hifenização. "
            "A transcrição pode diferir do original."
        )
        return f
    seguinte = paginas.get(f.pagina + 1)
    if seguinte is not None and _nivel(
        f.trecho, (pg.texto_extraido or "") + "\n" + (seguinte.texto_extraido or ""), pg.texto + "\n" + seguinte.texto
    ):
        f.verificacao = "ambigua"
        f.verificacao_detalhe = f"O trecho atravessa a quebra entre as páginas físicas {f.pagina} e {f.pagina + 1}."
        return f
    d = dobrar_estrito(f.trecho)
    outras = [
        n for n, txt in s.execute(
            select(Pagina.numero, Pagina.texto).where(Pagina.documento_id == f.documento_id, Pagina.numero != f.pagina)
        ).all() if d and d in dobrar_estrito(txt)
    ]
    if outras:
        f.verificacao = "ambigua"
        lista = ", ".join(str(n) for n in outras[:10])
        f.verificacao_detalhe = f"Não encontrado na página {f.pagina}, mas encontrado na(s) página(s) física(s) {lista}."
        return f
    f.verificacao = "nao_localizada"
    f.verificacao_detalhe = (
        "Não encontrado no texto da página nem do documento. Pode ser transcrição diferente, texto em imagem "
        "ou ordem de leitura do PDF (colunas). Confira no original."
    )
    return f


# ----------------------------------------------------------------------------------------
# Integridade das citações diretas (006-A, decisão E45)
# ----------------------------------------------------------------------------------------
def divergente(f: FonteDocumental) -> bool:
    """A conferência automática contradiz (ou não sustenta) o trecho: localização ambígua, não
    localizada ou OCR sem o trecho. Aceitar o trecho como fiel exige justificativa do pesquisador."""
    if f.verificacao in ("ambigua", "nao_localizada"):
        return True
    return f.verificacao == "ocr" and OCR_NAO_ENCONTRADO in (f.verificacao_detalhe or "")


def integridade(f: FonteDocumental | None, citacao_direta: bool) -> dict:
    """Situação de um conteúdo como citação acadêmica.

    - ``nao_se_aplica``: paráfrase, síntese, interpretação etc. Não há teste literal.
    - ``valida``: citação direta localizada literalmente no texto da página (decisão do PO), ou
      conferida pelo pesquisador no original (com justificativa quando a automática diverge).
    - ``bloqueada``: citação direta sem fonte, não localizada/ambígua sem conferência humana,
      conferência humana sem a justificativa exigida, ou marcada pelo pesquisador como divergente.
    As pendências da CHAMADA (página editorial, metadados) não bloqueiam: aparecem marcadas.
    """
    if not citacao_direta:
        return {"estado": "nao_se_aplica", "motivos": [], "exige_justificativa": False}
    motivos: list[str] = []
    if f is None or not f.documento_id or not (f.trecho or "").strip():
        motivos.append("citação direta sem documento, página e trecho de origem")
        return {"estado": "bloqueada", "motivos": motivos, "exige_justificativa": False}
    exige = divergente(f)
    if f.conferencia_resultado == "diverge":
        motivos.append("o pesquisador registrou que o trecho NÃO confere com o original")
    elif f.conferido_em is not None:
        if exige and not (f.conferencia_justificativa or "").strip():
            motivos.append("a conferência automática diverge da conferência humana e falta a justificativa")
    elif f.verificacao != "localizada":
        rotulo = {
            "localizada_normalizada": "localizada só após normalização",
            "ambigua": "correspondência ambígua",
            "ocr": "texto de OCR",
            "nao_localizada": "não localizada no texto do documento",
            "nao_verificada": "não verificada automaticamente",
        }.get(f.verificacao, f.verificacao)
        motivos.append(f"conferência automática: {rotulo}; falta a conferência do pesquisador no original")
    return {"estado": "bloqueada" if motivos else "valida", "motivos": motivos, "exige_justificativa": exige}


ROTULOS_ORIGEM_TEXTO = {"camada_texto": "Camada de texto do PDF", "normalizado": "Texto normalizado pelo Episteme",
                        "ocr": "OCR local", "manual": "Digitado pelo pesquisador"}
VERIFICADA_AUTOMATICA = "Verificada automaticamente (localização literal)"
CONFERIDA_PESQUISADOR = "Conferida no original pelo pesquisador"
VERIFICACAO_PENDENTE = "Verificação pendente"


def estado_verificacao(fo: dict | None, integ: dict) -> str:
    """008 (§4): estado de verificação em linguagem do pesquisador, a partir da saída de ``fonte_saida``
    e de ``integridade``. Não muda a regra (E45): localização literal vale sem conferência humana."""
    if integ.get("estado") == "nao_se_aplica":
        return "Não se aplica (fonte sem trecho transcrito)"
    if fo and fo.get("conferencia_resultado") == "diverge":
        return "Divergente: o pesquisador registrou que o trecho não confere com o original"
    if integ.get("estado") == "valida":
        return CONFERIDA_PESQUISADOR if fo and fo.get("conferido_em") else VERIFICADA_AUTOMATICA
    return VERIFICACAO_PENDENTE + (" — " + "; ".join(integ.get("motivos") or []) if integ.get("motivos") else "")


def registrar_conferencia(
    f: FonteDocumental, conferida: bool, nota: str | None, resultado: str | None = None, justificativa: str | None = None,
) -> None:
    """Conferência HUMANA do original, separada da automática.

    ``conferida=False`` desfaz a conferência. ``resultado`` = ``confere`` (padrão) ou ``diverge``.
    Aceitar como fiel um trecho que a conferência automática não sustenta exige justificativa."""
    f.conferencia_nota = (nota or "").strip() or None
    if not conferida:
        f.conferido_em = None
        f.conferencia_resultado = None
        f.conferencia_justificativa = None
        f.conferencia_verificacao = None
        return
    resultado = resultado or "confere"
    just = (justificativa or "").strip() or None
    if resultado == "confere" and divergente(f) and not just:
        raise ErroEpisteme(
            "A conferência automática não sustenta este trecho. Para registrá-lo como conferido no original, "
            "escreva a justificativa (por exemplo: página digitalizada sem texto, OCR com erros, ordem de colunas)."
        )
    f.conferido_em = agora()
    f.conferencia_resultado = resultado
    f.conferencia_justificativa = just
    f.conferencia_verificacao = f.verificacao


def invalidar_conferencia(f: FonteDocumental) -> bool:
    """Trecho, documento ou localização mudaram: a conferência humana anterior deixa de valer."""
    havia = f.conferido_em is not None or f.conferencia_resultado is not None
    f.conferido_em = None
    f.conferencia_resultado = None
    f.conferencia_justificativa = None
    f.conferencia_verificacao = None
    return havia


def instantaneo_fonte(f: FonteDocumental) -> dict:
    return {c: (v.isoformat() if hasattr(v, "isoformat") else v) for c, v in (
        (c, getattr(f, c)) for c in (
            "documento_id", "arquivo_sha256", "pagina", "pagina_editorial", "pagina_editorial_origem", "trecho",
            "origem_texto", "verificacao", "verificacao_detalhe", "conferido_em", "conferencia_resultado",
            "conferencia_justificativa", "conferencia_nota", "versao", "formato_citacao",
        ))}


def alterar_fonte(
    s: Session, f: FonteDocumental, *, documento_id: str | None = None, pagina: int | None = None,
    trecho: str | None = None, pagina_editorial: str | None = None, editorial_informada: bool = False,
    motivo: str = "fonte alterada",
) -> bool:
    """Altera trecho, documento ou localização com versão registrada; refaz a conferência
    automática e invalida a humana. Devolve True se algo mudou. Cópias reaproveitadas desta
    fonte NÃO mudam (cada uso tem a sua fonte; ver ``origem_fonte_id``)."""
    from episteme.modelos import RegistroVersao  # noqa: PLC0415

    antes = instantaneo_fonte(f)
    novo_doc = documento_id if documento_id is not None else f.documento_id
    nova_pag = pagina if pagina is not None else f.pagina
    novo_trecho = (trecho.strip() if trecho is not None else f.trecho)
    mudou_local = novo_doc != f.documento_id or nova_pag != f.pagina
    mudou_trecho = novo_trecho != f.trecho
    nova_ed = (pagina_editorial or "").strip()[:40] or None
    do_trecho = f.pagina_editorial_origem == "pesquisador_trecho"
    mudou_ed = editorial_informada and (
        (nova_ed is not None and (nova_ed != f.pagina_editorial or not do_trecho)) or (nova_ed is None and do_trecho))
    if not (mudou_local or mudou_trecho or mudou_ed):
        return False
    if mudou_local:
        doc = s.get(Documento, novo_doc) if novo_doc else None
        if novo_doc and doc is None:
            raise NaoEncontrado("Documento não encontrado.")
        total = doc.arquivo.num_paginas if doc and doc.arquivo else None
        if nova_pag is not None and (nova_pag < 1 or (total and nova_pag > total)):
            raise ErroEpisteme("Página física inexistente no documento.")
        f.documento_id = novo_doc
        f.arquivo_sha256 = doc.arquivo_sha256 if doc else None
        f.pagina = nova_pag
        if doc is not None and nova_pag is not None:
            o = s.scalar(select(Pagina.origem).where(Pagina.documento_id == doc.id, Pagina.numero == nova_pag))
            f.origem_texto = "ocr" if o == "ocr" else "camada_texto"
        if not editorial_informada:
            confirmar_editorial(s, f, None)
    if mudou_trecho:
        f.trecho = novo_trecho
    if editorial_informada:
        confirmar_editorial(s, f, nova_ed)
    s.add(RegistroVersao(entidade="fonte", entidade_id=f.id, versao=f.versao or 1, dados=antes, motivo=motivo))
    f.versao = (f.versao or 1) + 1
    invalidar_conferencia(f)
    verificar(s, f)
    return True



def registrar_formato(s: Session, f: FonteDocumental, formato: str | None) -> None:
    """Decisão do pesquisador sobre curta/longa (E80), com versão registrada. Não altera trecho nem
    localização, por isso não invalida a conferência."""
    from episteme.modelos import RegistroVersao  # noqa: PLC0415

    s.add(RegistroVersao(entidade="fonte", entidade_id=f.id, versao=f.versao or 1, dados=instantaneo_fonte(f),
                         motivo=f"formato da citação: {formato or 'critério automático'}"))
    f.versao = (f.versao or 1) + 1
    f.formato_citacao = formato


def fonte_saida(f: FonteDocumental | None, titulos: dict[str, str] | None = None) -> dict | None:
    if f is None:
        return None
    return {
        "id": f.id,
        "documento_id": f.documento_id,
        "documento_titulo": (titulos or {}).get(f.documento_id or ""),
        "arquivo_sha256": f.arquivo_sha256,
        "pagina": f.pagina,
        "pagina_editorial": f.pagina_editorial,
        "pagina_editorial_origem": f.pagina_editorial_origem,
        "trecho": f.trecho,
        "origem_texto": f.origem_texto,
        "destaque_id": f.destaque_id,
        "verificacao": f.verificacao,
        "verificacao_detalhe": f.verificacao_detalhe,
        "verificado_em": f.verificado_em,
        "conferido_em": f.conferido_em,
        "conferencia_nota": f.conferencia_nota,
        "conferencia_resultado": f.conferencia_resultado,
        "conferencia_justificativa": f.conferencia_justificativa,
        "conferencia_verificacao": f.conferencia_verificacao,
        "divergente": divergente(f),
        "versao": f.versao or 1,
        "origem_fonte_id": f.origem_fonte_id,
        "formato_citacao": f.formato_citacao,
        "formato": abnt.formato_citacao(f.trecho, f.formato_citacao),
    }


def copiar_fonte(s: Session, f: FonteDocumental | None) -> FonteDocumental | None:
    """Cópia independente (reutilização em outro projeto ou módulo), com a origem registrada em
    ``origem_fonte_id``: editar a cópia não altera a original, e vice-versa. A conferência humana
    acompanha a cópia porque se refere ao mesmo arquivo (SHA-256), página e trecho."""
    if f is None:
        return None
    n = FonteDocumental(**{c: getattr(f, c) for c in (
        "documento_id", "arquivo_sha256", "pagina", "pagina_editorial", "pagina_editorial_origem", "trecho",
        "origem_texto", "destaque_id", "verificacao", "verificacao_detalhe", "verificado_em", "conferido_em",
        "conferencia_nota", "conferencia_resultado", "conferencia_justificativa", "conferencia_verificacao", "formato_citacao",
    )})
    n.origem_fonte_id = f.id
    n.versao = 1
    s.add(n)
    s.flush()
    return n
