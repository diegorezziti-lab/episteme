"""Criação da aplicação FastAPI e rotas da API (Incremento A; as do Incremento B ficam em api/rotas_b.py)."""

from __future__ import annotations

import logging
import os
import uuid
import subprocess
import sys
from collections.abc import Callable, Iterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from pathlib import Path

from fastapi import Depends, FastAPI, File, Form, Query, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from episteme import __version__
from episteme.api import esquemas as E
from episteme.api import rotas_b, rotas_c, rotas_d, rotas_evidencias, rotas_fichamentos, rotas_investigacao, rotas_semantica
from episteme.api.listagem import documentos_saida, filtrar_ordenar
from episteme.banco import criar_engine, fabrica_sessoes, fts5_disponivel, revisao_atual
from episteme.config import Configuracao, parece_pasta_sincronizada
from episteme.modelos import (
    CAMPOS_METADADO,
    TIPOS_DOCUMENTO,
    TIPOS_PROJETO,
    Colecao,
    Documento,
    Etiqueta,
    ColecaoDocumento,
    EtiquetaDocumento,
    MetadadoDocumento,
    NotaProjeto,
    Projeto,
    ProjetoDocumento,
)
from episteme.seguranca import COOKIE, MiddlewareSeguranca
from episteme.servicos import armazenamento, auditoria, backup, sugestoes
from episteme.servicos.indexador import Indexador, Prioridade
from episteme.servicos.tarefas import ExecutorTarefas
from episteme.servicos.erros import ConfirmacaoNecessaria, ErroEpisteme, NaoEncontrado

log = logging.getLogger("episteme")

PASTA_INTERFACE = Path(__file__).parent / "static" / "interface"


def abrir_no_sistema(caminho: Path) -> None:
    """Abre um arquivo ou pasta com o aplicativo padrão do sistema operacional."""
    if sys.platform == "win32":
        os.startfile(str(caminho))  # type: ignore[attr-defined]
    elif sys.platform == "darwin":
        subprocess.Popen(["open", str(caminho)])
    else:
        subprocess.Popen(["xdg-open", str(caminho)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


class MiddlewarePrioridade:
    """Marca requisições interativas em andamento, para o trabalho em segundo plano ceder a vez
    (SIS-002). A consulta periódica de progresso não conta como interação."""

    IGNORAR = ("/api/indexacao", "/api/tarefas", "/api/semantica")

    def __init__(self, app, prioridade: Prioridade):
        self.app = app
        self.prioridade = prioridade

    async def __call__(self, scope, receive, send):
        caminho = scope.get("path", "") if scope.get("type") == "http" else ""
        if not caminho.startswith("/api/") or caminho.startswith(self.IGNORAR):
            await self.app(scope, receive, send)
            return
        self.prioridade.entrar()
        try:
            await self.app(scope, receive, send)
        finally:
            self.prioridade.sair()


def criar_app(
    cfg: Configuracao,
    token: str,
    encerrar: Callable[[], None] | None = None,
    abrir_externo: Callable[[Path], None] = abrir_no_sistema,
    indexacao_automatica: bool = True,
) -> FastAPI:
    engine = criar_engine(cfg.banco)
    Sessoes = fabrica_sessoes(engine)
    prioridade = Prioridade()
    indexador = Indexador(cfg, engine, ao_concluir=lambda s, did: sugestoes.gerar(s, cfg, did), prioridade=prioridade)
    executor = ExecutorTarefas(cfg, engine, prioridade, caminho_tesseract=lambda: cfg.extras.get("caminho_tesseract"))

    def _ocupado() -> str | None:
        """Por padrão, a indexação semântica espera o OCR e a indexação de texto (006-C, §12)."""
        if executor.atual:
            return "aguardando o OCR terminar"
        if indexador.atual:
            return "aguardando a indexação de texto terminar"
        return None

    from episteme.servicos.semantica import ServicoSemantico  # noqa: PLC0415 - registra os mecanismos opcionais

    semantica = ServicoSemantico(cfg, engine, prioridade, ocupado_externo=_ocupado)

    @asynccontextmanager
    async def ciclo(_app: FastAPI):
        if indexacao_automatica:
            indexador.iniciar()
            executor.iniciar()
            semantica.iniciar()  # só trabalha se o pesquisador ativou e pediu a indexação
        try:
            yield
        finally:
            semantica.parar()
            executor.parar()
            indexador.parar()

    app = FastAPI(
        title="Episteme", version=__version__, docs_url=None, redoc_url=None, openapi_url=None, lifespan=ciclo
    )
    app.state.indexador = indexador
    app.state.tarefas = executor
    app.state.semantica = semantica
    app.state.cfg = cfg
    app.state.engine = engine
    app.state.encerrar = encerrar
    app.state.abrir_externo = abrir_externo
    app.state.reinicio_necessario = False
    app.add_middleware(MiddlewareSeguranca, porta=cfg.porta, token=token)
    app.add_middleware(MiddlewarePrioridade, prioridade=prioridade)

    def sessao() -> Iterator[Session]:
        with Sessoes() as s:
            yield s

    # ---------- Erros ----------
    @app.exception_handler(ErroEpisteme)
    async def _erro(_: Request, exc: ErroEpisteme):
        corpo = {"detalhe": exc.mensagem}
        if getattr(exc, "pendencias", None) is not None:
            corpo["pendencias"] = exc.pendencias
        return JSONResponse(corpo, status_code=exc.status)

    @app.exception_handler(RequestValidationError)
    async def _validacao(_: Request, exc: RequestValidationError):
        msgs = []
        for e in exc.errors():
            campo = ".".join(str(x) for x in e.get("loc", [])[1:])
            msg = str(e.get("msg", "valor inválido")).removeprefix("Value error, ")
            msgs.append(f"{campo}: {msg}" if campo else msg)
        return JSONResponse({"detalhe": "Dados inválidos. " + "; ".join(msgs)}, status_code=422)

    # ---------- Entrada (token) ----------
    @app.get("/entrar", include_in_schema=False)
    def entrar(t: str = Query(default="")):
        import secrets as _s

        if not t or not _s.compare_digest(t, token):
            return JSONResponse(
                {"detalhe": "Link de entrada inválido ou expirado. Use o atalho do Episteme."}, status_code=401
            )
        resp = RedirectResponse("/", status_code=303)
        resp.set_cookie(COOKIE, token, httponly=True, samesite="strict", secure=False, path="/")
        return resp

    # ---------- Sistema ----------
    def _ultimo_backup() -> dict | None:
        itens = backup.listar_backups(cfg)
        return itens[0] if itens else None

    @app.get("/api/sistema/estado")
    def estado():
        return {
            "versao": __version__,
            "pasta_dados": str(cfg.pasta_dados),
            "pasta_sincronizada": parece_pasta_sincronizada(cfg.pasta_dados),
            "revisao_esquema": revisao_atual(engine),
            "fts5_disponivel": fts5_disponivel(),
            "tema": cfg.tema,
            "ultimo_backup": _ultimo_backup(),
            "reinicio_necessario": app.state.reinicio_necessario,
            "ia": {"disponivel": False, "generativa": False,
                   "motivo": "IA generativa (modelos de linguagem) não faz parte desta versão. A busca semântica local "
                             "(modelo de embeddings opcional, sem geração de texto) faz parte desde a v0.4.0: veja "
                             "Desempenho e busca semântica."},
            "tipos_projeto": list(TIPOS_PROJETO),
            "tipos_documento": list(TIPOS_DOCUMENTO),
            "encerramento_disponivel": encerrar is not None,
        }

    @app.put("/api/sistema/preferencias")
    def preferencias(dados: E.PreferenciasEntrada):
        cfg.tema = dados.tema
        cfg.salvar()
        return {"tema": cfg.tema}

    @app.put("/api/sistema/pasta-dados")
    def alterar_pasta(dados: E.PastaDadosEntrada):
        nova = Path(dados.caminho).expanduser()
        if not nova.is_absolute():
            raise ErroEpisteme("Informe um caminho absoluto (por exemplo, D:\\Pesquisa\\Episteme).")
        if nova.exists() and not nova.is_dir():
            raise ErroEpisteme("O caminho informado não é uma pasta.")
        if nova.exists() and any(nova.iterdir()) and not (nova / "episteme.db").exists():
            raise ErroEpisteme("A pasta precisa estar vazia ou já conter dados do Episteme.")
        cfg_nova = Configuracao(raiz=cfg.raiz, pasta_dados=nova, porta=cfg.porta, tema=cfg.tema, extras=cfg.extras)
        cfg_nova.salvar()
        app.state.reinicio_necessario = True
        auditoria_simples("pasta_dados_alterada")
        return {
            "pasta_dados_proxima_execucao": str(nova),
            "pasta_sincronizada": parece_pasta_sincronizada(nova),
            "reinicio_necessario": True,
            "aviso": "Os dados atuais não são movidos. Para levá-los, faça um backup e restaure-o.",
        }

    @app.post("/api/sistema/encerrar")
    def encerrar_rota():
        if encerrar is None:
            raise ErroEpisteme("Encerramento não disponível neste modo de execução.", 501)
        encerrar()
        return {"encerrando": True}

    @app.post("/api/sistema/abrir-pasta-backups")
    def abrir_pasta_backups():
        cfg.pasta_backups.mkdir(parents=True, exist_ok=True)
        _abrir(cfg.pasta_backups)
        return {"aberto": True}

    def _abrir(caminho: Path):
        try:
            app.state.abrir_externo(caminho)
        except Exception as exc:  # noqa: BLE001
            log.warning("falha ao abrir no sistema: %s", type(exc).__name__)
            raise ErroEpisteme("Não foi possível abrir com o aplicativo do sistema.", 500) from exc

    def auditoria_simples(tipo: str):
        with Sessoes() as s:
            auditoria.registrar(s, tipo, "sistema")
            s.commit()

    # ---------- Visão geral ----------
    @app.get("/api/visao-geral")
    def visao_geral(s: Session = Depends(sessao)):
        projetos = s.execute(
            select(Projeto).where(Projeto.arquivado.is_(False)).order_by(Projeto.atualizado_em.desc()).limit(6)
        ).scalars().all()
        docs = s.execute(select(Documento).order_by(Documento.criado_em.desc()).limit(6)).scalars().all()
        return {
            "contagens": {
                "projetos_ativos": s.scalar(select(func.count()).select_from(Projeto).where(Projeto.arquivado.is_(False))),
                "projetos_arquivados": s.scalar(select(func.count()).select_from(Projeto).where(Projeto.arquivado.is_(True))),
                "documentos": s.scalar(select(func.count()).select_from(Documento)),
                "notas": s.scalar(select(func.count()).select_from(NotaProjeto)),
            },
            "projetos_recentes": [_projeto_saida(s, p).model_dump(mode="json") for p in projetos],
            "documentos_recentes": [_documento_saida(s, d).model_dump(mode="json") for d in docs],
            "ultimo_backup": _ultimo_backup(),
        }

    # ---------- Projetos ----------
    def _projeto(s: Session, pid: str) -> Projeto:
        p = s.get(Projeto, pid)
        if p is None:
            raise NaoEncontrado("Projeto não encontrado.")
        return p

    def _projeto_saida(s: Session, p: Projeto) -> E.ProjetoSaida:
        out = E.ProjetoSaida.model_validate(p)
        out.num_notas = s.scalar(select(func.count()).select_from(NotaProjeto).where(NotaProjeto.projeto_id == p.id))
        out.num_documentos = s.scalar(
            select(func.count()).select_from(ProjetoDocumento).where(ProjetoDocumento.projeto_id == p.id)
        )
        return out

    @app.get("/api/projetos")
    def listar_projetos(incluir_arquivados: bool = False, s: Session = Depends(sessao)):
        q = select(Projeto).order_by(Projeto.arquivado, Projeto.titulo)
        if not incluir_arquivados:
            q = q.where(Projeto.arquivado.is_(False))
        return [_projeto_saida(s, p) for p in s.execute(q).scalars()]

    @app.post("/api/projetos", status_code=201)
    def criar_projeto(dados: E.ProjetoEntrada, s: Session = Depends(sessao)):
        p = Projeto(titulo=dados.titulo, tipo=dados.tipo, descricao=dados.descricao, nome_curto=dados.nome_curto)
        s.add(p)
        s.flush()
        auditoria.registrar(s, "projeto_criado", "projeto", p.id)
        s.commit()
        return _projeto_saida(s, p)

    @app.get("/api/projetos/{pid}")
    def obter_projeto(pid: str, s: Session = Depends(sessao)):
        return _projeto_saida(s, _projeto(s, pid))

    @app.put("/api/projetos/{pid}")
    def atualizar_projeto(pid: str, dados: E.ProjetoAtualizacao, s: Session = Depends(sessao)):
        p = _projeto(s, pid)
        p.titulo, p.tipo, p.descricao, p.arquivado = dados.titulo, dados.tipo, dados.descricao, dados.arquivado
        p.nome_curto = dados.nome_curto
        auditoria.registrar(s, "projeto_atualizado", "projeto", p.id)
        s.commit()
        return _projeto_saida(s, p)

    @app.delete("/api/projetos/{pid}")
    def excluir_projeto(pid: str, confirmar: bool = False, s: Session = Depends(sessao)):
        p = _projeto(s, pid)
        if not confirmar:
            raise ConfirmacaoNecessaria(
                "Excluir o projeto remove suas notas e vínculos (os documentos permanecem na biblioteca). Confirme."
            )
        s.delete(p)
        auditoria.registrar(s, "projeto_excluido", "projeto", pid)
        s.commit()
        return {"excluido": pid}

    # ---------- Notas ----------
    @app.get("/api/projetos/{pid}/notas")
    def listar_notas(pid: str, s: Session = Depends(sessao)):
        _projeto(s, pid)
        q = select(NotaProjeto).where(NotaProjeto.projeto_id == pid).order_by(NotaProjeto.atualizado_em.desc())
        return [E.NotaSaida.model_validate(n) for n in s.execute(q).scalars()]

    @app.post("/api/projetos/{pid}/notas", status_code=201)
    def criar_nota(pid: str, dados: E.NotaEntrada, s: Session = Depends(sessao)):
        _projeto(s, pid)
        n = NotaProjeto(projeto_id=pid, titulo=dados.titulo, corpo=dados.corpo)
        s.add(n)
        s.flush()
        auditoria.registrar(s, "nota_criada", "nota", n.id)
        s.commit()
        return E.NotaSaida.model_validate(n)

    def _nota(s: Session, nid: str) -> NotaProjeto:
        n = s.get(NotaProjeto, nid)
        if n is None:
            raise NaoEncontrado("Nota não encontrada.")
        return n

    @app.put("/api/notas/{nid}")
    def atualizar_nota(nid: str, dados: E.NotaEntrada, s: Session = Depends(sessao)):
        n = _nota(s, nid)
        n.titulo, n.corpo = dados.titulo, dados.corpo
        auditoria.registrar(s, "nota_atualizada", "nota", n.id)
        s.commit()
        return E.NotaSaida.model_validate(n)

    @app.delete("/api/notas/{nid}")
    def excluir_nota(nid: str, s: Session = Depends(sessao)):
        n = _nota(s, nid)
        s.delete(n)
        auditoria.registrar(s, "nota_excluida", "nota", nid)
        s.commit()
        return {"excluido": nid}

    # ---------- Documentos ----------
    def _documento(s: Session, did: str) -> Documento:
        d = s.get(Documento, did)
        if d is None:
            raise NaoEncontrado("Documento não encontrado.")
        return d

    def _metadados_atuais(s: Session, did: str) -> MetadadoDocumento | None:
        return s.execute(
            select(MetadadoDocumento)
            .where(MetadadoDocumento.documento_id == did)
            .order_by(MetadadoDocumento.versao.desc())
            .limit(1)
        ).scalar_one_or_none()

    def _documento_saida(s: Session, d: Documento) -> E.DocumentoSaida:
        return documentos_saida(s, [d])[0]

    @app.get("/api/documentos")
    def listar_documentos(
        projeto_id: str | None = None,
        colecao_id: str | None = None,
        etiqueta_id: str | None = None,
        autor: str | None = None,
        ano: str | None = None,
        tipo: str | None = None,
        incompletos: bool = False,
        ordem: str = "recentes",
        somente_diretos: bool = False,
        texto: str | None = None,
        s: Session = Depends(sessao),
    ):
        q = select(Documento).order_by(Documento.criado_em.desc())
        if projeto_id:
            _projeto(s, projeto_id)
            q = q.join(ProjetoDocumento, ProjetoDocumento.documento_id == Documento.id).where(
                ProjetoDocumento.projeto_id == projeto_id
            )
        if colecao_id and s.get(Colecao, colecao_id) is None:
            raise NaoEncontrado("Coleção não encontrada (pode ter sido excluída). Limpe o filtro.")
        if etiqueta_id and s.get(Etiqueta, etiqueta_id) is None:
            raise NaoEncontrado("Etiqueta não encontrada (pode ter sido unificada ou excluída). Limpe o filtro.")
        if colecao_id:
            # BIB-010: por padrão, a coleção inclui os documentos das subcoleções (sem duplicar).
            alvo = {colecao_id}
            if not somente_diretos:
                pais = dict(s.execute(select(Colecao.id, Colecao.pai_id)).all())
                mudou = True
                while mudou:
                    novos = {c for c, p in pais.items() if p in alvo and c not in alvo}
                    alvo |= novos
                    mudou = bool(novos)
            q = q.where(Documento.id.in_(
                select(ColecaoDocumento.documento_id).where(ColecaoDocumento.colecao_id.in_(alvo))
            ))
        if etiqueta_id:
            q = q.join(EtiquetaDocumento, EtiquetaDocumento.documento_id == Documento.id).where(
                EtiquetaDocumento.etiqueta_id == etiqueta_id
            )
        itens = documentos_saida(s, list(s.execute(q).scalars()))
        return filtrar_ordenar(itens, autor=autor, ano=ano, tipo=tipo, incompletos=incompletos, ordem=ordem, texto=texto)

    @app.post("/api/documentos/importar")
    def importar(
        arquivos: list[UploadFile] = File(...),
        projeto_id: str | None = Form(default=None),
        colecoes: str | None = Form(default=None),  # BIB-012: ids separados por vírgula (opcional)
        etiquetas: str | None = Form(default=None),
        s: Session = Depends(sessao),
    ):
        if not arquivos:
            raise ErroEpisteme("Nenhum arquivo enviado.")
        if len(arquivos) > 100:
            raise ErroEpisteme("Importe no máximo 100 arquivos por vez.")
        if projeto_id:
            _projeto(s, projeto_id)
        ids_col = [x for x in (colecoes or "").split(",") if x.strip()]
        ids_etq = [x for x in (etiquetas or "").split(",") if x.strip()]
        for cid in ids_col:
            if s.get(Colecao, cid) is None:
                raise NaoEncontrado("Coleção não encontrada.")
        for eid in ids_etq:
            if s.get(Etiqueta, eid) is None:
                raise NaoEncontrado("Etiqueta não encontrada.")
        resultados = []
        for arq in arquivos:
            try:
                r = armazenamento.importar_pdf(cfg, s, arq.filename, arq.file, projeto_id or None)
            except ErroEpisteme as e:
                r = armazenamento.ResultadoImportacao(armazenamento.nome_seguro(arq.filename), "erro", mensagem=e.mensagem)
            except Exception as exc:  # noqa: BLE001
                log.exception("falha inesperada na importação (%s)", type(exc).__name__)
                s.rollback()
                r = armazenamento.ResultadoImportacao(
                    armazenamento.nome_seguro(arq.filename), "erro", mensagem="Falha inesperada; nada foi gravado."
                )
            resultados.append(E.ResultadoImportacaoSaida(**r.__dict__))
            if r.documento_id and r.status in ("importado", "duplicado") and (ids_col or ids_etq):
                for cid in ids_col:
                    if s.get(ColecaoDocumento, (cid, r.documento_id)) is None:
                        s.add(ColecaoDocumento(colecao_id=cid, documento_id=r.documento_id))
                for eid in ids_etq:
                    if s.get(EtiquetaDocumento, (eid, r.documento_id)) is None:
                        s.add(EtiquetaDocumento(etiqueta_id=eid, documento_id=r.documento_id))
                s.commit()
        indexador.notificar()
        return {"resultados": resultados}

    @app.get("/api/documentos/{did}")
    def obter_documento(did: str, s: Session = Depends(sessao)):
        return _documento_saida(s, _documento(s, did))

    @app.put("/api/documentos/{did}/metadados")
    def atualizar_metadados(did: str, dados: E.MetadadosEntrada, s: Session = Depends(sessao)):
        _documento(s, did)
        atual = _metadados_atuais(s, did)
        novos = dados.model_dump()
        if atual is not None and all(getattr(atual, c) == novos[c] for c in CAMPOS_METADADO):
            return _documento_saida(s, _documento(s, did))  # nada mudou: não cria versão
        versao = (atual.versao + 1) if atual else 1
        s.add(MetadadoDocumento(documento_id=did, versao=versao, origem="manual", **novos))
        auditoria.registrar(s, "metadados_editados", "documento", did, f"versão {versao}")
        s.commit()
        return _documento_saida(s, _documento(s, did))

    @app.get("/api/documentos/{did}/metadados/versoes")
    def versoes_metadados(did: str, s: Session = Depends(sessao)):
        _documento(s, did)
        q = select(MetadadoDocumento).where(MetadadoDocumento.documento_id == did).order_by(MetadadoDocumento.versao.desc())
        return [E.MetadadosSaida.model_validate(m) for m in s.execute(q).scalars()]

    @app.get("/api/documentos/{did}/arquivo")
    def arquivo(did: str, s: Session = Depends(sessao)):
        d = _documento(s, did)
        if d.arquivo is None:
            raise NaoEncontrado("Este registro não possui arquivo.")
        caminho = armazenamento.caminho_original(cfg, d.arquivo.sha256)
        if not caminho.exists():
            raise NaoEncontrado("Arquivo original ausente no disco. Verifique a pasta de dados ou restaure um backup.")
        return FileResponse(
            caminho,
            media_type="application/pdf",
            headers={"Content-Disposition": "inline", "Cache-Control": "no-store"},
        )

    @app.post("/api/documentos/{did}/abrir-externo")
    def abrir_externo(did: str, s: Session = Depends(sessao)):
        d = _documento(s, did)
        if d.arquivo is None:
            raise NaoEncontrado("Este registro não possui arquivo.")
        caminho = armazenamento.caminho_original(cfg, d.arquivo.sha256)
        if not caminho.exists():
            raise NaoEncontrado("Arquivo original ausente no disco.")
        _abrir(caminho)
        return {"aberto": True}

    @app.delete("/api/documentos/{did}")
    def excluir_documento(did: str, confirmar: bool = False, s: Session = Depends(sessao)):
        armazenamento.excluir_documento(cfg, s, did, confirmar)
        if indexador.atual == did:
            indexador.cancelar(did)
        return {"excluido": did}

    # ---------- Vínculos projeto-documento ----------
    @app.put("/api/projetos/{pid}/documentos/{did}")
    def vincular(pid: str, did: str, s: Session = Depends(sessao)):
        _projeto(s, pid)
        _documento(s, did)
        if s.get(ProjetoDocumento, (pid, did)) is None:
            s.add(ProjetoDocumento(projeto_id=pid, documento_id=did))
            auditoria.registrar(s, "documento_vinculado", "projeto", pid)
            s.commit()
        return {"vinculado": True}

    @app.delete("/api/projetos/{pid}/documentos/{did}")
    def desvincular(pid: str, did: str, s: Session = Depends(sessao)):
        v = s.get(ProjetoDocumento, (pid, did))
        if v is None:
            raise NaoEncontrado("Vínculo não encontrado.")
        s.delete(v)
        auditoria.registrar(s, "documento_desvinculado", "projeto", pid)
        s.commit()
        return {"vinculado": False}

    # ---------- Backup ----------
    @app.get("/api/backups")
    def listar_backups():
        return backup.listar_backups(cfg)

    @app.post("/api/backups", status_code=201)
    def criar_backup():
        caminho = backup.criar_backup(cfg)
        auditoria_simples("backup_criado")
        return {"nome": caminho.name, "tamanho": caminho.stat().st_size, "manifesto": backup.ler_manifesto(caminho)}

    def _backup_por_nome(nome: str) -> Path:
        if "/" in nome or "\\" in nome or not nome.startswith(backup.PREFIXO) or not nome.endswith(".zip"):
            raise ErroEpisteme("Nome de backup inválido.")
        caminho = cfg.pasta_backups / nome
        if not caminho.exists():
            raise NaoEncontrado("Backup não encontrado.")
        return caminho

    @app.get("/api/backups/{nome}")
    def baixar_backup(nome: str):
        return FileResponse(_backup_por_nome(nome), media_type="application/zip", filename=nome)

    @app.post("/api/backups/restaurar")
    def restaurar(dados: E.RestauracaoEntrada):
        origem = _backup_por_nome(dados.nome_backup)
        carimbo = datetime.now(UTC).strftime("%Y%m%d-%H%M%S")
        destino = cfg.raiz / "restauracoes" / f"restauracao-{carimbo}-{uuid.uuid4().hex[:6]}"
        relatorio = backup.restaurar_backup(origem, destino)
        auditoria_simples("backup_restaurado_em_pasta_nova")
        return relatorio

    @app.post("/api/backups/ativar")
    def ativar(dados: E.AtivacaoEntrada):
        pasta = Path(dados.pasta)
        raiz_rest = (cfg.raiz / "restauracoes").resolve()
        if raiz_rest not in pasta.resolve().parents or not (pasta / "episteme.db").exists():
            raise ErroEpisteme("Só é possível ativar uma pasta criada por restauração.")
        nova = Configuracao(raiz=cfg.raiz, pasta_dados=pasta, porta=cfg.porta, tema=cfg.tema, extras=cfg.extras)
        nova.salvar()
        app.state.reinicio_necessario = True
        auditoria_simples("pasta_restaurada_ativada")
        return {"pasta_dados_proxima_execucao": str(pasta), "reinicio_necessario": True}

    rotas_b.registrar(app, cfg, sessao, indexador)
    rotas_c.registrar(app, cfg, sessao)
    rotas_d.registrar(app, cfg, sessao, indexador, executor)
    rotas_fichamentos.registrar(app, cfg, sessao)
    rotas_evidencias.registrar(app, cfg, sessao)
    rotas_investigacao.registrar(app, cfg, sessao)
    rotas_semantica.registrar(app, cfg, sessao, semantica)

    # ---------- Interface ----------
    if PASTA_INTERFACE.exists():
        app.mount("/assets", StaticFiles(directory=PASTA_INTERFACE / "assets"), name="assets")

        @app.get("/{caminho:path}", include_in_schema=False)
        def interface(caminho: str):
            if caminho.startswith("api/"):
                return JSONResponse({"detalhe": "Rota não encontrada."}, status_code=404)
            alvo = (PASTA_INTERFACE / caminho).resolve()
            if caminho and alvo.is_file() and PASTA_INTERFACE.resolve() in alvo.parents:
                return FileResponse(alvo)
            return FileResponse(PASTA_INTERFACE / "index.html", headers={"Cache-Control": "no-store"})
    else:

        @app.get("/", include_in_schema=False)
        def sem_interface():
            return Response(
                "Interface não compilada. Execute scripts\\instalar.ps1 (ou npm run build em frontend/).",
                media_type="text/plain; charset=utf-8",
            )

    return app
