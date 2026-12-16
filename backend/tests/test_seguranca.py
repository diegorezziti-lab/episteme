"""Proteções do serviço local (Host, token, cabeçalho anti-CSRF, Origin, CSP)."""

import socket

from fastapi.testclient import TestClient

from conftest import BASE, TOKEN


def test_api_sem_token_recusada(cliente):
    c = TestClient(cliente.app, base_url=BASE)
    assert c.get("/api/projetos").status_code == 401


def test_token_errado_recusado(cliente):
    c = TestClient(cliente.app, base_url=BASE)
    c.cookies.set("episteme_sessao", "outro")
    assert c.get("/api/projetos").status_code == 401


def test_host_falso_recusado(cliente):
    r = cliente.get("/api/projetos", headers={"Host": "atacante.example:8765"})
    assert r.status_code == 400


def test_host_localhost_aceito(cliente):
    assert cliente.get("/api/projetos", headers={"Host": "localhost:8765"}).status_code == 200


def test_escrita_sem_cabecalho_recusada(cliente):
    r = cliente.post("/api/projetos", json={"titulo": "X"}, headers={"X-Episteme": ""})
    assert r.status_code == 403


def test_origem_externa_recusada(cliente):
    r = cliente.post("/api/projetos", json={"titulo": "X"}, headers={"Origin": "https://site-malicioso.example"})
    assert r.status_code == 403


def test_origem_local_aceita(cliente):
    r = cliente.post("/api/projetos", json={"titulo": "X"}, headers={"Origin": BASE})
    assert r.status_code == 201


def test_entrada_define_cookie_httponly_strict(cliente):
    c = TestClient(cliente.app, base_url=BASE, follow_redirects=False)
    r = c.get(f"/entrar?t={TOKEN}")
    assert r.status_code == 303
    cookie = r.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=strict" in cookie


def test_entrada_com_token_errado(cliente):
    c = TestClient(cliente.app, base_url=BASE, follow_redirects=False)
    assert c.get("/entrar?t=errado").status_code == 401


def test_cabecalhos_de_seguranca(cliente):
    r = cliente.get("/api/sistema/estado")
    assert "default-src 'self'" in r.headers["content-security-policy"]
    assert r.headers["x-content-type-options"] == "nosniff"
    assert r.headers["x-frame-options"] == "DENY"
    assert r.headers["cache-control"] == "no-store"
    assert "access-control-allow-origin" not in r.headers


def test_sem_documentacao_publica_da_api(cliente):
    for rota in ("/docs", "/openapi.json", "/redoc"):
        assert cliente.get(rota).status_code in (404, 200)
        assert "swagger" not in cliente.get(rota).text.lower()


def test_nenhuma_conexao_externa(cliente, pdf, monkeypatch):
    """Executa operações típicas e falha se algo tentar abrir conexão de rede não-loopback."""
    tentativas = []
    original = socket.socket.connect

    def vigiar(self, endereco):
        host = endereco[0] if isinstance(endereco, tuple) else str(endereco)
        if host not in ("127.0.0.1", "localhost", "::1"):
            tentativas.append(host)
            raise OSError("conexão externa bloqueada no teste")
        return original(self, endereco)

    monkeypatch.setattr(socket.socket, "connect", vigiar)
    monkeypatch.setattr(socket, "getaddrinfo", lambda *a, **k: (_ for _ in ()).throw(OSError("DNS bloqueado")))
    p = cliente.post("/api/projetos", json={"titulo": "Rede"}).json()
    from conftest import importar

    importar(cliente, "a.pdf", pdf("rede"), p["id"])
    cliente.get("/api/visao-geral")
    cliente.post("/api/backups")
    assert tentativas == []
