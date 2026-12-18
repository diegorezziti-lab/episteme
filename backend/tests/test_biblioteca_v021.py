"""v0.2.1: coleções hierárquicas, lote, etiquetas, transparência da indexação, metadados em lote,
Crossref (simulado, sem rede), significado das cores e reutilização de marcações."""

from __future__ import annotations

import io
import json
import time
import urllib.error

import pytest
from conftest import importar, indexar
from pdf_sintetico import gerar_pdf

from episteme.servicos import crossref


def _doc(cliente, nome, paginas=None):
    return importar(cliente, nome, gerar_pdf(paginas or [[nome]]))["documento_id"]


# ---------- coleções hierárquicas ----------
def test_colecoes_hierarquicas_mover_e_impedir_ciclos(cliente):
    a = cliente.post("/api/colecoes", json={"nome": "Saúde mental"}).json()
    b = cliente.post("/api/colecoes", json={"nome": "Estresse", "pai_id": a["id"]}).json()
    c = cliente.post("/api/colecoes", json={"nome": "Burnout", "pai_id": b["id"]}).json()
    assert b["pai_id"] == a["id"] and c["pai_id"] == b["id"]
    assert cliente.post("/api/colecoes", json={"nome": "X", "pai_id": "nao-existe"}).status_code == 404
    # ciclo: mover "Saúde mental" para dentro de "Burnout"
    r = cliente.post(f"/api/colecoes/{a['id']}/mover", json={"pai_id": c["id"]})
    assert r.status_code == 400 and "dentro de si mesma" in r.json()["detalhe"]
    assert cliente.post(f"/api/colecoes/{a['id']}/mover", json={"pai_id": a["id"]}).status_code == 400
    # mover para a raiz e renomear sem perder a posição
    assert cliente.post(f"/api/colecoes/{c['id']}/mover", json={"pai_id": None}).json()["pai_id"] is None
    cliente.post(f"/api/colecoes/{c['id']}/mover", json={"pai_id": a["id"]})
    r = cliente.put(f"/api/colecoes/{c['id']}", json={"nome": "Burnout policial"})
    assert r.json()["nome"] == "Burnout policial" and r.json()["pai_id"] == a["id"]
    lista = {x["nome"]: x for x in cliente.get("/api/colecoes").json()}
    assert lista["Burnout policial"]["pai_id"] == a["id"]


def test_excluir_colecao_preserva_documentos_e_sobe_subcolecoes(cliente):
    did = _doc(cliente, "a.pdf")
    raiz = cliente.post("/api/colecoes", json={"nome": "Raiz"}).json()
    meio = cliente.post("/api/colecoes", json={"nome": "Meio", "pai_id": raiz["id"]}).json()
    filha = cliente.post("/api/colecoes", json={"nome": "Filha", "pai_id": meio["id"]}).json()
    cliente.put(f"/api/colecoes/{meio['id']}/documentos/{did}")
    cliente.put(f"/api/colecoes/{filha['id']}/documentos/{did}")
    assert cliente.delete(f"/api/colecoes/{meio['id']}").status_code == 200
    lista = {x["nome"]: x for x in cliente.get("/api/colecoes").json()}
    assert "Meio" not in lista and lista["Filha"]["pai_id"] == raiz["id"] and lista["Filha"]["num_documentos"] == 1
    assert cliente.get(f"/api/documentos/{did}").status_code == 200


# ---------- classificação em lote ----------
def test_classificacao_em_lote_adiciona_e_remove_sem_substituir(cliente):
    docs = [_doc(cliente, f"d{i}.pdf") for i in range(4)]
    col = cliente.post("/api/colecoes", json={"nome": "Revisão"}).json()["id"]
    e1 = cliente.post("/api/etiquetas", json={"nome": "estresse", "cor": "azul"}).json()["id"]
    e2 = cliente.post("/api/etiquetas", json={"nome": "ansiedade"}).json()["id"]
    cliente.put(f"/api/etiquetas/{e2}/documentos/{docs[0]}")  # classificação anterior
    cliente.put(f"/api/etiquetas/{e1}/documentos/{docs[1]}")
    r = cliente.post("/api/lote/classificacao", json={"documentos": docs[:3], "acao": "adicionar", "colecoes": [col], "etiquetas": [e1]}).json()
    assert r == {"documentos": 3, "vinculos_criados": 5, "vinculos_ja_existentes": 1, "vinculos_removidos": 0, "vinculos_inexistentes": 0}
    lista = {d["id"]: d for d in cliente.get("/api/documentos").json()}
    assert set(lista[docs[0]]["etiquetas"]) == {e1, e2}  # a etiqueta anterior continua
    r = cliente.post("/api/lote/classificacao", json={"documentos": docs, "acao": "remover", "etiquetas": [e1]}).json()
    assert r["vinculos_removidos"] == 3 and r["vinculos_inexistentes"] == 1
    lista = {d["id"]: d for d in cliente.get("/api/documentos").json()}
    assert lista[docs[0]]["etiquetas"] == [e2] and lista[docs[0]]["colecoes"] == [col]
    assert cliente.post("/api/lote/classificacao", json={"documentos": ["x"], "acao": "adicionar", "colecoes": [col]}).status_code == 404
    assert cliente.post("/api/lote/classificacao", json={"documentos": docs, "acao": "adicionar"}).status_code == 400


# ---------- etiquetas ----------
def test_unificacao_de_etiquetas_com_previa_e_preservacao_dos_vinculos(cliente):
    docs = [_doc(cliente, f"u{i}.pdf") for i in range(3)]
    a = cliente.post("/api/etiquetas", json={"nome": "burnout"}).json()["id"]
    b = cliente.post("/api/etiquetas", json={"nome": "Burn-out"}).json()["id"]
    c = cliente.post("/api/etiquetas", json={"nome": "esgotamento"}).json()["id"]
    cliente.put(f"/api/etiquetas/{a}/documentos/{docs[0]}")
    cliente.put(f"/api/etiquetas/{b}/documentos/{docs[0]}")
    cliente.put(f"/api/etiquetas/{b}/documentos/{docs[1]}")
    cliente.put(f"/api/etiquetas/{c}/documentos/{docs[2]}")
    previa = cliente.post("/api/etiquetas/unificar", json={"origens": [b, c], "destino": a}).json()
    assert previa["simulacao"] is True and previa["documentos_resultantes"] == 3
    assert {o["nome"]: o["num_documentos"] for o in previa["origens"]} == {"Burn-out": 2, "esgotamento": 1}
    assert len(cliente.get("/api/etiquetas").json()) == 3  # a prévia não altera nada
    r = cliente.post("/api/etiquetas/unificar", json={"origens": [b, c], "destino": a, "simular": False}).json()
    assert r["destino"]["num_documentos"] == 3
    etq = cliente.get("/api/etiquetas").json()
    assert [(e["nome"], e["num_documentos"]) for e in etq] == [("burnout", 3)]
    assert cliente.post("/api/etiquetas/unificar", json={"origens": [a], "destino": a}).status_code == 400


def test_etiquetas_renomear_cor_personalizada_e_contagem(cliente):
    e = cliente.post("/api/etiquetas", json={"nome": "tag", "cor": "turquesa"}).json()
    assert e["cor"] == "turquesa"
    r = cliente.put(f"/api/etiquetas/{e['id']}", json={"nome": "Tag nova"}).json()
    assert r["nome"] == "Tag nova" and r["cor"] == "turquesa"  # renomear não reseta a cor
    r = cliente.put(f"/api/etiquetas/{e['id']}", json={"nome": "Tag nova", "cor": "oliva"}).json()
    assert r["cor"] == "oliva"
    assert cliente.post("/api/etiquetas", json={"nome": "x", "cor": "#ff0000"}).status_code == 422


# ---------- transparência da indexação ----------
def test_detalhe_da_indexacao_lista_paginas_nao_pesquisaveis(cliente):
    did = _doc(cliente, "parcial.pdf", [["Texto"], [], ["Mais texto"], []])
    antes = cliente.get(f"/api/documentos/{did}/indexacao").json()
    assert antes["situacao"] == "em_andamento" and antes["paginas_nao_processadas"] == 4
    indexar(cliente)
    r = cliente.get(f"/api/documentos/{did}/indexacao").json()
    assert r["situacao"] == "concluida_com_paginas_sem_texto"
    assert r["total_paginas"] == 4 and r["paginas_processadas"] == 4 and r["paginas_pesquisaveis"] == 2
    assert r["paginas_sem_texto"] == [2, 4] and r["paginas_com_problema"] == []
    assert any("podem ser digitalizadas, em branco, capa ou ilustração" in m for m in r["motivos"])


# ---------- metadados: cabeçalho, lote e conflitos ----------
CABECALHO = [
    ["Police stressors and health: a synthetic review",
     "Police Practice and Research, 21(3), 245–262",
     "https://doi.org/10.1080/15614263.2020.1234567",
     "Received: 12 January 2019   Accepted: 3 March 2020",
     "Published online: 20 March 2020",
     "ISSN: 1561-4263",
     "Author manuscript; available in PMC 2021 March 3.",
     "HHS Public Access"],
]


def test_sugestoes_do_cabecalho_distinguem_datas_e_versao(cliente):
    did = _doc(cliente, "cab.pdf", CABECALHO)
    indexar(cliente)
    sugs = cliente.get(f"/api/documentos/{did}/sugestoes").json()
    por_campo: dict = {}
    for x in sugs:
        por_campo.setdefault(x["campo"], []).append(x)
    assert por_campo["periodico"][0]["valor"] == "Police Practice and Research"
    assert (por_campo["volume"][0]["valor"], por_campo["numero"][0]["valor"], por_campo["paginas"][0]["valor"]) == ("21", "3", "245–262")
    assert por_campo["data_publicacao"][0]["valor"] == "20 March 2020"
    assert "Published online" in por_campo["data_publicacao"][0]["detalhe"]
    assert por_campo["issn"][0]["valor"] == "1561-4263"
    assert por_campo["versao_documental"][0]["valor"] == "manuscrito_aceito"
    anos = {x["valor"] for x in por_campo["ano"]}
    assert anos == {"2020"}  # nem 2019 (recebimento) nem o "2020" de dentro do DOI viram outra coisa
    assert all("doi" not in x["detalhe"].lower() for x in por_campo["ano"])


def test_ano_do_doi_nao_vira_ano_da_publicacao(cliente):
    did = _doc(cliente, "doi.pdf", [["Artigo", "doi:10.1016/j.jcrimjus.2019.101634"]])
    indexar(cliente)
    campos = {x["campo"] for x in cliente.get(f"/api/documentos/{did}/sugestoes").json()}
    assert "ano" not in campos and "doi" in campos


def test_aceitar_sugestoes_em_lote_com_conflitos(cliente):
    did = _doc(cliente, "lote.pdf", CABECALHO)
    indexar(cliente)
    cliente.put(f"/api/documentos/{did}/metadados", json={"titulo": "Título aprovado", "volume": "99"})
    sugs = {x["campo"]: x for x in cliente.get(f"/api/documentos/{did}/sugestoes").json()}
    ids = [sugs[c]["id"] for c in ("periodico", "volume", "numero", "issn")]
    sim = cliente.post(f"/api/documentos/{did}/sugestoes/lote", json={"ids": ids, "simular": True}).json()
    assert [(c["campo"], c["aprovado"], c["sugerido"]) for c in sim["conflitos"]] == [("volume", "99", "21")]
    r = cliente.post(f"/api/documentos/{did}/sugestoes/lote", json={"ids": ids}).json()
    assert r["aplicadas"] == 0 and r["simulacao"] is True  # conflito sem confirmação: nada gravado
    r = cliente.post(f"/api/documentos/{did}/sugestoes/lote", json={"ids": ids, "substituir": True}).json()
    assert r["aplicadas"] == 4
    m = cliente.get(f"/api/documentos/{did}").json()["metadados"]
    assert (m["periodico"], m["volume"], m["numero"], m["issn"], m["titulo"]) == ("Police Practice and Research", "21", "3", "1561-4263", "Título aprovado")
    hist = cliente.get(f"/api/documentos/{did}/metadados/versoes").json()
    assert len(hist) == 2  # uma única versão nova para o lote
    # aprovação individual continua disponível
    restantes = cliente.get(f"/api/documentos/{did}/sugestoes").json()
    alvo = next(x for x in restantes if x["campo"] == "data_publicacao")
    assert cliente.post(f"/api/sugestoes/{alvo['id']}/decidir", json={"aceitar": True}).status_code == 200


def test_lote_recusa_dois_valores_para_o_mesmo_campo(cliente):
    did = _doc(cliente, "dup.pdf", [["© 2019 Elsevier Ltd.", "Published: 5 May 2020"]])
    indexar(cliente)
    anos = [x["id"] for x in cliente.get(f"/api/documentos/{did}/sugestoes").json() if x["campo"] == "ano"]
    assert len(anos) == 2
    r = cliente.post(f"/api/documentos/{did}/sugestoes/lote", json={"ids": anos})
    assert r.status_code == 400 and "ano" in r.json()["detalhe"]


# ---------- Crossref (sem rede: resposta simulada) ----------
RESPOSTA = {
    "status": "ok",
    "message": {
        "DOI": "10.1080/15614263.2020.1234567",
        "type": "journal-article",
        "title": ["Police stressors and health: a synthetic review"],
        "author": [{"given": "Ana", "family": "Exemplo"}, {"given": "João", "family": "Teste"}],
        "container-title": ["Police Practice and Research"],
        "volume": "21", "issue": "3", "page": "245-262", "publisher": "Informa UK Limited",
        "ISSN": ["1561-4263", "1477-271X"],
        "published-print": {"date-parts": [[2021, 6]]},
        "published-online": {"date-parts": [[2020, 3, 20]]},
    },
}


class _Resp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def test_crossref_envia_so_o_doi_e_gera_sugestoes_com_origem(cliente, monkeypatch):
    chamadas = []

    def falso(url, timeout):
        chamadas.append(url)
        return _Resp(json.dumps(RESPOSTA).encode())

    monkeypatch.setattr(crossref, "_abrir", falso)
    did = _doc(cliente, "cr.pdf", CABECALHO)
    indexar(cliente)
    r = cliente.post(f"/api/documentos/{did}/crossref", json={"doi": "https://doi.org/10.1080/15614263.2020.1234567"})
    assert r.status_code == 200, r.text
    assert chamadas == ["https://api.crossref.org/works/10.1080/15614263.2020.1234567"]
    sugs = [x for x in cliente.get(f"/api/documentos/{did}/sugestoes").json() if x["origem"] == "crossref"]
    por_campo = {x["campo"]: x["valor"] for x in sugs}
    assert por_campo["autores"] == ["Exemplo, Ana", "Teste, João"]
    assert por_campo["ano"] == "2021" and por_campo["editora"] == "Informa UK Limited"
    assert all("Crossref" in x["detalhe"] for x in sugs)
    # o ano do Crossref (impresso, 2021) diverge do ano do arquivo (online, 2020): sinalizado
    assert any(d["campo"] == "ano" for d in r.json()["divergencias"])
    m = cliente.get(f"/api/documentos/{did}").json()["metadados"]
    assert m["autores"] is None  # nada é aprovado automaticamente


def test_crossref_sem_conexao_nao_altera_nada(cliente, monkeypatch):
    def falha(url, timeout):
        raise urllib.error.URLError("sem rede")

    monkeypatch.setattr(crossref, "_abrir", falha)
    did = _doc(cliente, "off.pdf")
    antes = cliente.get(f"/api/documentos/{did}/sugestoes").json()
    r = cliente.post(f"/api/documentos/{did}/crossref", json={"doi": "10.1000/xyz"})
    assert r.status_code == 502 and "Nada foi alterado" in r.json()["detalhe"]
    assert cliente.get(f"/api/documentos/{did}/sugestoes").json() == antes
    assert cliente.post(f"/api/documentos/{did}/crossref", json={"doi": "nao-e-doi"}).status_code == 400


def test_crossref_titulo_divergente_e_sinalizado(cliente, monkeypatch):
    outro = json.loads(json.dumps(RESPOSTA))
    outro["message"]["title"] = ["A completely different published title"]
    monkeypatch.setattr(crossref, "_abrir", lambda url, timeout: _Resp(json.dumps(outro).encode()))
    did = _doc(cliente, "div.pdf")
    cliente.put(f"/api/documentos/{did}/metadados", json={"titulo": "Police stressors and health: preprint version"})
    r = cliente.post(f"/api/documentos/{did}/crossref", json={"doi": "10.1080/15614263.2020.1234567"}).json()
    assert [d["campo"] for d in r["divergencias"]] == ["titulo"]


# ---------- significado das cores ----------
def test_significado_das_cores(cliente):
    assert [c["cor"] for c in cliente.get("/api/destaques/cores").json()] == ["amarelo", "verde", "azul", "rosa"]
    cliente.put("/api/destaques/cores/verde", json={"significado": "Resultados e evidências empíricas"})
    cores = {c["cor"]: c["significado"] for c in cliente.get("/api/destaques/cores").json()}
    assert cores["verde"] == "Resultados e evidências empíricas" and cores["amarelo"] == ""
    cliente.put("/api/destaques/cores/verde", json={"significado": ""})
    assert {c["cor"]: c["significado"] for c in cliente.get("/api/destaques/cores").json()}["verde"] == ""
    assert cliente.put("/api/destaques/cores/preto", json={"significado": "x"}).status_code == 400


# ---------- reutilização explícita ----------
def test_reutilizar_destaque_e_anotacao_da_biblioteca_em_projeto(cliente):
    did = _doc(cliente, "r.pdf")
    p1 = cliente.post("/api/projetos", json={"titulo": "Projeto A"}).json()["id"]
    p2 = cliente.post("/api/projetos", json={"titulo": "Projeto B"}).json()["id"]
    h = cliente.post(f"/api/documentos/{did}/destaques", json={"pagina": 1, "trecho": "trecho central", "cor": "azul",
                                                                "retangulos": [[0.1, 0.1, 0.3, 0.02]]}).json()
    a = cliente.post(f"/api/documentos/{did}/anotacoes", json={"destaque_id": h["id"], "pagina": 1, "texto": "Nota da biblioteca"}).json()
    solta = cliente.post(f"/api/documentos/{did}/anotacoes", json={"pagina": 1, "texto": "Nota solta"}).json()
    # nada é compartilhado automaticamente
    assert cliente.get(f"/api/documentos/{did}/destaques?projeto_id={p1}").json() == []
    r = cliente.post(f"/api/destaques/{h['id']}/reutilizar", json={"projeto_id": p1})
    assert r.status_code == 201 and r.json()["anotacoes_copiadas"] == 1
    novo = r.json()["destaque"]
    assert (novo["projeto_id"], novo["origem_destaque_id"], novo["pagina"], novo["trecho"]) == (p1, h["id"], 1, "trecho central")
    assert cliente.post(f"/api/destaques/{h['id']}/reutilizar", json={"projeto_id": p1}).status_code == 409
    assert cliente.post(f"/api/destaques/{novo['id']}/reutilizar", json={"projeto_id": p2}).status_code == 400
    r = cliente.post(f"/api/anotacoes/{solta['id']}/reutilizar", json={"projeto_id": p1})
    assert r.status_code == 201 and r.json()["origem_anotacao_id"] == solta["id"]
    # o registro original permanece; o projeto B continua isolado
    assert len(cliente.get(f"/api/documentos/{did}/destaques").json()) == 1
    assert cliente.get(f"/api/documentos/{did}/destaques?projeto_id={p2}").json() == []
    m = cliente.get(f"/api/documentos/{did}/marcacoes?projeto_id={p1}").json()
    assert len(m["destaques"]) == 2
    copia = next(x for x in m["anotacoes"] if x["origem_anotacao_id"] == a["id"])
    assert copia["projeto_id"] == p1 and copia["origem"]["existe"] is True
    cliente.put(f"/api/anotacoes/{a['id']}", json={"texto": "Nota da biblioteca, revisada"})
    m = cliente.get(f"/api/documentos/{did}/marcacoes?projeto_id={p1}").json()
    copia = next(x for x in m["anotacoes"] if x["origem_anotacao_id"] == a["id"])
    assert copia["texto"] == "Nota da biblioteca" and copia["origem"]["texto_original_atual_difere"] is True


# ---------- biblioteca sintética grande ----------
def test_biblioteca_com_500_registros_30_colecoes_100_etiquetas(cliente):
    from sqlalchemy.orm import Session

    from episteme.modelos import ArquivoOriginal, Colecao, ColecaoDocumento, Documento, Etiqueta, EtiquetaDocumento, MetadadoDocumento

    eng = cliente.app.state.engine
    with Session(eng) as s:
        cols = [Colecao(nome=f"Coleção {i:02d}") for i in range(30)]
        s.add_all(cols)
        s.flush()
        for i, c in enumerate(cols[10:], start=10):
            c.pai_id = cols[i % 10].id  # 10 raízes com 2 subcoleções cada
        etqs = [Etiqueta(nome=f"etiqueta-{i:03d}", cor="azul") for i in range(100)]
        s.add_all(etqs)
        s.flush()
        for i in range(500):
            sha = f"{i:064x}"
            s.add(ArquivoOriginal(sha256=sha, tamanho=1, tipo_mime="application/pdf", nome_original=f"r{i}.pdf",
                                  caminho_relativo=f"originais/{sha[:2]}/{sha}.pdf", num_paginas=1))
            d = Documento(id=f"doc{i:04d}", arquivo_sha256=sha)
            s.add(d)
            s.add(MetadadoDocumento(documento_id=d.id, versao=1, origem="manual", titulo=f"Registro {i}",
                                    autores=[f"Autor{i % 37}, X"], ano=str(1990 + i % 35)))
        s.flush()
        for i in range(500):
            did = f"doc{i:04d}"
            s.add(ColecaoDocumento(colecao_id=cols[i % 30].id, documento_id=did))
            for k in range(3):
                s.add(EtiquetaDocumento(etiqueta_id=etqs[(i + k * 7) % 100].id, documento_id=did))
        col3 = cols[3].id
        etq_ids = [etqs[0].id, etqs[1].id]
        s.commit()
    t = time.perf_counter()
    docs = cliente.get("/api/documentos").json()
    t_lista = time.perf_counter() - t
    assert len(docs) == 500
    t = time.perf_counter()
    assert len(cliente.get("/api/colecoes").json()) == 30 and len(cliente.get("/api/etiquetas").json()) == 100
    # v0.3.0 (BIB-010): o filtro por coleção passou a incluir as subcoleções por padrão; a contagem
    # só de vínculos diretos continua verificada com somente_diretos=true.
    filtrado = cliente.get(f"/api/documentos?colecao_id={col3}&somente_diretos=true").json()
    assert len(filtrado) == 500 // 30 + (1 if 3 < 500 % 30 else 0)
    hierarquico = cliente.get(f"/api/documentos?colecao_id={col3}").json()  # col3 + subcoleções 13 e 23
    assert len(hierarquico) == len({d["id"] for d in hierarquico}) == 17 + 17 + 16
    ids = [d["id"] for d in docs[:300]]
    r = cliente.post("/api/lote/classificacao", json={"documentos": ids, "acao": "adicionar", "etiquetas": etq_ids}).json()
    t_ops = time.perf_counter() - t
    assert r["vinculos_criados"] + r["vinculos_ja_existentes"] == 600
    # limites generosos: detectam regressões grosseiras sem depender da máquina
    assert t_lista < 5 and t_ops < 5, (t_lista, t_ops)
