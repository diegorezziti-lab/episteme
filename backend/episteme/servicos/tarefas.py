"""Fila persistente de OCR sob demanda (BIB-009) e aplicação do texto reconhecido.

Uma tarefa de OCR é criada só por ação do pesquisador, para um documento já indexado, com as
páginas escolhidas (todas, selecionadas ou só as sem camada de texto). O executor processa uma
página por vez, grava cada página numa transação curta, cede às ações do pesquisador
(``Prioridade``) e pode ser pausado, retomado ou cancelado. A tarefa sobrevive ao reinício:
o progresso é a contagem de páginas já processadas, nunca um percentual estimado.

O texto reconhecido fica em ``pagina_ocr``. Ele só passa a ser o texto pesquisável da página
(``pagina.origem = 'ocr'``) quando a página NÃO tem camada de texto; páginas com camada de
texto mantêm o texto extraído, e o OCR fica disponível apenas para comparação.
"""

from __future__ import annotations

import logging
import threading

from sqlalchemy import func, select, update
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from episteme.config import Configuracao
from episteme.modelos import Documento, Indexacao, Pagina, PaginaOcr, Tarefa, agora
from episteme.servicos import extracao, normalizacao, ocr
from episteme.servicos.erros import ErroEpisteme, NaoEncontrado

log = logging.getLogger("episteme.tarefas")

MODOS_OCR = ("sem_texto", "todas", "selecionadas")


def pagina_sem_camada(pg: Pagina) -> bool:
    """Página sem camada de texto utilizável (critério da indexação: menos de MINIMO_CARACTERES
    visíveis) ou cujo texto pesquisável já veio do OCR."""
    return pg.origem == "ocr" or pg.estado == "sem_texto"


def aplicar_ocr(s: Session, pg: Pagina, reg: PaginaOcr) -> bool:
    """Usa o texto reconhecido como texto pesquisável da página, se ela não tem camada de texto."""
    if reg.estado != "ok" or not pagina_sem_camada(pg) or reg.arquivo_sha256 != pg.arquivo_sha256:
        return False
    r = normalizacao.normalizar(reg.texto)
    pg.texto = r.texto
    pg.variantes = "\n".join(r.variantes)
    pg.ajustes = r.ajustes.como_dict() or None
    pg.normalizacao = normalizacao.VERSAO
    pg.origem = "ocr"
    pg.estado = extracao.avaliar(r.texto)
    pg.num_caracteres = len(r.texto)
    pg.extrator = f"{reg.ferramenta} {reg.versao_ferramenta or ''}".strip()[:60]
    return True


def reaplicar_ocr(s: Session, did: str) -> int:
    """Depois de uma reindexação, volta a aplicar o OCR já feito (mesmo arquivo) às páginas sem texto."""
    regs = {r.numero: r for r in s.execute(select(PaginaOcr).where(PaginaOcr.documento_id == did)).scalars()}
    if not regs:
        return 0
    n = 0
    for pg in s.execute(select(Pagina).where(Pagina.documento_id == did, Pagina.numero.in_(list(regs)))).scalars():
        if pg.origem != "ocr" and aplicar_ocr(s, pg, regs[pg.numero]):
            n += 1
    return n


def atualizar_contagens(s: Session, did: str) -> None:
    reg = s.get(Indexacao, did)
    if reg is None:
        return
    s.flush()
    por_estado = dict(
        s.execute(select(Pagina.estado, func.count()).where(Pagina.documento_id == did).group_by(Pagina.estado)).all()
    )
    reg.paginas_processadas = sum(por_estado.values())
    reg.paginas_sem_texto = por_estado.get("sem_texto", 0)
    reg.paginas_problema = por_estado.get("problema", 0)


def criar_tarefa_ocr(
    s: Session, did: str, modo: str, idioma: str, paginas: list[int] | None, diag: ocr.Diagnostico,
    rotacoes: dict | None = None,
) -> Tarefa:
    doc = s.get(Documento, did)
    if doc is None or doc.arquivo_sha256 is None:
        raise NaoEncontrado("Documento não encontrado.")
    if not diag.disponivel:
        raise ErroEpisteme(diag.mensagem or "OCR indisponível: o Tesseract não foi encontrado.")
    try:
        idioma = ocr.validar_idioma(idioma)
    except ValueError as exc:
        raise ErroEpisteme(str(exc)) from exc
    faltam = [i for i in idioma.split("+") if i not in diag.idiomas]
    if faltam:
        raise ErroEpisteme(
            "O idioma " + ", ".join(faltam) + " não está instalado no Tesseract. "
            "O Episteme não baixa idiomas: instale-o e verifique novamente."
        )
    ix = s.get(Indexacao, did)
    if ix is None or ix.estado != "concluido":
        raise ErroEpisteme("Conclua a indexação do documento antes do OCR (é ela que identifica as páginas sem texto).")
    if modo not in MODOS_OCR:
        raise ErroEpisteme("Modo de OCR inválido.")
    ativa = s.scalar(
        select(Tarefa.id).where(Tarefa.documento_id == did, Tarefa.tipo == "ocr",
                                Tarefa.estado.in_(("pendente", "processando", "pausada")))
    )
    if ativa:
        raise ErroEpisteme("Já existe uma tarefa de OCR em andamento ou pausada para este documento.")
    total = doc.arquivo.num_paginas or ix.total_paginas or 0
    if modo == "todas":
        alvo = list(range(1, total + 1))
    elif modo == "selecionadas":
        alvo = sorted({p for p in (paginas or []) if 1 <= p <= total})
        if not alvo:
            raise ErroEpisteme(f"Informe páginas físicas entre 1 e {total}.")
    else:
        alvo = [pg.numero for pg in s.execute(
            select(Pagina).where(Pagina.documento_id == did).order_by(Pagina.numero)
        ).scalars() if pagina_sem_camada(pg)]
        if not alvo:
            raise ErroEpisteme("Todas as páginas deste documento têm camada de texto; não há páginas sem texto para o OCR.")
    t = Tarefa(
        tipo="ocr", documento_id=did, estado="pendente", total=len(alvo),
        parametros={"modo": modo, "idioma": idioma, "paginas": alvo, "dpi": ocr.DPI_PADRAO, "psm": ocr.PSM_PADRAO,
                    "ferramenta": "tesseract", "versao_ferramenta": diag.versao, "caminho": diag.caminho,
                    **({"rotacoes": rotacoes} if rotacoes else {})},
    )
    s.add(t)
    s.flush()
    return t


def tarefa_saida(t: Tarefa) -> dict:
    p = dict(t.parametros or {})
    p.pop("caminho", None)
    paginas = p.pop("paginas", [])
    return {
        "id": t.id, "tipo": t.tipo, "documento_id": t.documento_id, "estado": t.estado,
        "total": t.total, "processadas": t.processadas, "falhas": t.falhas, "mensagem": t.mensagem,
        "parametros": p, "paginas": paginas[:2000], "criado_em": t.criado_em, "atualizado_em": t.atualizado_em,
    }


class ExecutorTarefas:
    def __init__(self, cfg: Configuracao, engine: Engine, prioridade=None, caminho_tesseract=None):
        from episteme.servicos.indexador import Prioridade  # noqa: PLC0415

        self.cfg = cfg
        self.engine = engine
        self.prioridade = prioridade or Prioridade(folga=0, max_espera=0)
        self.caminho_tesseract = caminho_tesseract  # callable que devolve o caminho configurado
        self._sinal = threading.Event()
        self._parar = threading.Event()
        self._interromper: set[str] = set()
        self._trava = threading.Lock()
        self._thread: threading.Thread | None = None
        self.atual: str | None = None

    def iniciar(self) -> None:
        with Session(self.engine) as s:
            s.execute(update(Tarefa).where(Tarefa.estado == "processando")
                      .values(estado="pendente", mensagem="Retomada após encerramento do programa."))
            s.commit()
        if self._thread is None or not self._thread.is_alive():
            self._parar.clear()
            self._thread = threading.Thread(target=self._laco, name="episteme-tarefas", daemon=True)
            self._thread.start()
        self._sinal.set()

    def parar(self, espera: float = 10.0) -> None:
        self._parar.set()
        self._sinal.set()
        if self._thread is not None:
            self._thread.join(espera)

    def notificar(self) -> None:
        self._sinal.set()

    def _laco(self) -> None:
        while not self._parar.is_set():
            self._sinal.wait(timeout=30)
            self._sinal.clear()
            try:
                while not self._parar.is_set() and self.processar_proxima():
                    pass
            except Exception:  # noqa: BLE001
                log.exception("falha inesperada no executor de tarefas")

    # ---------- comandos ----------
    def pausar(self, tid: str) -> bool:
        return self._mudar(tid, ("pendente", "processando"), "pausada", "Pausada pelo pesquisador.")

    def cancelar(self, tid: str) -> bool:
        return self._mudar(tid, ("pendente", "processando", "pausada"), "cancelada",
                           "Cancelada pelo pesquisador; páginas já reconhecidas foram mantidas.")

    def retomar(self, tid: str) -> bool:
        ok = self._mudar(tid, ("pausada", "erro"), "pendente", None)
        self.notificar()
        return ok

    def _mudar(self, tid: str, de: tuple[str, ...], para: str, msg: str | None) -> bool:
        with self._trava:
            if self.atual == tid and para != "pendente":
                self._interromper.add(tid)
        with Session(self.engine) as s:
            t = s.get(Tarefa, tid)
            if t is None or t.estado not in de:
                return False
            t.estado, t.mensagem = para, msg
            s.commit()
        return True

    # ---------- processamento ----------
    def processar_pendentes(self) -> int:
        """Processa a fila na thread atual (testes). Não roda junto com a thread do executor."""
        self._parar.clear()
        n = 0
        while self.processar_proxima():
            n += 1
        return n

    def processar_proxima(self) -> bool:
        with Session(self.engine) as s:
            tid = s.scalar(select(Tarefa.id).where(Tarefa.estado == "pendente").order_by(Tarefa.criado_em).limit(1))
        if tid is None:
            return False
        with self._trava:
            self.atual = tid
        try:
            self._processar(tid)
        finally:
            with self._trava:
                self.atual = None
                self._interromper.discard(tid)
        return True

    def _interrompida(self, tid: str) -> bool:
        with self._trava:
            return tid in self._interromper or self._parar.is_set()

    def _processar(self, tid: str) -> None:
        from episteme.servicos.armazenamento import caminho_original  # noqa: PLC0415

        with Session(self.engine) as s:
            t = s.get(Tarefa, tid)
            doc = s.get(Documento, t.documento_id) if t else None
            if t is None or doc is None or doc.arquivo_sha256 is None:
                return
            p = t.parametros
            caminho_cfg = self.caminho_tesseract() if callable(self.caminho_tesseract) else None
            diag = ocr.diagnosticar(caminho_cfg)
            if not diag.disponivel or diag.caminho is None:
                t.estado, t.mensagem = "erro", (diag.mensagem or "Tesseract indisponível.")[:300]
                s.commit()
                return
            arquivo = caminho_original(self.cfg, doc.arquivo_sha256)
            if not arquivo.exists():
                t.estado, t.mensagem = "erro", "Arquivo original ausente no disco."
                s.commit()
                return
            sha = doc.arquivo_sha256
            t.estado, t.mensagem = "processando", None
            s.commit()
            paginas = p["paginas"]
            parametros = {"dpi": p["dpi"], "psm": p["psm"], "omp_thread_limit": ocr.LIMITE_THREADS, "saida": "tsv"}
            while t.processadas < len(paginas):
                if self._interrompida(tid):
                    break
                numero = paginas[t.processadas]
                rot = ocr.rotacao_da_pagina(p.get("rotacoes"), numero)
                parametros_pg = {**parametros, **({"rotacao": rot} if rot else {})}
                self.prioridade.aguardar(self._parar)
                try:
                    res = ocr.reconhecer(diag.caminho, ocr.renderizar_pgm(arquivo, numero, p["dpi"], rot), p["idioma"], p["psm"])
                    estado, msg = ("ok" if res.texto.strip() else "sem_texto"), None
                except Exception as exc:  # noqa: BLE001 - falha de UMA página não derruba a tarefa
                    res, estado, msg = ocr.ResultadoOcr("", None, 0), "falha", f"{type(exc).__name__}: {exc}"[:300]
                self.prioridade.aguardar(self._parar)
                reg = s.scalar(select(PaginaOcr).where(PaginaOcr.documento_id == doc.id, PaginaOcr.numero == numero))
                if reg is None:
                    reg = PaginaOcr(documento_id=doc.id, numero=numero)
                    s.add(reg)
                reg.arquivo_sha256 = sha
                reg.texto = res.texto
                reg.confianca_media = res.confianca_media
                reg.palavras = res.palavras
                reg.ferramenta = "tesseract"
                reg.versao_ferramenta = (diag.versao or "")[:60] or None
                reg.idioma = p["idioma"]
                reg.parametros = parametros_pg
                reg.estado = estado
                reg.mensagem = msg
                reg.processado_em = agora()
                s.flush()
                pg = s.scalar(select(Pagina).where(Pagina.documento_id == doc.id, Pagina.numero == numero))
                if pg is not None:
                    aplicar_ocr(s, pg, reg)
                atualizar_contagens(s, doc.id)
                t.processadas += 1
                if estado == "falha":
                    t.falhas += 1
                s.commit()
            s.refresh(t)
            if t.processadas >= len(paginas):
                t.estado = "concluida"
                t.mensagem = f"{t.falhas} página(s) com falha." if t.falhas else None
            elif self._parar.is_set() and t.estado == "processando":
                t.estado, t.mensagem = "pendente", "Será retomada na próxima execução."
            s.commit()

    def resumo(self) -> dict:
        with Session(self.engine) as s:
            ativas = [tarefa_saida(t) for t in s.execute(
                select(Tarefa).where(Tarefa.estado.in_(("pendente", "processando", "pausada", "erro")))
                .order_by(Tarefa.criado_em)
            ).scalars()]
        return {"atual": self.atual, "tarefas": ativas}
