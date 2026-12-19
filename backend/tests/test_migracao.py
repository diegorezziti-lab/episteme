"""Atualização 0.1.0 → 0.2.0: backup automático, migração 0001 → 0002 sem perda de dados,
indexação posterior dos PDFs existentes e backup/restauração depois da migração."""

from __future__ import annotations

import hashlib
import json
import sqlite3
import zipfile

import pytest
from conftest import indexar
from pdf_sintetico import gerar_pdf

from episteme import principal
from episteme.banco import criar_engine, integridade_ok, migrar, revisao_atual
from episteme.config import carregar
from episteme.servicos import backup
from episteme.servicos.armazenamento import caminho_original, caminho_relativo_esperado

AGORA = "2026-12-16 10:00:00.000000"


def _base_v010(cfg) -> dict:
    """Cria uma pasta de dados no formato da 0.1.0 (esquema 0001) com dados sintéticos,
    gravados exatamente nas tabelas e colunas que a 0.1.0 usava."""
    cfg.garantir_pastas()
    migrar(cfg.banco, "0001")
    docs = {}
    for nome, linhas in {"artigo.pdf": [["Saúde mental policial"], ["Atenção psicológica"]], "livro.pdf": [["Capítulo único"]]}.items():
        conteudo = gerar_pdf(linhas)
        sha = hashlib.sha256(conteudo).hexdigest()
        destino = caminho_original(cfg, sha)
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_bytes(conteudo)
        destino.chmod(0o444)
        docs[nome] = {"sha": sha, "id": f"doc-{nome[:5]}", "paginas": len(linhas)}
    con = sqlite3.connect(cfg.banco)
    with con:
        con.execute(
            "INSERT INTO projeto (id, titulo, tipo, descricao, arquivado, criado_em, atualizado_em) "
            "VALUES ('proj-1', 'Dissertação sintética', 'mestrado_profissional', 'desc', 0, ?, ?)",
            (AGORA, AGORA),
        )
        con.execute(
            "INSERT INTO nota_projeto (id, projeto_id, titulo, corpo, criado_em, atualizado_em) "
            "VALUES ('nota-1', 'proj-1', 'Nota', 'Corpo com acentuação: ção', ?, ?)",
            (AGORA, AGORA),
        )
        for nome, d in docs.items():
            con.execute(
                "INSERT INTO arquivo_original (sha256, tamanho, tipo_mime, nome_original, caminho_relativo, num_paginas, importado_em) "
                "VALUES (?, ?, 'application/pdf', ?, ?, ?, ?)",
                (d["sha"], caminho_original(cfg, d["sha"]).stat().st_size, nome, caminho_relativo_esperado(d["sha"]), d["paginas"], AGORA),
            )
            con.execute("INSERT INTO documento (id, arquivo_sha256, criado_em) VALUES (?, ?, ?)", (d["id"], d["sha"], AGORA))
        a = docs["artigo.pdf"]["id"]
        for v, titulo in ((1, "Título v1"), (2, "Título v2 corrigido")):
            con.execute(
                "INSERT INTO metadado_documento (id, documento_id, versao, origem, editado_em, titulo, autores, ano) "
                "VALUES (?, ?, ?, 'manual', ?, ?, ?, '2020')",
                (f"m{v}", a, v, AGORA, titulo, json.dumps(["Silva, Ana"])),
            )
        con.execute("INSERT INTO projeto_documento (projeto_id, documento_id, adicionado_em) VALUES ('proj-1', ?, ?)", (a, AGORA))
    con.close()
    return docs


COLUNAS_V010: dict[str, list[str]] = {}


def _instantaneo(cfg) -> dict:
    """Conteúdo das tabelas da v0.1.0, apenas nas colunas que já existiam nela (as revisões
    seguintes acrescentam colunas novas, vazias)."""
    con = sqlite3.connect(cfg.banco)
    try:
        saida = {}
        for t in ("projeto_documento", "metadado_documento", "arquivo_original", "documento", "nota_projeto", "projeto"):
            cols = [r[1] for r in con.execute(f"PRAGMA table_info({t})")]
            COLUNAS_V010.setdefault(t, cols)
            lista = ", ".join(c for c in COLUNAS_V010[t] if c != "nome_curto")
            saida[t] = con.execute(f"SELECT {lista} FROM {t} ORDER BY 1, 2").fetchall()
        return saida
    finally:
        con.close()


@pytest.fixture
def cfg010(raiz):
    c = carregar(raiz)
    docs = _base_v010(c)
    return c, docs


def test_atualizacao_faz_backup_migra_e_preserva_tudo(cfg010, estado):
    cfg, docs = cfg010
    antes = _instantaneo(cfg)
    hashes_antes = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in cfg.pasta_originais.glob("*/*.pdf")}

    resumo = principal.preparar(cfg)

    assert resumo["revisao_anterior"] == "0001"
    assert resumo["backup_automatico"] is not None
    # backup automático contém o banco ANTERIOR (revisão 0001) e os originais
    zip_backup = cfg.pasta_backups / resumo["backup_automatico"]
    manifesto = backup.ler_manifesto(zip_backup)
    assert manifesto["revisao_esquema"] == "0001"
    assert manifesto["contagens"]["documentos"] == 2 and "paginas_indexadas" not in manifesto["contagens"]
    # migração concluída sem perda
    eng = criar_engine(cfg.banco)
    try:
        assert revisao_atual(eng) == "0007"
    finally:
        eng.dispose()
    assert integridade_ok(cfg.banco) == (True, "ok")
    assert _instantaneo(cfg) == antes
    hashes_depois = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in cfg.pasta_originais.glob("*/*.pdf")}
    assert hashes_depois == hashes_antes
    assert all(nome == f"{h}.pdf" for nome, h in hashes_depois.items())  # nome = hash do conteúdo
    # nova execução não repete o backup (nada a migrar)
    assert principal.preparar(cfg)["backup_automatico"] is None


def test_documentos_existentes_sao_indexados_depois_da_migracao(cfg010, estado):
    from conftest import _cliente

    cfg, docs = cfg010
    principal.preparar(cfg)
    c = _cliente(cfg, estado)
    try:
        lista = {d["id"]: d for d in c.get("/api/documentos").json()}
        assert {d["indexacao"]["estado"] for d in lista.values()} == {"pendente"}
        # metadados, histórico e vínculos visíveis pela API nova
        art = lista[docs["artigo.pdf"]["id"]]
        assert art["metadados"]["titulo"] == "Título v2 corrigido" and art["metadados"]["versao"] == 2
        assert art["projetos"] == ["proj-1"]
        assert len(c.get(f"/api/documentos/{art['id']}/metadados/versoes").json()) == 2
        assert c.get("/api/projetos/proj-1/notas").json()[0]["corpo"] == "Corpo com acentuação: ção"
        assert indexar(c) == 2
        r = c.post("/api/busca", json={"consulta": "psicológica"}).json()
        assert [(x["documento_id"], x["pagina"]) for x in r["resultados"]] == [(docs["artigo.pdf"]["id"], 2)]
    finally:
        c.close()
        c.app.state.engine.dispose()


def test_backup_antigo_restaurado_e_migrado(cfg010, tmp_path):
    """Um backup feito pela 0.1.0 continua restaurável e é migrado ao ser ativado."""
    cfg, _ = cfg010
    zip_010 = backup.criar_backup(cfg)  # banco ainda na revisão 0001
    principal.preparar(cfg)
    destino = tmp_path / "restaurada"
    rel = backup.restaurar_backup(zip_010, destino)
    assert rel["contagens_conferem"] is True
    assert rel["revisao_esquema_do_backup"] == "0001"
    migrar(destino / "episteme.db")
    eng = criar_engine(destino / "episteme.db")
    try:
        assert revisao_atual(eng) == "0007"
    finally:
        eng.dispose()
    con = sqlite3.connect(destino / "episteme.db")
    try:
        assert con.execute("SELECT count(*) FROM indexacao WHERE estado = 'pendente'").fetchone()[0] == 2
    finally:
        con.close()


def test_backup_e_restauracao_depois_da_migracao(cfg010, tmp_path, estado):
    from conftest import _cliente

    cfg, docs = cfg010
    principal.preparar(cfg)
    c = _cliente(cfg, estado)
    try:
        indexar(c)
        did = docs["artigo.pdf"]["id"]
        col = c.post("/api/colecoes", json={"nome": "Coleção X"}).json()["id"]
        c.put(f"/api/colecoes/{col}/documentos/{did}")
        c.post(
            f"/api/documentos/{did}/destaques",
            json={"projeto_id": "proj-1", "pagina": 1, "trecho": "Saúde", "retangulos": [[0.1, 0.1, 0.2, 0.02]]},
        )
        c.post(f"/api/documentos/{did}/anotacoes", json={"projeto_id": "proj-1", "pagina": 1, "texto": "anotação"})
        nome = c.post("/api/backups").json()["nome"]
    finally:
        c.close()
        c.app.state.engine.dispose()
    zip_b = cfg.pasta_backups / nome
    manifesto = backup.ler_manifesto(zip_b)
    assert manifesto["revisao_esquema"] == "0007"
    assert manifesto["contagens"]["paginas_indexadas"] == 3
    assert manifesto["contagens"]["destaques"] == 1 and manifesto["contagens"]["anotacoes"] == 1
    with zipfile.ZipFile(zip_b) as z:
        assert sum(1 for n in z.namelist() if n.startswith("originais/")) == 2
    destino = tmp_path / "rest2"
    rel = backup.restaurar_backup(zip_b, destino)
    assert rel["contagens_conferem"] is True
    con = sqlite3.connect(destino / "episteme.db")
    try:
        # o índice FTS5 restaurado responde
        n = con.execute("SELECT count(*) FROM pagina_fts WHERE pagina_fts MATCH '\"saude\"'").fetchone()[0]
        assert n == 1
    finally:
        con.close()


def test_falha_na_migracao_preserva_backup_e_dados(cfg010, monkeypatch):
    """Se a migração falhar, o backup automático já existe e o banco continua na revisão 0001."""
    cfg, _ = cfg010

    def falha(*_a, **_k):
        raise RuntimeError("falha simulada na migração")

    monkeypatch.setattr("episteme.banco.migrar", falha)
    with pytest.raises(RuntimeError):
        principal.preparar(cfg)
    assert len(list(cfg.pasta_backups.glob("episteme-backup-*.zip"))) == 1
    eng = criar_engine(cfg.banco)
    try:
        assert revisao_atual(eng) == "0001"
    finally:
        eng.dispose()


def test_downgrade_e_upgrade_da_revisao_0002(cfg):
    """A revisão 0002 pode ser desfeita (recuperação técnica) sem afetar dados da 0001."""
    from alembic import command

    from episteme.banco import _alembic_cfg

    command.downgrade(_alembic_cfg(cfg.banco), "0001")
    con = sqlite3.connect(cfg.banco)
    try:
        tabelas = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    finally:
        con.close()
    assert "pagina" not in tabelas and "pagina_fts" not in tabelas and "projeto" in tabelas
    migrar(cfg.banco)
    assert integridade_ok(cfg.banco) == (True, "ok")
