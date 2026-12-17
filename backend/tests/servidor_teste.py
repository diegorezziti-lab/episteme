"""Servidor real do Episteme em processo separado, para testes de ciclo de vida e e2e.

Ciclo de vida determinístico (v0.2.1, correção do mecanismo de testes no Windows):

- ``parar()`` usa o mesmo caminho do uso real: ``POST /api/sistema/encerrar``. O
  serviço encerra de forma ordenada (para o indexador, fecha o banco e apaga
  ``instancia.json``). Só se ele não terminar há recurso a ``terminate``/``kill``.
  Em seguida exige que a porta esteja de fato fechada.
- ``iniciar()`` exige a porta livre antes de começar e só considera o serviço pronto
  quando ``instancia.json`` traz um token **diferente** do anterior e esse token é
  aceito por uma requisição autenticada ao próprio serviço (``/api/sistema/estado``).
  Porta aberta e arquivo existente não bastam: no Windows, ``terminate()`` é
  ``TerminateProcess`` (sem ``finally``) e deixa ``instancia.json`` antigo; além disso o
  ``python.exe`` do ambiente virtual é um lançador cujo processo filho (o servidor)
  pode continuar escutando por instantes depois que o lançador morreu.

As esperas são por condição verificável, com prazo máximo apenas para não travar a
execução em caso de defeito.
"""

from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

PORTA = 8799
HOST = "127.0.0.1"
RAIZ_BACKEND = Path(__file__).resolve().parents[1]
PRAZO_INICIO = 30.0
PRAZO_ENCERRAMENTO = 15.0
PRAZO_PORTA = 10.0

_SEM_PROXY = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def porta_aberta(porta: int = PORTA) -> bool:
    with socket.socket() as s:
        s.settimeout(0.3)
        return s.connect_ex((HOST, porta)) == 0


def requisitar(caminho: str, token: str | None = None, metodo: str = "GET", porta: int = PORTA) -> int | None:
    """Status HTTP da requisição ao serviço local, ou None se não houve conexão."""
    cab = {"Host": f"{HOST}:{porta}"}
    if token:
        cab["Cookie"] = f"episteme_sessao={token}"
    if metodo != "GET":
        cab["X-Episteme"] = "1"
    req = urllib.request.Request(f"http://{HOST}:{porta}{caminho}", method=metodo, headers=cab)
    try:
        with _SEM_PROXY.open(req, timeout=5) as r:
            return r.status
    except urllib.error.HTTPError as e:
        return e.code
    except OSError:
        return None


def ler_token(arquivo: Path) -> str | None:
    try:
        return json.loads(arquivo.read_text(encoding="utf-8"))["token"]
    except (OSError, ValueError, KeyError):
        return None


def aguardar_pronto(proc, arquivo: Path, token_anterior: str | None, prazo: float, porta: int = PORTA) -> str:
    """Devolve o token do serviço recém-iniciado quando ele responde autenticado.

    Rejeita ``instancia.json`` remanescente de execução anterior (mesmo token) e
    qualquer processo que aceite a conexão sem reconhecer o token novo.
    """
    limite = time.monotonic() + prazo
    while time.monotonic() < limite:
        if proc is not None and proc.poll() is not None:
            raise RuntimeError(f"o serviço terminou durante o início (código {proc.returncode})")
        token = ler_token(arquivo)
        if token and token != token_anterior and requisitar("/api/sistema/estado", token, porta=porta) == 200:
            return token
        time.sleep(0.1)
    raise TimeoutError("o serviço não ficou pronto (token novo aceito) dentro do prazo")


def aguardar_porta_fechada(prazo: float = PRAZO_PORTA, porta: int = PORTA) -> None:
    limite = time.monotonic() + prazo
    while time.monotonic() < limite:
        if not porta_aberta(porta):
            return
        time.sleep(0.1)
    raise AssertionError(f"a porta {porta} continuou aceitando conexões após o encerramento do serviço")


class Servidor:
    def __init__(self, home: Path):
        self.home = home
        self.proc: subprocess.Popen | None = None
        self.token: str | None = None
        self.arquivo = home / "execucao" / "instancia.json"
        self.saida = home.parent / f"{home.name}-saida.log"
        self.encerramentos_forcados = 0

    def _saida(self) -> str:
        try:
            return self.saida.read_text(encoding="utf-8", errors="replace")[-4000:]
        except OSError:
            return ""

    def iniciar(self) -> str:
        if porta_aberta():
            raise RuntimeError(f"a porta {PORTA} já está ocupada antes de iniciar o serviço de teste")
        anterior = ler_token(self.arquivo)
        env = {**os.environ, "EPISTEME_HOME": str(self.home), "PYTHONIOENCODING": "utf-8"}
        self.home.mkdir(parents=True, exist_ok=True)
        # Saída em arquivo, não em PIPE: um PIPE nunca lido pode encher e bloquear o serviço.
        with open(self.saida, "ab") as saida:
            self.proc = subprocess.Popen(
                [sys.executable, "-m", "episteme", "iniciar", "--sem-navegador", "--porta", str(PORTA)],
                cwd=RAIZ_BACKEND, env=env, stdout=saida, stderr=subprocess.STDOUT,
            )
        try:
            self.token = aguardar_pronto(self.proc, self.arquivo, anterior, PRAZO_INICIO)
        except (RuntimeError, TimeoutError) as e:
            self._forcar()
            raise RuntimeError(f"{e}\n--- saída do serviço ---\n{self._saida()}") from e
        return self.token

    def _forcar(self) -> None:
        if self.proc and self.proc.poll() is None:
            self.encerramentos_forcados += 1
            self.proc.terminate()
            try:
                self.proc.wait(timeout=PRAZO_ENCERRAMENTO)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait(timeout=PRAZO_ENCERRAMENTO)

    def parar(self) -> None:
        if self.proc is None:
            return
        if self.proc.poll() is None:
            if self.token:
                requisitar("/api/sistema/encerrar", self.token, metodo="POST")
            try:
                self.proc.wait(timeout=PRAZO_ENCERRAMENTO)
            except subprocess.TimeoutExpired:
                self._forcar()
        aguardar_porta_fechada()
        self.token = None
