"""Atualização 0.2.0 → 0.2.1: backup automático, migração 0002 → 0003 sem perda de dados e
reprocessamento seguro do texto (o texto antigo continua pesquisável até ser substituído)."""

from __future__ import annotations

import hashlib
import json
import sqlite3

from conftest import Estado, _cliente, indexar
from pdf_sintetico import gerar_pdf

from episteme import principal
from episteme.banco import criar_engine, integridade_ok, migrar, revisao_atual
from episteme.config import carregar
from episteme.servicos import backup
from episteme.servicos.armazenamento import caminho_original, caminho_relativo_esperado

AGORA = "2026-12-17 10:00:00.000000"
TABELAS_PRESERVADAS = (
    "projeto", "nota_projeto", "documento", "arquivo_original", "metadado_documento", "projeto_documento",
    "metadado_sugerido", "colecao", "colecao_documento", "etiqueta", "etiqueta_documento",
    "destaque", "anotacao", "estado_leitura",
)


def _base_v020(cfg) -> str:
    """Pasta de dados no formato da 0.2.0 (esquema 0002), gravada nas colunas que a 0.2.0 usava.
    As páginas têm o texto como a 0.2.0 o gravava (com a marca U+FFFE do PDFium)."""
    cfg.garantir_pastas()
    migrar(cfg.banco, "0002")
    conteudo = gerar_pdf([["Programa de avalia-", "ção psicológica"], ["Saúde mental policial"]])
    sha = hashlib.sha256(conteudo).hexdigest()
    destino = caminho_original(cfg, sha)
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_bytes(conteudo)
    destino.chmod(0o444)
    con = sqlite3.connect(cfg.banco)
    with con:
        x = con.execute
        x("INSERT INTO projeto (id, titulo, tipo, descricao, arquivado, criado_em, atualizado_em, nome_curto) "
          "VALUES ('proj-1', 'Dissertação sintética', 'mestrado_profissional', NULL, 0, ?, ?, 'PAAPM')", (AGORA, AGORA))
        x("INSERT INTO nota_projeto VALUES ('nota-1', 'proj-1', 'Nota', 'Corpo', ?, ?)", (AGORA, AGORA))
        x("INSERT INTO arquivo_original VALUES (?, ?, 'application/pdf', 'artigo.pdf', ?, 2, ?)",
          (sha, len(conteudo), caminho_relativo_esperado(sha), AGORA))
        x("INSERT INTO documento (id, arquivo_sha256, criado_em) VALUES ('doc-1', ?, ?)", (sha, AGORA))
        x("INSERT INTO metadado_documento (id, documento_id, versao, origem, editado_em, titulo, autores, ano, doi) "
          "VALUES ('m1', 'doc-1', 1, 'manual', ?, 'Título aprovado', ?, '2020', '10.1234/abc')", (AGORA, json.dumps(["Silva, Ana"])))
        x("INSERT INTO projeto_documento VALUES ('proj-1', 'doc-1', ?)", (AGORA,))
        for n, texto in ((1, "Programa de avalia\ufffeção psicológica"), (2, "Saúde mental policial")):
            x("INSERT INTO pagina (documento_id, arquivo_sha256, numero, rotulo, texto, origem, estado, num_caracteres, extrator, extraido_em) "
              "VALUES ('doc-1', ?, ?, NULL, ?, 'camada_texto', ?, ?, 'pypdfium2 5.15.2', ?)",
              (sha, n, texto, "problema" if n == 1 else "ok", len(texto), AGORA))
        x("INSERT INTO indexacao VALUES ('doc-1', ?, 'concluido', 2, 2, 0, 1, NULL, 'pypdfium2 5.15.2', ?)", (sha, AGORA))
        x("INSERT INTO metadado_sugerido VALUES ('s1', 'doc-1', 'titulo', '\"Título aprovado\"', 'info_pdf', NULL, 'aceita', ?, ?)", (AGORA, AGORA))
        x("INSERT INTO metadado_sugerido VALUES ('s2', 'doc-1', 'idioma', '\"en\"', 'heuristica_idioma', NULL, 'rejeitada', ?, ?)", (AGORA, AGORA))
        x("INSERT INTO colecao VALUES ('c1', 'Revisão', ?)", (AGORA,))
        x("INSERT INTO colecao_documento VALUES ('c1', 'doc-1')")
        x("INSERT INTO etiqueta VALUES ('e1', 'estresse', 'azul', ?)", (AGORA,))
        x("INSERT INTO etiqueta_documento VALUES ('e1', 'doc-1')")
        x("INSERT INTO destaque VALUES ('h1', 'proj-1', 'doc-1', ?, 1, 'verde', 'avaliação', ?, ?)",
          (sha, json.dumps([[0.1, 0.1, 0.3, 0.02]]), AGORA))
        x("INSERT INTO anotacao VALUES ('a1', 'proj-1', 'doc-1', 'h1', 1, 'Anotação do pesquisador', ?, ?)", (AGORA, AGORA))
        x("INSERT INTO estado_leitura VALUES ('doc-1', 2, '1.5', ?)", (AGORA,))
    con.close()
    return sha


def _conteudo(cfg) -> dict:
    con = sqlite3.connect(cfg.banco)
    try:
        saida = {}
        for t in TABELAS_PRESERVADAS:
            cols = [r[1] for r in con.execute(f"PRAGMA table_info({t})")]
            saida[t] = (cols, con.execute(f"SELECT * FROM {t} ORDER BY 1").fetchall())
        return saida
    finally:
        con.close()


def _mesmas_colunas(antes: dict, depois: dict) -> None:
    for t, (cols, linhas) in antes.items():
        cols_d, linhas_d = depois[t]
        idx = [cols_d.index(c) for c in cols]
        assert [tuple(ln[i] for i in idx) for ln in linhas_d] == linhas, t


def test_atualizacao_020_para_021_preserva_tudo_e_reprocessa_texto(raiz):
    cfg = carregar(raiz)
    sha = _base_v020(cfg)
    antes = _conteudo(cfg)
    pref = cfg.arquivo.read_text(encoding="utf-8") if cfg.arquivo.exists() else None

    resumo = principal.preparar(cfg)
    assert resumo["revisao_anterior"] == "0002" and resumo["backup_automatico"]
    manifesto = backup.ler_manifesto(cfg.pasta_backups / resumo["backup_automatico"])
    assert manifesto["revisao_esquema"] == "0002" and manifesto["contagens"]["destaques"] == 1
    eng = criar_engine(cfg.banco)
    try:
        assert revisao_atual(eng) == "0008"
    finally:
        eng.dispose()
    assert integridade_ok(cfg.banco)[0]
    _mesmas_colunas(antes, _conteudo(cfg))  # nada mudou nas colunas existentes
    if pref is not None:
        assert cfg.arquivo.read_text(encoding="utf-8") == pref
    con = sqlite3.connect(cfg.banco)
    try:
        estado, msg = con.execute("SELECT estado, mensagem FROM indexacao").fetchone()
        assert estado == "pendente" and "continua pesquisável" in msg
        # o texto antigo continua no índice até ser substituído
        assert con.execute("SELECT count(*) FROM pagina_fts WHERE pagina_fts MATCH 'policial'").fetchone()[0] == 1
    finally:
        con.close()

    c = _cliente(cfg, Estado())
    app = c.app
    with c:
        assert indexar(c) == 1
        p1 = c.get("/api/documentos/doc-1/paginas/1").json()
        assert "avaliação psicológica" in p1["texto"].replace("\n", " ")
        assert "\ufffe" in p1["texto_extraido"] and p1["normalizacao"] == "n1" and p1["estado"] == "ok"
        r = c.post("/api/busca", json={"consulta": "avaliação", "escopo": "biblioteca"}).json()
        assert [x["pagina"] for x in r["resultados"]] == [1]
        d = c.get("/api/documentos/doc-1/destaques?projeto_id=proj-1").json()
        assert [(h["id"], h["pagina"], h["trecho"], h["cor"]) for h in d] == [("h1", 1, "avaliação", "verde")]
        assert c.get("/api/documentos/doc-1/leitura").json()["pagina"] == 2
    app.state.engine.dispose()
    depois = _conteudo(cfg)
    for t in TABELAS_PRESERVADAS:
        if t != "documento":
            _mesmas_colunas({t: antes[t]}, depois)
    assert caminho_original(cfg, sha).exists()
    assert hashlib.sha256(caminho_original(cfg, sha).read_bytes()).hexdigest() == sha


def test_backup_automatico_da_020_restaura_e_confere(raiz, tmp_path):
    cfg = carregar(raiz)
    _base_v020(cfg)
    resumo = principal.preparar(cfg)
    destino = tmp_path / "restaurado"
    rel = backup.restaurar_backup(cfg.pasta_backups / resumo["backup_automatico"], destino)
    assert rel["contagens_conferem"] is True
    assert rel["revisao_esquema_do_backup"] == "0002"
