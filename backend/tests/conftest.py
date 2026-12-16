from __future__ import annotations

import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).parent))

from pdf_sintetico import gerar_pdf  # noqa: E402

from episteme.aplicacao import criar_app  # noqa: E402
from episteme.banco import migrar  # noqa: E402
from episteme.config import carregar  # noqa: E402

TOKEN = "token-de-teste-0123456789"
BASE = "http://127.0.0.1:8765"


@pytest.fixture
def raiz(tmp_path, monkeypatch):
    r = tmp_path / "EpistemeHome"
    monkeypatch.setenv("EPISTEME_HOME", str(r))
    return r


@pytest.fixture
def cfg(raiz):
    c = carregar(raiz)
    c.garantir_pastas()
    migrar(c.banco)
    return c


class Estado:
    encerrado = False
    abertos: list = []


@pytest.fixture
def estado():
    e = Estado()
    e.abertos = []
    return e


def _cliente(cfg, estado) -> TestClient:
    app = criar_app(
        cfg,
        TOKEN,
        encerrar=lambda: setattr(estado, "encerrado", True),
        abrir_externo=lambda p: estado.abertos.append(p),
        indexacao_automatica=False,  # os testes processam a fila de forma síncrona (indexar())
    )
    c = TestClient(app, base_url=BASE)
    c.cookies.set("episteme_sessao", TOKEN)
    c.headers.update({"X-Episteme": "1"})
    return c


@pytest.fixture
def cliente(cfg, estado):
    c = _cliente(cfg, estado)
    yield c
    c.close()
    c.app.state.engine.dispose()


@pytest.fixture
def novo_cliente(cfg, estado):
    """Fábrica: cria um cliente novo sobre a mesma pasta (simula reinício)."""
    criados = []

    def fabrica():
        c = _cliente(cfg, estado)
        criados.append(c)
        return c

    yield fabrica
    for c in criados:
        c.close()
        c.app.state.engine.dispose()


@pytest.fixture
def pdf():
    def fabrica(*textos: str, paginas: int = 1) -> bytes:
        base = list(textos) or ["Documento sintético de teste"]
        return gerar_pdf([[*base, f"Página {i + 1}"] for i in range(paginas)])

    return fabrica


def importar(cliente, nome: str, conteudo: bytes, projeto_id: str | None = None):
    dados = {"projeto_id": projeto_id} if projeto_id else None
    r = cliente.post(
        "/api/documentos/importar",
        files=[("arquivos", (nome, conteudo, "application/pdf"))],
        data=dados,
    )
    assert r.status_code == 200, r.text
    return r.json()["resultados"][0]


def indexar(cliente) -> int:
    """Processa a fila de indexação na thread do teste (determinístico)."""
    return cliente.app.state.indexador.processar_pendentes()
