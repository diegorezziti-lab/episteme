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
    nome_curto: Mapped[str | None] = mapped_column(String(40), nullable=True)  # rev. 0002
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
    "versao_documental",
    "issn",
    "data_disponibilizacao",
    "outros_identificadores",
)
VERSOES_DOCUMENTAIS = ("versao_editorial", "manuscrito_aceito", "manuscrito_autor", "preprint", "outra")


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
    # rev. 0003 (BIB-006/007/008)
    versao_documental: Mapped[str | None] = mapped_column(String(40), nullable=True)
    issn: Mapped[str | None] = mapped_column(String(40), nullable=True)
    data_disponibilizacao: Mapped[str | None] = mapped_column(String(30), nullable=True)
    outros_identificadores: Mapped[str | None] = mapped_column(Text, nullable=True)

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


# ======================================================================
# Revisão 0002 — Incremento B (biblioteca científica)
# ======================================================================

ORIGENS_TEXTO = ("camada_texto", "ocr")  # texto extraído do PDF × reconhecido por OCR
ESTADOS_PAGINA = ("ok", "sem_texto", "problema")
ESTADOS_INDEXACAO = ("pendente", "processando", "concluido", "erro", "cancelado")


class Pagina(Base):
    """Texto EXTRAÍDO de uma página física. Nunca é o original: é derivado e reconstruível.

    ``arquivo_sha256`` identifica a versão exata do arquivo de onde o texto saiu.
    ``numero`` é a página física (1 = primeira página do arquivo); ``rotulo`` é a
    numeração editorial declarada no próprio PDF, quando existe.
    """

    __tablename__ = "pagina"
    __table_args__ = (UniqueConstraint("documento_id", "numero"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    documento_id: Mapped[str] = mapped_column(ForeignKey("documento.id", ondelete="CASCADE"), index=True)
    arquivo_sha256: Mapped[str] = mapped_column(String(64))
    numero: Mapped[int] = mapped_column(Integer)
    rotulo: Mapped[str | None] = mapped_column(String(40), nullable=True)
    texto: Mapped[str] = mapped_column(Text, default="")  # normalizado (busca e leitura)
    texto_extraido: Mapped[str | None] = mapped_column(Text, nullable=True)  # rev. 0003: como o PDFium entregou
    normalizacao: Mapped[str | None] = mapped_column(String(20), nullable=True)  # rev. 0003: versão das regras
    ajustes: Mapped[dict | None] = mapped_column(JSON, nullable=True)  # rev. 0003: contagem por regra
    origem: Mapped[str] = mapped_column(String(20), default="camada_texto")
    estado: Mapped[str] = mapped_column(String(20), default="ok")
    num_caracteres: Mapped[int] = mapped_column(Integer, default=0)
    extrator: Mapped[str] = mapped_column(String(60))
    extraido_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora)


class Indexacao(Base):
    __tablename__ = "indexacao"

    documento_id: Mapped[str] = mapped_column(ForeignKey("documento.id", ondelete="CASCADE"), primary_key=True)
    arquivo_sha256: Mapped[str] = mapped_column(String(64))
    estado: Mapped[str] = mapped_column(String(20), default="pendente")
    total_paginas: Mapped[int | None] = mapped_column(Integer, nullable=True)
    paginas_processadas: Mapped[int] = mapped_column(Integer, default=0)
    paginas_sem_texto: Mapped[int] = mapped_column(Integer, default=0)
    paginas_problema: Mapped[int] = mapped_column(Integer, default=0)
    mensagem: Mapped[str | None] = mapped_column(String(300), nullable=True)
    extrator: Mapped[str | None] = mapped_column(String(60), nullable=True)
    atualizado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora, onupdate=agora)


class MetadadoSugerido(Base):
    """Metadado SUGERIDO por extração automática. Só vira metadado aprovado por decisão humana."""

    __tablename__ = "metadado_sugerido"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=novo_id)
    documento_id: Mapped[str] = mapped_column(ForeignKey("documento.id", ondelete="CASCADE"), index=True)
    campo: Mapped[str] = mapped_column(String(40))
    valor: Mapped[str] = mapped_column(Text)  # JSON
    origem: Mapped[str] = mapped_column(String(40))  # info_pdf | texto_pdf | heuristica_idioma
    detalhe: Mapped[str | None] = mapped_column(String(300), nullable=True)  # ex.: "página 1"
    estado: Mapped[str] = mapped_column(String(20), default="pendente")  # pendente | aceita | rejeitada
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora)
    decidido_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Colecao(Base):
    __tablename__ = "colecao"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=novo_id)
    nome: Mapped[str] = mapped_column(String(120), unique=True)
    pai_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)  # rev. 0003: hierarquia
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora)


class ColecaoDocumento(Base):
    __tablename__ = "colecao_documento"

    colecao_id: Mapped[str] = mapped_column(ForeignKey("colecao.id", ondelete="CASCADE"), primary_key=True)
    documento_id: Mapped[str] = mapped_column(ForeignKey("documento.id", ondelete="CASCADE"), primary_key=True)


class Etiqueta(Base):
    __tablename__ = "etiqueta"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=novo_id)
    nome: Mapped[str] = mapped_column(String(60), unique=True)
    cor: Mapped[str] = mapped_column(String(20), default="bronze")
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora)


class EtiquetaDocumento(Base):
    __tablename__ = "etiqueta_documento"

    etiqueta_id: Mapped[str] = mapped_column(ForeignKey("etiqueta.id", ondelete="CASCADE"), primary_key=True)
    documento_id: Mapped[str] = mapped_column(ForeignKey("documento.id", ondelete="CASCADE"), primary_key=True)


CORES_DESTAQUE = ("amarelo", "verde", "azul", "rosa")


class Destaque(Base):
    """Marcação do pesquisador sobre o PDF. O PDF original não é alterado.

    ``retangulos``: lista de [x, y, largura, altura] normalizados (0–1) em relação à página.
    ``trecho``: texto selecionado, como a camada de texto do PDF o forneceu.
    ``projeto_id`` NULL = biblioteca central (sem projeto ativo).
    """

    __tablename__ = "destaque"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=novo_id)
    projeto_id: Mapped[str | None] = mapped_column(ForeignKey("projeto.id", ondelete="CASCADE"), nullable=True, index=True)
    documento_id: Mapped[str] = mapped_column(ForeignKey("documento.id", ondelete="CASCADE"), index=True)
    arquivo_sha256: Mapped[str] = mapped_column(String(64))
    pagina: Mapped[int] = mapped_column(Integer)
    cor: Mapped[str] = mapped_column(String(20), default="amarelo")
    trecho: Mapped[str] = mapped_column(Text)
    retangulos: Mapped[list] = mapped_column(JSON)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora)
    # rev. 0003: página editorial indicada pelo pesquisador para ESTE destaque (INT-001)
    pagina_editorial_inicio: Mapped[str | None] = mapped_column(String(20), nullable=True)
    pagina_editorial_fim: Mapped[str | None] = mapped_column(String(20), nullable=True)
    # rev. 0003: reutilização explícita de um destaque da biblioteca central (UX-012)
    origem_destaque_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)


class Anotacao(Base):
    """Texto AUTORAL do pesquisador, vinculado a documento e página (e opcionalmente a um destaque)."""

    __tablename__ = "anotacao"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=novo_id)
    projeto_id: Mapped[str | None] = mapped_column(ForeignKey("projeto.id", ondelete="CASCADE"), nullable=True, index=True)
    documento_id: Mapped[str] = mapped_column(ForeignKey("documento.id", ondelete="CASCADE"), index=True)
    destaque_id: Mapped[str | None] = mapped_column(ForeignKey("destaque.id", ondelete="CASCADE"), nullable=True)
    pagina: Mapped[int | None] = mapped_column(Integer, nullable=True)
    texto: Mapped[str] = mapped_column(Text)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora)
    atualizado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora, onupdate=agora)
    origem_anotacao_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)  # rev. 0003


class EstadoLeitura(Base):
    """Última página e zoom por documento (P1)."""

    __tablename__ = "estado_leitura"

    documento_id: Mapped[str] = mapped_column(ForeignKey("documento.id", ondelete="CASCADE"), primary_key=True)
    pagina: Mapped[int] = mapped_column(Integer, default=1)
    zoom: Mapped[str] = mapped_column(String(20), default="largura")
    atualizado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora, onupdate=agora)


ORIGENS_PAGINACAO = ("declarada_arquivo", "pesquisador", "nao_identificada")


class PaginaEditorial(Base):
    """Paginação editorial CADASTRADA pelo pesquisador para uma página física (INT-001).

    ``inicio``/``fim``: rótulos editoriais (ex.: "108" e "109" quando a página física traz duas
    páginas da publicação). ``inicio`` NULL com ``sem_numero`` = página sem paginação editorial
    (capa, preliminares). A ausência de registro significa: usar o rótulo declarado pelo PDF,
    se houver, como informação NÃO conferida; caso contrário, paginação não identificada.
    """

    __tablename__ = "pagina_editorial"
    __table_args__ = (UniqueConstraint("documento_id", "pagina_fisica"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    documento_id: Mapped[str] = mapped_column(ForeignKey("documento.id", ondelete="CASCADE"), index=True)
    pagina_fisica: Mapped[int] = mapped_column(Integer)
    inicio: Mapped[str | None] = mapped_column(String(20), nullable=True)
    fim: Mapped[str | None] = mapped_column(String(20), nullable=True)
    sem_numero: Mapped[bool] = mapped_column(Boolean, default=False)
    atualizado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora, onupdate=agora)


class SignificadoCor(Base):
    """Significado que o pesquisador atribui a cada cor de destaque (UX-011). Não é regra científica."""

    __tablename__ = "significado_cor"

    cor: Mapped[str] = mapped_column(String(20), primary_key=True)
    significado: Mapped[str] = mapped_column(String(120))
