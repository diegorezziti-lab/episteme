"""Matriz de evidências (EVI-001/002/005/006/007), banco de conceitos (EVI-003) e banco de
argumentos (EVI-004), com rastreabilidade por célula e exportação XLSX/DOCX/Markdown.

Princípios: cada célula diz se o conteúdo é documental (com fonte), autoral ou não informado;
uma célula sem suporte documental é marcada; contagens de evidências nunca viram grau de
verdade; definições de um conceito não são consolidadas automaticamente; reutilização entre
projetos só por cópia explícita com origem registrada.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable
from datetime import datetime

from fastapi import Depends, FastAPI, Query, Response
from pydantic import BaseModel, Field
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from episteme.api.rotas_fichamentos import (
    ROTULOS_EDITORIAL,
    ROTULOS_VERIFICACAO,
    FonteEntrada,
    cabecalho_rascunho,
    fonte_de_entrada,
    verificar_exportacao,
)
from episteme.config import Configuracao
from episteme.modelos import (
    ESTADOS_PREENCHIMENTO,
    ESTADOS_REVISAO,
    NATUREZAS_CELULA,
    RELACOES_EVIDENCIA,
    TIPOS_COLUNA,
    TIPOS_NOTA_ARGUMENTO,
    Argumento,
    ArgumentoEvidencia,
    ArgumentoNota,
    CelulaFonte,
    Conceito,
    DefinicaoConceito,
    Documento,
    Fichamento,
    FichamentoTrecho,
    FonteDocumental,
    Matriz,
    MatrizCelula,
    MatrizLinha,
    ModeloRegistro,
    Projeto,
    RegistroVersao,
    RelacaoDefinicao,
)
from episteme.servicos import abnt, auditoria, exportacao, fontes, modelos_padrao
from episteme.servicos.busca import _titulos
from episteme.servicos.erros import ErroEpisteme, NaoEncontrado

ROTULOS_RELACAO = {"favoravel": "Favoráveis", "contraria": "Contrárias", "contextual": "Contextuais", "limitadora": "Limitadoras"}
ROTULOS_NOTA = {"observacao": "Observação", "interpretacao": "Interpretação", "hipotese": "Hipótese", "lacuna": "Lacuna"}
ROTULOS_NATUREZA = {"documental": "documental", "autoral": "autoral (pesquisador)", "metadado": "metadados aprovados",
                    "nao_informada": "não informada"}
ROTULOS_PREENCHIMENTO = {"preenchida": "", "vazia": "", "nao_informado": "[não informado pela fonte]",
                         "nao_aplicavel": "[não se aplica]"}
ROTULOS_NATUREZA_DEF = {"citacao_direta": "Citação direta", "parafrase": "Paráfrase do pesquisador",
                        "sintese": "Síntese do pesquisador", "autoral": "Formulação autoral do pesquisador"}


class Coluna(BaseModel):
    id: str = Field(min_length=1, max_length=40)
    nome: str = Field(min_length=1, max_length=200)
    tipo: str = Field(pattern="^(" + "|".join(TIPOS_COLUNA) + ")$")
    opcoes: list[str] | None = Field(default=None, max_length=100)
    largura: int | None = Field(default=None, ge=80, le=1200)  # px na interface (ajuste do pesquisador)


class MatrizEntrada(BaseModel):
    titulo: str = Field(min_length=1, max_length=300)
    modelo: str = Field(default="livre", max_length=60)
    descricao: str | None = Field(default=None, max_length=5000)
    colunas: list[Coluna] | None = Field(default=None, max_length=80)


class MatrizAtualizacao(BaseModel):
    titulo: str | None = Field(default=None, max_length=300)
    descricao: str | None = Field(default=None, max_length=5000)
    colunas: list[Coluna] | None = Field(default=None, max_length=80)
    motivo: str | None = Field(default=None, max_length=200)


class ModeloMatrizEntrada(BaseModel):
    nome: str = Field(min_length=1, max_length=200)
    descricao: str | None = Field(default=None, max_length=2000)
    colunas: list[Coluna] = Field(min_length=1, max_length=80)


class LinhaEntrada(BaseModel):
    documento_id: str | None = None


class CelulaEntrada(BaseModel):
    valor: str | int | float | None = None
    natureza: str | None = Field(default=None, pattern="^(" + "|".join(NATUREZAS_CELULA) + ")$")
    observacao: str | None = Field(default=None, max_length=10000)
    # vazia (não trabalhada), nao_informado (a fonte não traz), nao_aplicavel; omitido = deduzido do valor
    estado_preenchimento: str | None = Field(default=None, pattern="^(" + "|".join(ESTADOS_PREENCHIMENTO) + ")$")


class FonteCelulaEntrada(BaseModel):
    fonte: FonteEntrada | None = None
    fonte_id: str | None = None  # reaproveita uma fonte existente (ex.: de um fichamento) por CÓPIA
    nota: str | None = Field(default=None, max_length=5000)


class MapeamentoColuna(BaseModel):
    # "metadado:autor_ano", "metadado:documento", "campo:<id>", "item:<id>" ou None (não preencher)
    origem: str | None = Field(default=None, max_length=80)
    estado: str | None = Field(default=None, pattern="^(vazia|nao_informado|nao_aplicavel)$")


class DeFichamentoEntrada(BaseModel):
    fichamento_id: str
    # coluna -> conteúdo escolhido pelo pesquisador na prévia. Omitido: só as correspondências explícitas.
    mapeamento: dict[str, MapeamentoColuna] | None = None


class ReutilizarEntrada(BaseModel):
    projeto_id: str


class ConceitoEntrada(BaseModel):
    nome: str = Field(min_length=1, max_length=200)
    observacoes: str | None = Field(default=None, max_length=10000)


class DefinicaoEntrada(BaseModel):
    texto: str = Field(default="", max_length=20000)
    natureza: str = Field(default="citacao_direta", pattern="^(citacao_direta|parafrase|sintese|autoral)$")
    autor: str | None = Field(default=None, max_length=300)
    ano: str | None = Field(default=None, max_length=20)
    referencial: str | None = Field(default=None, max_length=300)
    observacoes: str | None = Field(default=None, max_length=10000)
    fonte: FonteEntrada | None = None


class DefinicaoAtualizacao(BaseModel):
    texto: str | None = Field(default=None, max_length=20000)
    natureza: str | None = Field(default=None, pattern="^(citacao_direta|parafrase|sintese|autoral)$")
    autor: str | None = Field(default=None, max_length=300)
    ano: str | None = Field(default=None, max_length=20)
    referencial: str | None = Field(default=None, max_length=300)
    observacoes: str | None = Field(default=None, max_length=10000)
    fonte: FonteEntrada | None = None  # substitui a fonte (nova ou reaproveitada)
    remover_fonte: bool = False
    motivo: str | None = Field(default=None, max_length=200)


class RelacaoAtualizacao(BaseModel):
    tipo: str | None = Field(default=None, pattern="^(convergencia|divergencia|complementaridade)$")
    nota: str | None = Field(default=None, max_length=5000)


class RelacaoEntrada(BaseModel):
    origem_id: str
    destino_id: str
    tipo: str = Field(pattern="^(convergencia|divergencia|complementaridade)$")
    nota: str | None = Field(default=None, max_length=5000)


class ArgumentoEntrada(BaseModel):
    enunciado: str = Field(min_length=1, max_length=5000)
    observacoes: str | None = Field(default=None, max_length=10000)


class EvidenciaEntrada(BaseModel):
    relacao: str = Field(pattern="^(" + "|".join(RELACOES_EVIDENCIA) + ")$")
    fonte: FonteEntrada | None = None
    fonte_id: str | None = None
    nota: str | None = Field(default=None, max_length=10000)


class EvidenciaAtualizacao(BaseModel):
    relacao: str | None = Field(default=None, pattern="^(" + "|".join(RELACOES_EVIDENCIA) + ")$")
    nota: str | None = Field(default=None, max_length=10000)  # justificativa da relação evidência–argumento
    fonte: FonteEntrada | None = None


class NotaArgumentoAtualizacao(BaseModel):
    tipo: str | None = Field(default=None, pattern="^(" + "|".join(TIPOS_NOTA_ARGUMENTO) + ")$")
    texto: str | None = Field(default=None, min_length=1, max_length=20000)


class NotaArgumentoEntrada(BaseModel):
    tipo: str = Field(pattern="^(" + "|".join(TIPOS_NOTA_ARGUMENTO) + ")$")
    texto: str = Field(min_length=1, max_length=20000)


def _validar_colunas(colunas: list[Coluna]) -> list[dict]:
    ids = [c.id for c in colunas]
    if len(set(ids)) != len(ids):
        raise ErroEpisteme("Há colunas com o mesmo identificador.")
    out = []
    for c in colunas:
        d = {"id": c.id, "nome": c.nome.strip(), "tipo": c.tipo}
        if c.largura:
            d["largura"] = c.largura
        if c.tipo == "selecao":
            ops = [o.strip()[:120] for o in (c.opcoes or []) if o and o.strip()]
            if not ops:
                raise ErroEpisteme(f"A coluna de seleção “{c.nome}” precisa de opções.")
            d["opcoes"] = list(dict.fromkeys(ops))
        out.append(d)
    return out


def _json(v):
    if isinstance(v, datetime):
        return v.isoformat()
    if isinstance(v, dict):
        return {k: _json(x) for k, x in v.items()}
    if isinstance(v, list):
        return [_json(x) for x in v]
    return v


def registrar(app: FastAPI, cfg: Configuracao, sessao: Callable) -> None:
    def _projeto(s: Session, pid: str) -> Projeto:
        p = s.get(Projeto, pid)
        if p is None:
            raise NaoEncontrado("Projeto não encontrado.")
        return p

    def _obter(s: Session, Modelo, oid: str, nome: str):
        o = s.get(Modelo, oid)
        if o is None:
            raise NaoEncontrado(f"{nome} não encontrado.")
        return o

    def _criar_fonte(s: Session, entrada: FonteEntrada | None, fonte_id: str | None) -> FonteDocumental:
        if fonte_id:
            return fontes.copiar_fonte(s, _obter(s, FonteDocumental, fonte_id, "Fonte"))
        fo = fonte_de_entrada(s, entrada)
        if fo is None:
            raise ErroEpisteme("Informe o documento (e, de preferência, a página e o trecho) da fonte.")
        return fo

    def _integ_trecho(fo: FonteDocumental | None) -> dict:
        """Trecho transcrito do documento (célula, evidência) é afirmado como literal; fonte sem trecho
        (só documento/página como apoio) não passa por teste literal."""
        return fontes.integridade(fo, bool(fo is not None and (fo.trecho or "").strip()))

    def _versao(s: Session, entidade: str, oid: str, versao: int, dados: dict, motivo: str | None) -> None:
        s.add(RegistroVersao(entidade=entidade, entidade_id=oid, versao=versao, dados=_json(dados), motivo=motivo))

    # ================== MATRIZES ==================
    def _modelos_matriz(s: Session) -> list[dict]:
        sistema = [{"id": k, "nome": v["nome"], "colunas": v["colunas"], "sistema": True} for k, v in modelos_padrao.MATRIZES.items()]
        proprios = [{"id": m.id, "nome": m.nome, "descricao": m.descricao, "colunas": m.definicao.get("colunas", []), "sistema": False}
                    for m in s.execute(select(ModeloRegistro).where(ModeloRegistro.tipo == "matriz").order_by(ModeloRegistro.nome)).scalars()]
        return sistema + proprios

    @app.get("/api/matrizes/modelos")
    def modelos_matriz(s: Session = Depends(sessao)):
        return {"modelos": _modelos_matriz(s), "tipos_coluna": list(TIPOS_COLUNA)}

    @app.post("/api/matrizes/modelos", status_code=201)
    def criar_modelo_matriz(dados: ModeloMatrizEntrada, s: Session = Depends(sessao)):
        m = ModeloRegistro(tipo="matriz", nome=dados.nome.strip(), descricao=dados.descricao,
                           definicao={"colunas": _validar_colunas(dados.colunas)}, sistema=False)
        s.add(m)
        s.commit()
        return {"id": m.id, "nome": m.nome, "colunas": m.definicao["colunas"], "sistema": False}

    @app.get("/api/projetos/{pid}/matrizes")
    def listar_matrizes(pid: str, s: Session = Depends(sessao)):
        _projeto(s, pid)
        n = dict(s.execute(select(MatrizLinha.matriz_id, func.count()).group_by(MatrizLinha.matriz_id)).all())
        return [{"id": m.id, "titulo": m.titulo, "modelo": m.modelo, "descricao": m.descricao, "num_colunas": len(m.colunas or []),
                 "num_linhas": n.get(m.id, 0), "versao": m.versao, "origem_matriz_id": m.origem_matriz_id, "atualizado_em": m.atualizado_em}
                for m in s.execute(select(Matriz).where(Matriz.projeto_id == pid).order_by(Matriz.atualizado_em.desc())).scalars()]

    @app.post("/api/projetos/{pid}/matrizes", status_code=201)
    def criar_matriz(pid: str, dados: MatrizEntrada, s: Session = Depends(sessao)):
        _projeto(s, pid)
        if dados.colunas:
            colunas = _validar_colunas(dados.colunas)
        else:
            modelo = next((m for m in _modelos_matriz(s) if m["id"] == dados.modelo), None)
            if modelo is None:
                raise NaoEncontrado("Modelo de matriz não encontrado.")
            colunas = [dict(c) for c in modelo["colunas"]]
        m = Matriz(projeto_id=pid, titulo=dados.titulo.strip(), modelo=dados.modelo, descricao=dados.descricao, colunas=colunas)
        s.add(m)
        auditoria.registrar(s, "matriz_criada", "matriz", m.id, dados.modelo)
        s.commit()
        return _matriz_saida(s, m)

    def _matriz(s: Session, mid: str) -> Matriz:
        return _obter(s, Matriz, mid, "Matriz")

    def _matriz_saida(s: Session, m: Matriz) -> dict:
        linhas = s.execute(select(MatrizLinha).where(MatrizLinha.matriz_id == m.id).order_by(MatrizLinha.ordem, MatrizLinha.criado_em)).scalars().all()
        lids = [ln.id for ln in linhas]
        celulas = list(s.execute(select(MatrizCelula).where(MatrizCelula.linha_id.in_(lids))).scalars()) if lids else []
        cids = [c.id for c in celulas]
        vinculos = s.execute(select(CelulaFonte).where(CelulaFonte.celula_id.in_(cids))).scalars().all() if cids else []
        fts = {f.id: f for f in s.execute(select(FonteDocumental).where(FonteDocumental.id.in_([v.fonte_id for v in vinculos])))
               .scalars()} if vinculos else {}
        docs = {ln.documento_id for ln in linhas} | {f.documento_id for f in fts.values()}
        tipos = {c["id"]: c["tipo"] for c in m.colunas or []}
        for c in celulas:
            if tipos.get(c.coluna_id) == "documento" and isinstance(c.valor, str):
                docs.add(c.valor)
        titulos = _titulos(s, sorted(d for d in docs if d))
        conceitos = {c.id: c.nome for c in s.execute(select(Conceito).where(Conceito.projeto_id == m.projeto_id)).scalars()}
        por_celula = defaultdict(list)
        for v in vinculos:
            fo = fontes.fonte_saida(fts.get(v.fonte_id), titulos)
            if fo:
                fo["nota"] = v.nota
                fo["integridade"] = _integ_trecho(fts.get(v.fonte_id))
                por_celula[v.celula_id].append(fo)
        por_linha = defaultdict(dict)
        for c in celulas:
            fs = por_celula.get(c.id, [])
            # A coluna "documento" identifica a própria fonte da linha: não é afirmação que precise de suporte.
            identifica_fonte = tipos.get(c.coluna_id) == "documento"
            estado = c.estado_preenchimento or ("preenchida" if c.valor not in (None, "") else "vazia")
            sem_suporte = not identifica_fonte and estado == "preenchida" and c.natureza != "metadado" and (
                (c.natureza == "documental" and not fs) or (c.natureza != "autoral" and not fs and c.valor not in (None, "")))
            por_linha[c.linha_id][c.coluna_id] = {
                "id": c.id, "valor": c.valor, "natureza": c.natureza, "observacao": c.observacao, "versao": c.versao,
                "estado_preenchimento": estado,
                "fontes": fs, "sem_suporte_documental": sem_suporte,
                "coluna_removida": c.coluna_id not in tipos,
                "exibicao": titulos.get(c.valor) if tipos.get(c.coluna_id) == "documento" else
                conceitos.get(c.valor, c.valor) if tipos.get(c.coluna_id) == "conceito" else None,
            }
        return {
            "id": m.id, "projeto_id": m.projeto_id, "titulo": m.titulo, "modelo": m.modelo, "descricao": m.descricao,
            "colunas": m.colunas, "versao": m.versao, "origem_matriz_id": m.origem_matriz_id, "atualizado_em": m.atualizado_em,
            "linhas": [{"id": ln.id, "ordem": ln.ordem, "documento_id": ln.documento_id, "documento_titulo": titulos.get(ln.documento_id or ""),
                        "fichamento_id": ln.fichamento_id, "celulas": por_linha.get(ln.id, {})} for ln in linhas],
        }

    @app.get("/api/matrizes/{mid}")
    def obter_matriz(mid: str, s: Session = Depends(sessao)):
        return _matriz_saida(s, _matriz(s, mid))

    def _versionar_matriz(s: Session, m: Matriz, motivo: str | None) -> None:
        _versao(s, "matriz", m.id, m.versao, {"titulo": m.titulo, "descricao": m.descricao, "colunas": m.colunas}, motivo)
        m.versao += 1

    @app.put("/api/matrizes/{mid}")
    def atualizar_matriz(mid: str, dados: MatrizAtualizacao, s: Session = Depends(sessao)):
        m = _matriz(s, mid)
        _versionar_matriz(s, m, dados.motivo or "estrutura editada")
        if dados.titulo and dados.titulo.strip():
            m.titulo = dados.titulo.strip()
        if dados.descricao is not None:
            m.descricao = dados.descricao
        if dados.colunas is not None:
            m.colunas = _validar_colunas(dados.colunas)  # células de colunas retiradas são mantidas, não apagadas
        s.commit()
        return _matriz_saida(s, m)

    @app.delete("/api/matrizes/{mid}")
    def excluir_matriz(mid: str, s: Session = Depends(sessao)):
        m = _matriz(s, mid)
        fids = [fid for (fid,) in s.execute(
            select(CelulaFonte.fonte_id).join(MatrizCelula, MatrizCelula.id == CelulaFonte.celula_id)
            .join(MatrizLinha, MatrizLinha.id == MatrizCelula.linha_id).where(MatrizLinha.matriz_id == mid)).all()]
        s.delete(m)
        s.flush()
        if fids:
            s.execute(delete(FonteDocumental).where(FonteDocumental.id.in_(fids)))
        auditoria.registrar(s, "matriz_excluida", "matriz", mid, None)
        s.commit()
        return {"excluido": mid}

    @app.post("/api/matrizes/{mid}/linhas", status_code=201)
    def adicionar_linha(mid: str, dados: LinhaEntrada, s: Session = Depends(sessao)):
        m = _matriz(s, mid)
        if dados.documento_id and s.get(Documento, dados.documento_id) is None:
            raise NaoEncontrado("Documento não encontrado.")
        ordem = (s.scalar(select(func.max(MatrizLinha.ordem)).where(MatrizLinha.matriz_id == mid)) or 0) + 1
        ln = MatrizLinha(matriz_id=mid, ordem=ordem, documento_id=dados.documento_id)
        s.add(ln)
        s.flush()
        col_doc = next((c["id"] for c in m.colunas if c["tipo"] == "documento"), None)
        if dados.documento_id and col_doc:
            s.add(MatrizCelula(linha_id=ln.id, coluna_id=col_doc, valor=dados.documento_id, natureza="documental"))
        m.atualizado_em = datetime.now().astimezone()
        s.commit()
        return _matriz_saida(s, m)

    @app.delete("/api/matrizes/linhas/{lid}")
    def excluir_linha(lid: str, s: Session = Depends(sessao)):
        ln = _obter(s, MatrizLinha, lid, "Linha")
        m = _matriz(s, ln.matriz_id)
        fids = [fid for (fid,) in s.execute(select(CelulaFonte.fonte_id).join(MatrizCelula, MatrizCelula.id == CelulaFonte.celula_id)
                                            .where(MatrizCelula.linha_id == lid)).all()]
        _versao(s, "matriz_linha", lid, 1, {"matriz_id": m.id, "documento_id": ln.documento_id,
                "celulas": {c.coluna_id: {"valor": c.valor, "natureza": c.natureza, "observacao": c.observacao}
                            for c in s.execute(select(MatrizCelula).where(MatrizCelula.linha_id == lid)).scalars()}}, "linha removida")
        s.delete(ln)
        s.flush()
        if fids:
            s.execute(delete(FonteDocumental).where(FonteDocumental.id.in_(fids)))
        s.commit()
        return _matriz_saida(s, m)

    def _celula(s: Session, lid: str, cid: str, criar: bool = True) -> tuple[MatrizCelula, Matriz]:
        ln = _obter(s, MatrizLinha, lid, "Linha")
        m = _matriz(s, ln.matriz_id)
        cel = s.scalar(select(MatrizCelula).where(MatrizCelula.linha_id == lid, MatrizCelula.coluna_id == cid))
        if cel is None:
            if not any(c["id"] == cid for c in m.colunas):
                raise NaoEncontrado("Coluna não encontrada.")
            cel = MatrizCelula(linha_id=lid, coluna_id=cid, natureza="nao_informada", versao=1)
            s.add(cel)
            s.flush()
        return cel, m

    @app.put("/api/matrizes/linhas/{lid}/celulas/{cid}")
    def atualizar_celula(lid: str, cid: str, dados: CelulaEntrada, s: Session = Depends(sessao)):
        cel, m = _celula(s, lid, cid)
        col = next((c for c in m.colunas if c["id"] == cid), None)
        valor = dados.valor
        if isinstance(valor, str):
            valor = valor.strip() or None
        if col and valor is not None:
            if col["tipo"] == "numero":
                try:
                    valor = float(str(valor).replace(",", "."))
                    valor = int(valor) if valor.is_integer() else valor
                except ValueError as exc:
                    raise ErroEpisteme(f"“{col['nome']}” aceita só números.") from exc
            elif col["tipo"] == "selecao" and valor not in col.get("opcoes", []):
                raise ErroEpisteme(f"Valor fora das opções de “{col['nome']}”.")
            elif col["tipo"] == "estado_revisao" and valor not in ESTADOS_REVISAO:
                raise ErroEpisteme("Estado de revisão inválido.")
            elif col["tipo"] == "documento" and s.get(Documento, str(valor)) is None:
                raise NaoEncontrado("Documento não encontrado.")
        if cel.valor is not None or cel.observacao:
            _versao(s, "celula", cel.id, cel.versao, {"valor": cel.valor, "natureza": cel.natureza, "observacao": cel.observacao,
                    "estado_preenchimento": cel.estado_preenchimento}, "célula editada")
            cel.versao += 1
        if cel.valor is None and not cel.observacao and cel.estado_preenchimento not in (None, "preenchida", "vazia"):
            _versao(s, "celula", cel.id, cel.versao, {"valor": cel.valor, "natureza": cel.natureza, "observacao": cel.observacao,
                    "estado_preenchimento": cel.estado_preenchimento}, "célula editada")
            cel.versao += 1
        cel.valor = valor
        if dados.estado_preenchimento in ("nao_informado", "nao_aplicavel"):
            cel.valor = None
            cel.estado_preenchimento = dados.estado_preenchimento
        else:
            cel.estado_preenchimento = "preenchida" if valor is not None else "vazia"
        if dados.observacao is not None:
            cel.observacao = dados.observacao.strip() or None
        if dados.natureza is not None:
            cel.natureza = dados.natureza
        elif cel.natureza == "nao_informada" and valor is not None:
            tem_fonte = s.scalar(select(func.count()).where(CelulaFonte.celula_id == cel.id))
            cel.natureza = "documental" if tem_fonte else "autoral"
        m.atualizado_em = datetime.now().astimezone()
        s.commit()
        return _matriz_saida(s, m)

    @app.post("/api/matrizes/linhas/{lid}/celulas/{cid}/fontes", status_code=201)
    def adicionar_fonte_celula(lid: str, cid: str, dados: FonteCelulaEntrada, s: Session = Depends(sessao)):
        cel, m = _celula(s, lid, cid)
        fo = _criar_fonte(s, dados.fonte, dados.fonte_id)
        s.add(CelulaFonte(celula_id=cel.id, fonte_id=fo.id, nota=(dados.nota or "").strip() or None))
        if cel.natureza == "nao_informada":
            cel.natureza = "documental"
        col = next((c for c in m.colunas if c["id"] == cid), None)
        if col and col["tipo"] == "trecho" and not cel.valor and fo.trecho:
            cel.valor = fo.trecho
        m.atualizado_em = datetime.now().astimezone()
        s.commit()
        return _matriz_saida(s, m)

    @app.delete("/api/matrizes/celulas/{celid}/fontes/{fid}")
    def remover_fonte_celula(celid: str, fid: str, s: Session = Depends(sessao)):
        cel = _obter(s, MatrizCelula, celid, "Célula")
        ln = _obter(s, MatrizLinha, cel.linha_id, "Linha")
        s.execute(delete(CelulaFonte).where(CelulaFonte.celula_id == celid, CelulaFonte.fonte_id == fid))
        s.execute(delete(FonteDocumental).where(FonteDocumental.id == fid))
        s.commit()
        return _matriz_saida(s, _matriz(s, ln.matriz_id))

    def _conteudos_fichamento(s: Session, f: Fichamento) -> dict[str, dict]:
        """Conteúdos de um fichamento disponíveis para a matriz, cada um com a sua natureza."""
        out: dict[str, dict] = {}
        if f.documento_id:
            out["metadado:documento"] = {"rotulo": "Documento do fichamento", "valor": f.documento_id, "natureza": "documental",
                                         "exibicao": _titulos(s, [f.documento_id]).get(f.documento_id)}
            m = abnt.metadados_aprovados(s, f.documento_id)
            if m is not None:
                ch = abnt.chamada(s, f.documento_id, None, "sem_numero", None)["texto"].strip("()")
                if m.autores or m.organizadores or m.editores or m.emissor:
                    out["metadado:autor_ano"] = {"rotulo": "Autor/ano (metadados aprovados)", "valor": ch, "natureza": "metadado"}
        rotulos = dict(modelos_padrao.ROTULOS_CAMPOS)
        if f.modelo_id and (mod := s.get(ModeloRegistro, f.modelo_id)):
            rotulos.update({c["id"]: c["nome"] for c in mod.definicao.get("campos", [])})
        for k, v in (f.campos or {}).items():
            out[f"campo:{k}"] = {"rotulo": f"Campo “{rotulos.get(k, k)}” (redação do pesquisador)", "valor": v, "natureza": "autoral",
                                 "campo": k}
        from episteme.api.rotas_fichamentos import ROTULOS_TRECHO  # noqa: PLC0415

        for t in s.execute(select(FichamentoTrecho).where(FichamentoTrecho.fichamento_id == f.id).order_by(FichamentoTrecho.ordem)).scalars():
            out[f"item:{t.id}"] = {"rotulo": ROTULOS_TRECHO.get(t.tipo, t.tipo), "valor": t.texto,
                                   "natureza": "documental" if t.tipo == "citacao_direta" else "autoral",
                                   "tipo_item": t.tipo, "fonte_id": t.fonte_id}
        return out

    def _sugestoes(m: Matriz, conteudos: dict[str, dict]) -> dict[str, dict]:
        """Só correspondências EXPLÍCITAS: coluna de documento ← documento; Autor/ano ← metadados
        aprovados (ou o campo autor/ano do fichamento); coluna com o mesmo significado de um campo do
        fichamento (ex.: campo “Resultados” → coluna Resultados). Itens (citações, paráfrases) nunca
        são distribuídos automaticamente: um trecho teórico não vira “resultado” sem decisão humana."""
        sug: dict[str, dict] = {}
        for c in m.colunas:
            cid, tipo = c["id"], c["tipo"]
            origem, motivo = None, None
            if tipo == "documento" and "metadado:documento" in conteudos:
                origem, motivo = "metadado:documento", "documento do fichamento"
            elif cid == "autor_ano":
                if "metadado:autor_ano" in conteudos:
                    origem, motivo = "metadado:autor_ano", "metadados aprovados do documento"
                elif "campo:autor_ano" in conteudos:
                    origem, motivo = "campo:autor_ano", "campo Autor/ano do fichamento"
            else:
                for chave, ct in conteudos.items():
                    if chave.startswith("campo:") and modelos_padrao.MAPA_FICHAMENTO_COLUNA.get(ct["campo"], ct["campo"]) == cid:
                        origem, motivo = chave, "campo do fichamento com o mesmo significado"
                        break
            if origem and tipo == "selecao" and conteudos[origem]["valor"] not in c.get("opcoes", []):
                origem, motivo = None, None  # valor livre fora das opções: o pesquisador escolhe
            if origem:
                sug[cid] = {"origem": origem, "motivo": motivo}
        return sug

    @app.get("/api/matrizes/{mid}/de-fichamento/previa")
    def previa_de_fichamento(mid: str, fichamento_id: str, s: Session = Depends(sessao)):
        """Prévia do mapeamento fichamento → linha da matriz, antes de gravar."""
        m = _matriz(s, mid)
        f = _obter(s, Fichamento, fichamento_id, "Fichamento")
        conteudos = _conteudos_fichamento(s, f)
        sug = _sugestoes(m, conteudos)
        return {
            "fichamento": {"id": f.id, "titulo": f.titulo, "modalidade": f.modalidade},
            "conteudos": [{"chave": k, **{x: v for x, v in ct.items() if x != "campo"}} for k, ct in conteudos.items()],
            "colunas": [{**c, "sugestao": sug.get(c["id"])} for c in m.colunas],
            "aviso": "Só foram sugeridas correspondências explícitas. Escolha o conteúdo de cada coluna; colunas sem escolha ficam vazias.",
        }

    @app.post("/api/matrizes/{mid}/de-fichamento", status_code=201)
    def linha_de_fichamento(mid: str, dados: DeFichamentoEntrada, s: Session = Depends(sessao)):
        """EVI-007: cria uma linha a partir de um fichamento, sem redigitar, mantendo vínculos e natureza."""
        m = _matriz(s, mid)
        f = _obter(s, Fichamento, dados.fichamento_id, "Fichamento")
        if f.projeto_id not in (None, m.projeto_id):
            raise ErroEpisteme("O fichamento pertence a outro projeto. Reutilize-o neste projeto antes.")
        conteudos = _conteudos_fichamento(s, f)
        if dados.mapeamento is None:
            mapa = {cid: MapeamentoColuna(origem=x["origem"]) for cid, x in _sugestoes(m, conteudos).items()}
        else:
            mapa = dados.mapeamento
        cols = {c["id"]: c for c in m.colunas}
        for cid, mp in mapa.items():
            if cid not in cols:
                raise NaoEncontrado(f"Coluna “{cid}” não existe nesta matriz.")
            if mp.origem and mp.origem not in conteudos:
                raise ErroEpisteme("Conteúdo escolhido não pertence ao fichamento.")
            if mp.origem and cols[cid]["tipo"] == "selecao" and conteudos[mp.origem]["valor"] not in cols[cid].get("opcoes", []):
                raise ErroEpisteme(f"“{cols[cid]['nome']}” aceita só as opções cadastradas.")
            if mp.origem == "metadado:documento" and cols[cid]["tipo"] != "documento":
                raise ErroEpisteme("O documento só pode ir para uma coluna do tipo documento.")
        ordem = (s.scalar(select(func.max(MatrizLinha.ordem)).where(MatrizLinha.matriz_id == mid)) or 0) + 1
        ln = MatrizLinha(matriz_id=mid, ordem=ordem, documento_id=f.documento_id, fichamento_id=f.id)
        s.add(ln)
        s.flush()
        preenchidas = []
        for cid, mp in mapa.items():
            if not mp.origem:
                if mp.estado in ("nao_informado", "nao_aplicavel"):
                    s.add(MatrizCelula(linha_id=ln.id, coluna_id=cid, valor=None, natureza="nao_informada",
                                       estado_preenchimento=mp.estado))
                continue
            ct = conteudos[mp.origem]
            valor = ct["valor"]
            if cols[cid]["tipo"] == "numero":
                try:
                    valor = float(str(valor).replace(",", "."))
                    valor = int(valor) if valor.is_integer() else valor
                except ValueError as exc:
                    raise ErroEpisteme(f"“{cols[cid]['nome']}” aceita só números.") from exc
            obs = {"metadado:autor_ano": "Dos metadados aprovados do documento.",
                   "metadado:documento": None}.get(mp.origem, f"Do fichamento “{f.titulo}” ({ct['rotulo']}).")
            cel = MatrizCelula(linha_id=ln.id, coluna_id=cid, valor=valor, natureza=ct["natureza"], observacao=obs,
                               estado_preenchimento="preenchida")
            s.add(cel)
            s.flush()
            if ct.get("fonte_id"):
                original = s.get(FonteDocumental, ct["fonte_id"])
                if original is not None:
                    fo = fontes.copiar_fonte(s, original)
                    s.add(CelulaFonte(celula_id=cel.id, fonte_id=fo.id))
            preenchidas.append(cid)
        m.atualizado_em = datetime.now().astimezone()
        s.commit()
        out = _matriz_saida(s, m)
        out["colunas_preenchidas"] = preenchidas
        return out

    def _copiar_linhas(s: Session, origem: Matriz, destino: Matriz) -> None:
        for ln in s.execute(select(MatrizLinha).where(MatrizLinha.matriz_id == origem.id)).scalars():
            nl = MatrizLinha(matriz_id=destino.id, ordem=ln.ordem, documento_id=ln.documento_id)
            s.add(nl)
            s.flush()
            for c in s.execute(select(MatrizCelula).where(MatrizCelula.linha_id == ln.id)).scalars():
                nc = MatrizCelula(linha_id=nl.id, coluna_id=c.coluna_id, valor=c.valor, natureza=c.natureza, observacao=c.observacao)
                s.add(nc)
                s.flush()
                for v in s.execute(select(CelulaFonte).where(CelulaFonte.celula_id == c.id)).scalars():
                    fo = fontes.copiar_fonte(s, s.get(FonteDocumental, v.fonte_id))
                    s.add(CelulaFonte(celula_id=nc.id, fonte_id=fo.id, nota=v.nota))

    @app.post("/api/matrizes/{mid}/reutilizar", status_code=201)
    def reutilizar_matriz(mid: str, dados: ReutilizarEntrada, s: Session = Depends(sessao)):
        m = _matriz(s, mid)
        _projeto(s, dados.projeto_id)
        if dados.projeto_id == m.projeto_id:
            raise ErroEpisteme("A matriz já pertence a este projeto.")
        nova = Matriz(projeto_id=dados.projeto_id, titulo=m.titulo, modelo=m.modelo, descricao=m.descricao,
                      colunas=[dict(c) for c in m.colunas], origem_matriz_id=m.id)
        s.add(nova)
        s.flush()
        _copiar_linhas(s, m, nova)
        auditoria.registrar(s, "matriz_reutilizada", "matriz", nova.id, f"origem {m.id}")
        s.commit()
        return _matriz_saida(s, nova)

    @app.get("/api/matrizes/{mid}/versoes")
    def versoes_matriz(mid: str, s: Session = Depends(sessao)):
        m = _matriz(s, mid)
        regs = s.execute(select(RegistroVersao).where(RegistroVersao.entidade == "matriz", RegistroVersao.entidade_id == mid)
                         .order_by(RegistroVersao.versao.desc())).scalars().all()
        return {"versao_atual": m.versao, "versoes": [{"versao": r.versao, "motivo": r.motivo, "criado_em": r.criado_em, "dados": r.dados} for r in regs]}

    @app.get("/api/matrizes/celulas/{celid}/versoes")
    def versoes_celula(celid: str, s: Session = Depends(sessao)):
        c = _obter(s, MatrizCelula, celid, "Célula")
        regs = s.execute(select(RegistroVersao).where(RegistroVersao.entidade == "celula", RegistroVersao.entidade_id == celid)
                         .order_by(RegistroVersao.versao.desc())).scalars().all()
        return {"versao_atual": c.versao, "versoes": [{"versao": r.versao, "motivo": r.motivo, "criado_em": r.criado_em, "dados": r.dados} for r in regs]}

    def _texto_celula(cel: dict | None, col: dict) -> str:
        if not cel:
            return ""
        if cel.get("estado_preenchimento") in ("nao_informado", "nao_aplicavel"):
            return ROTULOS_PREENCHIMENTO[cel["estado_preenchimento"]]
        v = cel.get("exibicao") or cel.get("valor")
        return "" if v is None else str(v)

    def _papel_celula(col: dict, cel: dict) -> str:
        """008 (§4): distingue a célula que só identifica o documento da linha da célula documental que exige fonte."""
        if col.get("tipo") == "documento":
            return "Identifica o documento da linha (não exige fonte)"
        return {"documental": "Conteúdo documental (exige fonte)", "autoral": "Formulação do pesquisador (fonte opcional)",
                "metadado": "Metadados aprovados do documento", "nao_informada": "Não informada"}.get(cel["natureza"], cel["natureza"])

    @app.get("/api/matrizes/{mid}/exportar")
    def exportar_matriz(mid: str, formato: str = Query(default="xlsx", pattern="^(xlsx|md)$"),
                        modo: str = Query(default="final", pattern="^(final|rascunho)$"), s: Session = Depends(sessao)):
        m = _matriz(s, mid)
        d = _matriz_saida(s, m)
        # 007 (§7): a coluna que identifica o documento leva o título completo (da linha, se a célula estiver
        # vazia) e, ao lado, a referência ABNT montada só com metadados aprovados (nunca inventada).
        cols_doc = [c["id"] for c in m.colunas if c.get("tipo") == "documento"]
        cab = []
        for c in m.colunas:
            cab.append(c["nome"])
            if c["id"] in cols_doc:
                cab.append(f"{c['nome']}: referência (ABNT, metadados aprovados)")
        refs_cache: dict[str, str] = {}

        def _ref_doc(did: str | None) -> str:
            if not did:
                return ""
            if did not in refs_cache:
                r = abnt.referencia(s, did)
                refs_cache[did] = r["texto"] if r["completa"] else (
                    f"{r['texto']} [REFERÊNCIA INCOMPLETA: {'; '.join(r['pendencias'])}]" if r["texto"] else
                    f"[REFERÊNCIA INDISPONÍVEL: {'; '.join(r['pendencias']) or 'metadados não aprovados'}]")
            return refs_cache[did]

        linhas, fontes_ln, docs, pend = [], [], set(), []
        for i, ln in enumerate(d["linhas"], start=1):
            valores = []
            for c in m.colunas:
                cel = ln["celulas"].get(c["id"])
                if c["id"] in cols_doc:
                    did = (cel or {}).get("valor") if cel and isinstance(cel.get("valor"), str) and cel.get("exibicao") else ln["documento_id"]
                    texto = _texto_celula(cel, c) if cel and cel.get("valor") not in (None, "") else (ln["documento_titulo"] or "")
                    valores += [texto, _ref_doc(did)]
                    if did:
                        docs.add(did)
                else:
                    valores.append(_texto_celula(cel, c))
            linhas.append(valores)
            if ln["documento_id"]:
                docs.add(ln["documento_id"])
            for c in m.colunas:
                cel = ln["celulas"].get(c["id"])
                if not cel:
                    continue
                papel = _papel_celula(c, cel)
                if not cel["fontes"]:
                    if cel["valor"] not in (None, "") or cel.get("estado_preenchimento") in ("nao_informado", "nao_aplicavel"):
                        situacao = ("SEM SUPORTE DOCUMENTAL: conteúdo documental sem fonte vinculada" if cel["sem_suporte_documental"] else
                                    ROTULOS_PREENCHIMENTO.get(cel.get("estado_preenchimento") or "", "") or
                                    ("não exige fonte" if c.get("tipo") == "documento" or cel["natureza"] in ("autoral", "metadado") else "sem fonte vinculada"))
                        fontes_ln.append([i, c["nome"], ROTULOS_NATUREZA.get(cel["natureza"], cel["natureza"]), papel, "—",
                                          "", "", "", "", "", situacao, "", "", cel["observacao"] or ""])
                    continue
                nf = len(cel["fontes"])
                for k, fo in enumerate(cel["fontes"], start=1):
                    if fo["documento_id"]:
                        docs.add(fo["documento_id"])
                    integ = fo.get("integridade") or {"estado": "nao_se_aplica", "motivos": []}
                    if integ["estado"] == "bloqueada":
                        pend.append({"linha": i, "coluna": c["nome"], "fonte_id": fo["id"], "trecho": (fo["trecho"] or "")[:160],
                                     "motivos": integ["motivos"]})
                    fontes_ln.append([
                        i, c["nome"], ROTULOS_NATUREZA.get(cel["natureza"], cel["natureza"]), papel, f"{k} de {nf}",
                        fo.get("documento_titulo") or fo["documento_id"] or "documento removido",
                        fo["pagina"] or "", f"{fo['pagina_editorial'] or '—'} ({ROTULOS_EDITORIAL.get(fo['pagina_editorial_origem'], '')})",
                        fo["trecho"], fontes.ROTULOS_ORIGEM_TEXTO.get(fo["origem_texto"] or "", fo["origem_texto"] or "—"),
                        fontes.estado_verificacao(fo, integ),
                        ROTULOS_VERIFICACAO.get(fo["verificacao"], fo["verificacao"]) or "—",
                        ("NÃO VERIFICADA — " + "; ".join(integ["motivos"])) if integ["estado"] == "bloqueada" else
                        ("válida" if integ["estado"] == "valida" else "não se aplica"),
                        "; ".join(x for x in (fo.get("nota"), fo.get("conferencia_justificativa"), cel["observacao"]) if x),
                    ])
        refs = [abnt.referencia(s, did) for did in sorted(docs)]
        verificar_exportacao(pend, modo)
        cab_f = ["Linha", "Coluna", "Natureza do conteúdo", "Papel da célula", "Fonte (n de N)", "Documento", "Página física",
                 "Página editorial (origem)", "Trecho", "Origem do texto", "Estado de verificação", "Conferência automática (detalhe)",
                 "Integridade da citação", "Notas"]
        cab_r = ["Referência (ABNT, metadados aprovados)", "Completa", "Pendências"]
        lin_r = [[r["texto"], "sim" if r["completa"] else "não", "; ".join(r["pendencias"])] for r in sorted(refs, key=lambda r: r["texto"].casefold())]
        nome = "".join(ch if ch.isalnum() or ch in "-_ " else "_" for ch in m.titulo)[:80].strip() or "matriz"
        if formato == "md":
            blocos = [("titulo", m.titulo), *cabecalho_rascunho(pend), ("nota", f"Versão {m.versao}. Exportado pelo Episteme."), ("tabela", (cab, linhas)),
                      ("secao", "Rastreabilidade por célula"), ("tabela", (cab_f, fontes_ln)), ("secao", "Referências"), ("tabela", (cab_r, lin_r))]
            return Response(exportacao.markdown(blocos).encode("utf-8"), media_type="text/markdown; charset=utf-8",
                            headers=exportacao.cabecalho_anexo(nome, "md"))
        abas = [(m.titulo, cab, linhas), ("Rastreabilidade", cab_f, fontes_ln), ("Referências", cab_r, lin_r)]
        if pend:
            nome += " (rascunho)"
            abas.insert(0, ("RASCUNHO - pendências", ["Linha", "Coluna", "Trecho", "Motivo"],
                            [[x["linha"], x["coluna"], x["trecho"], "[RASCUNHO] " + "; ".join(x["motivos"])] for x in pend]))
        conteudo = exportacao.xlsx(abas, m.titulo)
        return Response(conteudo, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                        headers=exportacao.cabecalho_anexo(nome, "xlsx"))

    # ================== CONCEITOS ==================
    def _conceito_saida(s: Session, c: Conceito) -> dict:
        defs = s.execute(select(DefinicaoConceito).where(DefinicaoConceito.conceito_id == c.id).order_by(DefinicaoConceito.criado_em)).scalars().all()
        fts = {f.id: f for f in s.execute(select(FonteDocumental).where(FonteDocumental.id.in_([d.fonte_id for d in defs if d.fonte_id]))).scalars()}
        titulos = _titulos(s, sorted({f.documento_id for f in fts.values() if f.documento_id}))
        rels = s.execute(select(RelacaoDefinicao).where(RelacaoDefinicao.conceito_id == c.id)).scalars().all()
        return {
            "id": c.id, "projeto_id": c.projeto_id, "nome": c.nome, "observacoes": c.observacoes, "versao": c.versao,
            "origem_conceito_id": c.origem_conceito_id, "atualizado_em": c.atualizado_em,
            "definicoes": [{"id": d.id, "texto": d.texto, "natureza": d.natureza, "autor": d.autor, "ano": d.ano,
                            "referencial": d.referencial, "observacoes": d.observacoes,
                            "fonte": fontes.fonte_saida(fts.get(d.fonte_id or ""), titulos),
                            "integridade": fontes.integridade(fts.get(d.fonte_id or ""), d.natureza == "citacao_direta")} for d in defs],
            "relacoes": [{"id": r.id, "origem_id": r.origem_id, "destino_id": r.destino_id, "tipo": r.tipo, "nota": r.nota} for r in rels],
        }

    @app.get("/api/projetos/{pid}/conceitos")
    def listar_conceitos(pid: str, s: Session = Depends(sessao)):
        _projeto(s, pid)
        n = dict(s.execute(select(DefinicaoConceito.conceito_id, func.count()).group_by(DefinicaoConceito.conceito_id)).all())
        return [{"id": c.id, "nome": c.nome, "num_definicoes": n.get(c.id, 0), "origem_conceito_id": c.origem_conceito_id, "versao": c.versao}
                for c in s.execute(select(Conceito).where(Conceito.projeto_id == pid).order_by(Conceito.nome)).scalars()]

    @app.post("/api/projetos/{pid}/conceitos", status_code=201)
    def criar_conceito(pid: str, dados: ConceitoEntrada, s: Session = Depends(sessao)):
        _projeto(s, pid)
        c = Conceito(projeto_id=pid, nome=dados.nome.strip(), observacoes=dados.observacoes)
        s.add(c)
        s.commit()
        return _conceito_saida(s, c)

    @app.get("/api/conceitos/{cid}")
    def obter_conceito(cid: str, s: Session = Depends(sessao)):
        return _conceito_saida(s, _obter(s, Conceito, cid, "Conceito"))

    def _versionar_conceito(s: Session, c: Conceito, motivo: str) -> None:
        d = _conceito_saida(s, c)
        _versao(s, "conceito", c.id, c.versao, {k: d[k] for k in ("nome", "observacoes", "definicoes", "relacoes")}, motivo)
        c.versao += 1

    @app.put("/api/conceitos/{cid}")
    def atualizar_conceito(cid: str, dados: ConceitoEntrada, s: Session = Depends(sessao)):
        c = _obter(s, Conceito, cid, "Conceito")
        _versionar_conceito(s, c, "conceito editado")
        c.nome, c.observacoes = dados.nome.strip(), dados.observacoes
        s.commit()
        return _conceito_saida(s, c)

    @app.delete("/api/conceitos/{cid}")
    def excluir_conceito(cid: str, s: Session = Depends(sessao)):
        c = _obter(s, Conceito, cid, "Conceito")
        fids = [d.fonte_id for d in s.execute(select(DefinicaoConceito).where(DefinicaoConceito.conceito_id == cid)).scalars() if d.fonte_id]
        s.delete(c)
        s.flush()
        if fids:
            s.execute(delete(FonteDocumental).where(FonteDocumental.id.in_(fids)))
        s.commit()
        return {"excluido": cid}

    @app.post("/api/conceitos/{cid}/definicoes", status_code=201)
    def adicionar_definicao(cid: str, dados: DefinicaoEntrada, s: Session = Depends(sessao)):
        c = _obter(s, Conceito, cid, "Conceito")
        _versionar_conceito(s, c, "definição adicionada")
        fo = fonte_de_entrada(s, dados.fonte, dados.texto if dados.natureza == "citacao_direta" else "")
        texto = dados.texto.strip()
        if dados.natureza == "citacao_direta":
            if fo is None:
                raise ErroEpisteme("Uma definição em citação direta precisa de documento e página de origem.")
            texto = fo.trecho
        if not texto:
            raise ErroEpisteme("Informe o texto da definição.")
        s.add(DefinicaoConceito(conceito_id=cid, texto=texto, natureza=dados.natureza, autor=dados.autor, ano=dados.ano,
                                referencial=dados.referencial, observacoes=dados.observacoes, fonte_id=fo.id if fo else None))
        s.commit()
        return _conceito_saida(s, c)

    @app.delete("/api/definicoes/{did}")
    def excluir_definicao(did: str, s: Session = Depends(sessao)):
        d = _obter(s, DefinicaoConceito, did, "Definição")
        c = _obter(s, Conceito, d.conceito_id, "Conceito")
        _versionar_conceito(s, c, "definição removida")
        fid = d.fonte_id
        s.delete(d)
        s.flush()
        if fid:
            s.execute(delete(FonteDocumental).where(FonteDocumental.id == fid))
        s.commit()
        return _conceito_saida(s, c)

    @app.put("/api/definicoes/{did}")
    def atualizar_definicao(did: str, dados: DefinicaoAtualizacao, s: Session = Depends(sessao)):
        """Edição de uma definição com versão do conceito. Corrigir a natureza (ex.: registrada por
        engano como citação direta) não exige excluir e recriar."""
        d = _obter(s, DefinicaoConceito, did, "Definição")
        c = _obter(s, Conceito, d.conceito_id, "Conceito")
        _versionar_conceito(s, c, dados.motivo or "definição editada")
        campos = dados.model_fields_set
        for k in ("autor", "ano", "referencial", "observacoes"):
            if k in campos:
                v = getattr(dados, k)
                setattr(d, k, (v or "").strip() or None)
        antiga_fonte = None
        if dados.remover_fonte and d.fonte_id:
            antiga_fonte, d.fonte_id = d.fonte_id, None
        if dados.fonte is not None:
            nova = fonte_de_entrada(s, dados.fonte, (dados.texto if dados.texto is not None else d.texto)
                                    if (dados.natureza or d.natureza) == "citacao_direta" else "")
            if nova is None:
                raise ErroEpisteme("Informe o documento ou escolha uma fonte registrada.")
            antiga_fonte, d.fonte_id = d.fonte_id, nova.id
        natureza = dados.natureza or d.natureza
        texto = dados.texto.strip() if dados.texto is not None else d.texto
        fo = s.get(FonteDocumental, d.fonte_id) if d.fonte_id else None
        if natureza == "citacao_direta":
            if fo is None:
                raise ErroEpisteme("Uma definição em citação direta precisa de documento e página de origem.")
            if d.natureza != "citacao_direta" or dados.texto is not None or dados.fonte is not None:
                # o texto passa a ser afirmado (ou reafirmado) como literal: nova conferência
                if not fontes.alterar_fonte(s, fo, trecho=texto or fo.trecho, motivo="definição em citação direta"):
                    if d.natureza != "citacao_direta":
                        fontes.invalidar_conferencia(fo)
                        fontes.verificar(s, fo)
                texto = fo.trecho
        if not (texto or "").strip():
            raise ErroEpisteme("Informe o texto da definição.")
        d.natureza, d.texto = natureza, texto
        if antiga_fonte:
            s.flush()
            s.execute(delete(FonteDocumental).where(FonteDocumental.id == antiga_fonte))
        s.commit()
        return _conceito_saida(s, c)

    @app.get("/api/conceitos/{cid}/versoes")
    def versoes_conceito(cid: str, s: Session = Depends(sessao)):
        c = _obter(s, Conceito, cid, "Conceito")
        regs = s.execute(select(RegistroVersao).where(RegistroVersao.entidade == "conceito", RegistroVersao.entidade_id == cid)
                         .order_by(RegistroVersao.versao.desc())).scalars().all()
        return {"versao_atual": c.versao, "versoes": [{"versao": r.versao, "motivo": r.motivo, "criado_em": r.criado_em, "dados": r.dados} for r in regs]}

    @app.put("/api/relacoes-definicao/{rid}")
    def atualizar_relacao(rid: str, dados: RelacaoAtualizacao, s: Session = Depends(sessao)):
        r = _obter(s, RelacaoDefinicao, rid, "Relação")
        c = _obter(s, Conceito, r.conceito_id, "Conceito")
        _versionar_conceito(s, c, "relação editada")
        if dados.tipo:
            r.tipo = dados.tipo
        if "nota" in dados.model_fields_set:
            r.nota = (dados.nota or "").strip() or None
        s.commit()
        return _conceito_saida(s, c)

    @app.post("/api/conceitos/{cid}/relacoes", status_code=201)
    def relacionar_definicoes(cid: str, dados: RelacaoEntrada, s: Session = Depends(sessao)):
        c = _obter(s, Conceito, cid, "Conceito")
        ids = {d.id for d in s.execute(select(DefinicaoConceito).where(DefinicaoConceito.conceito_id == cid)).scalars()}
        if dados.origem_id not in ids or dados.destino_id not in ids or dados.origem_id == dados.destino_id:
            raise ErroEpisteme("Escolha duas definições diferentes deste conceito.")
        s.add(RelacaoDefinicao(conceito_id=cid, origem_id=dados.origem_id, destino_id=dados.destino_id, tipo=dados.tipo, nota=dados.nota))
        s.commit()
        return _conceito_saida(s, c)

    @app.delete("/api/relacoes-definicao/{rid}")
    def excluir_relacao(rid: str, s: Session = Depends(sessao)):
        r = _obter(s, RelacaoDefinicao, rid, "Relação")
        c = _obter(s, Conceito, r.conceito_id, "Conceito")
        _versionar_conceito(s, c, "relação removida")
        s.delete(r)
        s.commit()
        return _conceito_saida(s, c)

    @app.post("/api/conceitos/{cid}/reutilizar", status_code=201)
    def reutilizar_conceito(cid: str, dados: ReutilizarEntrada, s: Session = Depends(sessao)):
        c = _obter(s, Conceito, cid, "Conceito")
        _projeto(s, dados.projeto_id)
        if dados.projeto_id == c.projeto_id:
            raise ErroEpisteme("O conceito já pertence a este projeto.")
        novo = Conceito(projeto_id=dados.projeto_id, nome=c.nome, observacoes=c.observacoes, origem_conceito_id=c.id)
        s.add(novo)
        s.flush()
        mapa = {}
        for d in s.execute(select(DefinicaoConceito).where(DefinicaoConceito.conceito_id == cid)).scalars():
            fo = fontes.copiar_fonte(s, s.get(FonteDocumental, d.fonte_id)) if d.fonte_id else None
            nd = DefinicaoConceito(conceito_id=novo.id, texto=d.texto, natureza=d.natureza, autor=d.autor, ano=d.ano,
                                   referencial=d.referencial, observacoes=d.observacoes, fonte_id=fo.id if fo else None)
            s.add(nd)
            s.flush()
            mapa[d.id] = nd.id
        for r in s.execute(select(RelacaoDefinicao).where(RelacaoDefinicao.conceito_id == cid)).scalars():
            s.add(RelacaoDefinicao(conceito_id=novo.id, origem_id=mapa[r.origem_id], destino_id=mapa[r.destino_id], tipo=r.tipo, nota=r.nota))
        s.commit()
        return _conceito_saida(s, novo)

    # ================== ARGUMENTOS ==================
    def _argumento_saida(s: Session, a: Argumento) -> dict:
        evs = s.execute(select(ArgumentoEvidencia).where(ArgumentoEvidencia.argumento_id == a.id).order_by(ArgumentoEvidencia.criado_em)).scalars().all()
        fts = {f.id: f for f in s.execute(select(FonteDocumental).where(FonteDocumental.id.in_([e.fonte_id for e in evs if e.fonte_id]))).scalars()}
        titulos = _titulos(s, sorted({f.documento_id for f in fts.values() if f.documento_id}))
        notas = s.execute(select(ArgumentoNota).where(ArgumentoNota.argumento_id == a.id).order_by(ArgumentoNota.criado_em)).scalars().all()
        grupos = {r: [] for r in RELACOES_EVIDENCIA}
        for e in evs:
            grupos[e.relacao].append({"id": e.id, "relacao": e.relacao, "nota": e.nota, "fonte": fontes.fonte_saida(fts.get(e.fonte_id or ""), titulos),
                                      "integridade": _integ_trecho(fts.get(e.fonte_id or ""))})
        return {
            "id": a.id, "projeto_id": a.projeto_id, "enunciado": a.enunciado, "observacoes": a.observacoes, "versao": a.versao,
            "origem_argumento_id": a.origem_argumento_id, "atualizado_em": a.atualizado_em,
            "evidencias": grupos, "contagens": {r: len(v) for r, v in grupos.items()},
            "aviso_contagem": "As contagens indicam apenas quantas evidências foram registradas; não expressam grau de verdade nem força do argumento.",
            "notas": [{"id": n.id, "tipo": n.tipo, "texto": n.texto, "criado_em": n.criado_em} for n in notas],
            "rotulos_relacao": {"favoravel": "Favorável", "contraria": "Contrária", "contextual": "Contextual", "limitadora": "Limitadora"},
        }

    @app.get("/api/projetos/{pid}/argumentos")
    def listar_argumentos(pid: str, s: Session = Depends(sessao)):
        _projeto(s, pid)
        cont = defaultdict(lambda: {r: 0 for r in RELACOES_EVIDENCIA})
        for aid, rel, n in s.execute(select(ArgumentoEvidencia.argumento_id, ArgumentoEvidencia.relacao, func.count())
                                     .group_by(ArgumentoEvidencia.argumento_id, ArgumentoEvidencia.relacao)).all():
            cont[aid][rel] = n
        return [{"id": a.id, "enunciado": a.enunciado, "contagens": cont[a.id], "versao": a.versao, "origem_argumento_id": a.origem_argumento_id}
                for a in s.execute(select(Argumento).where(Argumento.projeto_id == pid).order_by(Argumento.criado_em)).scalars()]

    @app.post("/api/projetos/{pid}/argumentos", status_code=201)
    def criar_argumento(pid: str, dados: ArgumentoEntrada, s: Session = Depends(sessao)):
        _projeto(s, pid)
        a = Argumento(projeto_id=pid, enunciado=dados.enunciado.strip(), observacoes=dados.observacoes)
        s.add(a)
        s.commit()
        return _argumento_saida(s, a)

    @app.get("/api/argumentos/{aid}")
    def obter_argumento(aid: str, s: Session = Depends(sessao)):
        return _argumento_saida(s, _obter(s, Argumento, aid, "Argumento"))

    def _versionar_argumento(s: Session, a: Argumento, motivo: str) -> None:
        d = _argumento_saida(s, a)
        _versao(s, "argumento", a.id, a.versao, {k: d[k] for k in ("enunciado", "observacoes", "evidencias", "notas")}, motivo)
        a.versao += 1

    @app.put("/api/argumentos/{aid}")
    def atualizar_argumento(aid: str, dados: ArgumentoEntrada, s: Session = Depends(sessao)):
        a = _obter(s, Argumento, aid, "Argumento")
        _versionar_argumento(s, a, "argumento editado")
        a.enunciado, a.observacoes = dados.enunciado.strip(), dados.observacoes
        s.commit()
        return _argumento_saida(s, a)

    @app.delete("/api/argumentos/{aid}")
    def excluir_argumento(aid: str, s: Session = Depends(sessao)):
        a = _obter(s, Argumento, aid, "Argumento")
        fids = [e.fonte_id for e in s.execute(select(ArgumentoEvidencia).where(ArgumentoEvidencia.argumento_id == aid)).scalars() if e.fonte_id]
        s.delete(a)
        s.flush()
        if fids:
            s.execute(delete(FonteDocumental).where(FonteDocumental.id.in_(fids)))
        s.commit()
        return {"excluido": aid}

    @app.post("/api/argumentos/{aid}/evidencias", status_code=201)
    def adicionar_evidencia(aid: str, dados: EvidenciaEntrada, s: Session = Depends(sessao)):
        a = _obter(s, Argumento, aid, "Argumento")
        _versionar_argumento(s, a, "evidência adicionada")
        fo = _criar_fonte(s, dados.fonte, dados.fonte_id)
        s.add(ArgumentoEvidencia(argumento_id=aid, relacao=dados.relacao, fonte_id=fo.id, nota=(dados.nota or "").strip() or None))
        s.commit()
        return _argumento_saida(s, a)

    @app.delete("/api/argumentos/evidencias/{eid}")
    def excluir_evidencia(eid: str, s: Session = Depends(sessao)):
        e = _obter(s, ArgumentoEvidencia, eid, "Evidência")
        a = _obter(s, Argumento, e.argumento_id, "Argumento")
        _versionar_argumento(s, a, "evidência removida")
        fid = e.fonte_id
        s.delete(e)
        s.flush()
        if fid:
            s.execute(delete(FonteDocumental).where(FonteDocumental.id == fid))
        s.commit()
        return _argumento_saida(s, a)

    @app.put("/api/argumentos/evidencias/{eid}")
    def atualizar_evidencia(eid: str, dados: EvidenciaAtualizacao, s: Session = Depends(sessao)):
        """Reclassificar a evidência, registrar a justificativa da relação ou trocar a fonte, com histórico."""
        e = _obter(s, ArgumentoEvidencia, eid, "Evidência")
        a = _obter(s, Argumento, e.argumento_id, "Argumento")
        _versionar_argumento(s, a, "evidência editada" + (f" ({e.relacao} → {dados.relacao})" if dados.relacao and dados.relacao != e.relacao else ""))
        if dados.relacao:
            e.relacao = dados.relacao
        if "nota" in dados.model_fields_set:
            e.nota = (dados.nota or "").strip() or None
        if dados.fonte is not None:
            nova = fonte_de_entrada(s, dados.fonte)
            if nova is None:
                raise ErroEpisteme("Informe o documento ou escolha uma fonte registrada.")
            antiga, e.fonte_id = e.fonte_id, nova.id
            if antiga:
                s.flush()
                s.execute(delete(FonteDocumental).where(FonteDocumental.id == antiga))
        s.commit()
        return _argumento_saida(s, a)

    @app.put("/api/argumentos/notas/{nid}")
    def atualizar_nota_argumento(nid: str, dados: NotaArgumentoAtualizacao, s: Session = Depends(sessao)):
        n = _obter(s, ArgumentoNota, nid, "Nota")
        a = _obter(s, Argumento, n.argumento_id, "Argumento")
        _versionar_argumento(s, a, "nota editada")
        if dados.tipo:
            n.tipo = dados.tipo
        if dados.texto is not None:
            n.texto = dados.texto.strip()
        s.commit()
        return _argumento_saida(s, a)

    @app.get("/api/argumentos/{aid}/versoes")
    def versoes_argumento(aid: str, s: Session = Depends(sessao)):
        a = _obter(s, Argumento, aid, "Argumento")
        regs = s.execute(select(RegistroVersao).where(RegistroVersao.entidade == "argumento", RegistroVersao.entidade_id == aid)
                         .order_by(RegistroVersao.versao.desc())).scalars().all()
        return {"versao_atual": a.versao, "versoes": [{"versao": r.versao, "motivo": r.motivo, "criado_em": r.criado_em, "dados": r.dados} for r in regs]}

    @app.post("/api/argumentos/{aid}/notas", status_code=201)
    def adicionar_nota_argumento(aid: str, dados: NotaArgumentoEntrada, s: Session = Depends(sessao)):
        a = _obter(s, Argumento, aid, "Argumento")
        _versionar_argumento(s, a, "nota adicionada")
        s.add(ArgumentoNota(argumento_id=aid, tipo=dados.tipo, texto=dados.texto.strip()))
        s.commit()
        return _argumento_saida(s, a)

    @app.delete("/api/argumentos/notas/{nid}")
    def excluir_nota_argumento(nid: str, s: Session = Depends(sessao)):
        n = _obter(s, ArgumentoNota, nid, "Nota")
        a = _obter(s, Argumento, n.argumento_id, "Argumento")
        _versionar_argumento(s, a, "nota removida")
        s.delete(n)
        s.commit()
        return _argumento_saida(s, a)

    @app.post("/api/argumentos/{aid}/reutilizar", status_code=201)
    def reutilizar_argumento(aid: str, dados: ReutilizarEntrada, s: Session = Depends(sessao)):
        a = _obter(s, Argumento, aid, "Argumento")
        _projeto(s, dados.projeto_id)
        if dados.projeto_id == a.projeto_id:
            raise ErroEpisteme("O argumento já pertence a este projeto.")
        novo = Argumento(projeto_id=dados.projeto_id, enunciado=a.enunciado, observacoes=a.observacoes, origem_argumento_id=a.id)
        s.add(novo)
        s.flush()
        for e in s.execute(select(ArgumentoEvidencia).where(ArgumentoEvidencia.argumento_id == aid)).scalars():
            fo = fontes.copiar_fonte(s, s.get(FonteDocumental, e.fonte_id)) if e.fonte_id else None
            s.add(ArgumentoEvidencia(argumento_id=novo.id, relacao=e.relacao, fonte_id=fo.id if fo else None, nota=e.nota))
        for n in s.execute(select(ArgumentoNota).where(ArgumentoNota.argumento_id == aid)).scalars():
            s.add(ArgumentoNota(argumento_id=novo.id, tipo=n.tipo, texto=n.texto))
        s.commit()
        return _argumento_saida(s, novo)

    # ================== exportação dos bancos ==================
    def _local(fo: dict | None) -> str:
        if not fo:
            return "sem fonte documental"
        return (f"{fo.get('documento_titulo') or 'documento'}, página física {fo['pagina'] or '—'}, página editorial "
                f"{fo['pagina_editorial'] or '—'} ({ROTULOS_EDITORIAL.get(fo['pagina_editorial_origem'], '')}); "
                f"conferência automática: {ROTULOS_VERIFICACAO.get(fo['verificacao'], fo['verificacao'])}; "
                f"{'conferido' if fo['conferido_em'] else 'não conferido'} pelo pesquisador")

    def _baixar(blocos, formato, nome, titulo):
        seguro = "".join(ch if ch.isalnum() or ch in "-_ " else "_" for ch in nome)[:80].strip() or "exportacao"
        if formato == "md":
            return Response(exportacao.markdown(blocos).encode("utf-8"), media_type="text/markdown; charset=utf-8",
                            headers=exportacao.cabecalho_anexo(seguro, "md"))
        return Response(exportacao.docx(blocos, titulo), media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                        headers=exportacao.cabecalho_anexo(seguro, "docx"))

    def _chamada_fonte(s: Session, fo: dict | None) -> str:
        if not fo or not fo.get("documento_id"):
            return ""
        return abnt.chamada(s, fo["documento_id"], fo["pagina_editorial"], fo["pagina_editorial_origem"], fo["pagina"])["texto"]

    @app.get("/api/projetos/{pid}/conceitos/exportar")
    def exportar_conceitos(pid: str, formato: str = Query(default="docx", pattern="^(docx|md)$"),
                           modo: str = Query(default="final", pattern="^(final|rascunho)$"), s: Session = Depends(sessao)):
        p = _projeto(s, pid)
        pend: list[dict] = []
        B: list[tuple] = [("titulo", f"Banco de conceitos — {p.titulo}"),
                          ("nota", "Definições registradas por autor. Nenhuma definição foi consolidada automaticamente.")]
        for c in s.execute(select(Conceito).where(Conceito.projeto_id == pid).order_by(Conceito.nome)).scalars():
            d = _conceito_saida(s, c)
            B.append(("secao", c.nome))
            if c.observacoes:
                B += [("rotulo", "Observação do pesquisador"), exportacao.p(c.observacoes)]
            for df in d["definicoes"]:
                B.append(("subsecao", " ".join(x for x in (df["autor"] or "Autor não informado", f"({df['ano']})" if df["ano"] else "") if x)))
                if df["natureza"] == "citacao_direta":
                    B.append(("rotulo", "Citação direta"))
                    if df["integridade"]["estado"] == "bloqueada":
                        pend.append({"conceito": c.nome, "definicao_id": df["id"], "trecho": df["texto"][:160], "motivos": df["integridade"]["motivos"]})
                        B.append(("alerta", "CITAÇÃO NÃO VERIFICADA — não usar como citação acadêmica: " + "; ".join(df["integridade"]["motivos"]) + "."))
                    B += exportacao.citacao_abnt(df["texto"], _chamada_fonte(s, df["fonte"]), (df["fonte"] or {}).get("formato_citacao"))
                else:
                    B += [("rotulo", ROTULOS_NATUREZA_DEF.get(df["natureza"], df["natureza"])), exportacao.p(df["texto"])]
                if df["referencial"]:
                    B.append(("nota", f"Referencial: {df['referencial']}"))
                B.append(("nota", _local(df["fonte"])))
            nomes = {df["id"]: (df["autor"] or "definição") for df in d["definicoes"]}
            for r in d["relacoes"]:
                B.append(("nota", f"Relação ({r['tipo']}) registrada pelo pesquisador: {nomes.get(r['origem_id'])} × {nomes.get(r['destino_id'])}"
                                  + (f" — {r['nota']}" if r["nota"] else "")))
        verificar_exportacao(pend, modo)
        B = B[:1] + cabecalho_rascunho(pend) + B[1:]
        return _baixar(B, formato, f"Conceitos - {p.titulo}" + (" (rascunho)" if pend else ""), p.titulo)

    @app.get("/api/projetos/{pid}/argumentos/exportar")
    def exportar_argumentos(pid: str, formato: str = Query(default="docx", pattern="^(docx|md)$"),
                            modo: str = Query(default="final", pattern="^(final|rascunho)$"), s: Session = Depends(sessao)):
        p = _projeto(s, pid)
        pend: list[dict] = []
        B: list[tuple] = [("titulo", f"Banco de argumentos — {p.titulo}")]
        for a in s.execute(select(Argumento).where(Argumento.projeto_id == pid).order_by(Argumento.criado_em)).scalars():
            d = _argumento_saida(s, a)
            B += [("secao", a.enunciado), ("rotulo", "Argumento formulado pelo pesquisador")]
            for rel, itens in d["evidencias"].items():
                if not itens:
                    continue
                B.append(("subsecao", f"Evidências {ROTULOS_RELACAO[rel].lower()} ({len(itens)} registrada(s))"))
                for e in itens:
                    if e["fonte"] and e["fonte"]["trecho"]:
                        if e["integridade"]["estado"] == "bloqueada":
                            pend.append({"argumento": a.enunciado[:120], "evidencia_id": e["id"], "trecho": e["fonte"]["trecho"][:160],
                                         "motivos": e["integridade"]["motivos"]})
                            B.append(("alerta", "CITAÇÃO NÃO VERIFICADA — não usar como citação acadêmica: " + "; ".join(e["integridade"]["motivos"]) + "."))
                        B += exportacao.citacao_abnt(e["fonte"]["trecho"], _chamada_fonte(s, e["fonte"]), e["fonte"].get("formato_citacao"))
                    B.append(("nota", _local(e["fonte"])))
                    if e["nota"]:
                        B += [("rotulo", "Justificativa do pesquisador para a relação"), exportacao.p(e["nota"])]
            for n in d["notas"]:
                B += [("rotulo", ROTULOS_NOTA[n["tipo"]] + " do pesquisador"), exportacao.p(n["texto"])]
            B.append(("nota", d["aviso_contagem"]))
        verificar_exportacao(pend, modo)
        B = B[:1] + cabecalho_rascunho(pend) + B[1:]
        return _baixar(B, formato, f"Argumentos - {p.titulo}" + (" (rascunho)" if pend else ""), p.titulo)
