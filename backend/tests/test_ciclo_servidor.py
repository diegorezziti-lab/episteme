"""Ciclo de vida do serviço: encerramento, reinício, porta e instância remanescente (v0.2.1).

Reproduz no Linux, de forma determinística, a situação vista no Windows durante o
teste e2e do Incremento A: ``instancia.json`` de uma execução anterior ainda existe
(``TerminateProcess`` não executa limpeza) enquanto algum processo ainda aceita
conexões na porta. O critério antigo ("arquivo existe e porta aberta") aceitava esse
estado e devolvia o token velho antes de o serviço novo escutar.
"""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
from servidor_teste import (
    Servidor,
    aguardar_pronto,
    ler_token,
    porta_aberta,
    requisitar,
)

from episteme import principal


class _Recusa401(BaseHTTPRequestHandler):
    """Simula um processo na porta que não reconhece o token (antigo ou de outro programa)."""

    def do_GET(self):  # noqa: N802
        self.send_response(401)
        self.end_headers()

    def log_message(self, *_a):
        pass


@pytest.fixture
def ocupante():
    srv = ThreadingHTTPServer(("127.0.0.1", 0), _Recusa401)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    yield srv.server_address[1]
    srv.shutdown()
    srv.server_close()


def _instancia_velha(pasta, porta, token="token-velho"):
    arq = pasta / "instancia.json"
    arq.parent.mkdir(parents=True, exist_ok=True)
    arq.write_text(json.dumps({"pid": 1, "porta": porta, "token": token}), encoding="utf-8")
    return arq


def test_criterio_antigo_aceitava_instancia_remanescente(tmp_path, ocupante):
    arq = _instancia_velha(tmp_path, ocupante)
    # Critério da v0.2.0: bastava o arquivo existir e a porta aceitar conexão.
    assert arq.exists() and porta_aberta(ocupante)
    assert ler_token(arq) == "token-velho"  # era este o token entregue ao navegador


def test_prontidao_rejeita_token_remanescente(tmp_path, ocupante):
    arq = _instancia_velha(tmp_path, ocupante)
    with pytest.raises(TimeoutError):
        aguardar_pronto(None, arq, token_anterior="token-velho", prazo=1.0, porta=ocupante)


def test_prontidao_rejeita_token_novo_nao_reconhecido(tmp_path, ocupante):
    arq = _instancia_velha(tmp_path, ocupante, token="token-novo")
    with pytest.raises(TimeoutError):
        aguardar_pronto(None, arq, token_anterior="token-velho", prazo=1.0, porta=ocupante)


def test_reinicios_sucessivos_do_servico_real(tmp_path):
    srv = Servidor(tmp_path / "home")
    tokens = []
    try:
        for _ in range(3):
            token = srv.iniciar()
            assert requisitar("/api/sistema/estado", token) == 200
            if tokens:
                assert requisitar("/api/sistema/estado", tokens[-1]) == 401  # token antigo recusado
            tokens.append(token)
            srv.parar()
            assert not porta_aberta()
            assert not srv.arquivo.exists(), "encerramento ordenado deve apagar instancia.json"
    finally:
        srv.parar()
    assert len(set(tokens)) == 3
    assert srv.encerramentos_forcados == 0, "o encerramento deve ocorrer pela rota do próprio serviço"


def test_iniciar_nao_confia_em_instancia_remanescente(cfg, ocupante, monkeypatch, capsys):
    _instancia_velha(cfg.pasta_execucao, ocupante)
    cfg.porta = ocupante
    abertos = []
    monkeypatch.setattr(principal.webbrowser, "open", abertos.append)
    assert principal.iniciar(cfg, abrir_navegador=True) == 2
    assert "já está em uso" in capsys.readouterr().out
    assert abertos == []


def test_instancia_ativa_respeita_sem_navegador(cfg, monkeypatch):
    _instancia_velha(cfg.pasta_execucao, 8799)
    monkeypatch.setattr(principal, "_instancia_ativa", lambda inst: True)
    abertos = []
    monkeypatch.setattr(principal.webbrowser, "open", abertos.append)
    assert principal.iniciar(cfg, abrir_navegador=False) == 0
    assert abertos == []
    assert principal.iniciar(cfg, abrir_navegador=True) == 0
    assert len(abertos) == 1
