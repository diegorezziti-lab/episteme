"""Rotas da v0.2.1: paginação editorial, transparência da indexação, hierarquia de coleções,
classificação em lote, gerenciamento de etiquetas, metadados em lote, Crossref, significado das
cores de destaque e reutilização explícita de destaques e anotações em projetos."""

from collections.abc import Callable

from fastapi import Depends, FastAPI
from pydantic import BaseModel, Field
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from episteme.api.rotas_b import CAMPOS_ANOTACAO, _saida, saida_destaques
from episteme.config import Configuracao
from episteme.modelos import (
    CORES_DESTAQUE,
    Anotacao,
    Colecao,
    ColecaoDocumento,
    Destaque,
    Documento,
    Etiqueta,
    EtiquetaDocumento,
    Indexacao,
    Pagina,
    Projeto,
    SignificadoCor,
)
from episteme.servicos import auditoria, crossref, paginacao, sugestoes
from episteme.servicos.busca import _titulos
from episteme.servicos.erros import ErroEpisteme, NaoEncontrado
from episteme.api import esquemas as E


class LoteEntrada(BaseModel):
    documentos: list[str] = Field(min_length=1, max_length=5000)
    acao: str = Field(pattern="^(adicionar|remover)$")
    colecoes: list[str] = Field(default_factory=list, max_length=200)
    etiquetas: list[str] = Field(default_factory=list, max_length=200)


class MoverEntrada(BaseModel):
    pai_id: str | None = None


class UnificarEntrada(BaseModel):
    origens: list[str] = Field(min_length=1, max_length=100)
    destino: str
    simular: bool = True


class SugestoesLoteEntrada(BaseModel):
    ids: list[str] = Field(min_length=1, max_length=200)
    aceitar: bool = True
    substituir: bool = False
    simular: bool = False


class CrossrefEntrada(BaseModel):
    doi: str = Field(min_length=6, max_length=300)


class SignificadoEntrada(BaseModel):
    significado: str = Field(default="", max_length=120)


class ReutilizarEntrada(BaseModel):
    projeto_id: str


def registrar(app: FastAPI, cfg: Configuracao, sessao: Callable) -> None:
    def _documento(s: Session, did: str) -> Documento:
        d = s.get(Documento, did)
        if d is None:
            raise NaoEncontrado("Documento não encontrado.")
        return d

    # ---------- INT-001: paginação editorial ----------
    @app.get("/api/documentos/{did}/paginacao")
    def obter_paginacao(did: str, s: Session = Depends(sessao)):
        _documento(s, did)
        m = paginacao.mapa(s, did)
        cont = {"pesquisador": 0, "declarada_arquivo": 0, "nao_identificada": 0}
        for it in m.values():
            cont[it["origem"]] += 1
        return {"total": len(m), "contagem": cont, "paginas": list(m.values())}

    @app.put("/api/documentos/{did}/paginacao/{fisica}")
    def definir_pagina(did: str, fisica: int, dados: E.PaginaEditorialEntrada, s: Session = Depends(sessao)):
        _documento(s, did)
        paginacao.definir(s, did, fisica, dados.inicio, dados.fim, dados.sem_numero)
        auditoria.registrar(s, "paginacao_editorial", "documento", did, f"página física {fisica}")
        s.commit()
        return paginacao.mapa(s, did)[fisica]

    @app.delete("/api/documentos/{did}/paginacao/{fisica}")
    def remover_pagina(did: str, fisica: int, s: Session = Depends(sessao)):
        _documento(s, did)
        n = paginacao.remover(s, did, fisica)
        s.commit()
        return {"removidas": n}

    @app.delete("/api/documentos/{did}/paginacao")
    def remover_paginacao(did: str, s: Session = Depends(sessao)):
        _documento(s, did)
        n = paginacao.remover(s, did)
        auditoria.registrar(s, "paginacao_editorial_removida", "documento", did, f"{n} páginas")
        s.commit()
        return {"removidas": n}

    @app.post("/api/documentos/{did}/paginacao/regra")
    def aplicar_regra(did: str, dados: E.RegraPaginacaoEntrada, s: Session = Depends(sessao)):
        _documento(s, did)
        n = paginacao.aplicar_regra(s, did, dados.de, dados.ate, dados.tipo, dados.inicio, dados.por_pagina)
        auditoria.registrar(s, "paginacao_editorial", "documento", did, f"regra {dados.tipo}: físicas {dados.de}–{dados.ate}")
        s.commit()
        return {"paginas_cadastradas": n}

    # ---------- INT-004: transparência da indexação ----------
    @app.get("/api/documentos/{did}/indexacao")
    def detalhe_indexacao(did: str, s: Session = Depends(sessao)):
        d = _documento(s, did)
        reg = s.get(Indexacao, did)
        total = (reg.total_paginas if reg and reg.total_paginas else None) or (d.arquivo.num_paginas if d.arquivo else None)
        linhas = s.execute(
            select(Pagina.numero, Pagina.estado, Pagina.ajustes).where(Pagina.documento_id == did).order_by(Pagina.numero)
        ).all()
        sem_texto = [n for n, e, _ in linhas if e == "sem_texto"]
        problema = [n for n, e, _ in linhas if e == "problema"]
        presumidas = sum((a or {}).get("hifens_unidos_presumidos", 0) for _, _, a in linhas)
        ambiguas = sum((a or {}).get("hifens_ambiguos", 0) for _, _, a in linhas)
        processadas = len(linhas)
        estado = reg.estado if reg else "sem_registro"
        nao_processadas = max(0, (total or 0) - processadas)
        if estado == "concluido":
            situacao = "concluida_com_paginas_sem_texto" if (sem_texto or problema) else "concluida"
        elif estado in ("pendente", "processando"):
            situacao = "em_andamento"
        else:
            situacao = estado  # cancelado | erro | sem_registro
        motivos = []
        if nao_processadas and estado != "concluido":
            motivos.append(f"{nao_processadas} página(s) ainda não processada(s) (indexação {estado}).")
        if sem_texto:
            motivos.append(
                f"{len(sem_texto)} página(s) sem camada de texto: podem ser digitalizadas, em branco, capa ou "
                "ilustração. O conteúdo delas não aparece na busca."
            )
        if problema:
            motivos.append(f"{len(problema)} página(s) com extração duvidosa: confira o texto antes de citar.")
        if presumidas:
            motivos.append(f"{presumidas} hifenização(ões) de fim de linha unidas por presunção: confira ao citar.")
        return {
            "documento_id": did,
            "estado": estado,
            "situacao": situacao,
            "mensagem": reg.mensagem if reg else None,
            "total_paginas": total,
            "paginas_processadas": processadas,
            "paginas_pesquisaveis": processadas - len(sem_texto),
            "paginas_sem_texto": sem_texto,
            "paginas_com_problema": problema,
            "paginas_nao_processadas": nao_processadas,
            "hifenizacoes_presumidas": presumidas,
            "hifenizacoes_ambiguas": ambiguas,
            "extrator": reg.extrator if reg else None,
            "motivos": motivos,
        }

    # ---------- BIB-001/002: hierarquia de coleções ----------
    @app.post("/api/colecoes/{cid}/mover")
    def mover_colecao(cid: str, dados: MoverEntrada, s: Session = Depends(sessao)):
        c = s.get(Colecao, cid)
        if c is None:
            raise NaoEncontrado("Coleção não encontrada.")
        destino = dados.pai_id
        if destino is not None:
            if s.get(Colecao, destino) is None:
                raise NaoEncontrado("Coleção de destino não encontrada.")
            pais = dict(s.execute(select(Colecao.id, Colecao.pai_id)).all())
            atual, passos = destino, 0
            while atual is not None and passos < 10_000:
                if atual == cid:
                    raise ErroEpisteme("Movimento inválido: a coleção ficaria dentro de si mesma ou de uma subcoleção sua.")
                atual, passos = pais.get(atual), passos + 1
        c.pai_id = destino
        auditoria.registrar(s, "colecao_movida", "colecoes", cid)
        s.commit()
        return {"id": c.id, "pai_id": c.pai_id}

    # ---------- BIB-003: classificação em lote ----------
    @app.post("/api/lote/classificacao")
    def classificar_em_lote(dados: LoteEntrada, s: Session = Depends(sessao)):
        docs = list(dict.fromkeys(dados.documentos))
        existentes = set(s.scalars(select(Documento.id).where(Documento.id.in_(docs))).all())
        if len(existentes) != len(docs):
            raise NaoEncontrado("Um ou mais documentos selecionados não existem mais.")
        if not dados.colecoes and not dados.etiquetas:
            raise ErroEpisteme("Escolha ao menos uma coleção ou etiqueta.")
        resumo = {"documentos": len(docs), "vinculos_criados": 0, "vinculos_ja_existentes": 0,
                  "vinculos_removidos": 0, "vinculos_inexistentes": 0}
        for Modelo, Vinculo, campo, ids in (
            (Colecao, ColecaoDocumento, "colecao_id", dados.colecoes),
            (Etiqueta, EtiquetaDocumento, "etiqueta_id", dados.etiquetas),
        ):
            for oid in dict.fromkeys(ids):
                if s.get(Modelo, oid) is None:
                    raise NaoEncontrado("Coleção ou etiqueta não encontrada.")
                ja = set(s.scalars(select(Vinculo.documento_id).where(getattr(Vinculo, campo) == oid, Vinculo.documento_id.in_(docs))).all())
                if dados.acao == "adicionar":
                    for did in docs:
                        if did in ja:
                            resumo["vinculos_ja_existentes"] += 1
                        else:
                            s.add(Vinculo(**{campo: oid, "documento_id": did}))
                            resumo["vinculos_criados"] += 1
                else:
                    s.execute(delete(Vinculo).where(getattr(Vinculo, campo) == oid, Vinculo.documento_id.in_(docs)))
                    resumo["vinculos_removidos"] += len(ja)
                    resumo["vinculos_inexistentes"] += len(docs) - len(ja)
        auditoria.registrar(s, f"classificacao_lote_{dados.acao}", "documento", None,
                            f"{len(docs)} documentos; {len(dados.colecoes)} coleções; {len(dados.etiquetas)} etiquetas")
        s.commit()
        return resumo

    # ---------- BIB-004/005: unificação de etiquetas ----------
    @app.post("/api/etiquetas/unificar")
    def unificar_etiquetas(dados: UnificarEntrada, s: Session = Depends(sessao)):
        destino = s.get(Etiqueta, dados.destino)
        if destino is None:
            raise NaoEncontrado("Etiqueta de destino não encontrada.")
        origens = [o for o in dict.fromkeys(dados.origens) if o != dados.destino]
        if not origens:
            raise ErroEpisteme("Escolha ao menos uma etiqueta diferente da etiqueta de destino.")
        etiquetas = []
        for oid in origens:
            e = s.get(Etiqueta, oid)
            if e is None:
                raise NaoEncontrado("Etiqueta não encontrada.")
            etiquetas.append(e)
        todos = set(s.scalars(select(EtiquetaDocumento.documento_id).where(EtiquetaDocumento.etiqueta_id.in_(origens + [destino.id]))).all())
        ja_destino = set(s.scalars(select(EtiquetaDocumento.documento_id).where(EtiquetaDocumento.etiqueta_id == destino.id)).all())
        previa = {
            "destino": {"id": destino.id, "nome": destino.nome, "num_documentos": len(ja_destino)},
            "origens": [
                {"id": e.id, "nome": e.nome,
                 "num_documentos": s.scalar(select(func.count()).where(EtiquetaDocumento.etiqueta_id == e.id)) or 0}
                for e in etiquetas
            ],
            "documentos_resultantes": len(todos),
            "documentos_envolvidos": [{"id": did, "titulo": t} for did, t in sorted(
                _titulos(s, sorted(todos)).items(), key=lambda x: (x[1] or "").casefold())][:200],
            "documentos_excluidos": 0,  # unificar nunca exclui documentos
            "simulacao": dados.simular,
        }
        if dados.simular:
            return previa
        for did in todos - ja_destino:
            s.add(EtiquetaDocumento(etiqueta_id=destino.id, documento_id=did))
        s.flush()
        for e in etiquetas:
            s.delete(e)  # vínculos da origem saem junto; o vínculo equivalente já está no destino
        auditoria.registrar(s, "etiquetas_unificadas", "etiquetas", destino.id,
                            f"{', '.join(e.nome for e in etiquetas)} → {destino.nome}"[:300])
        s.commit()
        previa["destino"]["num_documentos"] = len(todos)
        return previa

    # ---------- BIB-006/007: metadados em lote ----------
    @app.post("/api/documentos/{did}/sugestoes/lote")
    def decidir_sugestoes_lote(did: str, dados: SugestoesLoteEntrada, s: Session = Depends(sessao)):
        _documento(s, did)
        return sugestoes.decidir_lote(s, did, dados.ids, dados.aceitar, dados.substituir, dados.simular)

    # ---------- BIB-008: Crossref ----------
    @app.post("/api/documentos/{did}/crossref")
    def consultar_crossref(did: str, dados: CrossrefEntrada, s: Session = Depends(sessao)):
        _documento(s, did)
        s.close()  # nenhuma transação aberta durante a consulta externa
        msg = crossref.consultar(dados.doi)
        with Session(s.get_bind()) as s2:
            return crossref.gerar_sugestoes(s2, did, dados.doi.strip(), msg)

    # ---------- UX-011: significado das cores ----------
    @app.get("/api/destaques/cores")
    def listar_cores(s: Session = Depends(sessao)):
        sig = dict(s.execute(select(SignificadoCor.cor, SignificadoCor.significado)).all())
        return [{"cor": c, "significado": sig.get(c, "")} for c in CORES_DESTAQUE]

    @app.put("/api/destaques/cores/{cor}")
    def definir_cor(cor: str, dados: SignificadoEntrada, s: Session = Depends(sessao)):
        if cor not in CORES_DESTAQUE:
            raise ErroEpisteme("Cor de destaque inválida.")
        texto = " ".join(dados.significado.split())
        reg = s.get(SignificadoCor, cor)
        if not texto:
            if reg is not None:
                s.delete(reg)
        elif reg is None:
            s.add(SignificadoCor(cor=cor, significado=texto))
        else:
            reg.significado = texto
        s.commit()
        return {"cor": cor, "significado": texto}

    # ---------- UX-012: reutilização explícita em projeto ----------
    def _projeto(s: Session, pid: str) -> Projeto:
        p = s.get(Projeto, pid)
        if p is None:
            raise NaoEncontrado("Projeto não encontrado.")
        return p

    @app.post("/api/destaques/{hid}/reutilizar", status_code=201)
    def reutilizar_destaque(hid: str, dados: ReutilizarEntrada, s: Session = Depends(sessao)):
        h = s.get(Destaque, hid)
        if h is None:
            raise NaoEncontrado("Destaque não encontrado.")
        if h.projeto_id is not None:
            raise ErroEpisteme("Só destaques da biblioteca central podem ser reutilizados em projetos.")
        p = _projeto(s, dados.projeto_id)
        if s.scalar(select(Destaque.id).where(Destaque.origem_destaque_id == hid, Destaque.projeto_id == p.id)):
            raise ErroEpisteme("Este destaque já foi reutilizado neste projeto.", 409)
        novo = Destaque(
            projeto_id=p.id, documento_id=h.documento_id, arquivo_sha256=h.arquivo_sha256, pagina=h.pagina, cor=h.cor,
            trecho=h.trecho, retangulos=list(h.retangulos), pagina_editorial_inicio=h.pagina_editorial_inicio,
            pagina_editorial_fim=h.pagina_editorial_fim, origem_destaque_id=h.id,
        )
        s.add(novo)
        s.flush()
        copiadas = 0
        for a in s.execute(select(Anotacao).where(Anotacao.destaque_id == hid, Anotacao.projeto_id.is_(None))).scalars().all():
            s.add(Anotacao(projeto_id=p.id, documento_id=a.documento_id, destaque_id=novo.id, pagina=a.pagina,
                           texto=a.texto, origem_anotacao_id=a.id))
            copiadas += 1
        auditoria.registrar(s, "destaque_reutilizado", "documento", h.documento_id,
                            f"da biblioteca central para o projeto {p.titulo[:80]}; {copiadas} anotação(ões)")
        s.commit()
        return {"destaque": saida_destaques(s, h.documento_id, [novo])[0], "anotacoes_copiadas": copiadas}

    @app.post("/api/anotacoes/{aid}/reutilizar", status_code=201)
    def reutilizar_anotacao(aid: str, dados: ReutilizarEntrada, s: Session = Depends(sessao)):
        a = s.get(Anotacao, aid)
        if a is None:
            raise NaoEncontrado("Anotação não encontrada.")
        if a.projeto_id is not None:
            raise ErroEpisteme("Só anotações da biblioteca central podem ser reutilizadas em projetos.")
        if a.destaque_id is not None:
            raise ErroEpisteme("Esta anotação pertence a um destaque: reutilize o destaque.")
        p = _projeto(s, dados.projeto_id)
        if s.scalar(select(Anotacao.id).where(Anotacao.origem_anotacao_id == aid, Anotacao.projeto_id == p.id)):
            raise ErroEpisteme("Esta anotação já foi reutilizada neste projeto.", 409)
        nova = Anotacao(projeto_id=p.id, documento_id=a.documento_id, pagina=a.pagina, texto=a.texto, origem_anotacao_id=a.id)
        s.add(nova)
        s.flush()
        auditoria.registrar(s, "anotacao_reutilizada", "documento", a.documento_id, f"para o projeto {p.titulo[:80]}")
        s.commit()
        return _saida(nova, CAMPOS_ANOTACAO)

    @app.get("/api/documentos/{did}/marcacoes")
    def marcacoes_documento(did: str, projeto_id: str | None = None, s: Session = Depends(sessao)):
        """Destaques e anotações da biblioteca central e, se informado, do projeto (aba Anotações).
        Para itens reutilizados, informa a origem (data e texto original atual)."""
        _documento(s, did)
        hs = s.execute(
            select(Destaque).where(Destaque.documento_id == did,
                                   (Destaque.projeto_id.is_(None)) | (Destaque.projeto_id == projeto_id))
            .order_by(Destaque.pagina, Destaque.criado_em)
        ).scalars().all()
        ans = s.execute(
            select(Anotacao).where(Anotacao.documento_id == did,
                                   (Anotacao.projeto_id.is_(None)) | (Anotacao.projeto_id == projeto_id))
            .order_by(Anotacao.pagina, Anotacao.criado_em)
        ).scalars().all()
        origens = {}
        ids_o = [a.origem_anotacao_id for a in ans if a.origem_anotacao_id]
        if ids_o:
            for o in s.execute(select(Anotacao).where(Anotacao.id.in_(ids_o))).scalars():
                origens[o.id] = {"criado_em": o.criado_em.isoformat(), "existe": True, "alterada_depois": o.texto}
        anot = []
        for a in ans:
            d = _saida(a, CAMPOS_ANOTACAO)
            if a.origem_anotacao_id:
                o = origens.get(a.origem_anotacao_id)
                d["origem"] = (
                    {"criado_em": o["criado_em"], "existe": True, "texto_original_atual_difere": o["alterada_depois"] != a.texto}
                    if o else {"existe": False}
                )
            anot.append(d)
        return {"destaques": saida_destaques(s, did, list(hs)), "anotacoes": anot}
