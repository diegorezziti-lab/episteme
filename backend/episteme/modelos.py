"""Modelo de dados do Incremento A.

Princípios:
- IDs estáveis (UUID em texto); datas em UTC (ISO-8601).
- O arquivo original é identificado pelo SHA-256 e nunca é alterado.
- Metadados são versionados: cada edição cria uma nova linha.
- Campo ausente fica NULL; nada é presumido.

Tabelas de incrementos posteriores (páginas, destaques, consultas, evidências,
verificações, matrizes) serão criadas por migrações próprias quando usadas.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def agora() -> datetime:
    return datetime.now(UTC)


def novo_id() -> str:
    return str(uuid.uuid4())


class Base(DeclarativeBase):
    pass


TIPOS_PROJETO = (
    "mestrado_profissional",
    "mestrado_academico",
    "doutorado",
    "artigo",
    "revisao",
    "pesquisa_institucional",
    "relatorio",
    "livre",
)

TIPOS_DOCUMENTO = (
    "artigo",
    "livro",
    "capitulo",
    "tese_dissertacao",
    "norma",
    "relatorio",
    "documento_institucional",
    "outro",
)


class Projeto(Base):
    __tablename__ = "projeto"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=novo_id)
    titulo: Mapped[str] = mapped_column(String(300))
    tipo: Mapped[str] = mapped_column(String(40), default="livre")
    descricao: Mapped[str | None] = mapped_column(Text, nullable=True)
    arquivado: Mapped[bool] = mapped_column(Boolean, default=False)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora)
    atualizado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora, onupdate=agora)

    notas: Mapped[list[NotaProjeto]] = relationship(
        back_populates="projeto", cascade="all, delete-orphan", passive_deletes=True
    )


class NotaProjeto(Base):
    __tablename__ = "nota_projeto"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=novo_id)
    projeto_id: Mapped[str] = mapped_column(ForeignKey("projeto.id", ondelete="CASCADE"), index=True)
    titulo: Mapped[str] = mapped_column(String(300))
    corpo: Mapped[str] = mapped_column(Text, default="")
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora)
    atualizado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora, onupdate=agora)

    projeto: Mapped[Projeto] = relationship(back_populates="notas")


class ArquivoOriginal(Base):
    __tablename__ = "arquivo_original"

    sha256: Mapped[str] = mapped_column(String(64), primary_key=True)
    tamanho: Mapped[int] = mapped_column(Integer)
    tipo_mime: Mapped[str] = mapped_column(String(100))
    nome_original: Mapped[str] = mapped_column(String(500))
    caminho_relativo: Mapped[str] = mapped_column(String(500))
    num_paginas: Mapped[int | None] = mapped_column(Integer, nullable=True)
    importado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora)


class Documento(Base):
    __tablename__ = "documento"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=novo_id)
    arquivo_sha256: Mapped[str | None] = mapped_column(
        ForeignKey("arquivo_original.sha256", ondelete="RESTRICT"), unique=True, nullable=True
    )
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora)

    arquivo: Mapped[ArquivoOriginal | None] = relationship()
    metadados: Mapped[list[MetadadoDocumento]] = relationship(
        back_populates="documento",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="MetadadoDocumento.versao",
    )


CAMPOS_METADADO = (
    "titulo",
    "autores",
    "ano",
    "tipo_documento",
    "edicao",
    "idioma",
    "doi",
    "isbn",
    "periodico",
    "volume",
    "numero",
    "paginas",
    "editora",
    "local_publicacao",
    "url",
    "emissor",
    "numero_norma",
    "data_publicacao",
    "vigencia",
    "observacoes",
)


class MetadadoDocumento(Base):
    __tablename__ = "metadado_documento"
    __table_args__ = (UniqueConstraint("documento_id", "versao"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=novo_id)
    documento_id: Mapped[str] = mapped_column(ForeignKey("documento.id", ondelete="CASCADE"), index=True)
    versao: Mapped[int] = mapped_column(Integer)
    origem: Mapped[str] = mapped_column(String(20), default="manual")  # manual | importacao
    editado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora)

    titulo: Mapped[str | None] = mapped_column(Text, nullable=True)
    autores: Mapped[list | None] = mapped_column(JSON, nullable=True)  # lista de "Sobrenome, Nome"
    ano: Mapped[str | None] = mapped_column(String(20), nullable=True)
    tipo_documento: Mapped[str | None] = mapped_column(String(40), nullable=True)
    edicao: Mapped[str | None] = mapped_column(String(50), nullable=True)
    idioma: Mapped[str | None] = mapped_column(String(30), nullable=True)
    doi: Mapped[str | None] = mapped_column(String(200), nullable=True)
    isbn: Mapped[str | None] = mapped_column(String(40), nullable=True)
    periodico: Mapped[str | None] = mapped_column(Text, nullable=True)
    volume: Mapped[str | None] = mapped_column(String(30), nullable=True)
    numero: Mapped[str | None] = mapped_column(String(30), nullable=True)
    paginas: Mapped[str | None] = mapped_column(String(30), nullable=True)
    editora: Mapped[str | None] = mapped_column(Text, nullable=True)
    local_publicacao: Mapped[str | None] = mapped_column(Text, nullable=True)
    url: Mapped[str | None] = mapped_column(Text, nullable=True)
    emissor: Mapped[str | None] = mapped_column(Text, nullable=True)
    numero_norma: Mapped[str | None] = mapped_column(String(100), nullable=True)
    data_publicacao: Mapped[str | None] = mapped_column(String(30), nullable=True)
    vigencia: Mapped[str | None] = mapped_column(Text, nullable=True)
    observacoes: Mapped[str | None] = mapped_column(Text, nullable=True)

    documento: Mapped[Documento] = relationship(back_populates="metadados")


class ProjetoDocumento(Base):
    __tablename__ = "projeto_documento"

    projeto_id: Mapped[str] = mapped_column(ForeignKey("projeto.id", ondelete="CASCADE"), primary_key=True)
    documento_id: Mapped[str] = mapped_column(ForeignKey("documento.id", ondelete="CASCADE"), primary_key=True)
    adicionado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora)


class EventoAuditoria(Base):
    """Registro de operações. Nunca guarda conteúdo de documentos ou notas."""

    __tablename__ = "evento_auditoria"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=novo_id)
    momento: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora, index=True)
    tipo: Mapped[str] = mapped_column(String(60))
    entidade: Mapped[str] = mapped_column(String(60))
    entidade_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    resumo: Mapped[str | None] = mapped_column(String(300), nullable=True)
