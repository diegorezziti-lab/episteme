"""Importação e armazenamento de originais.

Regras:
- O original é gravado por SHA-256 em ``originais/<2 primeiros>/<hash>.pdf`` e
  marcado como somente leitura. Nunca é modificado.
- Importar o mesmo conteúdo novamente não cria nova cópia física.
- Só aceita PDF verdadeiro (assinatura ``%PDF-`` e abertura bem-sucedida pelo PDFium).
- Nenhum metadado é presumido a partir do arquivo: o usuário preenche.
"""

from __future__ import annotations

import hashlib
import os
import re
import stat
import unicodedata
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO

import pypdfium2 as pdfium
from sqlalchemy import select
from sqlalchemy.orm import Session

from episteme.config import TAMANHO_MAXIMO_PDF, Configuracao
from episteme.modelos import ArquivoOriginal, Documento, Projeto, ProjetoDocumento
from episteme.servicos import auditoria
from episteme.servicos.erros import ErroEpisteme, NaoEncontrado

BLOCO = 1024 * 1024


@dataclass
class ResultadoImportacao:
    nome: str
    status: str  # importado | duplicado | erro
    documento_id: str | None = None
    mensagem: str | None = None
    num_paginas: int | None = None


def nome_seguro(nome: str | None) -> str:
    """Nome para exibição: sem diretórios, sem caracteres de controle, tamanho limitado."""
    nome = (nome or "").replace("\\", "/").split("/")[-1]
    nome = unicodedata.normalize("NFC", nome)
    nome = "".join(c for c in nome if unicodedata.category(c)[0] != "C")
    nome = re.sub(r"\s+", " ", nome).strip()
    return (nome or "documento.pdf")[:255]


def caminho_original(cfg: Configuracao, sha256: str) -> Path:
    return cfg.pasta_originais / sha256[:2] / f"{sha256}.pdf"


def _gravar_temporario(cfg: Configuracao, fluxo: BinaryIO) -> tuple[Path, str, int, bytes]:
    cfg.pasta_temporaria.mkdir(parents=True, exist_ok=True)
    tmp = cfg.pasta_temporaria / f"importacao-{uuid.uuid4().hex}.part"
    h = hashlib.sha256()
    total = 0
    inicio = b""
    try:
        with open(tmp, "wb") as saida:
            while True:
                bloco = fluxo.read(BLOCO)
                if not bloco:
                    break
                if len(inicio) < 1024:
                    inicio += bloco[: 1024 - len(inicio)]
                total += len(bloco)
                if total > TAMANHO_MAXIMO_PDF:
                    raise ErroEpisteme(
                        f"Arquivo maior que o limite de {TAMANHO_MAXIMO_PDF // (1024 * 1024)} MB."
                    )
                h.update(bloco)
                saida.write(bloco)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise
    return tmp, h.hexdigest(), total, inicio


def _contar_paginas(caminho: Path) -> int:
    try:
        pdf = pdfium.PdfDocument(str(caminho))
    except pdfium.PdfiumError as exc:
        texto = str(exc).lower()
        if "password" in texto:
            raise ErroEpisteme("PDF protegido por senha: não é possível importá-lo nesta versão.") from exc
        raise ErroEpisteme("O arquivo não pôde ser lido como PDF (arquivo corrompido ou inválido).") from exc
    try:
        n = len(pdf)
    finally:
        pdf.close()
    if n < 1:
        raise ErroEpisteme("O PDF não contém páginas.")
    return n


def _somente_leitura(caminho: Path) -> None:
    os.chmod(caminho, stat.S_IREAD | stat.S_IRGRP | stat.S_IROTH)


def _permitir_escrita(caminho: Path) -> None:
    os.chmod(caminho, stat.S_IREAD | stat.S_IWRITE)


def importar_pdf(
    cfg: Configuracao,
    sessao: Session,
    nome: str | None,
    fluxo: BinaryIO,
    projeto_id: str | None = None,
) -> ResultadoImportacao:
    nome_exib = nome_seguro(nome)
    if projeto_id is not None and sessao.get(Projeto, projeto_id) is None:
        raise NaoEncontrado("Projeto não encontrado.")
    try:
        tmp, sha, tamanho, inicio = _gravar_temporario(cfg, fluxo)
    except ErroEpisteme as e:
        return ResultadoImportacao(nome_exib, "erro", mensagem=e.mensagem)

    try:
        if tamanho == 0:
            return ResultadoImportacao(nome_exib, "erro", mensagem="Arquivo vazio.")
        if b"%PDF-" not in inicio:
            return ResultadoImportacao(
                nome_exib, "erro", mensagem="O arquivo não é um PDF (assinatura %PDF- ausente)."
            )

        existente = sessao.execute(select(Documento).where(Documento.arquivo_sha256 == sha)).scalar_one_or_none()
        if existente is not None:
            vinculado = _vincular(sessao, projeto_id, existente.id)
            auditoria.registrar(sessao, "documento_duplicado", "documento", existente.id)
            sessao.commit()
            msg = "Arquivo idêntico já existe na biblioteca; nenhuma cópia nova foi criada."
            if vinculado:
                msg += " Vinculado ao projeto."
            return ResultadoImportacao(
                nome_exib, "duplicado", existente.id, msg, existente.arquivo.num_paginas if existente.arquivo else None
            )

        try:
            paginas = _contar_paginas(tmp)
        except ErroEpisteme as e:
            return ResultadoImportacao(nome_exib, "erro", mensagem=e.mensagem)

        destino = caminho_original(cfg, sha)
        destino.parent.mkdir(parents=True, exist_ok=True)
        if destino.exists():
            # Resto de uma operação anterior sem registro: o conteúdo é o mesmo (mesmo hash).
            tmp.unlink()
        else:
            os.replace(tmp, destino)
        _somente_leitura(destino)

        try:
            arquivo = ArquivoOriginal(
                sha256=sha,
                tamanho=tamanho,
                tipo_mime="application/pdf",
                nome_original=nome_exib,
                caminho_relativo=destino.relative_to(cfg.pasta_dados).as_posix(),
                num_paginas=paginas,
            )
            doc = Documento(arquivo_sha256=sha)
            sessao.add(arquivo)
            sessao.add(doc)
            sessao.flush()
            _vincular(sessao, projeto_id, doc.id)
            auditoria.registrar(sessao, "documento_importado", "documento", doc.id, f"{paginas} páginas")
            sessao.commit()
        except Exception:
            sessao.rollback()
            _permitir_escrita(destino)
            destino.unlink(missing_ok=True)
            raise
        return ResultadoImportacao(nome_exib, "importado", doc.id, None, paginas)
    finally:
        tmp.unlink(missing_ok=True)


def _vincular(sessao: Session, projeto_id: str | None, documento_id: str) -> bool:
    if projeto_id is None:
        return False
    if sessao.get(ProjetoDocumento, (projeto_id, documento_id)) is not None:
        return False
    sessao.add(ProjetoDocumento(projeto_id=projeto_id, documento_id=documento_id))
    return True


def excluir_documento(cfg: Configuracao, sessao: Session, documento_id: str, confirmar: bool) -> None:
    from episteme.servicos.erros import ConfirmacaoNecessaria

    doc = sessao.get(Documento, documento_id)
    if doc is None:
        raise NaoEncontrado("Documento não encontrado.")
    vinculos = sessao.execute(
        select(ProjetoDocumento).where(ProjetoDocumento.documento_id == documento_id)
    ).scalars().all()
    if vinculos and not confirmar:
        raise ConfirmacaoNecessaria(
            f"O documento está vinculado a {len(vinculos)} projeto(s). Confirme a exclusão."
        )
    sha = doc.arquivo_sha256
    sessao.delete(doc)
    sessao.flush()
    caminho = None
    if sha is not None:
        ainda_usado = sessao.execute(select(Documento).where(Documento.arquivo_sha256 == sha)).first()
        if ainda_usado is None:
            arq = sessao.get(ArquivoOriginal, sha)
            if arq is not None:
                caminho = cfg.pasta_dados / arq.caminho_relativo
                sessao.delete(arq)
    auditoria.registrar(sessao, "documento_excluido", "documento", documento_id)
    sessao.commit()
    if caminho is not None and caminho.exists():
        _permitir_escrita(caminho)
        caminho.unlink()
