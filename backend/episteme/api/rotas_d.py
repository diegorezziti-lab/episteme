"""Rotas da v0.3.0 (Frente A): OCR sob demanda, fila de indexação com pausa, contagem
hierárquica de coleções, vínculo de projetos em lote, revisão centralizada de metadados,
comparação de autorias, ajustes locais do sumário e leitura formatada do contexto."""

from __future__ import annotations

import re
from collections import defaultdict
from collections.abc import Callable
from pathlib import Path

from fastapi import Depends, FastAPI, Query
from pydantic import BaseModel, Field
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from episteme.api.listagem import documentos_saida
from episteme.config import Configuracao
from episteme.modelos import (
    Anotacao,
    Colecao,
    ColecaoDocumento,
    Destaque,
    Documento,
    Fichamento,
    MarcadorDocumento,
    Pagina,
    PaginaOcr,
    Projeto,
    ProjetoDocumento,
    Tarefa,
)
from episteme.servicos import armazenamento, auditoria, autores, extracao, ocr, tarefas
from episteme.servicos.busca import _titulos
from episteme.servicos.erros import ErroEpisteme, NaoEncontrado


class OcrEntrada(BaseModel):
    modo: str = Field(pattern="^(sem_texto|todas|selecionadas)$")
    idioma: str = Field(default="por+eng", max_length=20)
    paginas: list[int] | None = Field(default=None, max_length=20000)
    intervalo: str | None = Field(default=None, max_length=500)  # ex.: "1-5, 9, 12-14"
    # 006-A: usar a rotação de visualização escolhida pelo pesquisador (documento/página) ao reconhecer
    considerar_rotacao: bool = False


class CaminhoTesseractEntrada(BaseModel):
    caminho: str | None = Field(default=None, max_length=1000)


class LoteProjetoEntrada(BaseModel):
    documentos: list[str] = Field(min_length=1, max_length=5000)
    acao: str = Field(pattern="^(adicionar|remover)$")
    simular: bool = False


class CompararAutoresEntrada(BaseModel):
    atual: list[str] = Field(default_factory=list, max_length=500)
    outra: list[str] = Field(default_factory=list, max_length=500)


class MarcadorEntrada(BaseModel):
    titulo: str | None = Field(default=None, max_length=300)
    oculto: bool | None = None
    pagina: int | None = Field(default=None, ge=1)


RE_MARCADOR_TECNICO = re.compile(
    r"^(_?toc\d*|_ref\d*|_hlk\d*|_gob(ack)?|ole_link\d*|bookmark\d*|marcador\d*|bm_?\d+|anchor\d*|"
    r"page[_\- ]?\d+|p\d+|[a-z_]*\d{4,}|[_\W]+)$",
    re.IGNORECASE,
)


def marcador_tecnico(titulo: str) -> bool:
    """Identificador gerado por editor (_Toc123, _Ref456, bookmark12, OLE_LINK1...) em vez de título legível."""
    t = (titulo or "").strip()
    return not t or bool(RE_MARCADOR_TECNICO.match(t.replace(" ", "_")))


def interpretar_intervalo(texto: str, total: int) -> list[int]:
    paginas: set[int] = set()
    for parte in re.split(r"[;,]\s*", texto.strip()):
        if not parte:
            continue
        m = re.fullmatch(r"(\d+)\s*[-–]\s*(\d+)", parte)
        if m:
            a, b = int(m.group(1)), int(m.group(2))
            if a > b:
                a, b = b, a
            paginas.update(range(max(1, a), min(total, b) + 1))
        elif parte.isdigit():
            paginas.add(int(parte))
        else:
            raise ErroEpisteme(f"Intervalo de páginas inválido: “{parte}”. Use, por exemplo, 1-5, 9, 12-14.")
    return sorted(p for p in paginas if 1 <= p <= total)


def registrar(app: FastAPI, cfg: Configuracao, sessao: Callable, indexador, executor) -> None:
    def _documento(s: Session, did: str) -> Documento:
        d = s.get(Documento, did)
        if d is None:
            raise NaoEncontrado("Documento não encontrado.")
        return d

    def _projeto(s: Session, pid: str) -> Projeto:
        p = s.get(Projeto, pid)
        if p is None:
            raise NaoEncontrado("Projeto não encontrado.")
        return p

    # ---------- BIB-009: OCR ----------
    @app.get("/api/ocr/diagnostico")
    def diagnostico_ocr(renovar: bool = False):
        d = ocr.diagnosticar(cfg.extras.get("caminho_tesseract"), renovar=renovar).como_dict()
        d["caminho_configurado"] = cfg.extras.get("caminho_tesseract")
        d["instrucoes"] = (
            "O Episteme não baixa o Tesseract nem idiomas. Para usar o OCR, instale o Tesseract para Windows "
            "(com os dados de idioma Portuguese e English) a partir de uma fonte confiável escolhida por você e, se ele "
            "não estiver no caminho padrão (C:\\Program Files\\Tesseract-OCR), informe o caminho do tesseract.exe."
        )
        return d

    @app.put("/api/ocr/caminho")
    def definir_caminho_ocr(dados: CaminhoTesseractEntrada):
        if dados.caminho and dados.caminho.strip():
            p = Path(dados.caminho.strip())
            if not p.is_file():
                raise ErroEpisteme("Arquivo não encontrado. Informe o caminho completo do tesseract.exe.")
            cfg.extras["caminho_tesseract"] = str(p)
        else:
            cfg.extras.pop("caminho_tesseract", None)
        cfg.salvar()
        return ocr.diagnosticar(cfg.extras.get("caminho_tesseract"), renovar=True).como_dict()

    @app.post("/api/documentos/{did}/ocr", status_code=201)
    def solicitar_ocr(did: str, dados: OcrEntrada, s: Session = Depends(sessao)):
        doc = _documento(s, did)
        paginas = dados.paginas
        if dados.modo == "selecionadas" and dados.intervalo:
            paginas = interpretar_intervalo(dados.intervalo, (doc.arquivo.num_paginas if doc.arquivo else 0) or 0)
        diag = ocr.diagnosticar(cfg.extras.get("caminho_tesseract"))
        rotacoes = None
        if dados.considerar_rotacao:
            from episteme.modelos import EstadoLeitura  # noqa: PLC0415

            e = s.get(EstadoLeitura, did)
            if e is not None and (e.rotacao or e.rotacoes):
                rotacoes = {"documento": e.rotacao or 0, "paginas": dict(e.rotacoes or {})}
        t = tarefas.criar_tarefa_ocr(s, did, dados.modo, dados.idioma, paginas, diag, rotacoes)
        auditoria.registrar(s, "ocr_solicitado", "documento", did, f"{t.total} página(s); {dados.idioma}")
        s.commit()
        executor.notificar()
        return tarefas.tarefa_saida(t)

    @app.get("/api/documentos/{did}/ocr")
    def paginas_ocr(did: str, s: Session = Depends(sessao)):
        _documento(s, did)
        origem = dict(s.execute(select(Pagina.numero, Pagina.origem).where(Pagina.documento_id == did)).all())
        regs = s.execute(select(PaginaOcr).where(PaginaOcr.documento_id == did).order_by(PaginaOcr.numero)).scalars().all()
        ts = s.execute(select(Tarefa).where(Tarefa.documento_id == did).order_by(Tarefa.criado_em.desc()).limit(10)).scalars().all()
        return {
            "paginas": [{"numero": r.numero, "estado": r.estado, "confianca_media": r.confianca_media, "palavras": r.palavras,
                         "ferramenta": r.ferramenta, "versao_ferramenta": r.versao_ferramenta, "idioma": r.idioma,
                         "parametros": r.parametros, "mensagem": r.mensagem, "processado_em": r.processado_em,
                         "usado_na_busca": origem.get(r.numero) == "ocr"} for r in regs],
            "tarefas": [tarefas.tarefa_saida(t) for t in ts],
        }

    @app.get("/api/documentos/{did}/ocr/{numero}")
    def texto_ocr(did: str, numero: int, s: Session = Depends(sessao)):
        _documento(s, did)
        r = s.scalar(select(PaginaOcr).where(PaginaOcr.documento_id == did, PaginaOcr.numero == numero))
        if r is None:
            raise NaoEncontrado("Esta página não passou por OCR.")
        return {"numero": r.numero, "texto": r.texto, "confianca_media": r.confianca_media, "estado": r.estado,
                "ferramenta": r.ferramenta, "versao_ferramenta": r.versao_ferramenta, "idioma": r.idioma,
                "parametros": r.parametros, "processado_em": r.processado_em,
                "aviso": "Texto reconhecido automaticamente por OCR. Pode conter erros; confira no original."}

    @app.get("/api/tarefas")
    def listar_tarefas(s: Session = Depends(sessao)):
        r = executor.resumo()
        titulos = _titulos(s, sorted({t["documento_id"] for t in r["tarefas"]}))
        for t in r["tarefas"]:
            t["titulo"] = titulos.get(t["documento_id"])
        return r

    @app.post("/api/tarefas/{tid}/{acao}")
    def comandar_tarefa(tid: str, acao: str):
        if acao not in ("pausar", "retomar", "cancelar"):
            raise NaoEncontrado("Ação inválida.")
        ok = getattr(executor, acao)(tid)
        if not ok:
            raise ErroEpisteme("A tarefa não está num estado que permita essa ação.")
        return {"ok": True}

    # ---------- SIS-002: fila com pausa persistente ----------
    @app.post("/api/indexacao/pausar")
    def pausar_indexacao():
        indexador.pausar()
        return indexador.resumo()

    @app.post("/api/indexacao/continuar")
    def continuar_indexacao():
        indexador.continuar()
        return indexador.resumo()

    @app.get("/api/indexacao/fila")
    def fila_indexacao(s: Session = Depends(sessao)):
        r = indexador.resumo()
        titulos = _titulos(s, sorted({f["documento_id"] for f in r["fila"]} | ({r["atual"]["documento_id"]} if r["atual"] else set())))
        for f in r["fila"]:
            f["titulo"] = titulos.get(f["documento_id"])
        if r["atual"]:
            r["atual"]["titulo"] = titulos.get(r["atual"]["documento_id"])
        return r

    # ---------- BIB-010: contagem hierárquica ----------
    @app.get("/api/colecoes/contagens")
    def contagens_colecoes(s: Session = Depends(sessao)):
        filhos = defaultdict(list)
        cols = s.execute(select(Colecao.id, Colecao.pai_id)).all()
        for cid, pai in cols:
            if pai:
                filhos[pai].append(cid)
        docs = defaultdict(set)
        for cid, did in s.execute(select(ColecaoDocumento.colecao_id, ColecaoDocumento.documento_id)).all():
            docs[cid].add(did)

        def descendentes(cid: str, vistos: set[str]) -> set[str]:
            out = {cid}
            for f in filhos.get(cid, []):
                if f not in vistos:
                    vistos.add(f)
                    out |= descendentes(f, vistos)
            return out

        resultado = {}
        for cid, _ in cols:
            todas = descendentes(cid, {cid})
            distintos = set().union(*(docs.get(c, set()) for c in todas))
            resultado[cid] = {"diretos": len(docs.get(cid, set())), "com_subcolecoes": len(distintos),
                              "subcolecoes": len(todas) - 1}
        return resultado

    # ---------- BIB-012: vínculo com projeto em lote ----------
    @app.post("/api/projetos/{pid}/documentos/lote")
    def vincular_lote(pid: str, dados: LoteProjetoEntrada, s: Session = Depends(sessao)):
        _projeto(s, pid)
        ids = list(dict.fromkeys(dados.documentos))
        existentes = set(s.scalars(select(Documento.id).where(Documento.id.in_(ids))).all())
        faltam = [i for i in ids if i not in existentes]
        if faltam:
            raise NaoEncontrado(f"{len(faltam)} documento(s) não encontrado(s).")
        vinculados = set(s.scalars(select(ProjetoDocumento.documento_id).where(
            ProjetoDocumento.projeto_id == pid, ProjetoDocumento.documento_id.in_(ids))).all())
        if dados.acao == "adicionar":
            alvo = [i for i in ids if i not in vinculados]
            resumo = {"acao": "adicionar", "documentos": len(ids), "novos_vinculos": len(alvo), "ja_vinculados": len(vinculados)}
            if not dados.simular:
                for did in alvo:
                    s.add(ProjetoDocumento(projeto_id=pid, documento_id=did))
        else:
            alvo = [i for i in ids if i in vinculados]
            # O que o projeto registrou sobre esses documentos é MANTIDO (nada é apagado ao desvincular).
            n_dest = s.scalar(select(func.count()).where(Destaque.projeto_id == pid, Destaque.documento_id.in_(alvo))) or 0
            n_anot = s.scalar(select(func.count()).where(Anotacao.projeto_id == pid, Anotacao.documento_id.in_(alvo))) or 0
            n_fich = s.scalar(select(func.count()).where(Fichamento.projeto_id == pid, Fichamento.documento_id.in_(alvo))) or 0
            resumo = {"acao": "remover", "documentos": len(ids), "vinculos_removidos": len(alvo),
                      "nao_vinculados": len(ids) - len(alvo), "destaques_do_projeto_mantidos": n_dest,
                      "anotacoes_do_projeto_mantidas": n_anot, "fichamentos_do_projeto_mantidos": n_fich,
                      "aviso": "Desvincular não exclui documentos, PDFs, destaques, anotações nem fichamentos."}
            if not dados.simular and alvo:
                s.execute(delete(ProjetoDocumento).where(ProjetoDocumento.projeto_id == pid, ProjetoDocumento.documento_id.in_(alvo)))
        resumo["simulacao"] = dados.simular
        if not dados.simular:
            auditoria.registrar(s, f"projeto_lote_{dados.acao}", "projeto", pid, f"{len(alvo)} documento(s)")
            s.commit()
        return resumo

    # ---------- BIB-013/014: autorias e revisão centralizada ----------
    @app.post("/api/autores/comparar")
    def comparar_autores(dados: CompararAutoresEntrada):
        r = autores.comparar_listas(dados.atual, dados.outra)
        r["atual_sobrenome_primeiro"] = [autores.sobrenome_primeiro(n) for n in dados.atual]
        r["outra_sobrenome_primeiro"] = [autores.sobrenome_primeiro(n) for n in dados.outra]
        return r

    @app.get("/api/autores/estruturar")
    def estruturar_autor(nome: str = Query(min_length=1, max_length=500)):
        e = autores.estruturar(nome)
        e["sobrenome_primeiro"] = autores.sobrenome_primeiro(nome)
        e["abnt"] = autores.abnt(nome)
        return e

    @app.get("/api/revisao-metadados")
    def revisao_metadados(s: Session = Depends(sessao)):
        """Documentos que pedem revisão: campos essenciais ausentes, sugestões pendentes ou alertas."""
        itens = documentos_saida(s, list(s.execute(select(Documento).order_by(Documento.criado_em.desc())).scalars()))
        pend = [d for d in itens if d.campos_faltantes or d.sugestoes_pendentes or d.alertas or d.possiveis_duplicatas]
        return {
            "total_documentos": len(itens),
            "documentos": [
                {"id": d.id, "nome_exibicao": d.nome_exibicao, "titulo_provisorio": d.titulo_provisorio,
                 "nome_original": d.nome_original, "campos_faltantes": d.campos_faltantes,
                 "sugestoes_pendentes": d.sugestoes_pendentes, "alertas": d.alertas,
                 "possiveis_duplicatas": d.possiveis_duplicatas, "tipo_documento": d.metadados.tipo_documento,
                 "autores": d.metadados.autores, "ano": d.metadados.ano}
                for d in pend
            ],
        }

    # ---------- UX-015: sumário com ajustes locais ----------
    @app.get("/api/documentos/{did}/marcadores")
    def marcadores(did: str, s: Session = Depends(sessao)):
        d = _documento(s, did)
        originais = []
        if d.arquivo_sha256:
            caminho = armazenamento.caminho_original(cfg, d.arquivo_sha256)
            if caminho.exists():
                originais = extracao.sumario(caminho)
        ajustes = {m.chave: m for m in s.execute(select(MarcadorDocumento).where(
            MarcadorDocumento.documento_id == did, MarcadorDocumento.manual.is_(False))).scalars()}
        itens = []
        for i, o in enumerate(originais):
            chave = f"{i}"
            a = ajustes.get(chave)
            itens.append({"chave": chave, "titulo_original": o["titulo"], "titulo": a.titulo if a else o["titulo"],
                          "renomeado": bool(a and a.titulo != o["titulo"]), "oculto": bool(a and a.oculto),
                          "nivel": o["nivel"], "pagina": o["pagina"], "tecnico": marcador_tecnico(o["titulo"]), "manual": False})
        for m in s.execute(select(MarcadorDocumento).where(MarcadorDocumento.documento_id == did, MarcadorDocumento.manual.is_(True))
                           .order_by(MarcadorDocumento.pagina)).scalars():
            itens.append({"chave": m.id, "titulo_original": None, "titulo": m.titulo, "renomeado": False, "oculto": m.oculto,
                          "nivel": 0, "pagina": m.pagina, "tecnico": False, "manual": True})
        return {"marcadores": itens, "tecnicos": sum(1 for x in itens if x["tecnico"]),
                "aviso": "Ajustes ficam só no Episteme; o PDF original não é alterado."}

    @app.put("/api/documentos/{did}/marcadores/{chave}")
    def ajustar_marcador(did: str, chave: str, dados: MarcadorEntrada, s: Session = Depends(sessao)):
        _documento(s, did)
        m = s.get(MarcadorDocumento, chave)
        if m is not None and m.documento_id == did and m.manual:
            if dados.titulo is not None and dados.titulo.strip():
                m.titulo = dados.titulo.strip()
            if dados.oculto is not None:
                m.oculto = dados.oculto
            if dados.pagina is not None:
                m.pagina = dados.pagina
        else:
            if not chave.isdigit():
                raise NaoEncontrado("Marcador não encontrado.")
            m = s.scalar(select(MarcadorDocumento).where(MarcadorDocumento.documento_id == did, MarcadorDocumento.chave == chave))
            if m is None:
                m = MarcadorDocumento(documento_id=did, chave=chave, titulo=(dados.titulo or "").strip() or "—", manual=False)
                s.add(m)
            if dados.titulo is not None and dados.titulo.strip():
                m.titulo = dados.titulo.strip()
            if dados.oculto is not None:
                m.oculto = dados.oculto
        s.commit()
        return marcadores(did, s)

    @app.post("/api/documentos/{did}/marcadores", status_code=201)
    def criar_marcador(did: str, dados: MarcadorEntrada, s: Session = Depends(sessao)):
        d = _documento(s, did)
        if not dados.titulo or not dados.titulo.strip() or not dados.pagina:
            raise ErroEpisteme("Informe o título e a página física do marcador.")
        total = d.arquivo.num_paginas if d.arquivo else None
        if total and dados.pagina > total:
            raise ErroEpisteme("Página física inexistente no documento.")
        s.add(MarcadorDocumento(documento_id=did, titulo=dados.titulo.strip(), pagina=dados.pagina, manual=True))
        s.commit()
        return marcadores(did, s)

    @app.delete("/api/documentos/{did}/marcadores/{chave}")
    def remover_ajuste_marcador(did: str, chave: str, s: Session = Depends(sessao)):
        _documento(s, did)
        m = s.get(MarcadorDocumento, chave)
        if m is None or m.documento_id != did:
            m = s.scalar(select(MarcadorDocumento).where(MarcadorDocumento.documento_id == did, MarcadorDocumento.chave == chave))
        if m is not None:
            s.delete(m)  # manual: remove o marcador; do PDF: volta ao título original
            s.commit()
        return marcadores(did, s)
