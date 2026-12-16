"""Incremento B — extração por página e indexação (retomada, cancelamento, documentos grandes)."""

from __future__ import annotations

import hashlib
import time

import pytest
from conftest import importar, indexar
from pdf_sintetico import gerar_pdf
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from episteme.modelos import Indexacao, Pagina
from episteme.servicos import extracao, indexador as mod_indexador
from episteme.servicos.armazenamento import caminho_original


def _livro(n: int, prefixo: str = "Livro") -> bytes:
    return gerar_pdf([[f"{prefixo} página física {i + 1}", f"marcador{i + 1:04d} conteúdo sintético"] for i in range(n)])


def test_extracao_por_pagina_com_rotulos_e_pagina_sem_texto(cliente, cfg):
    conteudo = gerar_pdf(
        [["Capa do relatório"], ["Prefácio com texto"], [], ["Capítulo 1: saúde mental policial"]],
        rotulos="/Nums [0 << /S /r >> 3 << /S /D /St 1 >>]",
    )
    r = importar(cliente, "rotulos.pdf", conteudo)
    did = r["documento_id"]
    assert cliente.get(f"/api/documentos/{did}").json()["indexacao"]["estado"] == "pendente"
    assert indexar(cliente) == 1

    paginas = cliente.get(f"/api/documentos/{did}/paginas").json()
    assert [p["numero"] for p in paginas] == [1, 2, 3, 4]
    assert [p["rotulo"] for p in paginas] == ["i", "ii", "iii", "1"]
    assert [p["estado"] for p in paginas] == ["ok", "ok", "sem_texto", "ok"]
    assert all(p["origem"] == "camada_texto" for p in paginas)

    p4 = cliente.get(f"/api/documentos/{did}/paginas/4").json()
    assert p4["texto"] == "Capítulo 1: saúde mental policial"
    assert p4["extrator"].startswith("pypdfium2 ")
    # Página sem texto não recebe conteúdo inventado
    assert cliente.get(f"/api/documentos/{did}/paginas/3").json()["texto"] == ""

    ix = cliente.get(f"/api/documentos/{did}").json()["indexacao"]
    assert ix == {**ix, "estado": "concluido", "paginas_processadas": 4, "total_paginas": 4, "paginas_sem_texto": 1}


def test_avaliacao_de_pagina_problematica():
    assert extracao.avaliar("") == "sem_texto"
    assert extracao.avaliar("   \n ") == "sem_texto"
    assert extracao.avaliar("Texto normal de página") == "ok"
    assert extracao.avaliar("\ufffd" * 30 + "abc") == "problema"


def test_texto_vinculado_a_versao_do_arquivo_e_original_intacto(cliente, cfg):
    conteudo = _livro(3)
    did = importar(cliente, "a.pdf", conteudo)["documento_id"]
    indexar(cliente)
    sha = hashlib.sha256(conteudo).hexdigest()
    with Session(cliente.app.state.engine) as s:
        shas = set(s.execute(select(Pagina.arquivo_sha256).where(Pagina.documento_id == did)).scalars())
    assert shas == {sha}
    # integridade do original após a extração
    assert hashlib.sha256(caminho_original(cfg, sha).read_bytes()).hexdigest() == sha


def test_documento_grande_processado_em_lotes(cliente, monkeypatch):
    """400 páginas: processadas página a página, com gravações intermediárias (lotes)."""
    commits = []
    original = mod_indexador.Indexador._atualizar_contagens

    def espiao(s, reg):
        original(s, reg)
        commits.append(reg.paginas_processadas)

    monkeypatch.setattr(mod_indexador.Indexador, "_atualizar_contagens", staticmethod(espiao))
    did = importar(cliente, "grande.pdf", _livro(400))["documento_id"]
    inicio = time.perf_counter()
    indexar(cliente)
    duracao = time.perf_counter() - inicio
    ix = cliente.get(f"/api/documentos/{did}").json()["indexacao"]
    assert ix["estado"] == "concluido" and ix["paginas_processadas"] == 400
    assert commits[:3] == [20, 40, 60]  # progresso real gravado a cada lote
    r = cliente.post("/api/busca", json={"consulta": "marcador0377"}).json()
    assert [(x["documento_id"], x["pagina"]) for x in r["resultados"]] == [(did, 377)]
    print(f"\n400 páginas indexadas em {duracao:.2f}s")


def test_indexacao_interrompida_retoma_sem_duplicar(cliente, cfg, monkeypatch, novo_cliente):
    """Simula queda do programa no meio: as páginas gravadas ficam; a retomada continua da seguinte."""
    did = importar(cliente, "interrompido.pdf", _livro(50))["documento_id"]
    real = extracao.extrair_paginas

    def queda(caminho, inicio=1):
        for pg in real(caminho, inicio):
            if pg.numero == 33:
                raise KeyboardInterrupt  # interrupção abrupta (não é uma falha de extração)
            yield pg

    monkeypatch.setattr(mod_indexador.extracao, "extrair_paginas", queda)
    with pytest.raises(KeyboardInterrupt):
        indexar(cliente)
    with Session(cliente.app.state.engine) as s:
        reg = s.get(Indexacao, did)
        assert reg.estado == "processando"  # ficou no meio
        assert s.scalar(text("SELECT count(*) FROM pagina WHERE documento_id = :d"), {"d": did}) == 20  # 1 lote

    monkeypatch.setattr(mod_indexador.extracao, "extrair_paginas", real)
    chamadas = []

    def espiao(caminho, inicio=1):
        chamadas.append(inicio)
        yield from real(caminho, inicio)

    monkeypatch.setattr(mod_indexador.extracao, "extrair_paginas", espiao)
    c2 = novo_cliente()  # "reinício" do programa
    assert c2.app.state.indexador.recuperar_interrompidos() == 1
    indexar(c2)
    assert chamadas == [21]
    paginas = c2.get(f"/api/documentos/{did}/paginas").json()
    assert [p["numero"] for p in paginas] == list(range(1, 51))
    assert c2.get(f"/api/documentos/{did}").json()["indexacao"]["estado"] == "concluido"


def test_cancelamento_seguro_e_retomada(cliente, monkeypatch):
    did = importar(cliente, "cancelar.pdf", _livro(60))["documento_id"]
    ix = cliente.app.state.indexador
    real = extracao.extrair_paginas

    def cancela_no_meio(caminho, inicio=1):
        for pg in real(caminho, inicio):
            if pg.numero == 25:
                assert cliente.post("/api/indexacao/cancelar", params={"documento_id": did}).json()["cancelados"] == 1
            yield pg

    monkeypatch.setattr(mod_indexador.extracao, "extrair_paginas", cancela_no_meio)
    indexar(cliente)
    d = cliente.get(f"/api/documentos/{did}").json()["indexacao"]
    assert d["estado"] == "cancelado"
    assert d["paginas_processadas"] == 24
    assert "mantidas" in d["mensagem"]
    # nada fica pendente após cancelar
    assert indexar(cliente) == 0

    monkeypatch.setattr(mod_indexador.extracao, "extrair_paginas", real)
    assert cliente.post("/api/indexacao/retomar", params={"documento_id": did}).json()["retomados"] == 1
    indexar(cliente)
    d = cliente.get(f"/api/documentos/{did}").json()["indexacao"]
    assert d["estado"] == "concluido" and d["paginas_processadas"] == 60


def test_cancelar_fila_inteira(cliente):
    for i in range(3):
        importar(cliente, f"f{i}.pdf", _livro(2, prefixo=f"Fila{i}"))
    assert cliente.post("/api/indexacao/cancelar").json()["cancelados"] == 3
    assert indexar(cliente) == 0
    resumo = cliente.get("/api/indexacao").json()
    assert resumo["cancelados"] == 3 and resumo["pendentes"] == 0


def test_reindexar_refaz_texto_sem_tocar_original(cliente, cfg):
    conteudo = _livro(5)
    did = importar(cliente, "re.pdf", conteudo)["documento_id"]
    indexar(cliente)
    sha = hashlib.sha256(conteudo).hexdigest()
    mtime = caminho_original(cfg, sha).stat().st_mtime_ns
    assert cliente.post(f"/api/documentos/{did}/reindexar").status_code == 200
    assert cliente.get(f"/api/documentos/{did}").json()["indexacao"]["estado"] == "pendente"
    assert cliente.get(f"/api/documentos/{did}/paginas").json() == []
    indexar(cliente)
    assert len(cliente.get(f"/api/documentos/{did}/paginas").json()) == 5
    assert caminho_original(cfg, sha).stat().st_mtime_ns == mtime


def test_original_ausente_gera_erro_explicito(cliente, cfg):
    conteudo = _livro(2)
    did = importar(cliente, "sumiu.pdf", conteudo)["documento_id"]
    alvo = caminho_original(cfg, hashlib.sha256(conteudo).hexdigest())
    alvo.chmod(0o600)
    alvo.unlink()
    indexar(cliente)
    ix = cliente.get(f"/api/documentos/{did}").json()["indexacao"]
    assert ix["estado"] == "erro" and "ausente" in ix["mensagem"]
    v = cliente.get("/api/sistema/verificar-originais").json()
    assert v["problemas"] == [{"documento_id": did, "nome": "sumiu.pdf", "problema": "ausente"}]


def test_excluir_documento_remove_texto_e_indice(cliente):
    did = importar(cliente, "x.pdf", gerar_pdf([["termoexclusivo aqui"]]))["documento_id"]
    indexar(cliente)
    assert cliente.post("/api/busca", json={"consulta": "termoexclusivo"}).json()["total"] == 1
    assert cliente.delete(f"/api/documentos/{did}").status_code == 200
    assert cliente.post("/api/busca", json={"consulta": "termoexclusivo"}).json()["total"] == 0
    with Session(cliente.app.state.engine) as s:
        assert s.scalar(text("SELECT count(*) FROM pagina")) == 0


def test_thread_de_indexacao_em_segundo_plano(cfg, estado):
    """Com a indexação automática ligada (como no uso real), a fila é processada sozinha."""
    from conftest import BASE, TOKEN
    from fastapi.testclient import TestClient

    from episteme.aplicacao import criar_app

    app = criar_app(cfg, TOKEN, indexacao_automatica=True)
    with TestClient(app, base_url=BASE) as c:
        c.cookies.set("episteme_sessao", TOKEN)
        c.headers.update({"X-Episteme": "1"})
        did = importar(c, "auto.pdf", _livro(30))["documento_id"]
        for _ in range(100):
            if c.get(f"/api/documentos/{did}").json()["indexacao"]["estado"] == "concluido":
                break
            time.sleep(0.05)
        assert c.get(f"/api/documentos/{did}").json()["indexacao"]["estado"] == "concluido"
    app.state.engine.dispose()
