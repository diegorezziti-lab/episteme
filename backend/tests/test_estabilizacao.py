"""Estabilização da fundação (PROMPT 003, itens TEC-001 a TEC-004).

Cada teste tenta reproduzir uma hipótese de falha levantada na inspeção estática.
O resultado de cada um antes e depois da correção está em docs/ESTABILIZACAO_TEC.md.
"""

from __future__ import annotations

import hashlib
import io
import json
import os
import stat
import threading
import zipfile
from pathlib import Path

import pytest

from conftest import importar
from episteme.banco import criar_engine, fabrica_sessoes
from episteme.servicos import armazenamento, backup
from episteme.servicos.erros import ErroEpisteme


# ---------------------------------------------------------------- TEC-001
class FluxoSincronizado(io.BytesIO):
    """Faz as duas importações chegarem juntas ao ponto de gravação no banco."""

    def __init__(self, dados: bytes, barreira: threading.Barrier):
        super().__init__(dados)
        self.barreira = barreira

    def read(self, n=-1):
        bloco = super().read(n)
        if not bloco:
            try:
                self.barreira.wait(timeout=5)
            except threading.BrokenBarrierError:
                pass
        return bloco


def test_tec001_importacoes_simultaneas_do_mesmo_arquivo(cfg, pdf):
    conteudo = pdf("simultâneo", paginas=2)
    sha = hashlib.sha256(conteudo).hexdigest()
    engine = criar_engine(cfg.banco)
    Sessoes = fabrica_sessoes(engine)
    barreira = threading.Barrier(2)
    resultados, erros = [], []

    def trabalhar():
        with Sessoes() as s:
            try:
                resultados.append(
                    armazenamento.importar_pdf(cfg, s, "a.pdf", FluxoSincronizado(conteudo, barreira))
                )
            except Exception as exc:  # noqa: BLE001
                erros.append(exc)

    for _ in range(5):  # repete para aumentar a chance de colisão
        ts = [threading.Thread(target=trabalhar) for _ in range(2)]
        [t.start() for t in ts]
        [t.join() for t in ts]
    engine.dispose()

    assert erros == [], f"exceções: {erros!r}"
    estados = sorted(r.status for r in resultados)
    assert estados.count("importado") == 1
    assert all(r.status in ("importado", "duplicado") for r in resultados)
    ids = {r.documento_id for r in resultados}
    assert len(ids) == 1
    original = cfg.pasta_originais / sha[:2] / f"{sha}.pdf"
    assert original.exists(), "o original do documento registrado não pode ser apagado"
    assert original.read_bytes() == conteudo


# ---------------------------------------------------------------- TEC-002
def test_tec002_falha_na_remocao_fisica_nao_quebra_a_exclusao(cliente, cfg, pdf, monkeypatch):
    conteudo = pdf("x")
    did = importar(cliente, "a.pdf", conteudo)["documento_id"]
    sha = hashlib.sha256(conteudo).hexdigest()
    original = cfg.pasta_originais / sha[:2] / f"{sha}.pdf"

    real_unlink = Path.unlink

    def unlink_bloqueado(self, *a, **k):
        if self == original:
            raise PermissionError("arquivo em uso por outro processo (simulado)")
        return real_unlink(self, *a, **k)

    monkeypatch.setattr(Path, "unlink", unlink_bloqueado)
    r = cliente.delete(f"/api/documentos/{did}")
    assert r.status_code == 200, r.text
    assert cliente.get(f"/api/documentos/{did}").status_code == 404
    monkeypatch.setattr(Path, "unlink", real_unlink)

    # O arquivo ficou órfão; a próxima limpeza o remove e reimportar continua funcionando.
    assert original.exists()
    removidos = armazenamento.limpar_orfaos(cfg, criar_engine(cfg.banco))
    assert removidos == 1
    assert not original.exists()
    assert importar(cliente, "a.pdf", conteudo)["status"] == "importado"


def test_tec002_limpeza_nao_remove_originais_registrados(cliente, cfg, pdf):
    importar(cliente, "a.pdf", pdf("mantido"))
    estranho = cfg.pasta_originais / "zz" / "nao-e-hash.txt"
    estranho.parent.mkdir(parents=True, exist_ok=True)
    estranho.write_text("x")
    assert armazenamento.limpar_orfaos(cfg, criar_engine(cfg.banco)) == 0
    assert len(list(cfg.pasta_originais.rglob("*.pdf"))) == 1
    assert estranho.exists(), "arquivos que não seguem o padrão de nome não são tocados"


# ---------------------------------------------------------------- TEC-003
def _backup_valido(cliente, cfg, pdf) -> Path:
    importar(cliente, "a.pdf", pdf("conteúdo"))
    return cfg.pasta_backups / cliente.post("/api/backups").json()["nome"]


def _reescrever(origem: Path, destino: Path, alterar_manifesto=None, extras=None, banco=None):
    with zipfile.ZipFile(origem) as zin, zipfile.ZipFile(destino, "w") as zout:
        man = json.loads(zin.read("manifesto.json"))
        if alterar_manifesto:
            alterar_manifesto(man)
        for item in zin.infolist():
            if item.filename == "manifesto.json":
                continue
            dados = zin.read(item)
            if banco and item.filename == "banco/episteme.db":
                dados = banco
            zout.writestr(item, dados)
        for nome, dados in (extras or {}).items():
            zout.writestr(nome, dados)
        zout.writestr("manifesto.json", json.dumps(man))


def test_tec003_manifesto_com_caminho_externo_nao_altera_arquivos_fora(cliente, cfg, pdf, tmp_path):
    origem = _backup_valido(cliente, cfg, pdf)
    vitima = tmp_path / "vitima.txt"
    vitima.write_text("não deve ser alterado")
    os.chmod(vitima, stat.S_IREAD | stat.S_IWRITE)
    rel = os.path.relpath(vitima, tmp_path / "rest").replace(os.sep, "/")
    malicioso = tmp_path / "m.zip"

    def alterar(man):
        man["arquivos"].append(
            {"caminho": "originais/" + rel, "sha256": hashlib.sha256(vitima.read_bytes()).hexdigest(), "tamanho": 1}
        )

    _reescrever(origem, malicioso, alterar)
    with pytest.raises(ErroEpisteme):
        backup.restaurar_backup(malicioso, tmp_path / "rest")
    assert os.access(vitima, os.W_OK), "arquivo fora da pasta de restauração teve permissões alteradas"


def test_tec003_manifesto_lista_arquivo_ausente_do_zip(cliente, cfg, pdf, tmp_path):
    origem = _backup_valido(cliente, cfg, pdf)
    m = tmp_path / "m.zip"
    _reescrever(origem, m, lambda man: man["arquivos"].append(
        {"caminho": "originais/ab/" + "a" * 64 + ".pdf", "sha256": "a" * 64, "tamanho": 1}))
    with pytest.raises(ErroEpisteme):
        backup.restaurar_backup(m, tmp_path / "rest")


def test_tec003_banco_com_caminho_relativo_malicioso_e_recusado(cliente, cfg, pdf, tmp_path):
    """Um banco adulterado dentro do backup não pode apontar originais para fora da pasta de dados."""
    import sqlite3

    origem = _backup_valido(cliente, cfg, pdf)
    with zipfile.ZipFile(origem) as z:
        dados = z.read("banco/episteme.db")
    copia = tmp_path / "x.db"
    copia.write_bytes(dados)
    conn = sqlite3.connect(copia)
    conn.execute("UPDATE arquivo_original SET caminho_relativo = '../../../segredo.pdf'")
    conn.commit()
    conn.close()
    m = tmp_path / "m.zip"
    novo = copia.read_bytes()

    def alterar(man):
        for a in man["arquivos"]:
            if a["caminho"] == "banco/episteme.db":
                a["sha256"] = hashlib.sha256(novo).hexdigest()

    _reescrever(origem, m, alterar, banco=novo)
    with pytest.raises(ErroEpisteme):
        backup.restaurar_backup(m, tmp_path / "rest")


def test_tec003_servidor_nao_segue_caminho_relativo_adulterado(cliente, cfg, pdf, tmp_path):
    import sqlite3

    did = importar(cliente, "a.pdf", pdf("x"))["documento_id"]
    segredo = cfg.pasta_dados.parent / "segredo.pdf"
    segredo.write_bytes(b"%PDF-1.4 segredo")
    conn = sqlite3.connect(cfg.banco)
    conn.execute("UPDATE arquivo_original SET caminho_relativo = '../segredo.pdf'")
    conn.commit()
    conn.close()
    r = cliente.get(f"/api/documentos/{did}/arquivo")
    assert b"segredo" not in r.content


# ---------------------------------------------------------------- TEC-004
def test_tec004_backups_simultaneos(cliente, cfg, pdf):
    importar(cliente, "a.pdf", pdf("um"))
    importar(cliente, "b.pdf", pdf("dois", paginas=3))
    resultados, erros = [], []
    barreira = threading.Barrier(4)

    def fazer():
        try:
            barreira.wait(timeout=5)
            resultados.append(backup.criar_backup(cfg))
        except Exception as exc:  # noqa: BLE001
            erros.append(exc)

    ts = [threading.Thread(target=fazer) for _ in range(4)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert erros == [], f"exceções: {erros!r}"
    assert len({p.name for p in resultados}) == 4, "backups simultâneos sobrescreveram uns aos outros"
    for p in resultados:
        man = backup.ler_manifesto(p)
        with zipfile.ZipFile(p) as z:
            assert z.testzip() is None
            assert {a["caminho"] for a in man["arquivos"]} | {"manifesto.json"} == set(z.namelist())
    assert list(cfg.pasta_temporaria.iterdir()) == []
    assert not list(cfg.pasta_backups.glob("*.parcial"))
