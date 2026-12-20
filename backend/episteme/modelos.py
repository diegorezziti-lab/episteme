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

import hashlib
import uuid
from datetime import UTC, datetime

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    LargeBinary,
    String,
    Text,
    UniqueConstraint,
    event,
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
    "numero_paginas",
    "organizadores",
    "editores",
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
    # rev. 0004 (BIB-016): total de páginas de um LIVRO (≠ ``paginas``, intervalo de artigo/capítulo)
    numero_paginas: Mapped[str | None] = mapped_column(String(20), nullable=True)
    # rev. 0005: responsáveis pela obra (org., ed.), separados dos autores; mesma forma "Sobrenome, Nome"
    organizadores: Mapped[list | None] = mapped_column(JSON, nullable=True)
    editores: Mapped[list | None] = mapped_column(JSON, nullable=True)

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
    # rev. 0004 (INT-006): formas alternativas de hífen sem evidência, uma por linha. Só para
    # recuperação (indexadas no FTS); nunca exibidas como texto do documento. NULL = ainda não calculadas.
    variantes: Mapped[str | None] = mapped_column(Text, nullable=True)
    normalizacao: Mapped[str | None] = mapped_column(String(20), nullable=True)  # rev. 0003: versão das regras
    ajustes: Mapped[dict | None] = mapped_column(JSON, nullable=True)  # rev. 0003: contagem por regra
    origem: Mapped[str] = mapped_column(String(20), default="camada_texto")
    estado: Mapped[str] = mapped_column(String(20), default="ok")
    num_caracteres: Mapped[int] = mapped_column(Integer, default=0)
    extrator: Mapped[str] = mapped_column(String(60))
    extraido_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora)
    # rev. 0008 (006-D): identificação do texto pesquisável (16 hex do SHA-256), mantida a cada alteração
    impressao: Mapped[str | None] = mapped_column(String(16), nullable=True)


def impressao_texto(texto: str | None) -> str:
    return hashlib.sha256((texto or "").encode("utf-8")).hexdigest()[:16]


@event.listens_for(Pagina.texto, "set")
def _pagina_texto_alterado(alvo, valor, _antigo, _iniciador):
    alvo.impressao = impressao_texto(valor)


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
    # rev. 0005: rotação de VISUALIZAÇÃO (0/90/180/270) do documento e por página ({"12": 90}); o PDF não muda
    rotacao: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    rotacoes: Mapped[dict | None] = mapped_column(JSON, nullable=True)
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


# ======================================================================
# Revisão 0004 — v0.3.0 (OCR, fila, fichamentos, matriz de evidências)
# ======================================================================


class Preferencia(Base):
    """Preferências e estados persistentes do programa (ex.: fila de indexação pausada)."""

    __tablename__ = "preferencia"

    chave: Mapped[str] = mapped_column(String(60), primary_key=True)
    valor: Mapped[dict | list | str | int | bool | None] = mapped_column(JSON, nullable=True)
    atualizado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora, onupdate=agora)


ESTADOS_OCR_PAGINA = ("ok", "sem_texto", "falha")


class PaginaOcr(Base):
    """Texto RECONHECIDO por OCR, guardado à parte do texto extraído da camada do PDF (BIB-009).

    Registra ferramenta, versão, idioma e parâmetros. ``confianca_media`` é a média das
    confianças por palavra informadas pela ferramenta (0–100): indicador, não garantia.
    """

    __tablename__ = "pagina_ocr"
    __table_args__ = (UniqueConstraint("documento_id", "numero"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    documento_id: Mapped[str] = mapped_column(ForeignKey("documento.id", ondelete="CASCADE"), index=True)
    numero: Mapped[int] = mapped_column(Integer)
    arquivo_sha256: Mapped[str] = mapped_column(String(64))
    texto: Mapped[str] = mapped_column(Text, default="")
    confianca_media: Mapped[float | None] = mapped_column(Float, nullable=True)
    palavras: Mapped[int] = mapped_column(Integer, default=0)
    ferramenta: Mapped[str] = mapped_column(String(40))
    versao_ferramenta: Mapped[str | None] = mapped_column(String(60), nullable=True)
    idioma: Mapped[str] = mapped_column(String(40))
    parametros: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    estado: Mapped[str] = mapped_column(String(20), default="ok")
    mensagem: Mapped[str | None] = mapped_column(String(300), nullable=True)
    processado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora)


ESTADOS_TAREFA = ("pendente", "processando", "pausada", "concluida", "cancelada", "erro")


class Tarefa(Base):
    """Fila persistente de tarefas longas sob demanda (OCR). Sobrevive ao reinício."""

    __tablename__ = "tarefa"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=novo_id)
    tipo: Mapped[str] = mapped_column(String(20))
    documento_id: Mapped[str] = mapped_column(ForeignKey("documento.id", ondelete="CASCADE"), index=True)
    parametros: Mapped[dict] = mapped_column(JSON)
    estado: Mapped[str] = mapped_column(String(20), default="pendente", index=True)
    total: Mapped[int] = mapped_column(Integer, default=0)
    processadas: Mapped[int] = mapped_column(Integer, default=0)
    falhas: Mapped[int] = mapped_column(Integer, default=0)
    mensagem: Mapped[str | None] = mapped_column(String(300), nullable=True)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora)
    atualizado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora, onupdate=agora)


class MarcadorDocumento(Base):
    """Ajuste LOCAL do sumário (UX-015): renomear/ocultar um marcador do PDF ou criar um manual.
    O PDF não é alterado; ``chave`` identifica o marcador original (posição na árvore)."""

    __tablename__ = "marcador_documento"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=novo_id)
    documento_id: Mapped[str] = mapped_column(ForeignKey("documento.id", ondelete="CASCADE"), index=True)
    chave: Mapped[str | None] = mapped_column(String(120), nullable=True)
    titulo: Mapped[str] = mapped_column(String(300))
    pagina: Mapped[int | None] = mapped_column(Integer, nullable=True)
    oculto: Mapped[bool] = mapped_column(Boolean, default=False)
    manual: Mapped[bool] = mapped_column(Boolean, default=False)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora)


ORIGENS_TEXTO_FONTE = ("camada_texto", "normalizado", "ocr", "manual")
ESTADOS_VERIFICACAO = (
    "nao_verificada", "localizada", "localizada_normalizada", "ambigua", "ocr", "nao_localizada",
)


class FonteDocumental(Base):
    """Vínculo rastreável entre um conteúdo do pesquisador e um ponto do documento (FIC-003, EVI-002).

    Guarda o SHA-256 do arquivo, a página física, a página editorial com a ORIGEM da
    informação, o trecho e a origem do texto. ``verificacao`` é o resultado da conferência
    textual automática (sem IA); ``conferido_em`` registra a conferência HUMANA do original.
    """

    __tablename__ = "fonte_documental"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=novo_id)
    documento_id: Mapped[str | None] = mapped_column(ForeignKey("documento.id", ondelete="SET NULL"), nullable=True, index=True)
    arquivo_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    pagina: Mapped[int | None] = mapped_column(Integer, nullable=True)
    pagina_editorial: Mapped[str | None] = mapped_column(String(40), nullable=True)
    pagina_editorial_origem: Mapped[str] = mapped_column(String(30), default="nao_identificada")
    trecho: Mapped[str] = mapped_column(Text, default="")
    origem_texto: Mapped[str] = mapped_column(String(20), default="camada_texto")
    destaque_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    verificacao: Mapped[str] = mapped_column(String(30), default="nao_verificada")
    verificacao_detalhe: Mapped[str | None] = mapped_column(Text, nullable=True)
    verificado_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    conferido_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    conferencia_nota: Mapped[str | None] = mapped_column(Text, nullable=True)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora)
    # rev. 0005 (006-A): conferência humana explícita e fontes reaproveitáveis com versão
    conferencia_resultado: Mapped[str | None] = mapped_column(String(20), nullable=True)  # confere | diverge
    conferencia_justificativa: Mapped[str | None] = mapped_column(Text, nullable=True)
    conferencia_verificacao: Mapped[str | None] = mapped_column(String(30), nullable=True)
    versao: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    origem_fonte_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    # rev. 0008 (006-D, E80): curta/longa decidida pelo pesquisador; NULL = critério automático
    formato_citacao: Mapped[str | None] = mapped_column(String(10), nullable=True)


class ModeloRegistro(Base):
    """Modelo (template) de fichamento ou de matriz. ``sistema`` = modelo fornecido pelo programa."""

    __tablename__ = "modelo_registro"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=novo_id)
    tipo: Mapped[str] = mapped_column(String(20))  # fichamento | matriz
    chave: Mapped[str | None] = mapped_column(String(40), nullable=True)
    nome: Mapped[str] = mapped_column(String(200))
    descricao: Mapped[str | None] = mapped_column(Text, nullable=True)
    definicao: Mapped[dict] = mapped_column(JSON)
    sistema: Mapped[bool] = mapped_column(Boolean, default=False)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora)


MODALIDADES_FICHAMENTO = ("bibliografico", "conteudo", "citacoes", "critico", "metodologico", "tematico")
TIPOS_TRECHO = ("citacao_direta", "parafrase", "sintese", "interpretacao", "comentario_critico", "hipotese", "questao")
ESTADOS_REVISAO = ("rascunho", "em_revisao", "revisado")


class Fichamento(Base):
    __tablename__ = "fichamento"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=novo_id)
    projeto_id: Mapped[str | None] = mapped_column(ForeignKey("projeto.id", ondelete="CASCADE"), nullable=True, index=True)
    documento_id: Mapped[str | None] = mapped_column(ForeignKey("documento.id", ondelete="SET NULL"), nullable=True, index=True)
    modalidade: Mapped[str] = mapped_column(String(30))
    modelo_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    titulo: Mapped[str] = mapped_column(String(300))
    campos: Mapped[dict] = mapped_column(JSON, default=dict)
    temas: Mapped[list] = mapped_column(JSON, default=list)
    estado_revisao: Mapped[str] = mapped_column(String(20), default="rascunho")
    versao: Mapped[int] = mapped_column(Integer, default=1)
    origem_fichamento_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora)
    atualizado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora, onupdate=agora)


class FichamentoTrecho(Base):
    """Item do fichamento com natureza epistemológica explícita (FIC-002)."""

    __tablename__ = "fichamento_trecho"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=novo_id)
    fichamento_id: Mapped[str] = mapped_column(ForeignKey("fichamento.id", ondelete="CASCADE"), index=True)
    ordem: Mapped[int] = mapped_column(Integer, default=0)
    tipo: Mapped[str] = mapped_column(String(30))
    texto: Mapped[str] = mapped_column(Text, default="")
    fonte_id: Mapped[str | None] = mapped_column(ForeignKey("fonte_documental.id", ondelete="SET NULL"), nullable=True)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora)


class RegistroVersao(Base):
    """Instantâneo de uma versão anterior de fichamento, matriz, conceito ou argumento."""

    __tablename__ = "registro_versao"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    entidade: Mapped[str] = mapped_column(String(30))
    entidade_id: Mapped[str] = mapped_column(String(36), index=True)
    versao: Mapped[int] = mapped_column(Integer)
    dados: Mapped[dict] = mapped_column(JSON)
    motivo: Mapped[str | None] = mapped_column(String(200), nullable=True)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora)


TIPOS_COLUNA = ("texto", "numero", "data", "selecao", "documento", "trecho", "conceito", "estado_revisao")
NATUREZAS_CELULA = ("documental", "autoral", "metadado", "nao_informada")


class Matriz(Base):
    __tablename__ = "matriz"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=novo_id)
    projeto_id: Mapped[str] = mapped_column(ForeignKey("projeto.id", ondelete="CASCADE"), index=True)
    titulo: Mapped[str] = mapped_column(String(300))
    modelo: Mapped[str | None] = mapped_column(String(60), nullable=True)
    descricao: Mapped[str | None] = mapped_column(Text, nullable=True)
    colunas: Mapped[list] = mapped_column(JSON, default=list)
    versao: Mapped[int] = mapped_column(Integer, default=1)
    origem_matriz_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora)
    atualizado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora, onupdate=agora)


class MatrizLinha(Base):
    __tablename__ = "matriz_linha"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=novo_id)
    matriz_id: Mapped[str] = mapped_column(ForeignKey("matriz.id", ondelete="CASCADE"), index=True)
    ordem: Mapped[int] = mapped_column(Integer, default=0)
    documento_id: Mapped[str | None] = mapped_column(ForeignKey("documento.id", ondelete="SET NULL"), nullable=True)
    fichamento_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora)


class MatrizCelula(Base):
    __tablename__ = "matriz_celula"
    __table_args__ = (UniqueConstraint("linha_id", "coluna_id"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=novo_id)
    linha_id: Mapped[str] = mapped_column(ForeignKey("matriz_linha.id", ondelete="CASCADE"), index=True)
    coluna_id: Mapped[str] = mapped_column(String(40))
    valor: Mapped[dict | list | str | int | float | None] = mapped_column(JSON, nullable=True)
    natureza: Mapped[str] = mapped_column(String(20), default="nao_informada")
    observacao: Mapped[str | None] = mapped_column(Text, nullable=True)
    versao: Mapped[int] = mapped_column(Integer, default=1)
    atualizado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora, onupdate=agora)
    # rev. 0005: distingue célula vazia (ainda não trabalhada), não informado pela fonte e não aplicável
    estado_preenchimento: Mapped[str] = mapped_column(String(20), default="preenchida", server_default="preenchida")


ESTADOS_PREENCHIMENTO = ("preenchida", "vazia", "nao_informado", "nao_aplicavel")


class CelulaFonte(Base):
    __tablename__ = "celula_fonte"

    celula_id: Mapped[str] = mapped_column(ForeignKey("matriz_celula.id", ondelete="CASCADE"), primary_key=True)
    fonte_id: Mapped[str] = mapped_column(ForeignKey("fonte_documental.id", ondelete="CASCADE"), primary_key=True)
    nota: Mapped[str | None] = mapped_column(Text, nullable=True)


class Conceito(Base):
    __tablename__ = "conceito"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=novo_id)
    projeto_id: Mapped[str] = mapped_column(ForeignKey("projeto.id", ondelete="CASCADE"), index=True)
    nome: Mapped[str] = mapped_column(String(200))
    observacoes: Mapped[str | None] = mapped_column(Text, nullable=True)
    versao: Mapped[int] = mapped_column(Integer, default=1)
    origem_conceito_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora)
    atualizado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora, onupdate=agora)


class DefinicaoConceito(Base):
    """Uma definição de um conceito, por um autor. Várias convivem; nada é consolidado automaticamente."""

    __tablename__ = "definicao_conceito"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=novo_id)
    conceito_id: Mapped[str] = mapped_column(ForeignKey("conceito.id", ondelete="CASCADE"), index=True)
    texto: Mapped[str] = mapped_column(Text)
    natureza: Mapped[str] = mapped_column(String(30), default="citacao_direta")
    autor: Mapped[str | None] = mapped_column(String(300), nullable=True)
    ano: Mapped[str | None] = mapped_column(String(20), nullable=True)
    referencial: Mapped[str | None] = mapped_column(String(300), nullable=True)
    observacoes: Mapped[str | None] = mapped_column(Text, nullable=True)
    fonte_id: Mapped[str | None] = mapped_column(ForeignKey("fonte_documental.id", ondelete="SET NULL"), nullable=True)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora)


class RelacaoDefinicao(Base):
    __tablename__ = "relacao_definicao"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=novo_id)
    conceito_id: Mapped[str] = mapped_column(ForeignKey("conceito.id", ondelete="CASCADE"), index=True)
    origem_id: Mapped[str] = mapped_column(ForeignKey("definicao_conceito.id", ondelete="CASCADE"))
    destino_id: Mapped[str] = mapped_column(ForeignKey("definicao_conceito.id", ondelete="CASCADE"))
    tipo: Mapped[str] = mapped_column(String(30))  # convergencia | divergencia | complementaridade
    nota: Mapped[str | None] = mapped_column(Text, nullable=True)


RELACOES_EVIDENCIA = ("favoravel", "contraria", "contextual", "limitadora")
TIPOS_NOTA_ARGUMENTO = ("observacao", "interpretacao", "hipotese", "lacuna")


class Argumento(Base):
    __tablename__ = "argumento"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=novo_id)
    projeto_id: Mapped[str] = mapped_column(ForeignKey("projeto.id", ondelete="CASCADE"), index=True)
    enunciado: Mapped[str] = mapped_column(Text)
    observacoes: Mapped[str | None] = mapped_column(Text, nullable=True)
    versao: Mapped[int] = mapped_column(Integer, default=1)
    origem_argumento_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora)
    atualizado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora, onupdate=agora)


class ArgumentoEvidencia(Base):
    __tablename__ = "argumento_evidencia"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=novo_id)
    argumento_id: Mapped[str] = mapped_column(ForeignKey("argumento.id", ondelete="CASCADE"), index=True)
    relacao: Mapped[str] = mapped_column(String(20))
    fonte_id: Mapped[str | None] = mapped_column(ForeignKey("fonte_documental.id", ondelete="SET NULL"), nullable=True)
    nota: Mapped[str | None] = mapped_column(Text, nullable=True)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora)


class ArgumentoNota(Base):
    __tablename__ = "argumento_nota"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=novo_id)
    argumento_id: Mapped[str] = mapped_column(ForeignKey("argumento.id", ondelete="CASCADE"), index=True)
    tipo: Mapped[str] = mapped_column(String(20))
    texto: Mapped[str] = mapped_column(Text)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora)


# ======================================================================
# Revisão 0006 — v0.4.0, etapa 006-B (módulo de Investigação)
# ======================================================================

MODELOS_INVESTIGACAO = ("narrativa", "integrativa", "sistematica", "escopo", "teorica", "documental", "livre")
ESTADOS_INVESTIGACAO = ("planejamento", "busca", "selecao", "analise", "redacao", "concluida", "suspensa")
CLASSES_RESULTADO = ("pendente", "relevante", "nao_relevante", "contextual", "excluido", "aprofundar")
TIPOS_NOTA_INVESTIGACAO = (
    "duvida", "pendencia", "nota_metodologica", "contraponto", "contradicao", "lacuna", "interpretacao_alternativa",
)
TIPOS_VINCULO = (
    "destaque", "anotacao", "fichamento", "fichamento_trecho", "celula", "matriz", "definicao", "conceito",
    "evidencia", "argumento",
)


class Investigacao(Base):
    """Investigação científica dentro de um projeto (006-B). Organiza, não conclui."""

    __tablename__ = "investigacao"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=novo_id)
    projeto_id: Mapped[str] = mapped_column(ForeignKey("projeto.id", ondelete="CASCADE"), index=True)
    titulo: Mapped[str] = mapped_column(String(300))
    modelo: Mapped[str] = mapped_column(String(20), default="livre")
    questao: Mapped[str | None] = mapped_column(Text, nullable=True)
    objetivo: Mapped[str | None] = mapped_column(Text, nullable=True)
    problema: Mapped[str | None] = mapped_column(Text, nullable=True)
    hipoteses: Mapped[str | None] = mapped_column(Text, nullable=True)
    conceitos_centrais: Mapped[list] = mapped_column(JSON, default=list)
    referenciais: Mapped[list] = mapped_column(JSON, default=list)
    observacoes_metodologicas: Mapped[str | None] = mapped_column(Text, nullable=True)
    protocolo: Mapped[dict] = mapped_column(JSON, default=dict)  # campos do modelo (critérios, extração, síntese…)
    estado: Mapped[str] = mapped_column(String(20), default="planejamento")
    arquivada: Mapped[bool] = mapped_column(Boolean, default=False)
    versao: Mapped[int] = mapped_column(Integer, default=1)
    origem_investigacao_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora)
    atualizado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora, onupdate=agora)


class EstrategiaBusca(Base):
    """Planejamento de uma estratégia: listas de termos (registro do pesquisador) e a expressão
    booleana que de fato é executada. Termos cadastrados não são expandidos automaticamente."""

    __tablename__ = "estrategia_busca"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=novo_id)
    investigacao_id: Mapped[str] = mapped_column(ForeignKey("investigacao.id", ondelete="CASCADE"), index=True)
    nome: Mapped[str] = mapped_column(String(200))
    expressao: Mapped[str] = mapped_column(Text, default="")
    termos: Mapped[dict] = mapped_column(JSON, default=dict)
    escopo: Mapped[dict] = mapped_column(JSON, default=dict)
    notas: Mapped[str | None] = mapped_column(Text, nullable=True)
    ordem: Mapped[int] = mapped_column(Integer, default=0)
    versao: Mapped[int] = mapped_column(Integer, default=1)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora)
    atualizado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora, onupdate=agora)
    # 006-C: mecanismo de recuperação ("lexical", "semantico", "hibrido") e seus parâmetros
    mecanismo: Mapped[str] = mapped_column(String(20), default="lexical", server_default="lexical")
    parametros: Mapped[dict | None] = mapped_column(JSON, nullable=True)


class ExecucaoBusca(Base):
    """Registro IMUTÁVEL de uma execução: expressão, escopo resolvido, mecanismo, contagens,
    estado da indexação e assinatura do corpus naquele momento. Nunca é atualizado depois."""

    __tablename__ = "execucao_busca"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=novo_id)
    investigacao_id: Mapped[str] = mapped_column(ForeignKey("investigacao.id", ondelete="CASCADE"), index=True)
    estrategia_id: Mapped[str | None] = mapped_column(ForeignKey("estrategia_busca.id", ondelete="SET NULL"), nullable=True, index=True)
    estrategia_nome: Mapped[str] = mapped_column(String(200))
    estrategia_versao: Mapped[int] = mapped_column(Integer, default=1)
    expressao: Mapped[str] = mapped_column(Text)
    expressao_fts: Mapped[str] = mapped_column(Text)
    mecanismo: Mapped[str] = mapped_column(String(30), default="lexical")
    escopo: Mapped[dict] = mapped_column(JSON, default=dict)  # definição + descrição + documentos resolvidos
    projeto_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    total_paginas: Mapped[int] = mapped_column(Integer, default=0)
    total_documentos: Mapped[int] = mapped_column(Integer, default=0)
    resultados_guardados: Mapped[int] = mapped_column(Integer, default=0)
    truncada: Mapped[bool] = mapped_column(Boolean, default=False)
    cobertura: Mapped[dict] = mapped_column(JSON, default=dict)
    corpus: Mapped[dict] = mapped_column(JSON, default=dict)  # assinatura, documentos, páginas, revisão
    versao_episteme: Mapped[str] = mapped_column(String(20))
    revisao_esquema: Mapped[str | None] = mapped_column(String(20), nullable=True)
    duracao_ms: Mapped[int] = mapped_column(Integer, default=0)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora)
    # rev. 0007 (006-C): todas as páginas encontradas, de forma compacta, e parâmetros do mecanismo
    paginas_compactadas: Mapped[bytes | None] = mapped_column(LargeBinary, nullable=True)
    documentos_resultado: Mapped[list | None] = mapped_column(JSON, nullable=True)
    impressoes: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    parametros: Mapped[dict | None] = mapped_column(JSON, nullable=True)


class ResultadoExecucao(Base):
    """Instantâneo de uma página encontrada numa execução (texto e páginas como estavam)."""

    __tablename__ = "resultado_execucao"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=novo_id)
    execucao_id: Mapped[str] = mapped_column(ForeignKey("execucao_busca.id", ondelete="CASCADE"), index=True)
    ordem: Mapped[int] = mapped_column(Integer, default=0)
    documento_id: Mapped[str] = mapped_column(String(36), index=True)
    arquivo_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    titulo: Mapped[str | None] = mapped_column(Text, nullable=True)
    pagina: Mapped[int] = mapped_column(Integer)
    pagina_editorial: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    origem_texto: Mapped[str | None] = mapped_column(String(20), nullable=True)
    estado_pagina: Mapped[str | None] = mapped_column(String(20), nullable=True)
    pontuacao: Mapped[float | None] = mapped_column(Float, nullable=True)  # bm25 (lexical); outro mecanismo, outra escala
    ocorrencias: Mapped[int | None] = mapped_column(Integer, nullable=True)
    trecho: Mapped[list] = mapped_column(JSON, default=list)  # segmentos {texto, realce}
    contexto: Mapped[list] = mapped_column(JSON, default=list)
    trecho_sugerido: Mapped[str | None] = mapped_column(Text, nullable=True)  # recorte EXATO do texto extraído
    # 006-C: como a página foi recuperada (mecanismos que a encontraram; segmento semântico e similaridade)
    recuperacao: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    # rev. 0008 (006-D)
    impressao_pagina: Mapped[str | None] = mapped_column(String(16), nullable=True)  # texto da página no momento
    preservado_apos_execucao: Mapped[bool] = mapped_column(Boolean, default=False)  # trecho preservado depois, ao ser selecionado
    preservado_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    texto_igual_ao_da_execucao: Mapped[bool | None] = mapped_column(Boolean, nullable=True)


class ClassificacaoResultado(Base):
    """Classificação do PESQUISADOR para uma página dentro da investigação (vale para todas as
    execuções que a encontrarem). Nunca é atribuída automaticamente."""

    __tablename__ = "classificacao_resultado"
    __table_args__ = (UniqueConstraint("investigacao_id", "documento_id", "pagina"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=novo_id)
    investigacao_id: Mapped[str] = mapped_column(ForeignKey("investigacao.id", ondelete="CASCADE"), index=True)
    documento_id: Mapped[str] = mapped_column(String(36))
    pagina: Mapped[int] = mapped_column(Integer)
    classe: Mapped[str] = mapped_column(String(20), default="pendente")
    justificativa: Mapped[str | None] = mapped_column(Text, nullable=True)
    nota: Mapped[str | None] = mapped_column(Text, nullable=True)
    resultado_id: Mapped[str | None] = mapped_column(String(36), nullable=True)  # de onde foi classificada
    execucao_id: Mapped[str | None] = mapped_column(String(36), nullable=True)  # 006-C: execução de origem
    versao: Mapped[int] = mapped_column(Integer, default=1)
    atualizado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora, onupdate=agora)


class InvestigacaoVinculo(Base):
    """Rastreabilidade investigação → estratégia → execução → resultado → registro derivado
    (destaque, anotação, fichamento, célula, definição, evidência) ou associação explícita."""

    __tablename__ = "investigacao_vinculo"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=novo_id)
    investigacao_id: Mapped[str] = mapped_column(ForeignKey("investigacao.id", ondelete="CASCADE"), index=True)
    tipo: Mapped[str] = mapped_column(String(20))
    registro_id: Mapped[str] = mapped_column(String(36))
    resultado_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    execucao_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    estrategia_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    documento_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    pagina: Mapped[int | None] = mapped_column(Integer, nullable=True)
    nota: Mapped[str | None] = mapped_column(Text, nullable=True)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora)


class InvestigacaoNota(Base):
    """Dúvidas, pendências, notas metodológicas, contrapontos, contradições, lacunas e
    interpretações alternativas: texto do pesquisador, separado de qualquer conteúdo documental."""

    __tablename__ = "investigacao_nota"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=novo_id)
    investigacao_id: Mapped[str] = mapped_column(ForeignKey("investigacao.id", ondelete="CASCADE"), index=True)
    tipo: Mapped[str] = mapped_column(String(30))
    texto: Mapped[str] = mapped_column(Text)
    resolvida: Mapped[bool] = mapped_column(Boolean, default=False)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora)
    atualizado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora, onupdate=agora)
