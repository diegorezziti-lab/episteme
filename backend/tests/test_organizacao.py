"""Incremento B — sugestões de metadados, coleções, etiquetas, filtros, duplicatas,
destaques, anotações e estado de leitura."""

from __future__ import annotations

import hashlib

from conftest import importar, indexar
from pdf_sintetico import gerar_pdf

from episteme.servicos.armazenamento import caminho_original
from episteme.servicos.sugestoes import detectar_idioma, isbn_valido

TEXTO_PT = (
    "Este estudo trata da saúde mental dos policiais e das formas de atenção psicológica que são "
    "oferecidas pela instituição. Também se discute como os programas de acompanhamento podem ser "
    "avaliados, para que os resultados sejam comparáveis entre as unidades e os anos de observação."
)


def _doc_com_metadados(cliente, **extra):
    paginas = [
        ["Revista Sintética de Testes", "DOI: 10.1234/abcd.5678.", "ISBN 978-85-333-0227-3", "© 2021 Editora Fictícia"],
        [TEXTO_PT[i : i + 90] for i in range(0, len(TEXTO_PT), 90)],
    ]
    conteudo = gerar_pdf(paginas, titulo_info=extra.get("titulo", "Atenção psicológica policial"), autor_info=extra.get("autor"))
    did = importar(cliente, extra.get("nome", "meta.pdf"), conteudo)["documento_id"]
    indexar(cliente)
    return did


# ---------------- Sugestões ----------------
def test_sugestoes_com_origem_e_sem_alterar_metadados_aprovados(cliente):
    did = _doc_com_metadados(cliente, autor="Pereira, Ana; Lima, João")
    sug = cliente.get(f"/api/documentos/{did}/sugestoes").json()
    por_campo = {s["campo"]: s for s in sug}
    assert por_campo["titulo"]["valor"] == "Atenção psicológica policial"
    assert por_campo["titulo"]["origem"] == "info_pdf"
    assert por_campo["autores"]["valor"] == ["Pereira, Ana", "Lima, João"]
    assert por_campo["doi"]["valor"] == "10.1234/abcd.5678"
    assert por_campo["doi"]["detalhe"].startswith("Texto extraído da página 1")
    assert por_campo["isbn"]["valor"] == "978-85-333-0227-3"
    assert por_campo["ano"]["valor"] == "2021"
    assert por_campo["idioma"]["valor"] == "português"
    assert por_campo["idioma"]["origem"] == "heuristica_idioma"
    # campos não identificados ficam sem sugestão (nada presumido)
    assert "editora" not in por_campo and "periodico" not in por_campo
    # nada foi aprovado automaticamente
    doc = cliente.get(f"/api/documentos/{did}").json()
    assert doc["metadados"]["versao"] is None and doc["metadados"]["titulo"] is None
    assert doc["sugestoes_pendentes"] == len(sug)


def test_aceitar_cria_versao_e_rejeitar_mantem_historico(cliente):
    did = _doc_com_metadados(cliente)
    sug = {s["campo"]: s for s in cliente.get(f"/api/documentos/{did}/sugestoes").json()}
    r = cliente.post(f"/api/sugestoes/{sug['doi']['id']}/decidir", json={"aceitar": True})
    assert r.status_code == 200 and r.json()["estado"] == "aceita"
    doc = cliente.get(f"/api/documentos/{did}").json()
    assert doc["metadados"]["doi"] == "10.1234/abcd.5678"
    assert doc["metadados"]["versao"] == 1 and doc["metadados"]["origem"] == "sugestao_aceita"

    assert cliente.post(f"/api/sugestoes/{sug['ano']['id']}/decidir", json={"aceitar": False}).json()["estado"] == "rejeitada"
    assert cliente.get(f"/api/documentos/{did}").json()["metadados"]["ano"] is None
    # decidir de novo não é permitido
    assert cliente.post(f"/api/sugestoes/{sug['ano']['id']}/decidir", json={"aceitar": True}).status_code == 400
    todas = cliente.get(f"/api/documentos/{did}/sugestoes", params={"todas": True}).json()
    assert {s["estado"] for s in todas} >= {"aceita", "rejeitada", "pendente"}
    # regenerar não recria sugestões já decididas
    assert cliente.post(f"/api/documentos/{did}/sugestoes/gerar").json()["novas"] == 0


def test_sugestao_nao_substitui_valor_aprovado_sem_confirmacao(cliente):
    did = _doc_com_metadados(cliente)
    cliente.put(f"/api/documentos/{did}/metadados", json={"titulo": "Título definido pelo pesquisador"})
    sid = next(s["id"] for s in cliente.get(f"/api/documentos/{did}/sugestoes").json() if s["campo"] == "titulo")
    r = cliente.post(f"/api/sugestoes/{sid}/decidir", json={"aceitar": True})
    assert r.status_code == 409
    assert cliente.get(f"/api/documentos/{did}").json()["metadados"]["titulo"] == "Título definido pelo pesquisador"
    r = cliente.post(f"/api/sugestoes/{sid}/decidir", json={"aceitar": True, "substituir": True})
    assert r.status_code == 200
    versoes = cliente.get(f"/api/documentos/{did}/metadados/versoes").json()
    assert [v["titulo"] for v in versoes] == ["Atenção psicológica policial", "Título definido pelo pesquisador"]


def test_titulos_lixo_nao_viram_sugestao(cliente):
    did = _doc_com_metadados(cliente, titulo="Microsoft Word - rascunho_final.docx", nome="lixo.pdf")
    campos = {s["campo"] for s in cliente.get(f"/api/documentos/{did}/sugestoes").json()}
    assert "titulo" not in campos


def test_validacoes_auxiliares():
    assert isbn_valido("978-85-333-0227-3")
    assert not isbn_valido("978-85-333-0227-4")
    assert isbn_valido("0-306-40615-2")
    assert detectar_idioma("palavras poucas")[0] is None
    assert detectar_idioma(TEXTO_PT)[0] == "português"


# ---------------- Coleções, etiquetas, filtros ----------------
def test_colecoes_e_etiquetas_sem_duplicar_arquivos(cliente, cfg):
    conteudo = gerar_pdf([["doc colecionado"]])
    did = importar(cliente, "col.pdf", conteudo)["documento_id"]
    c1 = cliente.post("/api/colecoes", json={"nome": "Referencial teórico"}).json()["id"]
    c2 = cliente.post("/api/colecoes", json={"nome": "Metodologia"}).json()["id"]
    assert cliente.post("/api/colecoes", json={"nome": "Metodologia"}).status_code == 409
    e1 = cliente.post("/api/etiquetas", json={"nome": "ler depois", "cor": "azul"}).json()["id"]
    for cid in (c1, c2):
        assert cliente.put(f"/api/colecoes/{cid}/documentos/{did}").status_code == 200
    cliente.put(f"/api/etiquetas/{e1}/documentos/{did}")
    doc = cliente.get(f"/api/documentos/{did}").json()
    assert set(doc["colecoes"]) == {c1, c2} and doc["etiquetas"] == [e1]
    # um único arquivo físico
    arquivos = list(cfg.pasta_originais.glob("*/*.pdf"))
    assert arquivos == [caminho_original(cfg, hashlib.sha256(conteudo).hexdigest())]
    assert [d["id"] for d in cliente.get("/api/documentos", params={"colecao_id": c2}).json()] == [did]
    assert [d["id"] for d in cliente.get("/api/documentos", params={"etiqueta_id": e1}).json()] == [did]
    lista = {c["nome"]: c["num_documentos"] for c in cliente.get("/api/colecoes").json()}
    assert lista == {"Metodologia": 1, "Referencial teórico": 1}
    # excluir a coleção não exclui o documento
    assert cliente.delete(f"/api/colecoes/{c1}").status_code == 200
    assert cliente.get(f"/api/documentos/{did}").json()["colecoes"] == [c2]


def test_filtros_ordenacao_e_incompletos(cliente):
    ids = {}
    for nome, meta in {
        "x": {"titulo": "Zeta", "autores": ["Souza, Ana"], "ano": "2019", "tipo_documento": "artigo"},
        "y": {"titulo": "Alfa", "autores": ["Álvares, Bruno"], "ano": "2023", "tipo_documento": "livro"},
        "z": {"titulo": "Meio"},
    }.items():
        ids[nome] = importar(cliente, f"{nome}.pdf", gerar_pdf([[f"conteúdo {nome}"]]))["documento_id"]
        cliente.put(f"/api/documentos/{ids[nome]}/metadados", json=meta)

    def lista(**p):
        return [d["id"] for d in cliente.get("/api/documentos", params=p).json()]

    assert lista(autor="alvares") == [ids["y"]]  # sem acento e sem maiúscula
    assert lista(ano="2019") == [ids["x"]]
    assert lista(tipo="livro") == [ids["y"]]
    assert lista(incompletos=True) == [ids["z"]]
    assert lista(ordem="titulo") == [ids["y"], ids["z"], ids["x"]]
    assert lista(ordem="ano") == [ids["y"], ids["x"], ids["z"]]
    z = cliente.get(f"/api/documentos/{ids['z']}").json()
    assert z["campos_faltantes"] == ["autores", "ano", "tipo_documento"]


def test_possiveis_duplicatas_por_doi_sem_unir(cliente):
    a = importar(cliente, "a.pdf", gerar_pdf([["versão A"]]))["documento_id"]
    b = importar(cliente, "b.pdf", gerar_pdf([["versão B"]]))["documento_id"]
    cliente.put(f"/api/documentos/{a}/metadados", json={"doi": "10.5555/XYZ"})
    cliente.put(f"/api/documentos/{b}/metadados", json={"doi": "https://doi.org/10.5555/xyz"})
    assert cliente.get(f"/api/documentos/{a}").json()["possiveis_duplicatas"] == [b]
    assert len(cliente.get("/api/documentos").json()) == 2  # nada foi unido ou apagado


# ---------------- Destaques, anotações, leitura ----------------
def test_destaques_e_anotacoes_persistem_por_projeto(cliente, novo_cliente, cfg):
    conteudo = gerar_pdf([["página um"], ["Texto que será destacado pelo pesquisador"]])
    p1 = cliente.post("/api/projetos", json={"titulo": "P1"}).json()["id"]
    p2 = cliente.post("/api/projetos", json={"titulo": "P2"}).json()["id"]
    did = importar(cliente, "d.pdf", conteudo, p1)["documento_id"]
    corpo = {"projeto_id": p1, "pagina": 2, "cor": "verde", "trecho": "Texto que será destacado", "retangulos": [[0.1, 0.05, 0.5, 0.02]]}
    h = cliente.post(f"/api/documentos/{did}/destaques", json=corpo)
    assert h.status_code == 201, h.text
    hid = h.json()["id"]
    a = cliente.post(f"/api/documentos/{did}/anotacoes", json={"projeto_id": p1, "destaque_id": hid, "texto": "Minha interpretação."})
    assert a.status_code == 201 and a.json()["pagina"] == 2
    cliente.post(f"/api/documentos/{did}/anotacoes", json={"pagina": 1, "texto": "Nota da biblioteca central"})

    c2 = novo_cliente()  # reinício: dados persistem
    hs = c2.get(f"/api/documentos/{did}/destaques", params={"projeto_id": p1}).json()
    assert [(x["pagina"], x["cor"], x["trecho"], x["retangulos"]) for x in hs] == [
        (2, "verde", "Texto que será destacado", [[0.1, 0.05, 0.5, 0.02]])
    ]
    assert [x["texto"] for x in c2.get(f"/api/documentos/{did}/anotacoes", params={"projeto_id": p1}).json()] == ["Minha interpretação."]
    # isolamento entre projetos e biblioteca central
    assert c2.get(f"/api/documentos/{did}/destaques", params={"projeto_id": p2}).json() == []
    assert c2.get(f"/api/documentos/{did}/anotacoes", params={"projeto_id": p2}).json() == []
    assert [x["texto"] for x in c2.get(f"/api/documentos/{did}/anotacoes").json()] == ["Nota da biblioteca central"]
    # anotação não pode apontar para destaque de outro projeto
    r = c2.post(f"/api/documentos/{did}/anotacoes", json={"projeto_id": p2, "destaque_id": hid, "texto": "x"})
    assert r.status_code == 400
    # o PDF original não foi modificado
    sha = hashlib.sha256(conteudo).hexdigest()
    assert hashlib.sha256(caminho_original(cfg, sha).read_bytes()).hexdigest() == sha
    # excluir o destaque remove a anotação ligada a ele
    assert c2.delete(f"/api/destaques/{hid}").status_code == 200
    assert c2.get(f"/api/documentos/{did}/anotacoes", params={"projeto_id": p1}).json() == []


def test_validacao_de_destaque(cliente):
    did = importar(cliente, "v.pdf", gerar_pdf([["uma página"]]))["documento_id"]
    base = {"pagina": 1, "trecho": "x", "retangulos": [[0, 0, 0.1, 0.1]]}
    assert cliente.post(f"/api/documentos/{did}/destaques", json={**base, "pagina": 9}).status_code == 400
    assert cliente.post(f"/api/documentos/{did}/destaques", json={**base, "cor": "preto"}).status_code == 400
    assert cliente.post(f"/api/documentos/{did}/destaques", json={**base, "retangulos": [[0, 0, 7, 1]]}).status_code == 422


def test_estado_de_leitura(cliente):
    did = importar(cliente, "l.pdf", gerar_pdf([["a"], ["b"], ["c"]]))["documento_id"]
    # 006-A: a resposta ganhou a rotação de visualização (rotacao/rotacoes); página e zoom continuam iguais
    assert cliente.get(f"/api/documentos/{did}/leitura").json() == {"pagina": 1, "zoom": "largura", "rotacao": 0, "rotacoes": {}}
    assert cliente.put(f"/api/documentos/{did}/leitura", json={"pagina": 3, "zoom": "1.5"}).status_code == 200
    assert cliente.get(f"/api/documentos/{did}/leitura").json() == {"pagina": 3, "zoom": "1.5", "rotacao": 0, "rotacoes": {}}
    assert cliente.put(f"/api/documentos/{did}/leitura", json={"pagina": 99, "zoom": "pagina"}).json()["pagina"] == 3
    assert cliente.put(f"/api/documentos/{did}/leitura", json={"pagina": 1, "zoom": "abc"}).status_code == 422


def test_sumario_do_pdf(cliente):
    conteudo = gerar_pdf([["capa"], ["intro"], ["cap 1"]], sumario=[("Introdução", 1), ("Capítulo 1", 2)])
    did = importar(cliente, "s.pdf", conteudo)["documento_id"]
    assert cliente.get(f"/api/documentos/{did}/sumario").json() == [
        {"titulo": "Introdução", "nivel": 0, "pagina": 2},
        {"titulo": "Capítulo 1", "nivel": 0, "pagina": 3},
    ]


def test_nome_curto_do_projeto(cliente):
    p = cliente.post("/api/projetos", json={"titulo": "Dissertação de mestrado profissional sobre o PAAPM", "nome_curto": " PAAPM "}).json()
    assert p["nome_curto"] == "PAAPM"
    assert cliente.post("/api/projetos", json={"titulo": "x", "nome_curto": "a" * 41}).status_code == 422
