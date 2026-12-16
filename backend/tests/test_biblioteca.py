"""Biblioteca: importação de PDF, hash, deduplicação, metadados, exclusão."""

import hashlib
import os
import stat

from conftest import importar


def test_importar_preserva_original_byte_a_byte(cliente, cfg, pdf):
    conteudo = pdf("Avaliação psicológica", paginas=3)
    r = importar(cliente, "artigo público.pdf", conteudo)
    assert r["status"] == "importado"
    assert r["num_paginas"] == 3
    doc = cliente.get(f"/api/documentos/{r['documento_id']}").json()
    sha = hashlib.sha256(conteudo).hexdigest()
    assert doc["sha256"] == sha
    assert doc["nome_original"] == "artigo público.pdf"
    caminho = cfg.pasta_originais / sha[:2] / f"{sha}.pdf"
    assert caminho.read_bytes() == conteudo
    assert not (os.stat(caminho).st_mode & stat.S_IWUSR), "original deve ficar somente leitura"
    # o arquivo servido ao visualizador é idêntico ao original
    servido = cliente.get(f"/api/documentos/{r['documento_id']}/arquivo")
    assert servido.status_code == 200
    assert servido.headers["content-type"] == "application/pdf"
    assert servido.content == conteudo


def test_duplicata_nao_cria_copia_fisica(cliente, cfg, pdf):
    conteudo = pdf("mesmo conteúdo")
    a = importar(cliente, "a.pdf", conteudo)
    b = importar(cliente, "copia-renomeada.pdf", conteudo)
    assert b["status"] == "duplicado"
    assert b["documento_id"] == a["documento_id"]
    arquivos = [p for p in cfg.pasta_originais.rglob("*.pdf")]
    assert len(arquivos) == 1
    assert len(cliente.get("/api/documentos").json()) == 1


def test_duplicata_vincula_ao_projeto(cliente, pdf):
    p = cliente.post("/api/projetos", json={"titulo": "P"}).json()
    conteudo = pdf("x")
    importar(cliente, "a.pdf", conteudo)
    b = importar(cliente, "a.pdf", conteudo, p["id"])
    assert b["status"] == "duplicado"
    assert [d["id"] for d in cliente.get(f"/api/documentos?projeto_id={p['id']}").json()] == [b["documento_id"]]


def test_importacao_multipla(cliente, pdf):
    r = cliente.post(
        "/api/documentos/importar",
        files=[
            ("arquivos", ("um.pdf", pdf("um"), "application/pdf")),
            ("arquivos", ("dois.pdf", pdf("dois"), "application/pdf")),
            ("arquivos", ("falso.pdf", b"isto nao e pdf", "application/pdf")),
        ],
    )
    st = [x["status"] for x in r.json()["resultados"]]
    assert st == ["importado", "importado", "erro"]
    assert len(cliente.get("/api/documentos").json()) == 2


def test_arquivo_nao_pdf_renomeado(cliente, cfg):
    r = importar(cliente, "planilha.pdf", b"PK\x03\x04 conteudo de zip")
    assert r["status"] == "erro"
    assert "não é um PDF" in r["mensagem"]
    assert list(cfg.pasta_originais.rglob("*.pdf")) == []
    assert list(cfg.pasta_temporaria.iterdir()) == []


def test_pdf_corrompido(cliente, cfg, pdf):
    corrompido = pdf("x")[:60]  # assinatura válida, estrutura truncada
    r = importar(cliente, "corrompido.pdf", corrompido)
    assert r["status"] == "erro"
    assert cliente.get("/api/documentos").json() == []
    assert list(cfg.pasta_originais.rglob("*.pdf")) == []


def test_arquivo_vazio(cliente):
    assert importar(cliente, "vazio.pdf", b"")["status"] == "erro"


def test_nome_com_caminho_e_controle_e_saneado(cliente, pdf):
    r = importar(cliente, "..\\..\\Windows\\system.pdf", pdf("n"))
    doc = cliente.get(f"/api/documentos/{r['documento_id']}").json()
    assert doc["nome_original"] == "system.pdf"
    from episteme.servicos.armazenamento import nome_seguro

    assert nome_seguro("../a/b\\sys\x00te\u202em.pdf") == "system.pdf"
    assert nome_seguro("") == "documento.pdf"


def test_metadados_ausentes_ficam_em_branco(cliente, pdf):
    r = importar(cliente, "a.pdf", pdf("x"))
    m = cliente.get(f"/api/documentos/{r['documento_id']}").json()["metadados"]
    from episteme.modelos import CAMPOS_METADADO

    assert all(m[c] is None for c in CAMPOS_METADADO)


def test_metadados_editaveis_versionados_e_persistentes(cliente, novo_cliente, pdf):
    did = importar(cliente, "a.pdf", pdf("x"))["documento_id"]
    r = cliente.put(
        f"/api/documentos/{did}/metadados",
        json={"titulo": "Saúde mental policial", "autores": ["Silva, Ana", "  "], "ano": "2024", "doi": "  "},
    )
    assert r.status_code == 200
    m = r.json()["metadados"]
    assert m["autores"] == ["Silva, Ana"]
    assert m["doi"] is None and m["isbn"] is None
    assert m["versao"] == 1
    cliente.put(f"/api/documentos/{did}/metadados", json={"titulo": "Saúde mental policial", "ano": "2025"})
    # gravar o mesmo conteúdo não cria versão nova
    cliente.put(f"/api/documentos/{did}/metadados", json={"titulo": "Saúde mental policial", "ano": "2025"})
    depois = novo_cliente()
    versoes = depois.get(f"/api/documentos/{did}/metadados/versoes").json()
    assert [v["versao"] for v in versoes] == [2, 1]
    atual = depois.get(f"/api/documentos/{did}").json()["metadados"]
    assert atual["ano"] == "2025" and atual["autores"] is None


def test_tipo_documento_invalido(cliente, pdf):
    did = importar(cliente, "a.pdf", pdf("x"))["documento_id"]
    assert cliente.put(f"/api/documentos/{did}/metadados", json={"tipo_documento": "x"}).status_code == 422


def test_exclusao_com_vinculo_exige_confirmacao_e_remove_original(cliente, cfg, pdf):
    p = cliente.post("/api/projetos", json={"titulo": "P"}).json()
    conteudo = pdf("x")
    did = importar(cliente, "a.pdf", conteudo, p["id"])["documento_id"]
    cliente.put(f"/api/documentos/{did}/metadados", json={"titulo": "T"})
    assert cliente.delete(f"/api/documentos/{did}").status_code == 409
    assert list(cfg.pasta_originais.rglob("*.pdf")), "nada deve ser apagado sem confirmação"
    assert cliente.delete(f"/api/documentos/{did}?confirmar=true").status_code == 200
    assert cliente.get(f"/api/documentos/{did}").status_code == 404
    assert list(cfg.pasta_originais.rglob("*.pdf")) == []
    assert cliente.get(f"/api/projetos/{p['id']}").json()["num_documentos"] == 0
    # reimportar após exclusão funciona normalmente
    assert importar(cliente, "a.pdf", conteudo)["status"] == "importado"


def test_exclusao_sem_vinculo_nao_pede_confirmacao(cliente, pdf):
    did = importar(cliente, "a.pdf", pdf("x"))["documento_id"]
    assert cliente.delete(f"/api/documentos/{did}").status_code == 200


def test_vincular_desvincular(cliente, pdf):
    p = cliente.post("/api/projetos", json={"titulo": "P"}).json()
    did = importar(cliente, "a.pdf", pdf("x"))["documento_id"]
    assert cliente.put(f"/api/projetos/{p['id']}/documentos/{did}").status_code == 200
    assert cliente.get(f"/api/documentos/{did}").json()["projetos"] == [p["id"]]
    assert cliente.delete(f"/api/projetos/{p['id']}/documentos/{did}").status_code == 200
    assert cliente.get(f"/api/documentos/{did}").json()["projetos"] == []


def test_abrir_externo_usa_aplicativo_do_sistema(cliente, cfg, estado, pdf):
    did = importar(cliente, "a.pdf", pdf("x"))["documento_id"]
    assert cliente.post(f"/api/documentos/{did}/abrir-externo").status_code == 200
    assert len(estado.abertos) == 1
    assert estado.abertos[0].parent.parent == cfg.pasta_originais


def test_original_ausente_gera_erro_claro(cliente, cfg, pdf):
    conteudo = pdf("x")
    did = importar(cliente, "a.pdf", conteudo)["documento_id"]
    sha = hashlib.sha256(conteudo).hexdigest()
    caminho = cfg.pasta_originais / sha[:2] / f"{sha}.pdf"
    os.chmod(caminho, stat.S_IWUSR | stat.S_IRUSR)
    caminho.unlink()
    r = cliente.get(f"/api/documentos/{did}/arquivo")
    assert r.status_code == 404
    assert "ausente" in r.json()["detalhe"]
