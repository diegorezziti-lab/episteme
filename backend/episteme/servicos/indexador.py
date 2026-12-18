"""Indexação do texto dos documentos (extração por página + FTS5).

Funcionamento:
- Uma única thread de trabalho processa UM documento por vez, página a página.
- O texto é gravado em lotes (``TAMANHO_LOTE`` páginas por transação). Se o programa for
  fechado no meio, as páginas já gravadas permanecem e a indexação retoma da página seguinte.
- O cancelamento é verificado entre páginas; o que já foi gravado é mantido e o documento fica
  ``cancelado`` até o pesquisador pedir para retomar.
- Na inicialização, documentos que estavam ``processando`` (programa encerrado no meio) voltam a
  ``pendente`` e são retomados.
- O original nunca é aberto para escrita.
"""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable

from sqlalchemy import delete, func, select, update
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from episteme.config import Configuracao
from episteme.modelos import Documento, Indexacao, Pagina, Preferencia, agora
from episteme.servicos import extracao, normalizacao

log = logging.getLogger("episteme.indexador")

TAMANHO_LOTE = 20
TEMPO_MAX_LOTE = 0.5  # segundos: um lote é gravado ao atingir 20 páginas ou este tempo
LOTE_NORMALIZACAO = 50
CHAVE_PAUSA = "indexacao_pausada"


class Prioridade:
    """Prioridade das ações do pesquisador sobre o trabalho em segundo plano (SIS-002).

    O middleware registra cada requisição interativa em andamento; o indexador espera, entre
    páginas e antes de cada gravação, até que não haja requisição em andamento há ``folga``
    segundos. A espera tem limite (``max_espera``) para o trabalho nunca parar de vez.
    """

    def __init__(self, folga: float = 0.02, max_espera: float = 0.5):
        self._n = 0
        self._ultima = 0.0
        self._trava = threading.Lock()
        self.folga = folga
        self.max_espera = max_espera

    def entrar(self) -> None:
        with self._trava:
            self._n += 1

    def sair(self) -> None:
        with self._trava:
            self._n = max(0, self._n - 1)
            self._ultima = time.monotonic()

    def ocupado(self) -> bool:
        with self._trava:
            return self._n > 0 or time.monotonic() - self._ultima < self.folga

    def aguardar(self, parar: threading.Event | None = None) -> float:
        inicio = time.monotonic()
        while self.ocupado() and time.monotonic() - inicio < self.max_espera:
            if parar is not None and parar.is_set():
                break
            time.sleep(0.01)
        return time.monotonic() - inicio


def garantir_registro(s: Session, documento: Documento) -> Indexacao | None:
    """Cria (sem commit) o registro de indexação pendente de um documento com arquivo."""
    if documento.arquivo_sha256 is None:
        return None
    reg = s.get(Indexacao, documento.id)
    if reg is None:
        reg = Indexacao(
            documento_id=documento.id,
            arquivo_sha256=documento.arquivo_sha256,
            estado="pendente",
            total_paginas=documento.arquivo.num_paginas if documento.arquivo else None,
        )
        s.add(reg)
    return reg


class Indexador:
    def __init__(
        self,
        cfg: Configuracao,
        engine: Engine,
        ao_concluir: Callable[[Session, str], None] | None = None,
        prioridade: Prioridade | None = None,
    ):
        self.prioridade = prioridade or Prioridade(folga=0, max_espera=0)
        self.pausado = False
        self.cfg = cfg
        self.engine = engine
        self.ao_concluir = ao_concluir
        self._sinal = threading.Event()
        self._parar = threading.Event()
        self._cancelar: set[str] = set()
        self._trava = threading.Lock()
        self._thread: threading.Thread | None = None
        self.atual: str | None = None

    # ---------------- ciclo de vida ----------------
    def recuperar_interrompidos(self) -> int:
        with Session(self.engine) as s:
            r = s.execute(
                update(Indexacao)
                .where(Indexacao.estado == "processando")
                .values(estado="pendente", mensagem="Retomado após encerramento do programa.", atualizado_em=agora())
            )
            s.commit()
            return r.rowcount or 0

    def iniciar(self) -> None:
        self.recuperar_interrompidos()
        self.pausado = self._ler_pausa()
        if self._thread is None or not self._thread.is_alive():
            self._parar.clear()
            self._thread = threading.Thread(target=self._laco, name="episteme-indexador", daemon=True)
            self._thread.start()
        self._sinal.set()

    def parar(self, espera: float = 10.0) -> None:
        self._parar.set()
        self._sinal.set()
        if self._thread is not None:
            self._thread.join(espera)

    def notificar(self) -> None:
        self._sinal.set()

    def pausar(self) -> None:
        """Pausa a fila após a página atual, sem cancelar nada (os documentos ficam pendentes).
        A pausa é persistente: continua valendo depois de reiniciar o programa."""
        self.pausado = True
        self._gravar_pausa(True)

    def continuar(self) -> None:
        self.pausado = False
        self._gravar_pausa(False)
        self._sinal.set()

    def _gravar_pausa(self, valor: bool) -> None:
        with Session(self.engine) as s:
            p = s.get(Preferencia, CHAVE_PAUSA)
            if p is None:
                s.add(Preferencia(chave=CHAVE_PAUSA, valor=valor))
            else:
                p.valor = valor
            s.commit()

    def _ler_pausa(self) -> bool:
        try:
            with Session(self.engine) as s:
                p = s.get(Preferencia, CHAVE_PAUSA)
                return bool(p and p.valor)
        except Exception:  # noqa: BLE001 - banco antigo sem a tabela: sem pausa
            return False

    def _laco(self) -> None:
        while not self._parar.is_set():
            self._sinal.wait(timeout=30)
            self._sinal.clear()
            try:
                while not self._parar.is_set() and not self.pausado and (
                    self.processar_proximo() or self.completar_variantes()
                ):
                    pass
            except Exception:  # noqa: BLE001 - a thread nunca pode morrer silenciosamente
                log.exception("falha inesperada no indexador")

    # ---------------- comandos ----------------
    def cancelar(self, documento_id: str) -> bool:
        """Cancela um documento pendente ou em processamento. Devolve False se não havia o que cancelar."""
        with self._trava:
            if self.atual == documento_id:
                self._cancelar.add(documento_id)
                return True
        with Session(self.engine) as s:
            reg = s.get(Indexacao, documento_id)
            if reg is None or reg.estado != "pendente":
                return False
            reg.estado = "cancelado"
            reg.mensagem = "Cancelado pelo pesquisador antes de começar."
            s.commit()
            return True

    def cancelar_todos(self) -> int:
        with self._trava:
            if self.atual:
                self._cancelar.add(self.atual)
        with Session(self.engine) as s:
            r = s.execute(
                update(Indexacao)
                .where(Indexacao.estado == "pendente")
                .values(estado="cancelado", mensagem="Cancelado pelo pesquisador.", atualizado_em=agora())
            )
            s.commit()
            return (r.rowcount or 0) + (1 if self.atual else 0)

    def retomar(self, documento_id: str | None = None) -> int:
        """Volta para ``pendente`` documentos cancelados ou com erro (sem apagar o que já foi gravado)."""
        with Session(self.engine) as s:
            q = update(Indexacao).where(Indexacao.estado.in_(("cancelado", "erro")))
            if documento_id:
                q = q.where(Indexacao.documento_id == documento_id)
            r = s.execute(q.values(estado="pendente", mensagem=None, atualizado_em=agora()))
            s.commit()
        self.notificar()
        return r.rowcount or 0

    def reindexar(self, documento_id: str) -> None:
        """Apaga o texto extraído (nunca o original) e enfileira o documento do zero."""
        with self._trava:
            if self.atual == documento_id:
                self._cancelar.add(documento_id)
        # aguarda o término do documento atual, se for este
        for _ in range(200):
            with self._trava:
                if self.atual != documento_id:
                    break
            self._parar.wait(0.05)
        with Session(self.engine) as s:
            doc = s.get(Documento, documento_id)
            if doc is None or doc.arquivo_sha256 is None:
                return
            s.execute(delete(Pagina).where(Pagina.documento_id == documento_id))
            reg = garantir_registro(s, doc)
            reg.arquivo_sha256 = doc.arquivo_sha256
            reg.estado = "pendente"
            reg.paginas_processadas = reg.paginas_sem_texto = reg.paginas_problema = 0
            reg.mensagem = "Reindexação solicitada."
            s.commit()
        with self._trava:
            self._cancelar.discard(documento_id)
        self.notificar()

    # ---------------- processamento ----------------
    def processar_pendentes(self) -> int:
        """Processa toda a fila na thread atual (usado em testes e no modo sem thread)."""
        n = 0
        while self.processar_proximo():
            n += 1
        return n

    def processar_proximo(self) -> bool:
        with Session(self.engine) as s:
            did = s.execute(
                select(Indexacao.documento_id)
                .where(Indexacao.estado == "pendente")
                .order_by(Indexacao.atualizado_em)
                .limit(1)
            ).scalar_one_or_none()
        if did is None:
            return False
        with self._trava:
            self.atual = did
        try:
            self._processar(did)
        finally:
            with self._trava:
                self.atual = None
                self._cancelar.discard(did)
        return True

    def completar_variantes(self) -> bool:
        """Calcula as variantes de hífen (INT-006) de um documento já indexado que ainda não as
        tem (bases vindas da v0.2.1). Usa só o texto extraído gravado; o texto exibido não muda.
        Devolve True se processou um documento."""
        with Session(self.engine) as s:
            did = s.execute(
                select(Pagina.documento_id)
                .join(Indexacao, Indexacao.documento_id == Pagina.documento_id)
                .where(
                    Indexacao.estado == "concluido",
                    Pagina.variantes.is_(None),
                    Pagina.texto_extraido.is_not(None),
                    Pagina.origem == "camada_texto",
                )
                .limit(1)
            ).scalar_one_or_none()
            if did is None:
                return False
            with self._trava:
                self.atual = did
            try:
                self._normalizar_em_lotes(s, did)
                # páginas que não podem ter variantes (sem texto extraído) ficam marcadas como vazias
                s.execute(
                    update(Pagina)
                    .where(Pagina.documento_id == did, Pagina.variantes.is_(None))
                    .values(variantes="")
                )
                s.commit()
            finally:
                with self._trava:
                    self.atual = None
        return True

    def _cancelado(self, did: str) -> bool:
        with self._trava:
            return did in self._cancelar or self._parar.is_set() or self.pausado

    def _processar(self, did: str) -> None:
        from episteme.servicos.armazenamento import caminho_original  # noqa: PLC0415

        with Session(self.engine) as s:
            reg = s.get(Indexacao, did)
            doc = s.get(Documento, did)
            if reg is None or doc is None or doc.arquivo_sha256 is None:
                return
            sha = doc.arquivo_sha256
            if reg.arquivo_sha256 != sha:
                # O arquivo mudou (não deveria ocorrer): descarta texto antigo.
                s.execute(delete(Pagina).where(Pagina.documento_id == did))
                reg.arquivo_sha256 = sha
            caminho = caminho_original(self.cfg, sha)
            if not caminho.exists():
                reg.estado = "erro"
                reg.mensagem = "Arquivo original ausente no disco."
                s.commit()
                return
            # retoma da última página gravada; páginas gravadas pela v0.2.0 (sem o texto extraído
            # original) são reextraídas no lugar, sem apagar o texto atual antes de haver o novo.
            # Mudança só de regras de normalização não exige reextração: o texto original basta.
            ultima = s.scalar(select(func.max(Pagina.numero)).where(Pagina.documento_id == did)) or 0
            desatualizada = s.scalar(
                select(func.min(Pagina.numero)).where(
                    Pagina.documento_id == did,
                    Pagina.texto_extraido.is_(None),
                )
            )
            inicio = desatualizada if desatualizada is not None else ultima + 1
            reg.estado = "processando"
            reg.extrator = extracao.EXTRATOR
            reg.mensagem = None
            try:
                reg.total_paginas = extracao.contar_paginas(caminho)
            except Exception as exc:  # noqa: BLE001
                reg.estado = "erro"
                reg.mensagem = f"O PDF não pôde ser aberto para extração ({type(exc).__name__})."
                s.commit()
                return
            s.commit()

            # As páginas são extraídas SEM transação aberta e gravadas em lotes curtos: a trava
            # de escrita do SQLite fica com o indexador só durante a gravação (milissegundos),
            # e as ações do pesquisador têm prioridade (SIS-002).
            lote: list[tuple[int, dict]] = []
            ultimo_commit = time.monotonic()
            try:
                for pg in extracao.extrair_paginas(caminho, inicio=inicio):
                    if self._cancelado(did):
                        break
                    lote.append((pg.numero, {
                        "arquivo_sha256": sha,
                        "rotulo": pg.rotulo,
                        "texto": pg.texto,
                        "texto_extraido": pg.texto_extraido,
                        "normalizacao": "provisoria",  # até a normalização do documento inteiro
                        "ajustes": pg.ajustes,
                        "origem": "camada_texto",
                        "estado": pg.estado,
                        "num_caracteres": len(pg.texto),
                        "extrator": extracao.EXTRATOR,
                        "extraido_em": agora(),
                    }))
                    if len(lote) >= TAMANHO_LOTE or time.monotonic() - ultimo_commit > TEMPO_MAX_LOTE:
                        self._gravar_lote(s, did, reg, lote)
                        lote = []
                        ultimo_commit = time.monotonic()
                    self.prioridade.aguardar(self._parar)
                if lote:
                    self._gravar_lote(s, did, reg, lote)
            except Exception as exc:  # noqa: BLE001
                s.rollback()
                reg = s.get(Indexacao, did)
                if reg is not None:
                    self._atualizar_contagens(s, reg)
                    reg.estado = "erro"
                    reg.mensagem = f"Falha na extração ({type(exc).__name__}); páginas já gravadas foram mantidas."
                    s.commit()
                log.warning("falha na extração do documento %s: %s", did, type(exc).__name__)
                return

            self._atualizar_contagens(s, reg)
            if self._parar.is_set():
                reg.estado = "pendente"  # programa encerrando: retoma na próxima execução
                reg.mensagem = "Será retomado na próxima execução."
                s.commit()
                return
            if self.pausado:
                reg.estado = "pendente"
                reg.mensagem = f"Pausado na página {reg.paginas_processadas} de {reg.total_paginas}."
                s.commit()
                return
            if self._cancelado(did):
                reg.estado = "cancelado"
                reg.mensagem = (
                    f"Interrompido na página {reg.paginas_processadas} de {reg.total_paginas}. "
                    "As páginas já processadas foram mantidas."
                )
                s.commit()
                return
            self._normalizar_em_lotes(s, did)
            from episteme.servicos.tarefas import reaplicar_ocr  # noqa: PLC0415

            reaplicar_ocr(s, did)  # OCR já feito deste arquivo volta às páginas sem texto
            self._atualizar_contagens(s, reg)
            reg.estado = "concluido"
            reg.mensagem = None
            s.commit()
            if self.ao_concluir is not None:
                try:
                    self.ao_concluir(s, did)
                    s.commit()
                except Exception:  # noqa: BLE001 - sugestões nunca impedem a indexação
                    s.rollback()
                    log.exception("falha ao gerar sugestões de metadados")

    def _gravar_lote(self, s: Session, did: str, reg: Indexacao, lote: list[tuple[int, dict]]) -> None:
        self.prioridade.aguardar(self._parar)
        existentes = {
            p.numero: p for p in s.execute(
                select(Pagina).where(Pagina.documento_id == did, Pagina.numero.in_([n for n, _ in lote]))
            ).scalars()
        }
        for numero, campos in lote:
            pg = existentes.get(numero)
            if pg is None:
                s.add(Pagina(documento_id=did, numero=numero, **campos))
            else:
                for k, v in campos.items():
                    setattr(pg, k, v)
        self._atualizar_contagens(s, reg)
        s.commit()

    def _normalizar_em_lotes(self, s: Session, did: str) -> int:
        """Normalização final em memória, cedendo às ações do pesquisador entre páginas, e
        gravação em transações curtas de ``LOTE_NORMALIZACAO`` páginas."""
        linhas = s.execute(
            select(Pagina.id, Pagina.texto_extraido).where(Pagina.documento_id == did).order_by(Pagina.numero)
        ).all()
        s.commit()  # nenhuma transação aberta durante o cálculo
        brutos = [ln.texto_extraido or "" for ln in linhas]
        voc = normalizacao.vocabulario(brutos)
        pendentes: list[tuple[int, normalizacao.Resultado]] = []
        for ln, bruto in zip(linhas, brutos, strict=True):
            if ln.texto_extraido is None:
                continue
            pendentes.append((ln.id, normalizacao.normalizar(bruto, voc)))
            if len(pendentes) >= LOTE_NORMALIZACAO:
                self._gravar_normalizadas(s, pendentes)
                pendentes = []
            self.prioridade.aguardar(self._parar)
        if pendentes:
            self._gravar_normalizadas(s, pendentes)
        return len(linhas)

    def _gravar_normalizadas(self, s: Session, itens: list[tuple[int, normalizacao.Resultado]]) -> None:
        self.prioridade.aguardar(self._parar)
        for pid, r in itens:
            pg = s.get(Pagina, pid)
            if pg is None or pg.origem == "ocr":
                continue
            pg.texto = r.texto
            pg.variantes = "\n".join(r.variantes)
            pg.ajustes = r.ajustes.como_dict() or None
            pg.estado = extracao.avaliar(r.texto)
            pg.num_caracteres = len(r.texto)
            pg.normalizacao = normalizacao.VERSAO
        s.commit()

    @staticmethod
    def normalizar_documento(s: Session, did: str) -> int:
        """Normalização final (n1) com o vocabulário do documento inteiro, a partir do texto
        extraído original gravado. Determinística e reproduzível; não lê o PDF."""
        linhas = s.execute(
            select(Pagina.id, Pagina.texto_extraido).where(Pagina.documento_id == did).order_by(Pagina.numero)
        ).all()
        brutos = [ln.texto_extraido or "" for ln in linhas]
        resultados = normalizacao.normalizar_documento(brutos)
        for ln, r in zip(linhas, resultados, strict=True):
            pg = s.get(Pagina, ln.id)
            if pg is None or pg.texto_extraido is None:
                continue
            pg.texto = r.texto
            pg.variantes = "\n".join(r.variantes)
            pg.ajustes = r.ajustes.como_dict() or None
            pg.estado = extracao.avaliar(r.texto)
            pg.num_caracteres = len(r.texto)
            pg.normalizacao = normalizacao.VERSAO
        s.flush()
        return len(linhas)

    @staticmethod
    def _atualizar_contagens(s: Session, reg: Indexacao) -> None:
        s.flush()
        linhas = s.execute(
            select(Pagina.estado, func.count()).where(Pagina.documento_id == reg.documento_id).group_by(Pagina.estado)
        ).all()
        por_estado = dict(linhas)
        reg.paginas_processadas = sum(por_estado.values())
        reg.paginas_sem_texto = por_estado.get("sem_texto", 0)
        reg.paginas_problema = por_estado.get("problema", 0)
        reg.atualizado_em = agora()

    # ---------------- consulta ----------------
    def resumo(self) -> dict:
        with Session(self.engine) as s:
            por_estado = dict(s.execute(select(Indexacao.estado, func.count()).group_by(Indexacao.estado)).all())
            atual = None
            if self.atual:
                reg = s.get(Indexacao, self.atual)
                if reg is not None:
                    atual = {
                        "documento_id": reg.documento_id,
                        "paginas_processadas": reg.paginas_processadas,
                        "total_paginas": reg.total_paginas,
                    }
            fila = [
                {"documento_id": did, "estado": est, "paginas_processadas": pp, "total_paginas": tp, "mensagem": msg}
                for did, est, pp, tp, msg in s.execute(
                    select(Indexacao.documento_id, Indexacao.estado, Indexacao.paginas_processadas,
                           Indexacao.total_paginas, Indexacao.mensagem)
                    .where(Indexacao.estado.in_(("pendente", "processando", "erro", "cancelado")))
                    .order_by(Indexacao.atualizado_em)
                    .limit(200)
                ).all()
            ]
            variantes_pendentes = s.scalar(
                select(func.count(func.distinct(Pagina.documento_id))).where(
                    Pagina.variantes.is_(None), Pagina.texto_extraido.is_not(None)
                )
            ) or 0
        return {
            "pausado": self.pausado,
            "fila": fila,
            "variantes_pendentes": variantes_pendentes,
            "pendentes": por_estado.get("pendente", 0),
            "processando": por_estado.get("processando", 0),
            "concluidos": por_estado.get("concluido", 0),
            "erros": por_estado.get("erro", 0),
            "cancelados": por_estado.get("cancelado", 0),
            "atual": atual,
        }
