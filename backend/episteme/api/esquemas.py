from __future__ import annotations

from datetime import UTC, datetime

from pydantic import BaseModel, ConfigDict, Field, field_serializer, field_validator

from episteme.modelos import TIPOS_DOCUMENTO, TIPOS_PROJETO, VERSOES_DOCUMENTAIS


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
    nome_curto: str | None = Field(default=None, max_length=40)

    @field_validator("titulo")
    @classmethod
    def _titulo(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("O título não pode ficar vazio.")
        return v

    _curto = field_validator("nome_curto")(classmethod(lambda cls, v: _texto_opcional(v)))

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
    nome_curto: str | None = None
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
    versao_documental: str | None = None
    issn: str | None = Field(default=None, max_length=40)
    data_disponibilizacao: str | None = Field(default=None, max_length=30)
    outros_identificadores: str | None = Field(default=None, max_length=2000)
    numero_paginas: str | None = Field(default=None, max_length=20)  # BIB-016: total de páginas do livro
    organizadores: list[str] | None = None  # 006-A: responsáveis (org.), separados dos autores
    editores: list[str] | None = None  # 006-A: responsáveis (ed.)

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

    @field_validator("versao_documental")
    @classmethod
    def _versao(cls, v):
        if v is not None and v not in VERSOES_DOCUMENTAIS:
            raise ValueError("Versão documental inválida.")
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
    colecoes: list[str] = []
    etiquetas: list[str] = []
    indexacao: dict | None = None
    campos_faltantes: list[str] = []
    sugestoes_pendentes: int = 0
    possiveis_duplicatas: list[str] = []
    # v0.3.0
    pesquisabilidade: dict | None = None  # INT-007
    nome_exibicao: str | None = None  # BIB-015: título aprovado ou, provisoriamente, o nome do arquivo
    titulo_provisorio: bool = False
    alertas: list[str] = []  # BIB-016 e outros pontos que pedem revisão humana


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


# ---------------- Incremento B ----------------
CORES_ETIQUETA = ("bronze", "azul", "verde", "vermelho", "roxo", "cinza", "laranja", "turquesa", "rosa", "oliva")


class NomeEntrada(BaseModel):
    nome: str = Field(min_length=1, max_length=120)

    @field_validator("nome")
    @classmethod
    def _nome(cls, v: str) -> str:
        v = " ".join(v.split())
        if not v:
            raise ValueError("O nome não pode ficar vazio.")
        return v


class ColecaoEntrada(NomeEntrada):
    pai_id: str | None = None


class EtiquetaEntrada(NomeEntrada):
    nome: str = Field(min_length=1, max_length=60)
    cor: str = "bronze"

    @field_validator("cor")
    @classmethod
    def _cor(cls, v):
        if v not in CORES_ETIQUETA:
            raise ValueError("Cor inválida.")
        return v


class DecisaoSugestao(BaseModel):
    aceitar: bool
    substituir: bool = False


class DestaqueEntrada(BaseModel):
    projeto_id: str | None = None
    pagina: int = Field(ge=1)
    cor: str = "amarelo"
    trecho: str = Field(min_length=1, max_length=20000)
    retangulos: list[list[float]] = Field(min_length=1, max_length=500)

    @field_validator("retangulos")
    @classmethod
    def _rets(cls, v):
        for r in v:
            if len(r) != 4 or any(not (-0.01 <= x <= 1.01) for x in r):
                raise ValueError("Retângulos devem ter 4 valores normalizados entre 0 e 1.")
        return v


class DestaqueAtualizacao(BaseModel):
    cor: str | None = None
    alterar_pagina_editorial: bool = False  # True: grava pagina_editorial_inicio/fim (None remove)
    pagina_editorial_inicio: str | None = Field(default=None, max_length=20)
    pagina_editorial_fim: str | None = Field(default=None, max_length=20)


class PaginaEditorialEntrada(BaseModel):
    inicio: str | None = Field(default=None, max_length=20)
    fim: str | None = Field(default=None, max_length=20)
    sem_numero: bool = False


class RegraPaginacaoEntrada(BaseModel):
    de: int = Field(ge=1)
    ate: int = Field(ge=1)
    tipo: str = Field(pattern="^(sequencia|sem_numero|rotulos_do_arquivo)$")
    inicio: str | None = Field(default=None, max_length=20)
    por_pagina: int = Field(default=1, ge=1, le=4)


class AnotacaoEntrada(BaseModel):
    projeto_id: str | None = None
    pagina: int | None = Field(default=None, ge=1)
    destaque_id: str | None = None
    texto: str = Field(min_length=1, max_length=100_000)

    @field_validator("texto")
    @classmethod
    def _texto(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("A anotação não pode ficar vazia.")
        return v


class AnotacaoAtualizacao(BaseModel):
    texto: str = Field(min_length=1, max_length=100_000)


class EstadoLeituraEntrada(BaseModel):
    pagina: int = Field(ge=1)
    zoom: str = Field(max_length=20)
    # 006-A: rotação de visualização (o PDF não é alterado): do documento e, opcionalmente, por página
    rotacao: int | None = Field(default=None)
    rotacoes: dict[str, int] | None = None

    @field_validator("rotacao")
    @classmethod
    def _rot(cls, v):
        if v is not None and v not in (0, 90, 180, 270):
            raise ValueError("Rotação deve ser 0, 90, 180 ou 270 graus.")
        return v

    @field_validator("rotacoes")
    @classmethod
    def _rots(cls, v):
        if v is None:
            return v
        if len(v) > 5000 or any(not k.isdigit() or x not in (0, 90, 180, 270) for k, x in v.items()):
            raise ValueError("Rotações por página inválidas.")
        # 0 é mantido: uma página pode ficar na orientação original mesmo com o documento girado
        return dict(v)

    @field_validator("zoom")
    @classmethod
    def _zoom(cls, v):
        if v in ("largura", "pagina"):
            return v
        try:
            z = float(v)
        except ValueError as exc:
            raise ValueError("Zoom inválido.") from exc
        if not 0.25 <= z <= 5:
            raise ValueError("Zoom fora do intervalo.")
        return v


class BuscaEntrada(BaseModel):
    consulta: str = Field(min_length=1, max_length=500)
    escopo: str = "biblioteca"  # biblioteca | projeto | documentos
    projeto_id: str | None = None
    documentos: list[str] | None = Field(default=None, max_length=10000)  # 006-C: era 200
    deslocamento: int = Field(default=0, ge=0)
    limite: int = Field(default=50, ge=1, le=200)
    agrupar: bool = False  # agrupa por documento (a paginação passa a contar documentos)
    ordem: str = Field(default="relevancia", pattern="^(relevancia|pagina)$")
    ordenar_grupos: str = Field(default="relevancia", pattern="^(relevancia|titulo|ano|ocorrencias)$")  # UX-016
    # 006-D: mecanismo da busca rápida (lexical é o padrão; semântico e híbrido são opcionais)
    mecanismo: str = Field(default="lexical", pattern="^(lexical|semantico|hibrido)$")
    k: int | None = Field(default=None, ge=1, le=2000)  # trechos semânticos recuperados
    # 007: opções explícitas de recuperação (nenhuma é aplicada por padrão)
    ignorar_funcionais: bool = False
    ocultar_tipos: list[str] = Field(default_factory=list, max_length=2)
    exigir_termo: bool = False
    termos_discriminativos: bool = False  # 008
    similaridade_minima: float | None = Field(default=None, gt=0, lt=1)
