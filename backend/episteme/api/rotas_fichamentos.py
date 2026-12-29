"""Fichamentos (FIC-001..006), fontes documentais rastreáveis e exportação de fichamentos."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime

from fastapi import Depends, FastAPI, Query, Response
from pydantic import BaseModel, Field
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from episteme.config import Configuracao
from episteme.modelos import (
    ESTADOS_REVISAO,
    MODALIDADES_FICHAMENTO,
    TIPOS_TRECHO,
    Anotacao,
    Destaque,
    Documento,
    Fichamento,
    FichamentoTrecho,
    FonteDocumental,
    ModeloRegistro,
    Projeto,
    RegistroVersao,
)
from episteme.servicos import abnt, auditoria, exportacao, fontes, modelos_padrao
from episteme.servicos.busca import _titulos
from episteme.servicos.erros import ErroEpisteme, IntegridadeBloqueada, NaoEncontrado

ROTULOS_TRECHO = {
    "citacao_direta": "Citação direta (texto do documento)",
    "parafrase": "Paráfrase (redação do pesquisador)",
    "sintese": "Síntese (redação do pesquisador)",
    "interpretacao": "Interpretação do pesquisador",
    "comentario_critico": "Comentário crítico do pesquisador",
    "hipotese": "Hipótese do pesquisador",
    "questao": "Questão do pesquisador",
}
ROTULOS_VERIFICACAO = {
    "nao_verificada": "Não verificada",
    "localizada": "Localizada no texto extraído",
    "localizada_normalizada": "Localizada após normalização",
    "ambigua": "Correspondência ambígua",
    "ocr": "Texto de OCR",
    "nao_localizada": "Não localizada",
}
ROTULOS_EDITORIAL = {
    "pesquisador_trecho": "confirmada pelo pesquisador para este trecho",
    "paginacao_confirmada": "paginação editorial confirmada",
    "sem_numero": "página sem numeração editorial",
    "ambigua": "página física com mais de uma página editorial; não confirmada",
    "declarada_arquivo": "rótulo declarado pelo PDF, não conferido",
    "nao_identificada": "página editorial não identificada",
}


class FonteEntrada(BaseModel):
    # reaproveita uma fonte já registrada (de qualquer módulo) por cópia com origem registrada
    reutilizar_fonte_id: str | None = None
    documento_id: str | None = None
    pagina: int | None = Field(default=None, ge=1)
    trecho: str = Field(default="", max_length=20000)
    pagina_editorial: str | None = Field(default=None, max_length=40)
    destaque_id: str | None = None
    origem_texto: str | None = Field(default=None, pattern="^(camada_texto|normalizado|ocr|manual)$")


class TrechoEntrada(BaseModel):
    tipo: str = Field(pattern="^(" + "|".join(TIPOS_TRECHO) + ")$")
    texto: str = Field(default="", max_length=20000)
    fonte: FonteEntrada | None = None


class TrechoAtualizacao(BaseModel):
    tipo: str | None = Field(default=None, pattern="^(" + "|".join(TIPOS_TRECHO) + ")$")
    texto: str | None = Field(default=None, max_length=20000)
    ordem: int | None = None


class FichamentoEntrada(BaseModel):
    projeto_id: str | None = None
    documento_id: str | None = None
    modalidade: str = Field(pattern="^(" + "|".join(MODALIDADES_FICHAMENTO) + ")$")
    modelo_id: str | None = None
    titulo: str | None = Field(default=None, max_length=300)
    campos: dict[str, str] = Field(default_factory=dict)
    temas: list[str] = Field(default_factory=list, max_length=100)
    trechos: list[TrechoEntrada] = Field(default_factory=list, max_length=500)
    de_destaques: list[str] = Field(default_factory=list, max_length=500)
    de_anotacoes: list[str] = Field(default_factory=list, max_length=500)


class FichamentoAtualizacao(BaseModel):
    titulo: str | None = Field(default=None, max_length=300)
    modalidade: str | None = Field(default=None, pattern="^(" + "|".join(MODALIDADES_FICHAMENTO) + ")$")
    campos: dict[str, str] | None = None
    temas: list[str] | None = Field(default=None, max_length=100)
    estado_revisao: str | None = Field(default=None, pattern="^(" + "|".join(ESTADOS_REVISAO) + ")$")
    documento_id: str | None = None
    motivo: str | None = Field(default=None, max_length=200)


class ModeloFichamentoEntrada(BaseModel):
    nome: str = Field(min_length=1, max_length=200)
    modalidade: str = Field(pattern="^(" + "|".join(MODALIDADES_FICHAMENTO) + ")$")
    descricao: str | None = Field(default=None, max_length=2000)
    campos: list[dict] = Field(min_length=1, max_length=60)  # [{"id", "nome"}]


class EditorialEntrada(BaseModel):
    pagina_editorial: str | None = Field(default=None, max_length=40)


class ConferenciaEntrada(BaseModel):
    conferida: bool
    nota: str | None = Field(default=None, max_length=2000)
    resultado: str | None = Field(default=None, pattern="^(confere|diverge)$")
    justificativa: str | None = Field(default=None, max_length=4000)


class FonteAlteracao(BaseModel):
    """Correção de trecho, documento ou localização: gera nova versão e invalida a conferência humana."""
    documento_id: str | None = None
    pagina: int | None = Field(default=None, ge=1)
    trecho: str | None = Field(default=None, max_length=20000)
    pagina_editorial: str | None = Field(default=None, max_length=40)
    motivo: str | None = Field(default=None, max_length=200)
    # 006-D (E80): formato da citação direta decidido pelo pesquisador ("" volta ao critério automático)
    formato_citacao: str | None = Field(default=None, pattern="^(curta|longa|)$")


class ReutilizarEntrada(BaseModel):
    projeto_id: str


def fonte_de_entrada(s: Session, entrada: FonteEntrada | None, trecho_padrao: str = "") -> FonteDocumental | None:
    """Cria a fonte de um conteúdo a partir da entrada do componente de seleção de fontes:
    reaproveitando uma fonte registrada (cópia com ``origem_fonte_id``), um destaque, ou
    documento/página/trecho informados."""
    if entrada is None:
        return None
    if entrada.reutilizar_fonte_id:
        original = s.get(FonteDocumental, entrada.reutilizar_fonte_id)
        if original is None:
            raise NaoEncontrado("Fonte registrada não encontrada.")
        return fontes.copiar_fonte(s, original)
    if not (entrada.documento_id or entrada.destaque_id):
        return None
    return fontes.criar_fonte(s, entrada.documento_id, entrada.pagina, entrada.trecho or trecho_padrao,
                              entrada.pagina_editorial, entrada.destaque_id, entrada.origem_texto)


def sincronizar_textos(s: Session, fo: FonteDocumental) -> None:
    """O texto de uma citação direta É o trecho da fonte: mantém os registros que a exibem iguais."""
    from episteme.modelos import DefinicaoConceito  # noqa: PLC0415

    for t in s.execute(select(FichamentoTrecho).where(FichamentoTrecho.fonte_id == fo.id,
                                                      FichamentoTrecho.tipo == "citacao_direta")).scalars():
        t.texto = fo.trecho
    for d in s.execute(select(DefinicaoConceito).where(DefinicaoConceito.fonte_id == fo.id,
                                                       DefinicaoConceito.natureza == "citacao_direta")).scalars():
        d.texto = fo.trecho


def verificar_exportacao(pend: list[dict], modo: str) -> None:
    """Exportação FINAL recusada se houver citação direta bloqueada (regra aplicada no servidor,
    independentemente da interface). Em modo rascunho, segue com as pendências marcadas."""
    if pend and modo == "final":
        raise IntegridadeBloqueada(
            f"Há {len(pend)} citação(ões) direta(s) que não podem ser exportadas como citações acadêmicas válidas. "
            "Confira-as no original ou exporte como rascunho, com as pendências identificadas.", pend)


def cabecalho_rascunho(pend: list[dict]) -> list[tuple]:
    if not pend:
        return []
    return [("alerta", f"RASCUNHO DE TRABALHO — contém {len(pend)} citação(ões) direta(s) não verificada(s), marcadas abaixo. "
                       "Não use este arquivo como texto final sem conferir cada uma no original.")]


def _limpar_campos(c: dict[str, str]) -> dict[str, str]:
    return {str(k)[:60]: str(v)[:50000] for k, v in c.items() if isinstance(v, str) and v.strip()}


def _limpar_temas(t: list[str]) -> list[str]:
    return list(dict.fromkeys(x.strip()[:80] for x in t if x and x.strip()))


def instantaneo(s: Session, f: Fichamento) -> dict:
    trechos = s.execute(select(FichamentoTrecho).where(FichamentoTrecho.fichamento_id == f.id)
                        .order_by(FichamentoTrecho.ordem)).scalars().all()
    return {
        "titulo": f.titulo, "modalidade": f.modalidade, "documento_id": f.documento_id, "campos": f.campos,
        "temas": f.temas, "estado_revisao": f.estado_revisao,
        "trechos": [{"tipo": t.tipo, "texto": t.texto, "fonte": fontes.fonte_saida(s.get(FonteDocumental, t.fonte_id)) if t.fonte_id else None}
                    for t in trechos],
    }


def versionar(s: Session, f: Fichamento, motivo: str | None) -> None:
    """Guarda a versão atual antes de alterá-la e incrementa o número de versão."""
    dados = instantaneo(s, f)
    for v in ("trechos",):
        for t in dados[v]:
            if t["fonte"]:
                t["fonte"] = {k: (x.isoformat() if isinstance(x, datetime) else x) for k, x in t["fonte"].items()}
    s.add(RegistroVersao(entidade="fichamento", entidade_id=f.id, versao=f.versao, dados=dados, motivo=motivo))
    f.versao += 1


def registrar(app: FastAPI, cfg: Configuracao, sessao: Callable) -> None:
    def _fich(s: Session, fid: str) -> Fichamento:
        f = s.get(Fichamento, fid)
        if f is None:
            raise NaoEncontrado("Fichamento não encontrado.")
        return f

    def _projeto(s: Session, pid: str | None) -> str | None:
        if pid and s.get(Projeto, pid) is None:
            raise NaoEncontrado("Projeto não encontrado.")
        return pid or None

    def _doc(s: Session, did: str | None) -> str | None:
        if did and s.get(Documento, did) is None:
            raise NaoEncontrado("Documento não encontrado.")
        return did or None

    def _fonte(s: Session, fid: str) -> FonteDocumental:
        f = s.get(FonteDocumental, fid)
        if f is None:
            raise NaoEncontrado("Fonte não encontrada.")
        return f

    def _novo_trecho(s: Session, fich: Fichamento, ordem: int, dados: TrechoEntrada) -> FichamentoTrecho:
        fonte = fonte_de_entrada(s, dados.fonte, dados.texto if dados.tipo == "citacao_direta" else "")
        texto = dados.texto.strip()
        if dados.tipo == "citacao_direta":
            if fonte is None:
                raise ErroEpisteme("Uma citação direta precisa de documento e página de origem.")
            texto = fonte.trecho
            if not texto:
                raise ErroEpisteme("A citação direta está vazia.")
        t = FichamentoTrecho(fichamento_id=fich.id, ordem=ordem, tipo=dados.tipo, texto=texto, fonte_id=fonte.id if fonte else None)
        s.add(t)
        return t

    def _saida_resumo(f: Fichamento, titulos: dict, n_trechos: dict) -> dict:
        return {
            "id": f.id, "titulo": f.titulo, "modalidade": f.modalidade, "projeto_id": f.projeto_id,
            "documento_id": f.documento_id, "documento_titulo": titulos.get(f.documento_id or ""),
            "temas": f.temas, "estado_revisao": f.estado_revisao, "versao": f.versao,
            "origem_fichamento_id": f.origem_fichamento_id, "num_trechos": n_trechos.get(f.id, 0),
            "autor_ano": (f.campos or {}).get("autor_ano"), "atualizado_em": f.atualizado_em, "criado_em": f.criado_em,
        }

    def _saida(s: Session, f: Fichamento) -> dict:
        trechos = s.execute(select(FichamentoTrecho).where(FichamentoTrecho.fichamento_id == f.id)
                            .order_by(FichamentoTrecho.ordem, FichamentoTrecho.criado_em)).scalars().all()
        fts = {x.id: x for x in s.execute(select(FonteDocumental).where(
            FonteDocumental.id.in_([t.fonte_id for t in trechos if t.fonte_id]))).scalars()}
        ids = {f.documento_id} | {x.documento_id for x in fts.values()}
        titulos = _titulos(s, sorted(i for i in ids if i))
        saida = _saida_resumo(f, titulos, {f.id: len(trechos)})
        saida["campos"] = f.campos or {}
        saida["referencia"] = abnt.referencia(s, f.documento_id) if f.documento_id else None
        origem = s.get(Fichamento, f.origem_fichamento_id) if f.origem_fichamento_id else None
        saida["origem"] = {"id": origem.id, "titulo": origem.titulo, "projeto_id": origem.projeto_id} if origem else (
            {"id": f.origem_fichamento_id, "titulo": None, "projeto_id": None, "removido": True} if f.origem_fichamento_id else None)
        lista = []
        for t in trechos:
            fo = fts.get(t.fonte_id or "")
            item = {"id": t.id, "ordem": t.ordem, "tipo": t.tipo, "rotulo_tipo": ROTULOS_TRECHO[t.tipo], "texto": t.texto,
                    "autoral": t.tipo != "citacao_direta", "fonte": fontes.fonte_saida(fo, titulos),
                    "integridade": fontes.integridade(fo, t.tipo == "citacao_direta")}
            if fo is not None and fo.documento_id:
                item["chamada"] = abnt.chamada(s, fo.documento_id, fo.pagina_editorial, fo.pagina_editorial_origem, fo.pagina)
            lista.append(item)
        saida["trechos"] = lista
        return saida

    # ---------- modelos ----------
    @app.get("/api/fichamentos/modelos")
    def modelos_fichamento(s: Session = Depends(sessao)):
        sistema = [{"id": k, "modalidade": k, "nome": v["nome"], "descricao": v["descricao"], "sistema": True,
                    "campos": [{"id": c, "nome": modelos_padrao.ROTULOS_CAMPOS[c]} for c in v["campos"]]}
                   for k, v in modelos_padrao.MODALIDADES.items()]
        proprios = [{"id": m.id, "modalidade": m.definicao.get("modalidade"), "nome": m.nome, "descricao": m.descricao,
                     "sistema": False, "campos": m.definicao.get("campos", [])}
                    for m in s.execute(select(ModeloRegistro).where(ModeloRegistro.tipo == "fichamento")
                                       .order_by(ModeloRegistro.nome)).scalars()]
        return {"modelos": sistema + proprios, "tipos_trecho": ROTULOS_TRECHO}

    @app.post("/api/fichamentos/modelos", status_code=201)
    def criar_modelo_fichamento(dados: ModeloFichamentoEntrada, s: Session = Depends(sessao)):
        campos = []
        for c in dados.campos:
            nome = str(c.get("nome") or "").strip()[:120]
            cid = str(c.get("id") or "").strip()[:60] or f"campo_{len(campos) + 1}"
            if nome:
                campos.append({"id": cid, "nome": nome})
        if not campos:
            raise ErroEpisteme("Informe ao menos um campo com nome.")
        m = ModeloRegistro(tipo="fichamento", nome=dados.nome.strip(), descricao=dados.descricao,
                           definicao={"modalidade": dados.modalidade, "campos": campos}, sistema=False)
        s.add(m)
        s.commit()
        return {"id": m.id, "nome": m.nome, "modalidade": dados.modalidade, "campos": campos, "sistema": False}

    @app.delete("/api/fichamentos/modelos/{mid}")
    def excluir_modelo_fichamento(mid: str, s: Session = Depends(sessao)):
        m = s.get(ModeloRegistro, mid)
        if m is None or m.tipo != "fichamento":
            raise NaoEncontrado("Modelo não encontrado.")
        s.delete(m)  # fichamentos já criados guardam seus campos; nada se perde
        s.commit()
        return {"excluido": mid}

    # ---------- fichamentos ----------
    @app.get("/api/fichamentos")
    def listar_fichamentos(
        projeto_id: str | None = None,
        central: bool = False,
        documento_id: str | None = None,
        modalidade: str | None = None,
        estado: str | None = None,
        tema: str | None = None,
        autor: str | None = None,
        q: str | None = Query(default=None, max_length=300),
        s: Session = Depends(sessao),
    ):
        consulta = select(Fichamento).order_by(Fichamento.atualizado_em.desc())
        if projeto_id:
            _projeto(s, projeto_id)
            consulta = consulta.where(Fichamento.projeto_id == projeto_id)
        elif central:
            consulta = consulta.where(Fichamento.projeto_id.is_(None))
        if documento_id:
            consulta = consulta.where(Fichamento.documento_id == documento_id)
        if modalidade:
            consulta = consulta.where(Fichamento.modalidade == modalidade)
        if estado:
            consulta = consulta.where(Fichamento.estado_revisao == estado)
        itens = list(s.execute(consulta).scalars())
        dobrar = fontes.dobrar_estrito
        if tema:
            alvo = dobrar(tema)
            itens = [f for f in itens if any(alvo in dobrar(t) for t in f.temas or [])]
        titulos = _titulos(s, sorted({f.documento_id for f in itens if f.documento_id}))
        if autor:
            from episteme.servicos.abnt import metadados_aprovados  # noqa: PLC0415

            alvo = dobrar(autor)
            def _tem_autor(f):
                if alvo in dobrar((f.campos or {}).get("autor_ano", "")):
                    return True
                m = metadados_aprovados(s, f.documento_id) if f.documento_id else None
                return bool(m and any(alvo in dobrar(a) for a in (m.autores or [])))
            itens = [f for f in itens if _tem_autor(f)]
        if q and q.strip():
            alvo = dobrar(q)
            trechos_por = {}
            for fid, texto in s.execute(select(FichamentoTrecho.fichamento_id, FichamentoTrecho.texto).where(
                    FichamentoTrecho.fichamento_id.in_([f.id for f in itens]))).all():
                trechos_por.setdefault(fid, []).append(texto)
            itens = [f for f in itens if alvo in dobrar(" ".join([f.titulo, titulos.get(f.documento_id or "", "") or "",
                     " ".join((f.campos or {}).values()), " ".join(f.temas or []), " ".join(trechos_por.get(f.id, []))]))]
        n = dict(s.execute(select(FichamentoTrecho.fichamento_id, func.count()).group_by(FichamentoTrecho.fichamento_id)).all())
        return [_saida_resumo(f, titulos, n) for f in itens]

    @app.post("/api/fichamentos", status_code=201)
    def criar_fichamento(dados: FichamentoEntrada, s: Session = Depends(sessao)):
        pid = _projeto(s, dados.projeto_id)
        did = _doc(s, dados.documento_id)
        if dados.modelo_id and s.get(ModeloRegistro, dados.modelo_id) is None:
            raise NaoEncontrado("Modelo não encontrado.")
        destaques = [s.get(Destaque, h) for h in dict.fromkeys(dados.de_destaques)]
        anotacoes = [s.get(Anotacao, a) for a in dict.fromkeys(dados.de_anotacoes)]
        if any(x is None for x in destaques) or any(x is None for x in anotacoes):
            raise NaoEncontrado("Destaque ou anotação não encontrado.")
        if did is None:
            origens = {x.documento_id for x in destaques + anotacoes}
            if len(origens) == 1:
                did = origens.pop()
        titulo = (dados.titulo or "").strip()
        if not titulo:
            nome = _titulos(s, [did]).get(did) if did else None
            titulo = f"{modelos_padrao.MODALIDADES[dados.modalidade]['nome']}" + (f" — {nome}" if nome else "")
        f = Fichamento(projeto_id=pid, documento_id=did, modalidade=dados.modalidade, modelo_id=dados.modelo_id,
                       titulo=titulo[:300], campos=_limpar_campos(dados.campos), temas=_limpar_temas(dados.temas))
        s.add(f)
        s.flush()
        ordem = 0
        for h in destaques:
            _novo_trecho(s, f, ordem, TrechoEntrada(tipo="citacao_direta", texto=h.trecho, fonte=FonteEntrada(destaque_id=h.id)))
            ordem += 1
        for a in anotacoes:
            fonte = FonteEntrada(destaque_id=a.destaque_id) if a.destaque_id else (
                FonteEntrada(documento_id=a.documento_id, pagina=a.pagina) if a.pagina else None)
            _novo_trecho(s, f, ordem, TrechoEntrada(tipo="comentario_critico", texto=a.texto, fonte=fonte))
            ordem += 1
        for t in dados.trechos:
            _novo_trecho(s, f, ordem, t)
            ordem += 1
        auditoria.registrar(s, "fichamento_criado", "fichamento", f.id, f.modalidade)
        s.commit()
        return _saida(s, f)

    @app.get("/api/fichamentos/{fid}")
    def obter_fichamento(fid: str, s: Session = Depends(sessao)):
        return _saida(s, _fich(s, fid))

    @app.put("/api/fichamentos/{fid}")
    def atualizar_fichamento(fid: str, dados: FichamentoAtualizacao, s: Session = Depends(sessao)):
        f = _fich(s, fid)
        versionar(s, f, dados.motivo or "edição")
        if dados.titulo is not None and dados.titulo.strip():
            f.titulo = dados.titulo.strip()
        if dados.modalidade is not None:
            f.modalidade = dados.modalidade
        if dados.campos is not None:
            f.campos = _limpar_campos(dados.campos)
        if dados.temas is not None:
            f.temas = _limpar_temas(dados.temas)
        if dados.estado_revisao is not None:
            f.estado_revisao = dados.estado_revisao
        if "documento_id" in dados.model_fields_set:
            f.documento_id = _doc(s, dados.documento_id)
        s.commit()
        return _saida(s, f)

    @app.delete("/api/fichamentos/{fid}")
    def excluir_fichamento(fid: str, s: Session = Depends(sessao)):
        f = _fich(s, fid)
        fontes_ids = [t.fonte_id for t in s.execute(select(FichamentoTrecho).where(FichamentoTrecho.fichamento_id == fid)).scalars() if t.fonte_id]
        s.delete(f)
        s.flush()
        if fontes_ids:
            s.execute(delete(FonteDocumental).where(FonteDocumental.id.in_(fontes_ids)))
        auditoria.registrar(s, "fichamento_excluido", "fichamento", fid, None)
        s.commit()
        return {"excluido": fid}

    @app.post("/api/fichamentos/{fid}/trechos", status_code=201)
    def adicionar_trecho(fid: str, dados: TrechoEntrada, s: Session = Depends(sessao)):
        f = _fich(s, fid)
        versionar(s, f, "trecho adicionado")
        ordem = (s.scalar(select(func.max(FichamentoTrecho.ordem)).where(FichamentoTrecho.fichamento_id == fid)) or 0) + 1
        _novo_trecho(s, f, ordem, dados)
        f.atualizado_em = datetime.now().astimezone()
        s.commit()
        return _saida(s, f)

    def _trecho(s: Session, tid: str) -> FichamentoTrecho:
        t = s.get(FichamentoTrecho, tid)
        if t is None:
            raise NaoEncontrado("Item do fichamento não encontrado.")
        return t

    @app.put("/api/fichamentos/trechos/{tid}")
    def atualizar_trecho(tid: str, dados: TrechoAtualizacao, s: Session = Depends(sessao)):
        t = _trecho(s, tid)
        f = _fich(s, t.fichamento_id)
        versionar(s, f, "item editado")
        if dados.tipo is not None and dados.tipo != t.tipo:
            if dados.tipo == "citacao_direta":
                if not t.fonte_id:
                    raise ErroEpisteme("Para virar citação direta, o item precisa de documento e página de origem.")
                # o texto passa a ser afirmado como literal do documento: conferência refeita do zero
                fo = s.get(FonteDocumental, t.fonte_id)
                novo = (dados.texto if dados.texto is not None else t.texto).strip()
                if not fontes.alterar_fonte(s, fo, trecho=novo, motivo="item passou a citação direta"):
                    fontes.invalidar_conferencia(fo)
                    fontes.verificar(s, fo)
                t.texto = fo.trecho
                dados.texto = None
            # de citação direta para paráfrase etc.: o texto permanece, agora como redação do pesquisador
            t.tipo = dados.tipo
        if dados.texto is not None:
            if t.tipo == "citacao_direta":
                fo = s.get(FonteDocumental, t.fonte_id)
                # o texto mudou: nova versão da fonte, conferência automática refeita, humana invalidada
                fontes.alterar_fonte(s, fo, trecho=dados.texto, motivo="citação direta editada")
                t.texto = fo.trecho
            else:
                t.texto = dados.texto.strip()
        if dados.ordem is not None:
            # ordem = posição desejada na lista (0 = primeiro); os demais itens são renumerados
            lista = [x for x in s.execute(select(FichamentoTrecho).where(FichamentoTrecho.fichamento_id == f.id)
                     .order_by(FichamentoTrecho.ordem, FichamentoTrecho.criado_em)).scalars() if x.id != t.id]
            lista.insert(max(0, min(len(lista), dados.ordem)), t)
            for i, x in enumerate(lista):
                x.ordem = i
        f.atualizado_em = datetime.now().astimezone()
        s.commit()
        return _saida(s, f)

    @app.delete("/api/fichamentos/trechos/{tid}")
    def excluir_trecho(tid: str, s: Session = Depends(sessao)):
        t = _trecho(s, tid)
        f = _fich(s, t.fichamento_id)
        versionar(s, f, "item removido")
        fonte_id = t.fonte_id
        s.delete(t)
        s.flush()
        if fonte_id:
            s.execute(delete(FonteDocumental).where(FonteDocumental.id == fonte_id))
        s.commit()
        return _saida(s, f)

    @app.get("/api/fichamentos/{fid}/versoes")
    def versoes_fichamento(fid: str, s: Session = Depends(sessao)):
        f = _fich(s, fid)
        regs = s.execute(select(RegistroVersao).where(RegistroVersao.entidade == "fichamento", RegistroVersao.entidade_id == fid)
                         .order_by(RegistroVersao.versao.desc())).scalars().all()
        return {"versao_atual": f.versao,
                "versoes": [{"versao": r.versao, "motivo": r.motivo, "criado_em": r.criado_em, "dados": r.dados} for r in regs]}

    @app.post("/api/fichamentos/{fid}/reutilizar", status_code=201)
    def reutilizar_fichamento(fid: str, dados: ReutilizarEntrada, s: Session = Depends(sessao)):
        """Cópia explícita para outro projeto, com origem registrada. Editar a cópia não altera a original."""
        f = _fich(s, fid)
        pid = _projeto(s, dados.projeto_id)
        if pid == f.projeto_id:
            raise ErroEpisteme("O fichamento já pertence a este projeto.")
        novo = Fichamento(projeto_id=pid, documento_id=f.documento_id, modalidade=f.modalidade, modelo_id=f.modelo_id,
                          titulo=f.titulo, campos=dict(f.campos or {}), temas=list(f.temas or []),
                          estado_revisao="rascunho", origem_fichamento_id=f.id)
        s.add(novo)
        s.flush()
        for t in s.execute(select(FichamentoTrecho).where(FichamentoTrecho.fichamento_id == fid)).scalars():
            fo = fontes.copiar_fonte(s, s.get(FonteDocumental, t.fonte_id)) if t.fonte_id else None
            s.add(FichamentoTrecho(fichamento_id=novo.id, ordem=t.ordem, tipo=t.tipo, texto=t.texto, fonte_id=fo.id if fo else None))
        auditoria.registrar(s, "fichamento_reutilizado", "fichamento", novo.id, f"origem {f.id}")
        s.commit()
        return _saida(s, novo)

    # ---------- fontes ----------
    @app.get("/api/fontes")
    def listar_fontes(
        documento_id: str | None = None,
        projeto_id: str | None = None,
        q: str | None = Query(default=None, max_length=300),
        limite: int = Query(default=100, ge=1, le=500),
        s: Session = Depends(sessao),
    ):
        """Fontes já registradas em qualquer módulo, para reaproveitar sem redigitar (seletor de fontes).
        Fontes iguais (mesmo arquivo, página, página editorial e trecho) aparecem uma vez, com os usos."""
        from episteme.modelos import (  # noqa: PLC0415
            ArgumentoEvidencia, Argumento, CelulaFonte, Conceito, DefinicaoConceito, Matriz, MatrizCelula, MatrizLinha,
        )

        usos: dict[str, list[dict]] = {}

        def uso(fid, modulo, oid, titulo, pid):
            usos.setdefault(fid, []).append({"modulo": modulo, "id": oid, "titulo": titulo, "projeto_id": pid})

        for fid, fich_id, titulo, pid in s.execute(
                select(FichamentoTrecho.fonte_id, Fichamento.id, Fichamento.titulo, Fichamento.projeto_id)
                .join(Fichamento, Fichamento.id == FichamentoTrecho.fichamento_id).where(FichamentoTrecho.fonte_id.is_not(None))).all():
            uso(fid, "fichamento", fich_id, titulo, pid)
        for fid, mid, titulo, pid in s.execute(
                select(CelulaFonte.fonte_id, Matriz.id, Matriz.titulo, Matriz.projeto_id)
                .join(MatrizCelula, MatrizCelula.id == CelulaFonte.celula_id).join(MatrizLinha, MatrizLinha.id == MatrizCelula.linha_id)
                .join(Matriz, Matriz.id == MatrizLinha.matriz_id)).all():
            uso(fid, "matriz", mid, titulo, pid)
        for fid, cid, nome, pid in s.execute(
                select(DefinicaoConceito.fonte_id, Conceito.id, Conceito.nome, Conceito.projeto_id)
                .join(Conceito, Conceito.id == DefinicaoConceito.conceito_id).where(DefinicaoConceito.fonte_id.is_not(None))).all():
            uso(fid, "conceito", cid, nome, pid)
        for fid, aid, enun, pid in s.execute(
                select(ArgumentoEvidencia.fonte_id, Argumento.id, Argumento.enunciado, Argumento.projeto_id)
                .join(Argumento, Argumento.id == ArgumentoEvidencia.argumento_id).where(ArgumentoEvidencia.fonte_id.is_not(None))).all():
            uso(fid, "argumento", aid, enun[:120], pid)
        consulta = select(FonteDocumental).where(FonteDocumental.documento_id.is_not(None)).order_by(FonteDocumental.criado_em.desc())
        if documento_id:
            consulta = consulta.where(FonteDocumental.documento_id == documento_id)
        itens = list(s.execute(consulta).scalars())
        if projeto_id:
            itens = [f for f in itens if any(u["projeto_id"] in (projeto_id, None) for u in usos.get(f.id, []))]
        if q and q.strip():
            alvo = fontes.dobrar_estrito(q)
            itens = [f for f in itens if alvo in fontes.dobrar_estrito(f.trecho)]
        vistos: dict[tuple, dict] = {}
        titulos = _titulos(s, sorted({f.documento_id for f in itens if f.documento_id}))
        for f in itens:
            chave = (f.arquivo_sha256, f.pagina, f.pagina_editorial, fontes.colapsar(f.trecho))
            if chave in vistos:
                vistos[chave]["usos"] += usos.get(f.id, [])
                vistos[chave]["equivalentes"] += 1
                continue
            if len(vistos) >= limite:
                continue
            saida = fontes.fonte_saida(f, titulos)
            saida["usos"] = list(usos.get(f.id, []))
            saida["equivalentes"] = 1
            vistos[chave] = saida
        return {"fontes": list(vistos.values()),
                "aviso": "Reaproveitar cria uma cópia vinculada à fonte escolhida (origem registrada); alterar uma não altera a outra."}

    @app.get("/api/fontes/{fid}")
    def obter_fonte(fid: str, s: Session = Depends(sessao)):
        fo = _fonte(s, fid)
        return fontes.fonte_saida(fo, _titulos(s, [fo.documento_id] if fo.documento_id else []))

    @app.get("/api/fontes/{fid}/versoes")
    def versoes_fonte(fid: str, s: Session = Depends(sessao)):
        fo = _fonte(s, fid)
        regs = s.execute(select(RegistroVersao).where(RegistroVersao.entidade == "fonte", RegistroVersao.entidade_id == fid)
                         .order_by(RegistroVersao.versao.desc())).scalars().all()
        return {"versao_atual": fo.versao or 1,
                "versoes": [{"versao": r.versao, "motivo": r.motivo, "criado_em": r.criado_em, "dados": r.dados} for r in regs]}

    @app.put("/api/fontes/{fid}")
    def alterar_fonte(fid: str, dados: FonteAlteracao, s: Session = Depends(sessao)):
        fo = _fonte(s, fid)
        campos = dados.model_fields_set
        mudou = fontes.alterar_fonte(
            s, fo, documento_id=dados.documento_id if "documento_id" in campos else None,
            pagina=dados.pagina if "pagina" in campos else None,
            trecho=dados.trecho if "trecho" in campos else None,
            pagina_editorial=dados.pagina_editorial, editorial_informada="pagina_editorial" in campos,
            motivo=dados.motivo or "fonte corrigida",
        )
        if mudou:
            sincronizar_textos(s, fo)
            auditoria.registrar(s, "fonte_alterada", "fonte", fo.id, f"versão {fo.versao}")
        if "formato_citacao" in campos and (dados.formato_citacao or None) != fo.formato_citacao:
            fontes.registrar_formato(s, fo, dados.formato_citacao or None)
        s.commit()
        return fontes.fonte_saida(fo, _titulos(s, [fo.documento_id] if fo.documento_id else []))

    @app.put("/api/fontes/{fid}/editorial")
    def confirmar_editorial(fid: str, dados: EditorialEntrada, s: Session = Depends(sessao)):
        fo = _fonte(s, fid)
        # a página editorial faz parte da localização: mudar invalida a conferência humana anterior
        fontes.alterar_fonte(s, fo, pagina_editorial=dados.pagina_editorial, editorial_informada=True,
                             motivo="página editorial do trecho")
        if not dados.pagina_editorial:
            fontes.confirmar_editorial(s, fo, None)
        s.commit()
        return fontes.fonte_saida(fo)

    @app.post("/api/fontes/{fid}/verificar")
    def verificar_fonte(fid: str, s: Session = Depends(sessao)):
        fo = _fonte(s, fid)
        fontes.verificar(s, fo)
        s.commit()
        return fontes.fonte_saida(fo)

    @app.put("/api/fontes/{fid}/conferencia")
    def conferir_fonte(fid: str, dados: ConferenciaEntrada, s: Session = Depends(sessao)):
        fo = _fonte(s, fid)
        fontes.registrar_conferencia(fo, dados.conferida, dados.nota, dados.resultado, dados.justificativa)
        auditoria.registrar(s, "conferencia_humana", "fonte", fo.id,
                            (fo.conferencia_resultado or "conferida") if dados.conferida else "desfeita")
        s.commit()
        return fontes.fonte_saida(fo)

    @app.get("/api/fontes/{fid}/citacao")
    def citacao_formatada(
        fid: str,
        tipo: str = Query(default="citacao_direta", pattern="^(citacao_direta|indireta)$"),
        modo: str = Query(default="final", pattern="^(final|rascunho)$"),
        s: Session = Depends(sessao),
    ):
        """Cópia de uma citação com chamada autor-data e referência (só metadados aprovados).

        ``tipo=citacao_direta``: o trecho literal entre aspas (ou recuado, se longo). Recusada (409)
        em modo final quando a integridade está bloqueada; em ``modo=rascunho`` sai com a marca
        inequívoca de pendência. ``tipo=indireta`` (paráfrase, síntese): só chamada e referência; o
        trecho literal não é copiado, e não há teste de correspondência literal."""
        fo = _fonte(s, fid)
        ch = abnt.chamada(s, fo.documento_id, fo.pagina_editorial, fo.pagina_editorial_origem, fo.pagina)
        ref = abnt.referencia(s, fo.documento_id)
        avisos = list(ch["pendencias"]) + [f"referência incompleta: {p}" for p in ref["pendencias"]]
        base = {"chamada": ch["texto"], "referencia": ref["texto"], "referencia_completa": ref["completa"]}
        if tipo == "indireta":
            return {**base, "citacao": ch["texto"], "avisos": avisos, "integridade": fontes.integridade(fo, False), "rascunho": False}
        integ = fontes.integridade(fo, True)
        if integ["estado"] == "bloqueada" and modo == "final":
            raise IntegridadeBloqueada(
                "Esta citação direta não pode ser copiada como citação acadêmica válida: " + "; ".join(integ["motivos"]) + ".",
                [{"fonte_id": fo.id, "motivos": integ["motivos"]}],
            )
        if fo.origem_texto == "ocr":
            avisos.append("trecho de OCR: confira a transcrição no original")
        fmt = abnt.formato_citacao(fo.trecho, fo.formato_citacao)
        longa = fmt["longa"]
        if fmt["limitrofe"]:
            avisos.append(fmt["descricao"])
        texto = f"{fo.trecho} {ch['texto']}." if longa else f"“{fo.trecho}” {ch['texto']}."
        rascunho = integ["estado"] == "bloqueada"
        if rascunho:
            texto = "[RASCUNHO — CITAÇÃO NÃO VERIFICADA: " + "; ".join(integ["motivos"]) + "] " + texto
        return {**base, "citacao": texto, "longa": longa, "formato": fmt, "avisos": avisos + integ["motivos"], "integridade": integ,
                "rascunho": rascunho}

    # ---------- exportação ----------
    def _blocos_fichamento(s: Session, f: Fichamento, nivel: str = "titulo", modo: str = "final",
                           pend: list | None = None) -> tuple[list[tuple], set[str]]:
        d = _saida(s, f)
        pend = pend if pend is not None else []
        B: list[tuple] = [(nivel, d["titulo"])]
        meta = [f"Modalidade: {modelos_padrao.MODALIDADES[f.modalidade]['nome']}",
                f"Estado de revisão: {f.estado_revisao.replace('_', ' ')}", f"Versão: {f.versao}"]
        if f.temas:
            meta.append("Temas: " + ", ".join(f.temas))
        B.append(("nota", " · ".join(meta)))
        if d["origem"]:
            B.append(("nota", "Reutilizado de outro projeto (origem registrada)."))
        docs: set[str] = set()
        if d["referencia"]:
            docs.add(f.documento_id)
            B.append(("subsecao", "Documento"))
            segs = [exportacao._seg(x["texto"], x["negrito"]) for x in d["referencia"]["segmentos"]]
            B.append(("paragrafo", segs))
            if not d["referencia"]["completa"]:
                B.append(("nota", "Referência incompleta: falta " + "; ".join(d["referencia"]["pendencias"]) + "."))
        rotulos = dict(modelos_padrao.ROTULOS_CAMPOS)
        if f.modelo_id and (m := s.get(ModeloRegistro, f.modelo_id)):
            rotulos.update({c["id"]: c["nome"] for c in m.definicao.get("campos", [])})
        if d["campos"]:
            B.append(("subsecao", "Registro do pesquisador"))
            B.append(("rotulo", "Conteúdo autoral do pesquisador"))
            for k, v in d["campos"].items():
                B.append(exportacao.p(exportacao._seg(rotulos.get(k, k) + ": ", True), v))
        if d["trechos"]:
            B.append(("subsecao", "Trechos e notas"))
        for t in d["trechos"]:
            B.append(("rotulo", t["rotulo_tipo"]))
            fo = t["fonte"]
            if t["tipo"] == "citacao_direta":
                integ = t["integridade"]
                if integ["estado"] == "bloqueada":
                    pend.append({"fichamento": f.titulo, "item_id": t["id"], "fonte_id": fo["id"] if fo else None,
                                 "trecho": t["texto"][:160], "motivos": integ["motivos"]})
                    B.append(("alerta", "CITAÇÃO NÃO VERIFICADA — não usar como citação acadêmica: " + "; ".join(integ["motivos"]) + "."))
                B += exportacao.citacao_abnt(t["texto"], t.get("chamada", {}).get("texto", ""), (fo or {}).get("formato_citacao"))
            else:
                B.append(exportacao.p(t["texto"]))
            if fo:
                if fo["documento_id"]:
                    docs.add(fo["documento_id"])
                loc = [f"Documento: {fo.get('documento_titulo') or fo['documento_id'] or 'removido'}",
                       f"página física {fo['pagina']}" if fo["pagina"] else "página física não informada",
                       f"página editorial {fo['pagina_editorial'] or '—'} ({ROTULOS_EDITORIAL.get(fo['pagina_editorial_origem'], '')})",
                       f"origem do texto: {fontes.ROTULOS_ORIGEM_TEXTO.get(fo['origem_texto'] or '', fo['origem_texto'])}",
                       f"conferência automática: {ROTULOS_VERIFICACAO.get(fo['verificacao'], fo['verificacao'])}",
                       "conferido pelo pesquisador no original" if fo["conferido_em"] else "não conferido pelo pesquisador"]
                B.append(("nota", "; ".join(loc) + "."))
                if t.get("chamada") and t["chamada"]["pendencias"]:
                    B.append(("nota", "Pendências da citação: " + "; ".join(t["chamada"]["pendencias"]) + "."))
        return B, docs

    def _referencias(s: Session, docs: set[str]) -> list[tuple]:
        if not docs:
            return []
        refs = sorted((abnt.referencia(s, d) for d in docs), key=lambda r: r["texto"].casefold())
        B: list[tuple] = [("secao", "Referências")]
        for r in refs:
            B.append(("paragrafo", [exportacao._seg(x["texto"], x["negrito"]) for x in r["segmentos"]]))
            if not r["completa"]:
                B.append(("nota", "Referência incompleta: falta " + "; ".join(r["pendencias"]) + "."))
        return B

    def _resposta(blocos: list[tuple], formato: str, nome: str, titulo: str) -> Response:
        seguro = "".join(c if c.isalnum() or c in "-_ " else "_" for c in nome)[:80].strip() or "fichamento"
        if formato == "md":
            return Response(exportacao.markdown(blocos).encode("utf-8"), media_type="text/markdown; charset=utf-8",
                            headers=exportacao.cabecalho_anexo(seguro, "md"))
        return Response(exportacao.docx(blocos, titulo),
                        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                        headers=exportacao.cabecalho_anexo(seguro, "docx"))

    @app.get("/api/fichamentos/{fid}/exportar")
    def exportar_fichamento(fid: str, formato: str = Query(default="docx", pattern="^(docx|md)$"),
                            modo: str = Query(default="final", pattern="^(final|rascunho)$"), s: Session = Depends(sessao)):
        f = _fich(s, fid)
        pend: list[dict] = []
        blocos, docs = _blocos_fichamento(s, f, "titulo", modo, pend)
        verificar_exportacao(pend, modo)
        blocos = cabecalho_rascunho(pend) + blocos
        blocos += _referencias(s, docs)
        blocos.append(("nota", "Exportado pelo Episteme. Citações diretas são texto do documento; os demais itens são do pesquisador."))
        return _resposta(blocos, formato, f.titulo + (" (rascunho)" if pend else ""), f.titulo)

    @app.get("/api/projetos/{pid}/fichamentos/exportar")
    def exportar_fichamentos_projeto(pid: str, formato: str = Query(default="docx", pattern="^(docx|md)$"),
                                     modo: str = Query(default="final", pattern="^(final|rascunho)$"), s: Session = Depends(sessao)):
        p = s.get(Projeto, pid)
        if p is None:
            raise NaoEncontrado("Projeto não encontrado.")
        blocos: list[tuple] = [("titulo", f"Fichamentos — {p.titulo}")]
        todos: set[str] = set()
        pend: list[dict] = []
        for f in s.execute(select(Fichamento).where(Fichamento.projeto_id == pid).order_by(Fichamento.titulo)).scalars():
            b, docs = _blocos_fichamento(s, f, "secao", modo, pend)
            blocos += b
            todos |= docs
        verificar_exportacao(pend, modo)
        blocos = blocos[:1] + cabecalho_rascunho(pend) + blocos[1:]
        blocos += _referencias(s, todos)
        return _resposta(blocos, formato, f"Fichamentos - {p.titulo}" + (" (rascunho)" if pend else ""), p.titulo)
