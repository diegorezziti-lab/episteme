"""Projetos e notas: persistência, isolamento, exclusão com confirmação."""


def test_criar_listar_projeto(cliente):
    r = cliente.post("/api/projetos", json={"titulo": "  Dissertação PAAPM  ", "tipo": "mestrado_profissional"})
    assert r.status_code == 201
    p = r.json()
    assert p["titulo"] == "Dissertação PAAPM"
    assert p["descricao"] is None
    assert [x["id"] for x in cliente.get("/api/projetos").json()] == [p["id"]]


def test_titulo_vazio_e_tipo_invalido(cliente):
    assert cliente.post("/api/projetos", json={"titulo": "   "}).status_code == 422
    assert cliente.post("/api/projetos", json={"titulo": "A", "tipo": "inventado"}).status_code == 422


def test_dois_projetos_persistem_apos_reinicio_sem_misturar_notas(cliente, novo_cliente):
    a = cliente.post("/api/projetos", json={"titulo": "Projeto A"}).json()
    b = cliente.post("/api/projetos", json={"titulo": "Projeto B"}).json()
    cliente.post(f"/api/projetos/{a['id']}/notas", json={"titulo": "Nota A", "corpo": "Conteúdo de A — ação"})
    cliente.post(f"/api/projetos/{b['id']}/notas", json={"titulo": "Nota B", "corpo": "Conteúdo de B"})

    depois = novo_cliente()  # nova aplicação e nova conexão sobre o mesmo banco
    titulos = sorted(p["titulo"] for p in depois.get("/api/projetos").json())
    assert titulos == ["Projeto A", "Projeto B"]
    notas_a = depois.get(f"/api/projetos/{a['id']}/notas").json()
    notas_b = depois.get(f"/api/projetos/{b['id']}/notas").json()
    assert [n["titulo"] for n in notas_a] == ["Nota A"]
    assert [n["titulo"] for n in notas_b] == ["Nota B"]
    assert notas_a[0]["corpo"] == "Conteúdo de A — ação"


def test_editar_e_arquivar(cliente):
    p = cliente.post("/api/projetos", json={"titulo": "P"}).json()
    r = cliente.put(f"/api/projetos/{p['id']}", json={"titulo": "P2", "tipo": "artigo", "arquivado": True})
    assert r.json()["arquivado"] is True
    assert cliente.get("/api/projetos").json() == []
    assert len(cliente.get("/api/projetos?incluir_arquivados=true").json()) == 1


def test_excluir_projeto_exige_confirmacao_e_preserva_documentos(cliente, pdf):
    from conftest import importar

    p = cliente.post("/api/projetos", json={"titulo": "P"}).json()
    cliente.post(f"/api/projetos/{p['id']}/notas", json={"titulo": "n"})
    d = importar(cliente, "doc.pdf", pdf("x"), p["id"])
    assert cliente.delete(f"/api/projetos/{p['id']}").status_code == 409
    assert cliente.delete(f"/api/projetos/{p['id']}?confirmar=true").status_code == 200
    assert cliente.get(f"/api/projetos/{p['id']}").status_code == 404
    doc = cliente.get(f"/api/documentos/{d['documento_id']}").json()
    assert doc["projetos"] == []  # vínculo removido, documento preservado


def test_notas_crud(cliente):
    p = cliente.post("/api/projetos", json={"titulo": "P"}).json()
    n = cliente.post(f"/api/projetos/{p['id']}/notas", json={"titulo": "Ideia", "corpo": "a"}).json()
    r = cliente.put(f"/api/notas/{n['id']}", json={"titulo": "Ideia 2", "corpo": "b"})
    assert r.json()["corpo"] == "b"
    assert cliente.delete(f"/api/notas/{n['id']}").status_code == 200
    assert cliente.get(f"/api/projetos/{p['id']}/notas").json() == []


def test_projeto_inexistente(cliente):
    assert cliente.get("/api/projetos/nao-existe").status_code == 404
    assert cliente.post("/api/projetos/nao-existe/notas", json={"titulo": "x"}).status_code == 404


def test_visao_geral(cliente):
    cliente.post("/api/projetos", json={"titulo": "P"})
    v = cliente.get("/api/visao-geral").json()
    assert v["contagens"]["projetos_ativos"] == 1
    assert v["contagens"]["documentos"] == 0
