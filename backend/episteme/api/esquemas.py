from __future__ import annotations

from datetime import UTC, datetime

from pydantic import BaseModel, ConfigDict, Field, field_serializer, field_validator

from episteme.modelos import TIPOS_DOCUMENTO, TIPOS_PROJETO


class Saida(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    @field_serializer("*", when_used="json", check_fields=False)
    def _datas(self, v):
        if isinstance(v, datetime):
            if v.tzinfo is None:
                v = v.replace(tzinfo=UTC)
            return v.isoformat()
        return v


def _texto_opcional(v):
    if v is None:
        return None
    if isinstance(v, str):
        v = v.strip()
        return v or None
    return v


class ProjetoEntrada(BaseModel):
    titulo: str = Field(min_length=1, max_length=300)
    tipo: str = "livre"
    descricao: str | None = Field(default=None, max_length=20000)

    @field_validator("titulo")
    @classmethod
    def _titulo(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("O título não pode ficar vazio.")
        return v

    @field_validator("tipo")
    @classmethod
    def _tipo(cls, v: str) -> str:
        if v not in TIPOS_PROJETO:
            raise ValueError("Tipo de projeto inválido.")
        return v

    _desc = field_validator("descricao")(classmethod(lambda cls, v: _texto_opcional(v)))


class ProjetoAtualizacao(ProjetoEntrada):
    arquivado: bool = False


class ProjetoSaida(Saida):
    id: str
    titulo: str
    tipo: str
    descricao: str | None
    arquivado: bool
    criado_em: datetime
    atualizado_em: datetime
    num_notas: int = 0
    num_documentos: int = 0


class NotaEntrada(BaseModel):
    titulo: str = Field(min_length=1, max_length=300)
    corpo: str = Field(default="", max_length=1_000_000)

    @field_validator("titulo")
    @classmethod
    def _titulo(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("O título não pode ficar vazio.")
        return v


class NotaSaida(Saida):
    id: str
    projeto_id: str
    titulo: str
    corpo: str
    criado_em: datetime
    atualizado_em: datetime


class MetadadosEntrada(BaseModel):
    titulo: str | None = Field(default=None, max_length=2000)
    autores: list[str] | None = None
    ano: str | None = Field(default=None, max_length=20)
    tipo_documento: str | None = None
    edicao: str | None = Field(default=None, max_length=50)
    idioma: str | None = Field(default=None, max_length=30)
    doi: str | None = Field(default=None, max_length=200)
    isbn: str | None = Field(default=None, max_length=40)
    periodico: str | None = Field(default=None, max_length=2000)
    volume: str | None = Field(default=None, max_length=30)
    numero: str | None = Field(default=None, max_length=30)
    paginas: str | None = Field(default=None, max_length=30)
    editora: str | None = Field(default=None, max_length=2000)
    local_publicacao: str | None = Field(default=None, max_length=2000)
    url: str | None = Field(default=None, max_length=4000)
    emissor: str | None = Field(default=None, max_length=2000)
    numero_norma: str | None = Field(default=None, max_length=100)
    data_publicacao: str | None = Field(default=None, max_length=30)
    vigencia: str | None = Field(default=None, max_length=2000)
    observacoes: str | None = Field(default=None, max_length=20000)

    @field_validator("*", mode="before")
    @classmethod
    def _limpar(cls, v):
        if isinstance(v, list):
            itens = [s.strip() for s in v if isinstance(s, str) and s.strip()]
            return itens or None
        return _texto_opcional(v)

    @field_validator("tipo_documento")
    @classmethod
    def _tipo(cls, v):
        if v is not None and v not in TIPOS_DOCUMENTO:
            raise ValueError("Tipo de documento inválido.")
        return v


class MetadadosSaida(MetadadosEntrada, Saida):
    versao: int | None = None
    origem: str | None = None
    editado_em: datetime | None = None


class DocumentoSaida(Saida):
    id: str
    criado_em: datetime
    nome_original: str | None
    sha256: str | None
    tamanho: int | None
    num_paginas: int | None
    metadados: MetadadosSaida
    projetos: list[str] = []


class ResultadoImportacaoSaida(BaseModel):
    nome: str
    status: str
    documento_id: str | None
    mensagem: str | None
    num_paginas: int | None


class PreferenciasEntrada(BaseModel):
    tema: str

    @field_validator("tema")
    @classmethod
    def _tema(cls, v):
        if v not in ("claro", "escuro", "automatico"):
            raise ValueError("Tema inválido.")
        return v


class PastaDadosEntrada(BaseModel):
    caminho: str = Field(min_length=1, max_length=1000)


class RestauracaoEntrada(BaseModel):
    nome_backup: str = Field(min_length=1, max_length=300)


class AtivacaoEntrada(BaseModel):
    pasta: str = Field(min_length=1, max_length=1000)
