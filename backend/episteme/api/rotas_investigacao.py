"""Módulo de Investigação (PROMPT 006-B): investigações por projeto, estratégias de busca com
expressões booleanas, escopo documental, execuções registradas, classificação manual dos
resultados, rastreabilidade dos registros derivados, área de trabalho, modelos de protocolo e
exportação do relatório.

O sistema não conclui, não pontua hipóteses e não classifica resultados: tudo isso é registro do
pesquisador. Contagens são informativas e nunca indicam relevância ou robustez.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable
from datetime import datetime
from types import SimpleNamespace

from fastapi import Depends, FastAPI, Query, Response
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from episteme.api.rotas_fichamentos import (
    ROTULOS_EDITORIAL,
    ROTULOS_VERIFICACAO,
    cabecalho_rascunho,
    verificar_exportacao,
)
from episteme.config import Configuracao
from episteme.modelos import (
    CLASSES_RESULTADO,
    ESTADOS_INVESTIGACAO,
    MODELOS_INVESTIGACAO,
    TIPOS_NOTA_INVESTIGACAO,
    TIPOS_VINCULO,
    Anotacao,
    Argumento,
    ArgumentoEvidencia,
    CelulaFonte,
    ClassificacaoResultado,
    Conceito,
    DefinicaoConceito,
    Destaque,
    EstrategiaBusca,
    ExecucaoBusca,
    Fichamento,
    FichamentoTrecho,
    FonteDocumental,
    Investigacao,
    InvestigacaoNota,
    InvestigacaoVinculo,
    Matriz,
    MatrizCelula,
    MatrizLinha,
    Projeto,
    RegistroVersao,
    ResultadoExecucao,
)
from episteme.servicos import abnt, auditoria, exportacao, fontes, tipo_pagina
from episteme.servicos import investigacao as inv
from episteme.servicos.consulta_booleana import analisar, validar
from episteme.servicos.erros import ErroEpisteme, NaoEncontrado

ROTULOS_CLASSE = {
    "pendente": "Pendente de análise", "relevante": "Relevante", "nao_relevante": "Não relevante",
    "contextual": "Contextual", "excluido": "Excluído", "aprofundar": "Selecionado para aprofundamento",
}
ROTULOS_ESTADO = {
    "planejamento": "Planejamento", "busca": "Busca", "selecao": "Seleção", "analise": "Análise",
    "redacao": "Redação", "concluida": "Concluída", "suspensa": "Suspensa",
}
ROTULOS_NOTA = {
    "duvida": "Dúvida", "pendencia": "Pendência", "nota_metodologica": "Nota metodológica", "contraponto": "Contraponto",
    "contradicao": "Contradição", "lacuna": "Lacuna", "interpretacao_alternativa": "Interpretação alternativa",
}
SELECIONADAS = ("relevante", "aprofundar", "contextual")
LIMITE_LISTA_COMPARACAO = 500
AVISO_CONTAGENS = ("Contagens de páginas, documentos ou classificações são informativas: não indicam relevância, "
                   "robustez nem qualidade das evidências.")
MODELOS_VINCULO = {
    "destaque": Destaque, "anotacao": Anotacao, "fichamento": Fichamento, "fichamento_trecho": FichamentoTrecho,
    "celula": MatrizCelula, "matriz": Matriz, "definicao": DefinicaoConceito, "conceito": Conceito,
    "evidencia": ArgumentoEvidencia, "argumento": Argumento,
}

_PAD_MODELO = "^(" + "|".join(MODELOS_INVESTIGACAO) + ")$"
_PAD_ESTADO = "^(" + "|".join(ESTADOS_INVESTIGACAO) + ")$"


class InvestigacaoEntrada(BaseModel):
    titulo: str = Field(min_length=1, max_length=300)
    modelo: str = Field(default="livre", pattern=_PAD_MODELO)
    questao: str | None = Field(default=None, max_length=20000)
    objetivo: str | None = Field(default=None, max_length=20000)
    problema: str | None = Field(default=None, max_length=20000)
    hipoteses: str | None = Field(default=None, max_length=20000)
    conceitos_centrais: list[str] = Field(default_factory=list, max_length=200)
    referenciais: list[str] = Field(default_factory=list, max_length=200)
    observacoes_metodologicas: str | None = Field(default=None, max_length=50000)
    protocolo: dict[str, str] = Field(default_factory=dict)
    estado: str = Field(default="planejamento", pattern=_PAD_ESTADO)


class InvestigacaoAtualizacao(BaseModel):
    titulo: str | None = Field(default=None, min_length=1, max_length=300)
    modelo: str | None = Field(default=None, pattern=_PAD_MODELO)
    questao: str | None = Field(default=None, max_length=20000)
    objetivo: str | None = Field(default=None, max_length=20000)
    problema: str | None = Field(default=None, max_length=20000)
    hipoteses: str | None = Field(default=None, max_length=20000)
    conceitos_centrais: list[str] | None = Field(default=None, max_length=200)
    referenciais: list[str] | None = Field(default=None, max_length=200)
    observacoes_metodologicas: str | None = Field(default=None, max_length=50000)
    protocolo: dict[str, str] | None = None
    estado: str | None = Field(default=None, pattern=_PAD_ESTADO)
    motivo: str | None = Field(default=None, max_length=200)


_PAD_MECANISMO = "^(lexical|semantico|hibrido)$"


class EstrategiaEntrada(BaseModel):
    nome: str = Field(min_length=1, max_length=200)
    expressao: str = Field(default="", max_length=2000)
    termos: dict = Field(default_factory=dict)
    escopo: dict = Field(default_factory=dict)
    notas: str | None = Field(default=None, max_length=20000)
    mecanismo: str = Field(default="lexical", pattern=_PAD_MECANISMO)
    parametros: dict | None = None


class EstrategiaAtualizacao(BaseModel):
    nome: str | None = Field(default=None, min_length=1, max_length=200)
    expressao: str | None = Field(default=None, max_length=2000)
    termos: dict | None = None
    escopo: dict | None = None
    notas: str | None = Field(default=None, max_length=20000)
    mecanismo: str | None = Field(default=None, pattern=_PAD_MECANISMO)
    parametros: dict | None = None
    motivo: str | None = Field(default=None, max_length=200)


class ExpressaoEntrada(BaseModel):
    expressao: str = Field(default="", max_length=2000)


class ClassificacaoEntrada(BaseModel):
    documento_id: str
    pagina: int = Field(ge=1)
    classe: str = Field(pattern="^(" + "|".join(CLASSES_RESULTADO) + ")$")
    justificativa: str | None = Field(default=None, max_length=10000)
    nota: str | None = Field(default=None, max_length=10000)
    resultado_id: str | None = None
    execucao_id: str | None = None  # 006-C: página fora do instantâneo detalhado


class VinculoEntrada(BaseModel):
    tipo: str = Field(pattern="^(" + "|".join(TIPOS_VINCULO) + ")$")
    registro_id: str = Field(min_length=1, max_length=36)
    resultado_id: str | None = None
    # 006-C: página fora do instantâneo detalhado (sem resultado_id): execução + documento + página
    execucao_id: str | None = None
    documento_id: str | None = None
    pagina: int | None = Field(default=None, ge=1)
    nota: str | None = Field(default=None, max_length=5000)


class NotaEntrada(BaseModel):
    tipo: str = Field(pattern="^(" + "|".join(TIPOS_NOTA_INVESTIGACAO) + ")$")
    texto: str = Field(min_length=1, max_length=20000)


class NotaAtualizacao(BaseModel):
    tipo: str | None = Field(default=None, pattern="^(" + "|".join(TIPOS_NOTA_INVESTIGACAO) + ")$")
    texto: str | None = Field(default=None, min_length=1, max_length=20000)
    resolvida: bool | None = None


class ReutilizarEntrada(BaseModel):
    projeto_id: str


class ArquivarEntrada(BaseModel):
    arquivada: bool = True


def _j(v):
    if isinstance(v, datetime):
        return v.isoformat()
    if isinstance(v, dict):
        return {k: _j(x) for k, x in v.items()}
    if isinstance(v, list):
        return [_j(x) for x in v]
    return v


def _lista_textos(v: list[str] | None) -> list[str]:
    return list(dict.fromkeys(x.strip()[:300] for x in (v or []) if x and x.strip()))


def _protocolo(p: dict | None) -> dict[str, str]:
    return {k: str(v)[:50000] for k, v in (p or {}).items() if k in inv.CAMPOS_PROTOCOLO and isinstance(v, str) and v.strip()}


def registrar(app: FastAPI, cfg: Configuracao, sessao: Callable) -> None:
    def _obter(s: Session, Modelo, oid: str, nome: str):
        o = s.get(Modelo, oid)
        if o is None:
            raise NaoEncontrado(f"{nome} não encontrada." if nome.endswith("a") else f"{nome} não encontrado.")
        return o

    def _inv(s: Session, iid: str) -> Investigacao:
        return _obter(s, Investigacao, iid, "Investigação")

    def _ctx():
        """Contexto da camada de recuperação semântica (None quando o recurso opcional não existe)."""
        return getattr(app.state, "semantica", None)

    def _versao(s: Session, entidade: str, oid: str, versao: int, dados: dict, motivo: str | None) -> None:
        s.add(RegistroVersao(entidade=entidade, entidade_id=oid, versao=versao, dados=_j(dados), motivo=motivo))

    # ------------------------------------------------------------------ saídas
    def _estrategia_saida(e: EstrategiaBusca, ultima: ExecucaoBusca | None = None) -> dict:
        v = (validar(e.expressao) if (e.mecanismo or "lexical") != "semantico"
             else {"valida": True, "erro": None, "posicao": None, "termos": []}) if e.expressao.strip() else {"valida": False, "erro": "Expressão ainda não escrita.", "posicao": None}
        esc = inv.limpar_escopo(e.escopo)
        return {
            "id": e.id, "investigacao_id": e.investigacao_id, "nome": e.nome, "expressao": e.expressao,
            "termos": inv.limpar_termos(e.termos or {}), "escopo": esc, "escopo_texto": inv.descrever_escopo(esc),
            "notas": e.notas, "versao": e.versao, "validacao": v,
            "mecanismo": e.mecanismo or "lexical", "parametros": e.parametros or {}, "criado_em": e.criado_em, "atualizado_em": e.atualizado_em,
            "ultima_execucao": _execucao_resumo(ultima) if ultima else None,
        }

    def _execucao_resumo(x: ExecucaoBusca) -> dict:
        esc = x.escopo or {}
        return {
            "id": x.id, "investigacao_id": x.investigacao_id, "estrategia_id": x.estrategia_id, "estrategia_nome": x.estrategia_nome,
            "estrategia_versao": x.estrategia_versao, "expressao": x.expressao, "expressao_fts": x.expressao_fts,
            "mecanismo": x.mecanismo, "escopo_texto": esc.get("texto"), "escopo": {k: v for k, v in esc.items() if k != "documentos_resolvidos"},
            "documentos_no_escopo": esc.get("documentos_no_escopo"), "total_paginas": x.total_paginas,
            "total_documentos": x.total_documentos, "resultados_guardados": x.resultados_guardados, "truncada": x.truncada,
            "paginas_acessiveis": x.total_paginas if x.paginas_compactadas is not None else x.resultados_guardados,
            "instantaneo_parcial": x.paginas_compactadas is not None and x.total_paginas > x.resultados_guardados,
            "parametros": x.parametros or {},
            "cobertura": x.cobertura, "aviso_cobertura": inv.aviso_cobertura(x.cobertura or {}), "corpus": x.corpus,
            "versao_episteme": x.versao_episteme, "revisao_esquema": x.revisao_esquema, "duracao_ms": x.duracao_ms,
            "criado_em": x.criado_em, "reexecucao_de": esc.get("reexecucao_de"),
        }

    def _ultimas(s: Session, iid: str) -> dict[str, ExecucaoBusca]:
        out: dict[str, ExecucaoBusca] = {}
        for x in s.execute(select(ExecucaoBusca).where(ExecucaoBusca.investigacao_id == iid)
                           .order_by(ExecucaoBusca.criado_em.desc())).scalars():
            if x.estrategia_id and x.estrategia_id not in out:
                out[x.estrategia_id] = x
        return out

    def _inv_saida(s: Session, i: Investigacao, completa: bool = True) -> dict:
        d = {
            "id": i.id, "projeto_id": i.projeto_id, "titulo": i.titulo, "modelo": i.modelo,
            "modelo_nome": inv.MODELOS[i.modelo]["nome"], "questao": i.questao, "objetivo": i.objetivo, "problema": i.problema,
            "hipoteses": i.hipoteses, "conceitos_centrais": i.conceitos_centrais or [], "referenciais": i.referenciais or [],
            "observacoes_metodologicas": i.observacoes_metodologicas, "protocolo": i.protocolo or {},
            "campos_protocolo": [{"id": c, "nome": inv.CAMPOS_PROTOCOLO[c]} for c in inv.MODELOS[i.modelo]["campos"]],
            "estado": i.estado, "rotulo_estado": ROTULOS_ESTADO[i.estado], "arquivada": i.arquivada, "versao": i.versao,
            "origem_investigacao_id": i.origem_investigacao_id, "criado_em": i.criado_em, "atualizado_em": i.atualizado_em,
        }
        if completa:
            ult = _ultimas(s, i.id)
            d["estrategias"] = [_estrategia_saida(e, ult.get(e.id)) for e in s.execute(
                select(EstrategiaBusca).where(EstrategiaBusca.investigacao_id == i.id)
                .order_by(EstrategiaBusca.ordem, EstrategiaBusca.criado_em)).scalars()]
            d["num_execucoes"] = s.scalar(select(func.count()).select_from(ExecucaoBusca).where(ExecucaoBusca.investigacao_id == i.id))
            d["aviso_modelo"] = inv.AVISO_MODELO
        return d

    def _instantaneo(s: Session, i: Investigacao) -> dict:
        d = _inv_saida(s, i, completa=False)
        return {k: d[k] for k in ("titulo", "modelo", "questao", "objetivo", "problema", "hipoteses", "conceitos_centrais",
                                  "referenciais", "observacoes_metodologicas", "protocolo", "estado", "arquivada")}

    def _versionar(s: Session, i: Investigacao, motivo: str) -> None:
        _versao(s, "investigacao", i.id, i.versao, _instantaneo(s, i), motivo)
        i.versao += 1  # atualizado_em é renovado pelo onupdate do modelo

    # ------------------------------------------------------------------ catálogo e validação
    @app.get("/api/investigacoes/modelos")
    def modelos_investigacao():
        return {  # "mecanismos": disponibilidade real de cada mecanismo agora (006-C)
            "modelos": [{"id": k, "nome": v["nome"], "campos": v["campos"]} for k, v in inv.MODELOS.items()],
            "campos_protocolo": inv.CAMPOS_PROTOCOLO, "listas_termos": inv.LISTAS_TERMOS, "aviso_modelo": inv.AVISO_MODELO,
            "estados": ROTULOS_ESTADO, "classes": ROTULOS_CLASSE, "tipos_nota": ROTULOS_NOTA,
            "mecanismos": inv.mecanismos_disponiveis(_ctx()), "aviso_contagens": AVISO_CONTAGENS,
        }

    @app.post("/api/investigacoes/validar-expressao")
    def validar_expressao(dados: ExpressaoEntrada):
        return validar(dados.expressao)

    # ------------------------------------------------------------------ investigações
    @app.get("/api/projetos/{pid}/investigacoes")
    def listar_investigacoes(pid: str, arquivadas: bool = False, s: Session = Depends(sessao)):
        _obter(s, Projeto, pid, "Projeto")
        q = select(Investigacao).where(Investigacao.projeto_id == pid)
        if not arquivadas:
            q = q.where(Investigacao.arquivada.is_(False))
        out = []
        for i in s.execute(q.order_by(Investigacao.atualizado_em.desc())).scalars():
            d = _inv_saida(s, i, completa=False)
            d["num_estrategias"] = s.scalar(select(func.count()).select_from(EstrategiaBusca).where(EstrategiaBusca.investigacao_id == i.id))
            d["num_execucoes"] = s.scalar(select(func.count()).select_from(ExecucaoBusca).where(ExecucaoBusca.investigacao_id == i.id))
            out.append(d)
        return out

    @app.post("/api/projetos/{pid}/investigacoes", status_code=201)
    def criar_investigacao(pid: str, dados: InvestigacaoEntrada, s: Session = Depends(sessao)):
        _obter(s, Projeto, pid, "Projeto")
        i = Investigacao(
            projeto_id=pid, titulo=dados.titulo.strip(), modelo=dados.modelo, questao=dados.questao, objetivo=dados.objetivo,
            problema=dados.problema, hipoteses=dados.hipoteses, conceitos_centrais=_lista_textos(dados.conceitos_centrais),
            referenciais=_lista_textos(dados.referenciais), observacoes_metodologicas=dados.observacoes_metodologicas,
            protocolo=_protocolo(dados.protocolo), estado=dados.estado,
        )
        s.add(i)
        s.flush()
        auditoria.registrar(s, "investigacao_criada", "investigacao", i.id, i.titulo[:120])
        s.commit()
        return _inv_saida(s, i)

    @app.get("/api/investigacoes/{iid}")
    def obter_investigacao(iid: str, s: Session = Depends(sessao)):
        return _inv_saida(s, _inv(s, iid))

    @app.put("/api/investigacoes/{iid}")
    def atualizar_investigacao(iid: str, dados: InvestigacaoAtualizacao, s: Session = Depends(sessao)):
        i = _inv(s, iid)
        campos = dados.model_fields_set - {"motivo"}
        if not campos:
            return _inv_saida(s, i)
        _versionar(s, i, dados.motivo or "investigação editada")
        for k in campos:
            v = getattr(dados, k)
            if k in ("conceitos_centrais", "referenciais"):
                v = _lista_textos(v)
            elif k == "protocolo":
                v = _protocolo(v)
            elif k == "titulo":
                v = (v or "").strip() or i.titulo
            elif k in ("modelo", "estado") and v is None:
                continue
            setattr(i, k, v)
        s.commit()
        return _inv_saida(s, i)

    @app.post("/api/investigacoes/{iid}/arquivar")
    def arquivar_investigacao(iid: str, dados: ArquivarEntrada, s: Session = Depends(sessao)):
        i = _inv(s, iid)
        if i.arquivada != dados.arquivada:
            _versionar(s, i, "arquivada" if dados.arquivada else "desarquivada")
            i.arquivada = dados.arquivada
            s.commit()
        return _inv_saida(s, i)

    @app.get("/api/investigacoes/{iid}/versoes")
    def versoes_investigacao(iid: str, s: Session = Depends(sessao)):
        i = _inv(s, iid)
        regs = s.execute(select(RegistroVersao).where(RegistroVersao.entidade == "investigacao", RegistroVersao.entidade_id == iid)
                         .order_by(RegistroVersao.versao.desc())).scalars().all()
        return {"versao_atual": i.versao, "versoes": [{"versao": r.versao, "motivo": r.motivo, "criado_em": r.criado_em, "dados": r.dados} for r in regs]}

    @app.post("/api/investigacoes/{iid}/reutilizar", status_code=201)
    def reutilizar_investigacao(iid: str, dados: ReutilizarEntrada, s: Session = Depends(sessao)):
        """Cópia independente no outro projeto: campos, estratégias e notas. Execuções, classificações e
        vínculos pertencem ao corpus e aos registros do projeto de origem e não são copiados."""
        i = _inv(s, iid)
        _obter(s, Projeto, dados.projeto_id, "Projeto")
        n = Investigacao(projeto_id=dados.projeto_id, titulo=i.titulo, modelo=i.modelo, questao=i.questao, objetivo=i.objetivo,
                         problema=i.problema, hipoteses=i.hipoteses, conceitos_centrais=list(i.conceitos_centrais or []),
                         referenciais=list(i.referenciais or []), observacoes_metodologicas=i.observacoes_metodologicas,
                         protocolo=dict(i.protocolo or {}), estado="planejamento", origem_investigacao_id=i.id)
        s.add(n)
        s.flush()
        for e in s.execute(select(EstrategiaBusca).where(EstrategiaBusca.investigacao_id == iid)).scalars():
            s.add(EstrategiaBusca(investigacao_id=n.id, nome=e.nome, expressao=e.expressao, termos=dict(e.termos or {}),
                                  escopo=dict(e.escopo or {}), notas=e.notas, ordem=e.ordem))
        for nt in s.execute(select(InvestigacaoNota).where(InvestigacaoNota.investigacao_id == iid)).scalars():
            s.add(InvestigacaoNota(investigacao_id=n.id, tipo=nt.tipo, texto=nt.texto, resolvida=nt.resolvida))
        auditoria.registrar(s, "investigacao_reutilizada", "investigacao", n.id, f"origem {i.id}")
        s.commit()
        return _inv_saida(s, n)

    # ------------------------------------------------------------------ estratégias
    def _estr(s: Session, eid: str) -> EstrategiaBusca:
        return _obter(s, EstrategiaBusca, eid, "Estratégia")

    @app.post("/api/investigacoes/{iid}/estrategias", status_code=201)
    def criar_estrategia(iid: str, dados: EstrategiaEntrada, s: Session = Depends(sessao)):
        i = _inv(s, iid)
        ordem = (s.scalar(select(func.max(EstrategiaBusca.ordem)).where(EstrategiaBusca.investigacao_id == iid)) or 0) + 1
        e = EstrategiaBusca(investigacao_id=i.id, nome=dados.nome.strip(), expressao=dados.expressao.strip(),
                            termos=inv.limpar_termos(dados.termos), escopo=inv.limpar_escopo(dados.escopo), notas=dados.notas, ordem=ordem,
                            mecanismo=dados.mecanismo, parametros=inv.limpar_parametros(dados.parametros))
        s.add(e)
        s.commit()
        return _estrategia_saida(e)

    @app.put("/api/estrategias/{eid}")
    def atualizar_estrategia(eid: str, dados: EstrategiaAtualizacao, s: Session = Depends(sessao)):
        e = _estr(s, eid)
        campos = dados.model_fields_set - {"motivo"}
        if not campos:
            return _estrategia_saida(e)
        _versao(s, "estrategia", e.id, e.versao, {"nome": e.nome, "expressao": e.expressao, "termos": e.termos,
                                                   "escopo": e.escopo, "notas": e.notas, "mecanismo": e.mecanismo,
                                                   "parametros": e.parametros}, dados.motivo or "estratégia editada")
        e.versao += 1
        if dados.nome is not None:
            e.nome = dados.nome.strip()
        if dados.expressao is not None:
            e.expressao = dados.expressao.strip()
        if dados.termos is not None:
            e.termos = inv.limpar_termos(dados.termos)
        if dados.escopo is not None:
            e.escopo = inv.limpar_escopo(dados.escopo)
        if "notas" in campos:
            e.notas = dados.notas
        if dados.mecanismo is not None:
            e.mecanismo = dados.mecanismo
        if "parametros" in campos:
            e.parametros = inv.limpar_parametros(dados.parametros)
        s.commit()
        return _estrategia_saida(e, _ultimas(s, e.investigacao_id).get(e.id))

    @app.get("/api/estrategias/{eid}/versoes")
    def versoes_estrategia(eid: str, s: Session = Depends(sessao)):
        e = _estr(s, eid)
        regs = s.execute(select(RegistroVersao).where(RegistroVersao.entidade == "estrategia", RegistroVersao.entidade_id == eid)
                         .order_by(RegistroVersao.versao.desc())).scalars().all()
        return {"versao_atual": e.versao, "versoes": [{"versao": r.versao, "motivo": r.motivo, "criado_em": r.criado_em, "dados": r.dados} for r in regs]}

    @app.post("/api/estrategias/{eid}/restaurar")
    def restaurar_estrategia(eid: str, versao: int = Query(ge=1), s: Session = Depends(sessao)):
        """Restaura o conteúdo de uma versão anterior como uma NOVA versão (006-D). O histórico não é
        apagado: a versão atual vai para o histórico, e as execuções antigas continuam como estão."""
        e = _estr(s, eid)
        r = s.execute(select(RegistroVersao).where(RegistroVersao.entidade == "estrategia", RegistroVersao.entidade_id == eid,
                                                   RegistroVersao.versao == versao)).scalar_one_or_none()
        if r is None:
            raise NaoEncontrado("Versão da estratégia não encontrada no histórico.")
        d = r.dados or {}
        _versao(s, "estrategia", e.id, e.versao, {"nome": e.nome, "expressao": e.expressao, "termos": e.termos,
                                                   "escopo": e.escopo, "notas": e.notas, "mecanismo": e.mecanismo,
                                                   "parametros": e.parametros}, f"restauração da versão {versao}")
        e.versao += 1
        e.nome = d.get("nome") or e.nome
        e.expressao = d.get("expressao") or e.expressao
        e.termos = d.get("termos") if d.get("termos") is not None else e.termos
        e.escopo = d.get("escopo") if d.get("escopo") is not None else e.escopo
        e.notas = d.get("notas")
        e.mecanismo = d.get("mecanismo") or "lexical"  # versões da 006-B não tinham mecanismo: eram lexicais
        e.parametros = inv.limpar_parametros(d.get("parametros"))
        auditoria.registrar(s, "estrategia_restaurada", "estrategia_busca", e.id, f"versão {versao} restaurada como versão {e.versao}")
        s.commit()
        return _estrategia_saida(e, _ultimas(s, e.investigacao_id).get(e.id))

    @app.delete("/api/estrategias/{eid}")
    def excluir_estrategia(eid: str, s: Session = Depends(sessao)):
        """As execuções já registradas permanecem no histórico (com o nome e a expressão gravados)."""
        e = _estr(s, eid)
        iid = e.investigacao_id
        s.delete(e)
        s.commit()
        return _inv_saida(s, _inv(s, iid))

    @app.post("/api/estrategias/{eid}/escopo/previa")
    def previa_escopo(eid: str, dados: dict | None = None, s: Session = Depends(sessao)):
        e = _estr(s, eid)
        i = _inv(s, e.investigacao_id)
        esc = inv.resolver_escopo(s, i.projeto_id, (dados or {}).get("escopo") or e.escopo or {})
        from episteme.servicos import busca

        cob = busca.cobertura(s, escopo_ids=esc.ids)
        return {**esc.descricao, "cobertura": cob, "aviso_cobertura": inv.aviso_cobertura(cob)}

    @app.post("/api/estrategias/{eid}/executar", status_code=201)
    def executar_estrategia(eid: str, s: Session = Depends(sessao)):
        e = _estr(s, eid)
        i = _inv(s, e.investigacao_id)
        if not e.expressao.strip():
            raise ErroEpisteme("Escreva a expressão de busca antes de executar.")
        x = inv.executar(s, i.id, i.projeto_id, e, ctx=_ctx())
        auditoria.registrar(s, "estrategia_executada", "execucao_busca", x.id, f"{x.total_paginas} página(s)")
        s.commit()
        return _execucao_resumo(x)

    # ------------------------------------------------------------------ execuções e resultados
    @app.get("/api/investigacoes/{iid}/execucoes")
    def listar_execucoes(iid: str, s: Session = Depends(sessao)):
        _inv(s, iid)
        return [_execucao_resumo(x) for x in s.execute(select(ExecucaoBusca).where(ExecucaoBusca.investigacao_id == iid)
                                                        .order_by(ExecucaoBusca.criado_em.desc())).scalars()]

    @app.get("/api/execucoes/{xid}")
    def obter_execucao(xid: str, s: Session = Depends(sessao)):
        x = _obter(s, ExecucaoBusca, xid, "Execução")
        d = _execucao_resumo(x)
        # o corpus que a MESMA definição de escopo alcançaria hoje (documentos novos, removidos, reindexados)
        hoje = inv.resolver_escopo(s, x.projeto_id, (x.escopo or {}).get("definicao") or {})
        atual = inv.assinatura_corpus(s, hoje.ids)
        d["corpus_atual"] = atual
        d["corpus_mudou"] = atual["assinatura"] != (x.corpus or {}).get("assinatura")
        return d

    @app.post("/api/execucoes/{xid}/reexecutar", status_code=201)
    def reexecutar(xid: str, s: Session = Depends(sessao)):
        """Nova execução com a MESMA expressão e definição de escopo gravadas na execução anterior.
        O registro anterior não é alterado; a nova execução aponta para ele."""
        x = _obter(s, ExecucaoBusca, xid, "Execução")
        i = _inv(s, x.investigacao_id)

        estr = SimpleNamespace(  # estratégia como estava naquela execução
            id=x.estrategia_id, nome=x.estrategia_nome, versao=x.estrategia_versao, expressao=x.expressao,
            escopo=(x.escopo or {}).get("definicao") or {}, mecanismo=x.mecanismo or "lexical",
            parametros={k: v for k, v in (x.parametros or {}).items() if k in inv.PARAMETROS_REEXECUCAO})
        n = inv.executar(s, i.id, i.projeto_id, estr, ctx=_ctx())
        n.escopo = {**(n.escopo or {}), "reexecucao_de": x.id}
        auditoria.registrar(s, "estrategia_reexecutada", "execucao_busca", n.id, f"reexecução de {x.id}")
        s.commit()
        return _execucao_resumo(n)

    def _classes(s: Session, iid: str) -> dict[tuple[str, int], ClassificacaoResultado]:
        return {(c.documento_id, c.pagina): c for c in s.execute(
            select(ClassificacaoResultado).where(ClassificacaoResultado.investigacao_id == iid)).scalars()}

    def _classificacao_saida(c: ClassificacaoResultado | None) -> dict:
        if c is None:
            return {"classe": "pendente", "rotulo": ROTULOS_CLASSE["pendente"], "justificativa": None, "nota": None, "registrada": False}
        return {"classe": c.classe, "rotulo": ROTULOS_CLASSE[c.classe], "justificativa": c.justificativa, "nota": c.nota,
                "registrada": True, "versao": c.versao, "atualizado_em": c.atualizado_em}

    def _resultado_saida(r: ResultadoExecucao, c: ClassificacaoResultado | None) -> dict:
        return {
            "id": r.id, "execucao_id": r.execucao_id, "ordem": r.ordem, "documento_id": r.documento_id, "titulo": r.titulo,
            "arquivo_sha256": r.arquivo_sha256, "pagina": r.pagina, "pagina_editorial": r.pagina_editorial,
            "origem_texto": r.origem_texto, "estado_pagina": r.estado_pagina, "pontuacao": r.pontuacao,
            "ocorrencias": r.ocorrencias, "trecho": r.trecho, "contexto": r.contexto, "trecho_sugerido": r.trecho_sugerido,
            "classificacao": _classificacao_saida(c), "recuperacao": r.recuperacao,
            # 006-D: trecho gravado na execução × preservado depois, quando o pesquisador selecionou a página
            "instantaneo": not r.preservado_apos_execucao,
            "preservado_apos_execucao": bool(r.preservado_apos_execucao), "preservado_em": r.preservado_em,
            "texto_igual_ao_da_execucao": r.texto_igual_ao_da_execucao if r.preservado_apos_execucao else True,
            "posicao_na_execucao": r.ordem + 1,
        }

    def _detalhes(s: Session, x: ExecucaoBusca, chaves: list[tuple[str, int, float | None]], cls) -> list[dict]:
        """Saída das páginas pedidas: do instantâneo gravado quando existe; senão montadas agora do
        texto atual (marcadas como tal, com a indicação de se o documento continua o mesmo)."""
        if not chaves:
            return []
        alvo = {(d, p) for d, p, _ in chaves}
        docs = sorted({d for d, _ in alvo})
        snap = {}
        for i in range(0, len(docs), 500):
            for r in s.execute(select(ResultadoExecucao).where(ResultadoExecucao.execucao_id == x.id,
                                                               ResultadoExecucao.documento_id.in_(docs[i:i + 500]))).scalars():
                if (r.documento_id, r.pagina) in alvo:
                    snap[(r.documento_id, r.pagina)] = r
        faltam = [(d, p, sc) for d, p, sc in chaves if (d, p) not in snap]
        vivos = {(o["documento_id"], o["pagina"]): o for o in inv.montar_fora_do_instantaneo(s, x, faltam)}
        out = []
        for d, p, _ in chaves:
            c = cls.get((d, p))
            if (d, p) in snap:
                o = _resultado_saida(snap[(d, p)], c)
            else:
                o = {**vivos[(d, p)], "id": None, "execucao_id": x.id, "classificacao": _classificacao_saida(c)}
            out.append(o)
        # 007 (§6.2): tipo provável da página (texto atual), só informativo
        tipos = tipo_pagina.classificar_pares(s, [(o["documento_id"], o["pagina"]) for o in out])
        for o in out:
            tp = tipos.get((o["documento_id"], o["pagina"]), ("corpo", None))
            o["tipo_pagina"] = {"tipo": tp[0], "motivo": tp[1]}
        return out

    @app.get("/api/execucoes/{xid}/resultados")
    def resultados_execucao(xid: str, agrupar: bool = False, classe: str | None = None, documento_id: str | None = None,
                            limite: int = Query(default=100, ge=1, le=2000), deslocamento: int = Query(default=0, ge=0),
                            paginas_por_documento: int = Query(default=50, ge=1, le=500), s: Session = Depends(sessao)):
        """Paginação sobre TODAS as páginas encontradas (006-C). Agrupado, a paginação conta documentos
        e cada grupo traz até ``paginas_por_documento`` páginas, com o total do documento."""
        x = _obter(s, ExecucaoBusca, xid, "Execução")
        cls = _classes(s, x.investigacao_id)
        todas = inv.entradas(s, x)
        contagem = defaultdict(int)
        for d, p, _ in todas:
            c = cls.get((d, p))
            contagem[c.classe if c else "pendente"] += 1
        linhas = todas
        if documento_id:
            linhas = [e for e in linhas if e[0] == documento_id]
        if classe:
            linhas = [e for e in linhas if ((cls[(e[0], e[1])].classe if (e[0], e[1]) in cls else "pendente") == classe)]
        base = {"execucao": _execucao_resumo(x), "total": len(linhas), "contagem_classes": dict(contagem), "aviso_contagens": AVISO_CONTAGENS,
                "deslocamento": deslocamento, "limite": limite}
        if agrupar:
            grupos: dict[str, list] = {}
            for e in linhas:
                grupos.setdefault(e[0], []).append(e)
            ordem = list(grupos.items())
            visiveis = ordem[deslocamento: deslocamento + limite]
            pedir = []
            for _, es in visiveis:
                pedir += sorted(es, key=lambda e: e[1])[:paginas_por_documento]
            det = {(o["documento_id"], o["pagina"]): o for o in _detalhes(s, x, pedir, cls)}
            saida = []
            for did, es in visiveis:
                pags = sorted(es, key=lambda e: e[1])
                mostradas = [det[(d, p)] for d, p, _ in pags[:paginas_por_documento]]
                saida.append({"documento_id": did, "titulo": mostradas[0].get("titulo") if mostradas else None,
                              "paginas_encontradas": len(pags), "paginas_omitidas": max(0, len(pags) - len(mostradas)), "paginas": mostradas})
            return {**base, "total_documentos": len(ordem), "grupos": saida}
        return {**base, "resultados": _detalhes(s, x, linhas[deslocamento: deslocamento + limite], cls)}

    def _par_execucoes(s: Session, iid: str, a: str, b: str):
        xa, xb = _obter(s, ExecucaoBusca, a, "Execução"), _obter(s, ExecucaoBusca, b, "Execução")
        if xa.investigacao_id != iid or xb.investigacao_id != iid:
            raise ErroEpisteme("As execuções precisam ser da mesma investigação.")
        return xa, xb

    def _diferencas(xa: ExecucaoBusca, xb: ExecucaoBusca) -> list[dict]:
        """007: diferenças de corpus, cobertura, mecanismo e parâmetros entre duas execuções (só registro;
        nenhuma é tratada como melhor)."""
        def campos(x: ExecucaoBusca) -> dict:
            p, esc, corp = x.parametros or {}, x.escopo or {}, x.corpus or {}
            cob = p.get("cobertura_semantica") or {}
            fus = p.get("fusao") or {}
            return {
                "Estratégia": f"{x.estrategia_nome} (versão {x.estrategia_versao})",
                "Expressão de busca": x.expressao,
                "Mecanismo": x.mecanismo,
                "Consulta semântica": p.get("consulta_semantica"),
                "k (trechos semânticos candidatos)": p.get("k"),
                "Fusão": f"{fus.get('metodo')} (constante {fus.get('k')})" if fus else None,
                "Modelo": f"{p.get('modelo')} ({(p.get('revisao_modelo') or '')[:12]})" if p.get("modelo") else None,
                "Escopo": esc.get("texto"),
                "Documentos no escopo": esc.get("documentos_no_escopo"),
                "Cobertura semântica": f"{cob.get('documentos_indexados')} de {cob.get('documentos_no_escopo')} documento(s)" if cob else None,
                "Corpus (assinatura)": (corp.get("assinatura") or "")[:12] or None,
                "Páginas indexadas no corpus": corp.get("paginas_indexadas"),
                "Filtros de resultado": ", ".join(p.get("filtros") or []) or None,
                "Versão do Episteme": x.versao_episteme,
                "Registro parcial (anterior à 006-C)": "sim" if x.truncada else None,
            }
        ca, cb = campos(xa), campos(xb)
        return [{"campo": k, "a": ca[k], "b": cb[k]} for k in ca if ca[k] != cb[k]]

    @app.get("/api/investigacoes/{iid}/comparar")
    def comparar_execucoes(iid: str, a: str, b: str, listas: bool = True, s: Session = Depends(sessao)):
        """Comparação de conjuntos (páginas e documentos) entre duas execuções da investigação.
        Não atribui superioridade a nenhuma estratégia. ``listas=false`` devolve só contagens e
        diferenças; os grupos por documento vêm, paginados, de ``/comparar/grupo``."""
        xa, xb = _par_execucoes(s, iid, a, b)

        def _pags(x):
            return {(d, p): sc for d, p, sc in inv.entradas(s, x)}

        pa, pb = _pags(xa), _pags(xb)
        cls = _classes(s, iid)

        def _lista(chaves, fonte, x):
            ordem = sorted(chaves, key=lambda k: (k[0], k[1]))[:LIMITE_LISTA_COMPARACAO]
            return _detalhes(s, x, [(d, p, fonte[(d, p)]) for d, p in ordem], cls)

        da, db = {k[0] for k in pa}, {k[0] for k in pb}
        # documentos com páginas exclusivas (um documento pode estar nas duas execuções com páginas diferentes)
        doc_so_a = {d for d, _ in pa.keys() - pb.keys()}
        doc_so_b = {d for d, _ in pb.keys() - pa.keys()}
        out = {
            "a": _execucao_resumo(xa), "b": _execucao_resumo(xb),
            "paginas": {"ambas": len(pa.keys() & pb.keys()), "so_a": len(pa.keys() - pb.keys()), "so_b": len(pb.keys() - pa.keys())},
            "documentos": {"ambas": len(da & db), "so_a": len(da - db), "so_b": len(db - da)},
            # 007: totais e documentos que contêm páginas de cada grupo (um documento pode estar nos dois lados)
            "totais": {"paginas_a": len(pa), "paginas_b": len(pb), "documentos_a": len(da), "documentos_b": len(db)},
            "documentos_com_paginas": {"so_a": len(doc_so_a), "so_b": len(doc_so_b), "ambas": len({d for d, _ in pa.keys() & pb.keys()})},
            "diferencas": _diferencas(xa, xb),
            "limite_lista": LIMITE_LISTA_COMPARACAO,
            "aviso": "Comparação de conjuntos de páginas. Contagens não indicam qualidade: encontrar mais páginas não torna uma estratégia melhor."
                     + (f" As listas mostram até {LIMITE_LISTA_COMPARACAO} páginas de cada grupo; as contagens consideram todas." if listas else "")
                     + (" Ao menos uma execução é anterior à 006-C e guardou só parte das páginas." if xa.truncada or xb.truncada else ""),
        }
        if listas:
            out.update({"so_a": _lista(pa.keys() - pb.keys(), pa, xa), "so_b": _lista(pb.keys() - pa.keys(), pb, xb),
                        "ambas": _lista(pa.keys() & pb.keys(), pa, xa)})
        return out

    @app.get("/api/investigacoes/{iid}/comparar/grupo")
    def comparar_grupo(iid: str, a: str, b: str, grupo: str = Query(pattern="^(so_a|so_b|ambas)$"),
                       limite: int = Query(default=20, ge=1, le=200), deslocamento: int = Query(default=0, ge=0),
                       s: Session = Depends(sessao)):
        """007: um grupo da comparação (só na A, só na B, em ambas) agrupado por documento e paginado por
        documento. Cada documento traz todas as suas páginas do grupo (números de página física) e a posição
        de cada uma na execução de origem. Nenhuma execução é alterada."""
        xa, xb = _par_execucoes(s, iid, a, b)
        ea, eb = inv.entradas(s, xa), inv.entradas(s, xb)
        pos_a = {(d, p): i + 1 for i, (d, p, _) in enumerate(ea)}
        pos_b = {(d, p): i + 1 for i, (d, p, _) in enumerate(eb)}
        if grupo == "so_a":
            chaves, origem = [k for k in pos_a if k not in pos_b], pos_a
        elif grupo == "so_b":
            chaves, origem = [k for k in pos_b if k not in pos_a], pos_b
        else:
            chaves, origem = [k for k in pos_a if k in pos_b], pos_a
        por_doc: dict[str, list] = {}
        for d, p in chaves:  # na ordem de relevância da execução de origem
            por_doc.setdefault(d, []).append(p)
        ordem = list(por_doc.items())
        visiveis = ordem[deslocamento: deslocamento + limite]
        from episteme.servicos import busca as _busca
        titulos = _busca._titulos(s, [d for d, _ in visiveis])
        docs = []
        for d, pags in visiveis:
            docs.append({"documento_id": d, "titulo": titulos.get(d), "total_paginas": len(pags),
                         "paginas": [{"pagina": p, "posicao_a": pos_a.get((d, p)), "posicao_b": pos_b.get((d, p))}
                                     for p in sorted(pags)],
                         "melhor_posicao": min(origem[(d, p)] for p in pags)})
        return {"grupo": grupo, "total_paginas": len(chaves), "total_documentos": len(ordem),
                "deslocamento": deslocamento, "limite": limite, "documentos": docs}

    # ------------------------------------------------------------------ classificação
    @app.put("/api/investigacoes/{iid}/classificacoes")
    def classificar(iid: str, dados: ClassificacaoEntrada, s: Session = Depends(sessao)):
        _inv(s, iid)
        if dados.classe == "excluido" and not (dados.justificativa or "").strip():
            raise ErroEpisteme("Excluir um resultado exige justificativa do pesquisador.")
        c = s.execute(select(ClassificacaoResultado).where(
            ClassificacaoResultado.investigacao_id == iid, ClassificacaoResultado.documento_id == dados.documento_id,
            ClassificacaoResultado.pagina == dados.pagina)).scalar_one_or_none()
        if c is None:
            c = ClassificacaoResultado(investigacao_id=iid, documento_id=dados.documento_id, pagina=dados.pagina)
            s.add(c)
        else:
            _versao(s, "classificacao", c.id, c.versao, {"classe": c.classe, "justificativa": c.justificativa, "nota": c.nota},
                    f"classificação alterada ({c.classe} → {dados.classe})")
            c.versao += 1
        c.classe = dados.classe
        c.justificativa = (dados.justificativa or "").strip() or None
        if "nota" in dados.model_fields_set:
            c.nota = (dados.nota or "").strip() or None
        if dados.resultado_id:
            r = s.get(ResultadoExecucao, dados.resultado_id)
            c.resultado_id = dados.resultado_id
            c.execucao_id = r.execucao_id if r else c.execucao_id
        elif dados.execucao_id:
            x = _obter(s, ExecucaoBusca, dados.execucao_id, "Execução")
            if x.investigacao_id != iid:
                raise ErroEpisteme("A execução não pertence a esta investigação.")
            c.execucao_id = x.id
            # 006-D: página fora do instantâneo selecionada pelo pesquisador: o trecho é preservado agora
            c.resultado_id = inv.preservar_resultado(s, x, dados.documento_id, dados.pagina).id
        s.commit()
        return {"documento_id": c.documento_id, "pagina": c.pagina, **_classificacao_saida(c)}

    @app.get("/api/investigacoes/{iid}/classificacoes")
    def listar_classificacoes(iid: str, s: Session = Depends(sessao)):
        _inv(s, iid)
        return [{"documento_id": c.documento_id, "pagina": c.pagina, **_classificacao_saida(c)} for c in _classes(s, iid).values()]

    # ------------------------------------------------------------------ vínculos (rastreabilidade)
    def _resumo_registro(s: Session, tipo: str, rid: str) -> dict | None:
        o = s.get(MODELOS_VINCULO[tipo], rid)
        if o is None:
            return None
        if tipo == "fichamento":
            return {"titulo": o.titulo, "fichamento_id": o.id}
        if tipo == "fichamento_trecho":
            f = s.get(Fichamento, o.fichamento_id)
            return {"titulo": f.titulo if f else "fichamento", "fichamento_id": o.fichamento_id, "tipo_item": o.tipo}
        if tipo == "conceito":
            return {"titulo": o.nome, "conceito_id": o.id}
        if tipo == "definicao":
            c = s.get(Conceito, o.conceito_id)
            return {"titulo": c.nome if c else "conceito", "conceito_id": o.conceito_id, "natureza": o.natureza}
        if tipo == "argumento":
            return {"titulo": o.enunciado[:200], "argumento_id": o.id}
        if tipo == "evidencia":
            a = s.get(Argumento, o.argumento_id)
            return {"titulo": a.enunciado[:200] if a else "argumento", "argumento_id": o.argumento_id, "relacao": o.relacao}
        if tipo == "matriz":
            return {"titulo": o.titulo, "matriz_id": o.id}
        if tipo == "celula":
            ln = s.get(MatrizLinha, o.linha_id)
            m = s.get(Matriz, ln.matriz_id) if ln else None
            return {"titulo": m.titulo if m else "matriz", "matriz_id": m.id if m else None, "coluna_id": o.coluna_id}
        if tipo == "destaque":
            return {"titulo": (o.trecho or "")[:160], "documento_id": o.documento_id, "pagina": o.pagina}
        if tipo == "anotacao":
            return {"titulo": (o.texto or "")[:160], "documento_id": o.documento_id, "pagina": o.pagina}
        return {}

    def _vinculo_saida(s: Session, v: InvestigacaoVinculo) -> dict:
        return {"id": v.id, "tipo": v.tipo, "registro_id": v.registro_id, "resultado_id": v.resultado_id, "execucao_id": v.execucao_id,
                "estrategia_id": v.estrategia_id, "documento_id": v.documento_id, "pagina": v.pagina, "nota": v.nota,
                "criado_em": v.criado_em, "registro": _resumo_registro(s, v.tipo, v.registro_id)}

    @app.post("/api/investigacoes/{iid}/vinculos", status_code=201)
    def vincular(iid: str, dados: VinculoEntrada, s: Session = Depends(sessao)):
        _inv(s, iid)
        if s.get(MODELOS_VINCULO[dados.tipo], dados.registro_id) is None:
            raise NaoEncontrado("Registro a vincular não encontrado.")
        v = InvestigacaoVinculo(investigacao_id=iid, tipo=dados.tipo, registro_id=dados.registro_id, nota=dados.nota)
        if dados.resultado_id:
            r = _obter(s, ResultadoExecucao, dados.resultado_id, "Resultado")
            x = s.get(ExecucaoBusca, r.execucao_id)
            if x is None or x.investigacao_id != iid:
                raise ErroEpisteme("O resultado não pertence a esta investigação.")
            v.resultado_id, v.execucao_id, v.estrategia_id = r.id, x.id, x.estrategia_id
            v.documento_id, v.pagina = r.documento_id, r.pagina
        elif dados.execucao_id:
            x = _obter(s, ExecucaoBusca, dados.execucao_id, "Execução")
            if x.investigacao_id != iid:
                raise ErroEpisteme("A execução não pertence a esta investigação.")
            if not dados.documento_id or not dados.pagina:
                raise ErroEpisteme("Informe o documento e a página do resultado.")
            r = inv.preservar_resultado(s, x, dados.documento_id, dados.pagina)  # valida e preserva o trecho (006-D)
            v.resultado_id = r.id
            v.execucao_id, v.estrategia_id = x.id, x.estrategia_id
            v.documento_id, v.pagina = dados.documento_id, dados.pagina
        s.add(v)
        s.commit()
        return _vinculo_saida(s, v)

    @app.delete("/api/investigacoes/vinculos/{vid}")
    def desvincular(vid: str, s: Session = Depends(sessao)):
        v = _obter(s, InvestigacaoVinculo, vid, "Vínculo")
        s.delete(v)
        s.commit()
        return {"removido": vid}

    # ------------------------------------------------------------------ notas
    def _nota_saida(n: InvestigacaoNota) -> dict:
        return {"id": n.id, "tipo": n.tipo, "rotulo": ROTULOS_NOTA[n.tipo], "texto": n.texto, "resolvida": n.resolvida,
                "criado_em": n.criado_em, "atualizado_em": n.atualizado_em}

    @app.post("/api/investigacoes/{iid}/notas", status_code=201)
    def criar_nota(iid: str, dados: NotaEntrada, s: Session = Depends(sessao)):
        _inv(s, iid)
        n = InvestigacaoNota(investigacao_id=iid, tipo=dados.tipo, texto=dados.texto.strip())
        s.add(n)
        s.commit()
        return _nota_saida(n)

    @app.put("/api/investigacoes/notas/{nid}")
    def atualizar_nota(nid: str, dados: NotaAtualizacao, s: Session = Depends(sessao)):
        n = _obter(s, InvestigacaoNota, nid, "Nota")
        _versao(s, "nota_investigacao", n.id, 0, {"tipo": n.tipo, "texto": n.texto, "resolvida": n.resolvida}, "nota editada")
        if dados.tipo:
            n.tipo = dados.tipo
        if dados.texto:
            n.texto = dados.texto.strip()
        if dados.resolvida is not None:
            n.resolvida = dados.resolvida
        s.commit()
        return _nota_saida(n)

    @app.delete("/api/investigacoes/notas/{nid}")
    def excluir_nota(nid: str, s: Session = Depends(sessao)):
        n = _obter(s, InvestigacaoNota, nid, "Nota")
        _versao(s, "nota_investigacao", n.id, 0, {"tipo": n.tipo, "texto": n.texto, "resolvida": n.resolvida}, "nota excluída")
        s.delete(n)
        s.commit()
        return {"removida": nid}

    # ------------------------------------------------------------------ área de trabalho
    def _selecionados(s: Session, iid: str, classes=SELECIONADAS) -> list[dict]:
        """Páginas classificadas pelo pesquisador, com o instantâneo mais recente que as encontrou."""
        cls = [c for c in _classes(s, iid).values() if c.classe in classes]
        out = []
        for c in cls:
            r = s.execute(select(ResultadoExecucao).join(ExecucaoBusca, ExecucaoBusca.id == ResultadoExecucao.execucao_id)
                          .where(ExecucaoBusca.investigacao_id == iid, ResultadoExecucao.documento_id == c.documento_id,
                                 ResultadoExecucao.pagina == c.pagina).order_by(ExecucaoBusca.criado_em.desc()).limit(1)).scalar_one_or_none()
            if r:
                item = _resultado_saida(r, c)
            else:  # página classificada fora do instantâneo (006-C): montada agora, marcada como tal
                x = s.get(ExecucaoBusca, c.execucao_id) if c.execucao_id else None
                viv = inv.montar_fora_do_instantaneo(s, x, [(c.documento_id, c.pagina, None)]) if x else []
                item = ({**viv[0], "id": None, "classificacao": _classificacao_saida(c)} if viv
                        else {"documento_id": c.documento_id, "pagina": c.pagina, "classificacao": _classificacao_saida(c)})
            out.append(item)
        out.sort(key=lambda d: ((d.get("titulo") or "").casefold(), d["pagina"]))
        return out

    @app.get("/api/investigacoes/{iid}/area")
    def area_trabalho(iid: str, s: Session = Depends(sessao)):
        i = _inv(s, iid)
        vinc = [_vinculo_saida(s, v) for v in s.execute(select(InvestigacaoVinculo).where(InvestigacaoVinculo.investigacao_id == iid)
                                                         .order_by(InvestigacaoVinculo.criado_em)).scalars()]
        grupos = {"fichamentos": [], "conceitos": [], "argumentos": [], "matrizes": [], "destaques_anotacoes": []}
        for v in vinc:
            t = v["tipo"]
            g = ("fichamentos" if t.startswith("fichamento") else "conceitos" if t in ("conceito", "definicao")
                 else "argumentos" if t in ("argumento", "evidencia") else "matrizes" if t in ("matriz", "celula") else "destaques_anotacoes")
            grupos[g].append(v)
        notas = [_nota_saida(n) for n in s.execute(select(InvestigacaoNota).where(InvestigacaoNota.investigacao_id == iid)
                                                   .order_by(InvestigacaoNota.criado_em)).scalars()]
        contagem = defaultdict(int)
        for c in _classes(s, iid).values():
            contagem[c.classe] += 1
        return {
            "investigacao": _inv_saida(s, i), "selecionados": _selecionados(s, iid), "excluidos": _selecionados(s, iid, ("excluido",)),
            "vinculos": grupos, "notas": notas, "contagem_classes": dict(contagem), "aviso_contagens": AVISO_CONTAGENS,
        }

    # ------------------------------------------------------------------ exportação
    def _fontes_derivadas(s: Session, v: InvestigacaoVinculo) -> list[tuple[str, str, FonteDocumental | None, bool]]:
        """(rótulo, texto do pesquisador ou vazio, fonte, é citação direta) dos registros derivados."""
        o = s.get(MODELOS_VINCULO[v.tipo], v.registro_id)
        if o is None:
            return []
        if v.tipo == "fichamento_trecho":
            return [(f"Item de fichamento ({o.tipo.replace('_', ' ')})", "" if o.tipo == "citacao_direta" else o.texto,
                     s.get(FonteDocumental, o.fonte_id) if o.fonte_id else None, o.tipo == "citacao_direta")]
        if v.tipo == "definicao":
            return [(f"Definição de conceito ({o.natureza.replace('_', ' ')})", "" if o.natureza == "citacao_direta" else o.texto,
                     s.get(FonteDocumental, o.fonte_id) if o.fonte_id else None, o.natureza == "citacao_direta")]
        if v.tipo == "evidencia":
            fo = s.get(FonteDocumental, o.fonte_id) if o.fonte_id else None
            return [(f"Evidência de argumento ({o.relacao})", o.nota or "", fo, bool(fo and (fo.trecho or "").strip()))]
        if v.tipo == "celula":
            out = []
            for cf in s.execute(select(CelulaFonte).where(CelulaFonte.celula_id == o.id)).scalars():
                fo = s.get(FonteDocumental, cf.fonte_id)
                out.append(("Fonte de célula de matriz", "", fo, bool(fo and (fo.trecho or "").strip())))
            return out
        return []

    def _nota_local(fo: FonteDocumental) -> str:
        return "; ".join([
            f"página física {fo.pagina}" if fo.pagina else "página física não informada",
            f"página editorial {fo.pagina_editorial or '—'} ({ROTULOS_EDITORIAL.get(fo.pagina_editorial_origem, '')})",
            f"origem do texto: {fo.origem_texto}",
            f"conferência automática: {ROTULOS_VERIFICACAO.get(fo.verificacao, fo.verificacao)}",
            "conferido pelo pesquisador no original" if fo.conferido_em else "não conferido pelo pesquisador",
        ]) + "."

    @app.get("/api/investigacoes/{iid}/exportar")
    def exportar_investigacao(iid: str, formato: str = Query(default="docx", pattern="^(docx|md)$"),
                              modo: str = Query(default="final", pattern="^(final|rascunho)$"), s: Session = Depends(sessao)):
        i = _inv(s, iid)
        d = _inv_saida(s, i)
        p_ = exportacao.p
        seg = exportacao._seg
        B: list[tuple] = [("titulo", i.titulo)]
        B.append(("nota", f"Investigação · modelo: {d['modelo_nome']} · estado: {d['rotulo_estado']} · versão {i.versao} · "
                          f"criada em {i.criado_em:%d/%m/%Y} · modificada em {i.atualizado_em:%d/%m/%Y %H:%M}"
                          + (" · arquivada" if i.arquivada else "")))
        B.append(("nota", inv.AVISO_MODELO))
        pend: list[dict] = []
        limitacoes: list[str] = []
        docs: set[str] = set()

        B.append(("secao", "Identificação e delimitação"))
        B.append(("rotulo", "Texto do pesquisador"))
        for rot, val in (("Questão de pesquisa", i.questao), ("Objetivo", i.objetivo), ("Problema investigado", i.problema)):
            B.append(p_(seg(rot + ": ", True), val or "não registrado"))
        B.append(("rotulo", "Hipóteses ou pressupostos do pesquisador (não verificados pelo sistema)"))
        B.append(p_(i.hipoteses or "não registrados"))
        B.append(p_(seg("Conceitos centrais: ", True), ", ".join(i.conceitos_centrais or []) or "não registrados"))
        B.append(p_(seg("Referenciais teóricos: ", True), ", ".join(i.referenciais or []) or "não registrados"))
        if i.observacoes_metodologicas:
            B.append(p_(seg("Observações metodológicas: ", True), i.observacoes_metodologicas))

        B.append(("secao", "Protocolo"))
        for c in d["campos_protocolo"]:
            if c["id"] == "sintese_autoral":
                continue
            B.append(p_(seg(c["nome"] + ": ", True), (i.protocolo or {}).get(c["id"]) or "não registrado"))

        B.append(("secao", "Estratégias de busca e execuções"))
        execs = s.execute(select(ExecucaoBusca).where(ExecucaoBusca.investigacao_id == iid).order_by(ExecucaoBusca.criado_em)).scalars().all()
        for e in d["estrategias"]:
            B.append(("subsecao", e["nome"]))
            B.append(p_(seg("Expressão: ", True), e["expressao"] or "—"))
            for k, rot in inv.LISTAS_TERMOS.items():
                if e["termos"].get(k):
                    B.append(p_(seg(rot + ": ", True), "; ".join(e["termos"][k])))
            B.append(p_(seg("Escopo documental: ", True), e["escopo_texto"]))
            if e["notas"]:
                B.append(p_(seg("Notas: ", True), e["notas"]))
        if execs:
            B.append(("subsecao", "Histórico de execuções"))
            linhas = []
            for x in execs:
                pm = x.parametros or {}
                mec_txt = x.mecanismo + (f" ({pm['modelo']}, revisão {str(pm.get('revisao_modelo') or '')[:12]}, k = {pm.get('k')}"
                                         + (f", fusão {pm['fusao']['metodo']}" if pm.get("fusao") else "") + ")" if pm.get("modelo") else "")
                linhas.append([f"{x.criado_em:%d/%m/%Y %H:%M}", x.estrategia_nome, x.expressao, mec_txt, (x.escopo or {}).get("texto", ""),
                               f"{x.total_paginas} pág. / {x.total_documentos} doc." + (" (guardadas só as mais relevantes)" if x.truncada else ""),
                               inv.aviso_cobertura(x.cobertura or {}) or "corpus do escopo pesquisável",
                               (x.corpus or {}).get("assinatura", "")[:12]])
                av = inv.aviso_cobertura(x.cobertura or {})
                if av:
                    limitacoes.append(f"Execução de {x.criado_em:%d/%m/%Y %H:%M} ({x.estrategia_nome}): {av}")
                if x.truncada:
                    limitacoes.append(f"Execução de {x.criado_em:%d/%m/%Y %H:%M}: só as {x.resultados_guardados} páginas mais bem pontuadas foram guardadas.")
            B.append(("tabela", (["Data", "Estratégia", "Expressão", "Mecanismo", "Escopo", "Resultados", "Cobertura", "Corpus (assinatura)"], linhas)))
            B.append(("nota", AVISO_CONTAGENS))
        else:
            B.append(p_("Nenhuma execução registrada."))

        B.append(("secao", "Seleção documental"))
        cont = defaultdict(int)
        for c in _classes(s, iid).values():
            cont[c.classe] += 1
        B.append(p_("; ".join(f"{ROTULOS_CLASSE[k]}: {v}" for k, v in sorted(cont.items())) or "Nenhuma classificação registrada."))
        B.append(("nota", "Classificações registradas pelo pesquisador. " + AVISO_CONTAGENS))
        exc = _selecionados(s, iid, ("excluido",))
        if exc:
            B.append(("subsecao", "Justificativas de exclusão"))
            for r in exc:
                B.append(p_(seg(f"{r.get('titulo') or r['documento_id']}, página física {r['pagina']}: ", True),
                            r["classificacao"]["justificativa"] or "—"))

        B.append(("secao", "Resultados selecionados"))
        sel = _selecionados(s, iid)
        if not sel:
            B.append(p_("Nenhum resultado classificado como relevante, contextual ou para aprofundamento."))
        atual_doc = None
        for r in sel:
            if r["documento_id"] != atual_doc:
                atual_doc = r["documento_id"]
                B.append(("subsecao", r.get("titulo") or r["documento_id"]))
                docs.add(r["documento_id"])
            ed = r.get("pagina_editorial") or {}
            ed_txt = (ed.get("inicio") or "—") + (f"–{ed['fim']}" if ed.get("fim") else "")
            B.append(p_(seg(f"{r['classificacao']['rotulo']} · página física {r['pagina']} · página editorial {ed_txt} "
                            f"({ROTULOS_EDITORIAL.get(ed.get('origem'), ed.get('origem') or '')}) · origem do texto: {r.get('origem_texto') or '—'}", True)))
            mudou = "; o texto da página mudou desde a execução." if r.get("texto_igual_ao_da_execucao") is False else "."
            if r.get("preservado_apos_execucao"):
                quando = r.get("preservado_em")
                quando = f"{quando:%d/%m/%Y %H:%M}" if hasattr(quando, "strftime") else (str(quando)[:16] if quando else "data não registrada")
                limitacoes.append(f"{r.get('titulo') or r['documento_id']}, p. física {r['pagina']}: trecho preservado em {quando}, quando o "
                                  "pesquisador selecionou a página (fora do instantâneo da execução)" + mudou)
            elif r.get("instantaneo") is False:
                limitacoes.append(f"{r.get('titulo') or r['documento_id']}, p. física {r['pagina']}: trecho montado na exportação a partir do texto "
                                  "atual (fora do instantâneo da execução)" + mudou)
            if r.get("trecho_sugerido"):
                B.append(("rotulo", "Trecho localizado pela busca no texto extraído (não é citação conferida)"))
                B.append(("citacao", r["trecho_sugerido"]))
            if r.get("origem_texto") == "ocr":
                limitacoes.append(f"{r.get('titulo') or r['documento_id']}, p. física {r['pagina']}: texto de OCR, pode conter erros.")
            if not ed.get("confirmada"):
                limitacoes.append(f"{r.get('titulo') or r['documento_id']}, p. física {r['pagina']}: página editorial não confirmada.")
            if r["classificacao"].get("nota"):
                B.append(("rotulo", "Comentário do pesquisador"))
                B.append(p_(r["classificacao"]["nota"]))

        vincs = s.execute(select(InvestigacaoVinculo).where(InvestigacaoVinculo.investigacao_id == iid)
                          .order_by(InvestigacaoVinculo.criado_em)).scalars().all()
        derivados = [(v, x) for v in vincs for x in _fontes_derivadas(s, v)]
        if derivados:
            B.append(("secao", "Registros derivados e fontes"))
            for v, (rot, texto_autoral, fo, direta) in derivados:
                resumo = _resumo_registro(s, v.tipo, v.registro_id) or {}
                B.append(("rotulo", f"{rot} — {resumo.get('titulo', '')}"))
                if texto_autoral:
                    B.append(p_(seg("Texto do pesquisador: ", True), texto_autoral))
                if fo is None:
                    B.append(("nota", "Sem fonte documental."))
                    continue
                if fo.documento_id:
                    docs.add(fo.documento_id)
                if direta:
                    integ = fontes.integridade(fo, True)
                    if integ["estado"] == "bloqueada":
                        pend.append({"investigacao": i.titulo, "fonte_id": fo.id, "trecho": (fo.trecho or "")[:160], "motivos": integ["motivos"]})
                        B.append(("alerta", "CITAÇÃO NÃO VERIFICADA — não usar como citação acadêmica: " + "; ".join(integ["motivos"]) + "."))
                    ch = abnt.chamada(s, fo.documento_id, fo.pagina_editorial, fo.pagina_editorial_origem, fo.pagina)
                    B += exportacao.citacao_abnt(fo.trecho, ch["texto"], fo.formato_citacao)
                    if ch["pendencias"]:
                        B.append(("nota", "Pendências da citação: " + "; ".join(ch["pendencias"]) + "."))
                elif fo.trecho:
                    B.append(("rotulo", "Trecho de apoio do documento"))
                    B.append(("citacao", fo.trecho))
                B.append(("nota", _nota_local(fo)))

        notas = s.execute(select(InvestigacaoNota).where(InvestigacaoNota.investigacao_id == iid).order_by(InvestigacaoNota.tipo, InvestigacaoNota.criado_em)).scalars().all()
        if notas:
            B.append(("secao", "Notas do pesquisador"))
            for n in notas:
                B.append(("rotulo", ROTULOS_NOTA[n.tipo] + (" (resolvida)" if n.resolvida else "")))
                B.append(p_(n.texto))
                if n.tipo in ("pendencia", "duvida") and not n.resolvida:
                    limitacoes.append(f"{ROTULOS_NOTA[n.tipo]} em aberto: {n.texto[:200]}")

        if "sintese_autoral" in inv.MODELOS[i.modelo]["campos"]:
            B.append(("secao", "Síntese autoral"))
            B.append(("rotulo", "Texto do pesquisador"))
            B.append(p_((i.protocolo or {}).get("sintese_autoral") or "não registrada"))

        B.append(("secao", "Pendências de verificação e limitações"))
        if (i.protocolo or {}).get("limitacoes"):
            B.append(("rotulo", "Limitações registradas pelo pesquisador"))
            B.append(p_(i.protocolo["limitacoes"]))
        B.append(("rotulo", "Pendências identificadas pelo Episteme (registros, não julgamentos)"))
        for lim in list(dict.fromkeys(limitacoes)) or ["Nenhuma pendência técnica identificada."]:
            B.append(p_("• " + lim))

        verificar_exportacao(pend, modo)
        B = B[:1] + cabecalho_rascunho(pend) + B[1:]
        if docs:
            refs = sorted((abnt.referencia(s, d_) for d_ in docs), key=lambda r: r["texto"].casefold())
            B.append(("secao", "Referências"))
            for r in refs:
                B.append(("paragrafo", [seg(x["texto"], x["negrito"]) for x in r["segmentos"]]))
                if not r["completa"]:
                    B.append(("nota", "Referência incompleta: falta " + "; ".join(r["pendencias"]) + "."))
        B.append(("nota", ("Exportado pelo Episteme. Trechos localizados pela busca e citações são texto dos documentos; "
                           "questão, hipóteses, comentários, notas e síntese são do pesquisador. O sistema não produziu conclusões.")))
        nome = f"Investigação - {i.titulo}" + (" (rascunho)" if pend else "")
        seguro = "".join(c if c.isalnum() or c in "-_ " else "_" for c in nome)[:80].strip() or "investigacao"
        if formato == "md":
            return Response(exportacao.markdown(B).encode("utf-8"), media_type="text/markdown; charset=utf-8",
                            headers=exportacao.cabecalho_anexo(seguro, "md"))
        return Response(exportacao.docx(B, i.titulo), media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                        headers=exportacao.cabecalho_anexo(seguro, "docx"))

    _ = analisar  # a validação usa o mesmo analisador que a execução
