"""Backup e restauração: completude, verificação de hashes e recusa de arquivos adulterados."""

import json
import zipfile

import pytest

from conftest import importar
from episteme.servicos import backup
from episteme.servicos.erros import ErroEpisteme


def _popular(cliente, pdf):
    a = cliente.post("/api/projetos", json={"titulo": "Projeto A"}).json()
    b = cliente.post("/api/projetos", json={"titulo": "Projeto B"}).json()
    cliente.post(f"/api/projetos/{a['id']}/notas", json={"titulo": "Nota A", "corpo": "çãé"})
    d1 = importar(cliente, "um.pdf", pdf("um", paginas=2), a["id"])["documento_id"]
    d2 = importar(cliente, "dois.pdf", pdf("dois"), b["id"])["documento_id"]
    cliente.put(f"/api/documentos/{d1}/metadados", json={"titulo": "Título 1", "autores": ["Souza, B."]})
    return a, b, d1, d2


def test_backup_e_restauracao_preservam_dados_e_vinculos(cliente, cfg, pdf, tmp_path):
    a, b, d1, d2 = _popular(cliente, pdf)
    r = cliente.post("/api/backups")
    assert r.status_code == 201
    nome = r.json()["nome"]
    man = r.json()["manifesto"]
    assert man["contagens"]["projetos"] == 2 and man["contagens"]["documentos"] == 2
    assert len(man["arquivos"]) == 3  # banco + 2 originais

    destino = tmp_path / "restaurado"
    rel = backup.restaurar_backup(cfg.pasta_backups / nome, destino)
    assert rel["contagens_conferem"] is True
    assert rel["integridade"] == "ok"

    # Abre a pasta restaurada como se fosse a pasta de dados
    from fastapi.testclient import TestClient

    from conftest import BASE, TOKEN
    from episteme.aplicacao import criar_app
    from episteme.config import Configuracao

    cfg2 = Configuracao(raiz=tmp_path / "raiz2", pasta_dados=destino)
    app2 = criar_app(cfg2, TOKEN)
    c2 = TestClient(app2, base_url=BASE)
    c2.cookies.set("episteme_sessao", TOKEN)
    try:
        assert sorted(p["titulo"] for p in c2.get("/api/projetos").json()) == ["Projeto A", "Projeto B"]
        assert c2.get(f"/api/projetos/{a['id']}/notas").json()[0]["corpo"] == "çãé"
        doc1 = c2.get(f"/api/documentos/{d1}").json()
        assert doc1["metadados"]["titulo"] == "Título 1"
        assert doc1["projetos"] == [a["id"]]
        assert c2.get(f"/api/documentos/{d2}").json()["projetos"] == [b["id"]]
        original = cliente.get(f"/api/documentos/{d1}/arquivo").content
        assert c2.get(f"/api/documentos/{d1}/arquivo").content == original
    finally:
        c2.close()
        app2.state.engine.dispose()


def test_restauracao_recusa_destino_nao_vazio(cliente, cfg, pdf, tmp_path):
    _popular(cliente, pdf)
    nome = cliente.post("/api/backups").json()["nome"]
    destino = tmp_path / "ocupado"
    destino.mkdir()
    (destino / "algo.txt").write_text("x")
    with pytest.raises(ErroEpisteme):
        backup.restaurar_backup(cfg.pasta_backups / nome, destino)
    assert (destino / "algo.txt").exists()


def test_restauracao_detecta_original_adulterado(cliente, cfg, pdf, tmp_path):
    _popular(cliente, pdf)
    nome = cliente.post("/api/backups").json()["nome"]
    origem = cfg.pasta_backups / nome
    adulterado = tmp_path / "adulterado.zip"
    with zipfile.ZipFile(origem) as zin, zipfile.ZipFile(adulterado, "w") as zout:
        for item in zin.infolist():
            dados = zin.read(item)
            if item.filename.startswith("originais/"):
                dados = dados.replace(b"Tj", b"TJ", 1)
            zout.writestr(item, dados)
    destino = tmp_path / "rest"
    with pytest.raises(ErroEpisteme, match="hash divergente"):
        backup.restaurar_backup(adulterado, destino)
    assert not destino.exists(), "restauração falha não deve deixar pasta parcial"


def test_restauracao_recusa_caminho_malicioso(cliente, cfg, pdf, tmp_path):
    _popular(cliente, pdf)
    nome = cliente.post("/api/backups").json()["nome"]
    malicioso = tmp_path / "malicioso.zip"
    with zipfile.ZipFile(cfg.pasta_backups / nome) as zin, zipfile.ZipFile(malicioso, "w") as zout:
        for item in zin.infolist():
            zout.writestr(item, zin.read(item))
        zout.writestr("../../fora.txt", "x")
    with pytest.raises(ErroEpisteme, match="não permitido"):
        backup.restaurar_backup(malicioso, tmp_path / "rest")
    assert not (tmp_path / "fora.txt").exists()


def test_zip_invalido(tmp_path):
    lixo = tmp_path / "x.zip"
    lixo.write_bytes(b"nao e zip")
    with pytest.raises(ErroEpisteme):
        backup.restaurar_backup(lixo, tmp_path / "d")


def test_backup_detecta_original_alterado_no_disco(cliente, cfg, pdf):
    import os
    import stat

    _popular(cliente, pdf)
    arq = next(cfg.pasta_originais.rglob("*.pdf"))
    os.chmod(arq, stat.S_IWUSR | stat.S_IRUSR)
    arq.write_bytes(arq.read_bytes() + b"\n%alterado")
    r = cliente.post("/api/backups")
    assert r.status_code == 400
    assert "alterado" in r.json()["detalhe"]
    assert backup.listar_backups(cfg) == []


def test_api_restaurar_e_ativar(cliente, cfg, pdf):
    _popular(cliente, pdf)
    nome = cliente.post("/api/backups").json()["nome"]
    assert [b["nome"] for b in cliente.get("/api/backups").json()] == [nome]
    rel = cliente.post("/api/backups/restaurar", json={"nome_backup": nome}).json()
    assert rel["contagens_conferem"] is True
    r = cliente.post("/api/backups/ativar", json={"pasta": rel["destino"]})
    assert r.status_code == 200 and r.json()["reinicio_necessario"] is True
    conf = json.loads((cfg.raiz / "configuracao.json").read_text(encoding="utf-8"))
    assert conf["pasta_dados"] == rel["destino"]
    # não é possível ativar pasta arbitrária
    assert cliente.post("/api/backups/ativar", json={"pasta": str(cfg.pasta_dados)}).status_code == 400


def test_nome_de_backup_invalido(cliente):
    assert cliente.post("/api/backups/restaurar", json={"nome_backup": "../episteme.db"}).status_code == 400
    assert cliente.get("/api/backups/..%2Fepisteme.db").status_code in (400, 404)
