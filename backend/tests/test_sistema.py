"""Configuração, migrações, encerramento e estado do sistema."""

import json
import sqlite3

from episteme import __version__
from episteme.banco import criar_engine, fts5_disponivel, migrar, precisa_migrar, revisao_atual
from episteme.config import carregar, parece_pasta_sincronizada


def test_estado_informa_ia_indisponivel_de_forma_explicita(cliente):
    e = cliente.get("/api/sistema/estado").json()
    assert e["versao"] == __version__
    assert e["ia"]["disponivel"] is False
    assert "IA generativa" in e["ia"]["motivo"] and "busca semântica local" in e["ia"]["motivo"]  # 007: texto atualizado
    assert e["revisao_esquema"] == "0008"


def test_fts5_disponivel():
    assert fts5_disponivel() is True


def test_tema_persistido(cliente, cfg):
    assert cliente.put("/api/sistema/preferencias", json={"tema": "escuro"}).status_code == 200
    assert carregar(cfg.raiz).tema == "escuro"
    assert cliente.put("/api/sistema/preferencias", json={"tema": "roxo"}).status_code == 422


def test_encerrar(cliente, estado):
    assert cliente.post("/api/sistema/encerrar").status_code == 200
    assert estado.encerrado is True


def test_alterar_pasta_de_dados(cliente, cfg, tmp_path):
    nova = tmp_path / "OneDrive - Pessoal" / "Episteme"
    r = cliente.put("/api/sistema/pasta-dados", json={"caminho": str(nova)})
    assert r.status_code == 200
    assert r.json()["pasta_sincronizada"] is True  # aviso de pasta sincronizada
    assert json.loads((cfg.raiz / "configuracao.json").read_text(encoding="utf-8"))["pasta_dados"] == str(nova)
    assert cliente.put("/api/sistema/pasta-dados", json={"caminho": "relativo"}).status_code == 400
    ocupada = tmp_path / "ocupada"
    ocupada.mkdir()
    (ocupada / "x").write_text("x")
    assert cliente.put("/api/sistema/pasta-dados", json={"caminho": str(ocupada)}).status_code == 400


def test_pasta_sincronizada_heuristica(tmp_path):
    assert parece_pasta_sincronizada(tmp_path / "OneDrive" / "x")
    assert not parece_pasta_sincronizada(tmp_path / "AppData" / "Local" / "Episteme")


def test_migracao_em_banco_novo_e_idempotente(tmp_path):
    banco = tmp_path / "e.db"
    migrar(banco)
    migrar(banco)
    eng = criar_engine(banco)
    try:
        assert revisao_atual(eng) == "0008"
        assert not precisa_migrar(eng, banco)
    finally:
        eng.dispose()
    conn = sqlite3.connect(banco)
    tabelas = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    conn.close()
    assert {"projeto", "nota_projeto", "documento", "arquivo_original", "metadado_documento",
            "projeto_documento", "evento_auditoria"} <= tabelas


def test_reaplicar_migracoes_preserva_dados(tmp_path):
    """Reexecutar a migração (como ocorre a cada inicialização) não pode apagar dados."""
    banco = tmp_path / "e.db"
    migrar(banco)
    conn = sqlite3.connect(banco)
    conn.execute(
        "INSERT INTO projeto (id, titulo, tipo, arquivado, criado_em, atualizado_em) "
        "VALUES ('p1', 'Teste', 'livre', 0, '2026-01-01', '2026-01-01')"
    )
    conn.commit()
    conn.close()
    migrar(banco)  # reaplicar não pode apagar dados
    conn = sqlite3.connect(banco)
    assert conn.execute("SELECT titulo FROM projeto").fetchone()[0] == "Teste"
    conn.close()


def test_auditoria_sem_conteudo_sensivel(cliente, cfg, pdf):
    from conftest import importar

    p = cliente.post("/api/projetos", json={"titulo": "Título Secreto do Projeto"}).json()
    cliente.post(f"/api/projetos/{p['id']}/notas", json={"titulo": "t", "corpo": "Conteúdo confidencial da nota"})
    importar(cliente, "relatorio-confidencial.pdf", pdf("Texto sigiloso"), p["id"])
    conn = sqlite3.connect(cfg.banco)
    linhas = " ".join(str(x) for r in conn.execute("SELECT * FROM evento_auditoria") for x in r)
    conn.close()
    for termo in ("Secreto", "confidencial", "sigiloso"):
        assert termo not in linhas


def test_cli_diagnostico(raiz, capsys):
    from episteme.principal import main

    assert main(["diagnostico"]) == 0
    saida = json.loads(capsys.readouterr().out)
    assert saida["versao_episteme"] == __version__
