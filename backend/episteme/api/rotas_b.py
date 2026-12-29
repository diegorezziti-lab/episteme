"""Rotas do Incremento B: indexação, busca, sugestões, coleções, etiquetas, destaques,
anotações, estado de leitura e verificação de originais."""


import hashlib
from collections.abc import Callable

from fastapi import Depends, FastAPI, Query
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from episteme.api import esquemas as E
from episteme.config import Configuracao
from episteme.modelos import (
    CORES_DESTAQUE,
    Anotacao,
    ArquivoOriginal,
    Colecao,
    ColecaoDocumento,
    Destaque,
    Documento,
    EstadoLeitura,
    Etiqueta,
    EtiquetaDocumento,
    MetadadoSugerido,
    Pagina,
    Projeto,
)
from episteme.servicos import armazenamento, auditoria, busca, extracao, paginacao, sugestoes
from episteme.servicos.erros import ErroEpisteme, NaoEncontrado
from episteme.servicos.indexador import Indexador


def _saida(obj, campos: tuple[str, ...]) -> dict:
    out = {}
    for c in campos:
        v = getattr(obj, c)
        out[c] = v.isoformat() if hasattr(v, "isoformat") else v
    return out


CAMPOS_DESTAQUE = (
    "id", "projeto_id", "documento_id", "pagina", "cor", "trecho", "retangulos", "criado_em",
    "pagina_editorial_inicio", "pagina_editorial_fim", "origem_destaque_id",
)
CAMPOS_ANOTACAO = (
    "id", "projeto_id", "documento_id", "destaque_id", "pagina", "texto", "criado_em", "atualizado_em",
    "origem_anotacao_id",
)


def saida_destaques(s: Session, did: str, lista: list) -> list[dict]:
    """Destaques com a localização editorial e a origem da informação (INT-001)."""
    situacao = paginacao.mapa(s, did) if lista else {}
    out = []
    for h in lista:
        d = _saida(h, CAMPOS_DESTAQUE)
        d["local_editorial"] = paginacao.local_editorial(h, situacao.get(h.pagina))
        out.append(d)
    return out


def registrar(
    app: FastAPI,
    cfg: Configuracao,
    sessao: Callable,
    indexador: Indexador,
) -> None:
    def _documento(s: Session, did: str) -> Documento:
        d = s.get(Documento, did)
        if d is None:
            raise NaoEncontrado("Documento não encontrado.")
        return d

    def _projeto_opcional(s: Session, pid: str | None) -> str | None:
        if pid and s.get(Projeto, pid) is None:
            raise NaoEncontrado("Projeto não encontrado.")
        return pid or None

    # ---------- Indexação ----------
    @app.get("/api/indexacao")
    def estado_indexacao():
        return indexador.resumo()

    @app.post("/api/indexacao/cancelar")
    def cancelar_indexacao(documento_id: str | None = None):
        n = indexador.cancelar(documento_id) if documento_id else indexador.cancelar_todos()
        return {"cancelados": int(n)}

    @app.post("/api/indexacao/retomar")
    def retomar_indexacao(documento_id: str | None = None):
        return {"retomados": indexador.retomar(documento_id)}

    @app.post("/api/documentos/{did}/reindexar")
    def reindexar(did: str, s: Session = Depends(sessao)):
        _documento(s, did)
        s.close()
        indexador.reindexar(did)
        return {"reindexacao": "enfileirada"}

    @app.get("/api/documentos/{did}/paginas/{numero}")
    def texto_pagina(did: str, numero: int, s: Session = Depends(sessao)):
        _documento(s, did)
        pg = s.execute(select(Pagina).where(Pagina.documento_id == did, Pagina.numero == numero)).scalar_one_or_none()
        if pg is None:
            raise NaoEncontrado("Página ainda não indexada.")
        return _saida(
            pg,
            ("numero", "rotulo", "texto", "texto_extraido", "normalizacao", "ajustes", "origem", "estado",
             "num_caracteres", "extrator", "extraido_em"),
        )

    @app.get("/api/documentos/{did}/paginas")
    def estados_paginas(did: str, s: Session = Depends(sessao)):
        _documento(s, did)
        linhas = s.execute(
            select(Pagina.numero, Pagina.rotulo, Pagina.estado, Pagina.origem)
            .where(Pagina.documento_id == did)
            .order_by(Pagina.numero)
        ).all()
        return [{"numero": n, "rotulo": r, "estado": e, "origem": o} for n, r, e, o in linhas]

    @app.get("/api/documentos/{did}/sumario")
    def sumario(did: str, s: Session = Depends(sessao)):
        d = _documento(s, did)
        if d.arquivo_sha256 is None:
            return []
        caminho = armazenamento.caminho_original(cfg, d.arquivo_sha256)
        if not caminho.exists():
            raise NaoEncontrado("Arquivo original ausente no disco.")
        return extracao.sumario(caminho)

    # ---------- Busca ----------
    @app.post("/api/busca")
    def buscar(dados: E.BuscaEntrada, s: Session = Depends(sessao)):
        projeto_id = documentos = None
        if dados.escopo == "projeto":
            if not dados.projeto_id:
                raise ErroEpisteme("Selecione um projeto para buscar dentro dele.")
            projeto_id = _projeto_opcional(s, dados.projeto_id)
        elif dados.escopo == "documentos":
            if not dados.documentos:
                raise ErroEpisteme("Selecione ao menos um documento.")
            documentos = dados.documentos
        elif dados.escopo != "biblioteca":
            raise ErroEpisteme("Escopo de busca inválido.")
        if dados.mecanismo != "lexical":
            from episteme.servicos import busca_mecanismos  # noqa: PLC0415

            return busca_mecanismos.buscar(
                s, dados.consulta, dados.mecanismo, getattr(app.state, "semantica", None), projeto_id=projeto_id,
                documentos=documentos, k=dados.k, limite=dados.limite, deslocamento=dados.deslocamento, agrupar=dados.agrupar,
                ordenar_grupos=dados.ordenar_grupos if dados.ordenar_grupos != "ocorrencias" else "relevancia",
                filtros={"ignorar_funcionais": dados.ignorar_funcionais, "ocultar_tipos": dados.ocultar_tipos,
                         "exigir_termo": dados.exigir_termo, "similaridade_minima": dados.similaridade_minima,
                         "termos_discriminativos": dados.termos_discriminativos},
                ordem_paginas=dados.ordem == "pagina")
        return busca.buscar(
            s, dados.consulta, projeto_id=projeto_id, documentos=documentos,
            limite=dados.limite, deslocamento=dados.deslocamento,
            ordem_paginas=dados.ordem == "pagina", agrupar=dados.agrupar, ordenar_grupos=dados.ordenar_grupos,
            ignorar_funcionais=dados.ignorar_funcionais, ocultar_tipos=dados.ocultar_tipos,
        )

    @app.get("/api/busca/contexto")
    def contexto_busca(
        documento_id: str, pagina: int, q: str = Query(min_length=1, max_length=500), leitura: bool = False,
        s: Session = Depends(sessao),
    ):
        _documento(s, documento_id)
        pg = s.execute(
            select(Pagina).where(Pagina.documento_id == documento_id, Pagina.numero == pagina)
        ).scalar_one_or_none()
        if pg is None:
            raise NaoEncontrado("Página ainda não indexada.")
        c = busca.traduzir(q)
        trechos = busca.contexto(pg.texto or "", c.itens)
        if leitura:  # UX-017: só apresentação; palavras e pontuação são mantidas
            trechos = [[{**sg, "texto": busca.formatar_leitura(sg["texto"])} for sg in t] for t in trechos]
        return {"pagina": pagina, "trechos": trechos, "leitura": leitura, "origem_texto": pg.origem,
                "aviso": "Formatação para leitura: quebras de linha internas foram unidas. Não é transcrição literal."
                if leitura else None}

    @app.get("/api/documentos/{did}/busca")
    def buscar_no_documento(did: str, q: str = Query(min_length=1, max_length=500), s: Session = Depends(sessao)):
        _documento(s, did)
        r = busca.buscar(s, q, documentos=[did], limite=500, ordem_paginas=True)
        return {
            "termos": r["termos"],
            "itens": r["itens"],
            "modo": r["modo"],
            "total": r["total"],
            "total_ocorrencias": r["total_ocorrencias"],
            "paginas": [
                {"pagina": x["pagina"], "rotulo": x["rotulo"], "trecho": x["trecho"], "ocorrencias": x["ocorrencias"]}
                for x in r["resultados"]
            ],
            "indexado": not r["cobertura"]["nao_indexados"],
        }

    # ---------- Sugestões de metadados ----------
    def _sugestao_saida(m: MetadadoSugerido) -> dict:
        import json

        return {
            "id": m.id,
            "documento_id": m.documento_id,
            "campo": m.campo,
            "valor": json.loads(m.valor),
            "origem": m.origem,
            "detalhe": m.detalhe,
            "estado": m.estado,
            "criado_em": m.criado_em.isoformat(),
            "decidido_em": m.decidido_em.isoformat() if m.decidido_em else None,
        }

    @app.get("/api/documentos/{did}/sugestoes")
    def listar_sugestoes(did: str, todas: bool = False, s: Session = Depends(sessao)):
        _documento(s, did)
        q = select(MetadadoSugerido).where(MetadadoSugerido.documento_id == did)
        if not todas:
            q = q.where(MetadadoSugerido.estado == "pendente")
        return [_sugestao_saida(m) for m in s.execute(q.order_by(MetadadoSugerido.campo, MetadadoSugerido.criado_em)).scalars()]

    @app.post("/api/documentos/{did}/sugestoes/gerar")
    def gerar_sugestoes(did: str, s: Session = Depends(sessao)):
        _documento(s, did)
        n = sugestoes.gerar(s, cfg, did)
        s.commit()
        return {"novas": n}

    @app.post("/api/sugestoes/{sid}/decidir")
    def decidir_sugestao(sid: str, dados: E.DecisaoSugestao, s: Session = Depends(sessao)):
        return _sugestao_saida(sugestoes.decidir(s, sid, dados.aceitar, dados.substituir))

    # ---------- Coleções e etiquetas ----------
    def _crud_agrupador(prefixo: str, Modelo, Vinculo, campo_id: str, rotulo: str, Entrada):
        @app.get(f"/api/{prefixo}", name=f"listar_{prefixo}")
        def listar(s: Session = Depends(sessao)):
            contagem = dict(
                s.execute(select(getattr(Vinculo, campo_id), func.count()).group_by(getattr(Vinculo, campo_id))).all()
            )
            itens = s.execute(select(Modelo).order_by(Modelo.nome)).scalars().all()
            return [_item(i, contagem.get(i.id, 0)) for i in itens]

        def _item(i, n: int) -> dict:
            out = {"id": i.id, "nome": i.nome, "num_documentos": n}
            if hasattr(i, "cor"):
                out["cor"] = i.cor
            if hasattr(i, "pai_id"):
                out["pai_id"] = i.pai_id
            return out

        @app.post(f"/api/{prefixo}", status_code=201, name=f"criar_{prefixo}")
        def criar(dados: Entrada, s: Session = Depends(sessao)):
            if getattr(dados, "pai_id", None) and s.get(Modelo, dados.pai_id) is None:
                raise NaoEncontrado("Coleção superior não encontrada.")
            obj = Modelo(**dados.model_dump())
            s.add(obj)
            try:
                s.flush()
            except IntegrityError as exc:
                s.rollback()
                raise ErroEpisteme(f"Já existe {rotulo} com esse nome.", 409) from exc
            auditoria.registrar(s, f"{prefixo}_criada", prefixo, obj.id)
            s.commit()
            return _item(obj, 0)

        def _obter(s: Session, oid: str):
            o = s.get(Modelo, oid)
            if o is None:
                raise NaoEncontrado(f"{rotulo.capitalize()} não encontrada.")
            return o

        @app.put(f"/api/{prefixo}/{{oid}}", name=f"atualizar_{prefixo}")
        def atualizar(oid: str, dados: Entrada, s: Session = Depends(sessao)):
            o = _obter(s, oid)
            # Só os campos enviados; a posição na hierarquia muda apenas pela rota "mover".
            for k, v in dados.model_dump(exclude_unset=True).items():
                if k != "pai_id":
                    setattr(o, k, v)
            try:
                s.commit()
            except IntegrityError as exc:
                s.rollback()
                raise ErroEpisteme(f"Já existe {rotulo} com esse nome.", 409) from exc
            return _item(o, s.scalar(select(func.count()).where(getattr(Vinculo, campo_id) == o.id)) or 0)

        @app.delete(f"/api/{prefixo}/{{oid}}", name=f"excluir_{prefixo}")
        def excluir(oid: str, s: Session = Depends(sessao)):
            o = _obter(s, oid)
            if hasattr(o, "pai_id"):
                # Subcoleções sobem um nível (passam à coleção superior da excluída); nada é apagado nelas.
                for filha in s.execute(select(Modelo).where(Modelo.pai_id == o.id)).scalars():
                    filha.pai_id = o.pai_id
            s.delete(o)  # remove só o agrupador e os vínculos; documentos ficam intactos
            auditoria.registrar(s, f"{prefixo}_excluida", prefixo, oid)
            s.commit()
            return {"excluido": oid}

        @app.put(f"/api/{prefixo}/{{oid}}/documentos/{{did}}", name=f"vincular_{prefixo}")
        def vincular(oid: str, did: str, s: Session = Depends(sessao)):
            _obter(s, oid)
            _documento(s, did)
            if s.get(Vinculo, (oid, did)) is None:
                s.add(Vinculo(**{campo_id: oid, "documento_id": did}))
                s.commit()
            return {"vinculado": True}

        @app.delete(f"/api/{prefixo}/{{oid}}/documentos/{{did}}", name=f"desvincular_{prefixo}")
        def desvincular(oid: str, did: str, s: Session = Depends(sessao)):
            v = s.get(Vinculo, (oid, did))
            if v is not None:
                s.delete(v)
                s.commit()
            return {"vinculado": False}

    _crud_agrupador("colecoes", Colecao, ColecaoDocumento, "colecao_id", "coleção", E.ColecaoEntrada)
    _crud_agrupador("etiquetas", Etiqueta, EtiquetaDocumento, "etiqueta_id", "etiqueta", E.EtiquetaEntrada)

    # ---------- Destaques ----------
    def _destaque(s: Session, hid: str) -> Destaque:
        h = s.get(Destaque, hid)
        if h is None:
            raise NaoEncontrado("Destaque não encontrado.")
        return h

    @app.get("/api/documentos/{did}/destaques")
    def listar_destaques(did: str, projeto_id: str | None = None, s: Session = Depends(sessao)):
        _documento(s, did)
        q = select(Destaque).where(Destaque.documento_id == did)
        q = q.where(Destaque.projeto_id == projeto_id) if projeto_id else q.where(Destaque.projeto_id.is_(None))
        return saida_destaques(s, did, list(s.execute(q.order_by(Destaque.pagina, Destaque.criado_em)).scalars()))

    @app.post("/api/documentos/{did}/destaques", status_code=201)
    def criar_destaque(did: str, dados: E.DestaqueEntrada, s: Session = Depends(sessao)):
        d = _documento(s, did)
        if d.arquivo_sha256 is None:
            raise ErroEpisteme("Documento sem arquivo.")
        if dados.cor not in CORES_DESTAQUE:
            raise ErroEpisteme("Cor de destaque inválida.")
        if d.arquivo and d.arquivo.num_paginas and dados.pagina > d.arquivo.num_paginas:
            raise ErroEpisteme("Página inexistente no documento.")
        h = Destaque(
            projeto_id=_projeto_opcional(s, dados.projeto_id),
            documento_id=did,
            arquivo_sha256=d.arquivo_sha256,
            pagina=dados.pagina,
            cor=dados.cor,
            trecho=dados.trecho,
            retangulos=dados.retangulos,
        )
        s.add(h)
        s.flush()
        auditoria.registrar(s, "destaque_criado", "documento", did, f"página {dados.pagina}")
        s.commit()
        return saida_destaques(s, did, [h])[0]

    @app.put("/api/destaques/{hid}")
    def atualizar_destaque(hid: str, dados: E.DestaqueAtualizacao, s: Session = Depends(sessao)):
        h = _destaque(s, hid)
        if dados.cor is not None:
            if dados.cor not in CORES_DESTAQUE:
                raise ErroEpisteme("Cor de destaque inválida.")
            h.cor = dados.cor
        if dados.alterar_pagina_editorial:
            ini = paginacao.validar_rotulo(dados.pagina_editorial_inicio)
            fim = paginacao.validar_rotulo(dados.pagina_editorial_fim)
            if fim and not ini:
                raise ErroEpisteme("Informe a página editorial inicial do destaque.")
            h.pagina_editorial_inicio, h.pagina_editorial_fim = ini, (fim if fim != ini else None)
            auditoria.registrar(s, "destaque_pagina_editorial", "documento", h.documento_id, ini or "removida")
        s.commit()
        return saida_destaques(s, h.documento_id, [h])[0]

    @app.delete("/api/destaques/{hid}")
    def excluir_destaque(hid: str, s: Session = Depends(sessao)):
        h = _destaque(s, hid)
        s.delete(h)  # anotações vinculadas ao destaque são removidas junto (ON DELETE CASCADE)
        auditoria.registrar(s, "destaque_excluido", "documento", h.documento_id)
        s.commit()
        return {"excluido": hid}

    # ---------- Anotações ----------
    def _anotacao(s: Session, aid: str) -> Anotacao:
        a = s.get(Anotacao, aid)
        if a is None:
            raise NaoEncontrado("Anotação não encontrada.")
        return a

    @app.get("/api/documentos/{did}/anotacoes")
    def listar_anotacoes(did: str, projeto_id: str | None = None, s: Session = Depends(sessao)):
        _documento(s, did)
        q = select(Anotacao).where(Anotacao.documento_id == did)
        q = q.where(Anotacao.projeto_id == projeto_id) if projeto_id else q.where(Anotacao.projeto_id.is_(None))
        return [_saida(a, CAMPOS_ANOTACAO) for a in s.execute(q.order_by(Anotacao.pagina, Anotacao.criado_em)).scalars()]

    @app.post("/api/documentos/{did}/anotacoes", status_code=201)
    def criar_anotacao(did: str, dados: E.AnotacaoEntrada, s: Session = Depends(sessao)):
        _documento(s, did)
        pid = _projeto_opcional(s, dados.projeto_id)
        pagina = dados.pagina
        if dados.destaque_id:
            h = _destaque(s, dados.destaque_id)
            if h.documento_id != did or h.projeto_id != pid:
                raise ErroEpisteme("O destaque pertence a outro documento ou projeto.")
            pagina = h.pagina
        a = Anotacao(projeto_id=pid, documento_id=did, destaque_id=dados.destaque_id, pagina=pagina, texto=dados.texto)
        s.add(a)
        s.flush()
        auditoria.registrar(s, "anotacao_criada", "documento", did)
        s.commit()
        return _saida(a, CAMPOS_ANOTACAO)

    @app.put("/api/anotacoes/{aid}")
    def atualizar_anotacao(aid: str, dados: E.AnotacaoAtualizacao, s: Session = Depends(sessao)):
        a = _anotacao(s, aid)
        a.texto = dados.texto
        s.commit()
        return _saida(a, CAMPOS_ANOTACAO)

    @app.delete("/api/anotacoes/{aid}")
    def excluir_anotacao(aid: str, s: Session = Depends(sessao)):
        a = _anotacao(s, aid)
        s.delete(a)
        auditoria.registrar(s, "anotacao_excluida", "documento", a.documento_id)
        s.commit()
        return {"excluido": aid}

    # ---------- Estado de leitura ----------
    @app.get("/api/documentos/{did}/leitura")
    def obter_leitura(did: str, s: Session = Depends(sessao)):
        _documento(s, did)
        e = s.get(EstadoLeitura, did)
        if not e:
            return {"pagina": 1, "zoom": "largura", "rotacao": 0, "rotacoes": {}}
        return {"pagina": e.pagina, "zoom": e.zoom, "rotacao": e.rotacao or 0, "rotacoes": e.rotacoes or {}}

    @app.put("/api/documentos/{did}/leitura")
    def salvar_leitura(did: str, dados: E.EstadoLeituraEntrada, s: Session = Depends(sessao)):
        d = _documento(s, did)
        pagina = dados.pagina
        if d.arquivo and d.arquivo.num_paginas:
            pagina = min(pagina, d.arquivo.num_paginas)
        e = s.get(EstadoLeitura, did) or EstadoLeitura(documento_id=did)
        e.pagina, e.zoom = pagina, dados.zoom
        if dados.rotacao is not None:
            e.rotacao = dados.rotacao
        if dados.rotacoes is not None:
            e.rotacoes = dados.rotacoes
        s.add(e)
        s.commit()
        return {"pagina": e.pagina, "zoom": e.zoom, "rotacao": e.rotacao or 0, "rotacoes": e.rotacoes or {}}

    # ---------- Manutenção: verificação dos originais ----------
    @app.get("/api/sistema/verificar-originais")
    def verificar_originais(completo: bool = False, s: Session = Depends(sessao)):
        """Confere se cada original registrado existe (e, com ``completo``, se o SHA-256 confere)."""
        problemas = []
        total = 0
        for arq, did in s.execute(
            select(ArquivoOriginal, Documento.id).join(Documento, Documento.arquivo_sha256 == ArquivoOriginal.sha256)
        ).all():
            total += 1
            caminho = armazenamento.caminho_original(cfg, arq.sha256)
            if not caminho.exists():
                problemas.append({"documento_id": did, "nome": arq.nome_original, "problema": "ausente"})
                continue
            if caminho.stat().st_size != arq.tamanho:
                problemas.append({"documento_id": did, "nome": arq.nome_original, "problema": "tamanho_divergente"})
                continue
            if completo:
                h = hashlib.sha256()
                with open(caminho, "rb") as f:
                    for bloco in iter(lambda: f.read(1024 * 1024), b""):
                        h.update(bloco)
                if h.hexdigest() != arq.sha256:
                    problemas.append({"documento_id": did, "nome": arq.nome_original, "problema": "hash_divergente"})
        return {"verificados": total, "completo": completo, "problemas": problemas}
