"""INT-001: paginação física × editorial, inclusive páginas duplas, preliminares e ambiguidade."""

from __future__ import annotations

import pytest
from conftest import importar, indexar
from pdf_sintetico import gerar_pdf

from episteme.servicos.paginacao import de_romano, romano


@pytest.fixture
def doc(cliente):
    # 6 páginas físicas; o PDF declara rótulos i, ii e 1, 2, 3, 4 (um por página física)
    pdf = gerar_pdf([[f"Página física {n}"] for n in range(1, 7)], rotulos="/Nums [0 << /S /r >> 2 << /S /D >>]")
    did = importar(cliente, "duplo.pdf", pdf)["documento_id"]
    indexar(cliente)
    return did


def _pag(cliente, did):
    r = cliente.get(f"/api/documentos/{did}/paginacao")
    assert r.status_code == 200
    return {p["pagina_fisica"]: p for p in r.json()["paginas"]}


def test_rotulos_declarados_sao_preservados_mas_nao_confirmados(cliente, doc):
    p = _pag(cliente, doc)
    assert p[1]["rotulo_declarado"] == "i" and p[3]["rotulo_declarado"] == "1"
    assert p[3]["origem"] == "declarada_arquivo" and p[3]["confirmada"] is False


def test_paginacao_desconhecida_quando_nao_ha_rotulo(cliente):
    did = importar(cliente, "s.pdf", gerar_pdf([["a"], ["b"]]))["documento_id"]
    indexar(cliente)
    p = _pag(cliente, did)
    assert p[1]["origem"] == "nao_identificada" and p[1]["inicio"] is None


def test_pagina_dupla_e_preliminares_por_regra(cliente, doc):
    # capa e folha de rosto sem numeração; a partir da física 3, duas páginas editoriais por física, começando em 105
    assert cliente.post(f"/api/documentos/{doc}/paginacao/regra", json={"de": 1, "ate": 2, "tipo": "sem_numero"}).json()["paginas_cadastradas"] == 2
    r = cliente.post(f"/api/documentos/{doc}/paginacao/regra", json={"de": 3, "ate": 6, "tipo": "sequencia", "inicio": "105", "por_pagina": 2})
    assert r.json()["paginas_cadastradas"] == 4
    p = _pag(cliente, doc)
    assert p[1]["sem_numero"] and p[1]["origem"] == "pesquisador"
    assert (p[3]["inicio"], p[3]["fim"]) == ("105", "106")
    assert (p[5]["inicio"], p[5]["fim"]) == ("109", "110")  # a página física 5 traz as editoriais 109 e 110
    assert p[5]["rotulo_declarado"] == "3"  # o rótulo do arquivo continua visível, intocado


def test_edicao_manual_de_uma_pagina_e_intervalo(cliente, doc):
    r = cliente.put(f"/api/documentos/{doc}/paginacao/4", json={"inicio": "108", "fim": "109"})
    assert r.status_code == 200 and (r.json()["inicio"], r.json()["fim"]) == ("108", "109")
    assert cliente.put(f"/api/documentos/{doc}/paginacao/4", json={"inicio": "1<script>"}).status_code == 400
    assert cliente.put(f"/api/documentos/{doc}/paginacao/99", json={"inicio": "1"}).status_code == 400
    assert cliente.put(f"/api/documentos/{doc}/paginacao/4", json={}).status_code == 400
    cliente.delete(f"/api/documentos/{doc}/paginacao/4")
    assert _pag(cliente, doc)[4]["origem"] == "declarada_arquivo"


def test_sequencia_romana_e_confirmacao_dos_rotulos(cliente, doc):
    cliente.post(f"/api/documentos/{doc}/paginacao/regra", json={"de": 1, "ate": 2, "tipo": "sequencia", "inicio": "xi"})
    cliente.post(f"/api/documentos/{doc}/paginacao/regra", json={"de": 3, "ate": 6, "tipo": "rotulos_do_arquivo"})
    p = _pag(cliente, doc)
    assert (p[1]["inicio"], p[2]["inicio"]) == ("xi", "xii")
    assert p[6]["inicio"] == "4" and p[6]["confirmada"]
    assert romano(1999) == "mcmxcix" and de_romano("xiv") == 14 and de_romano("iiii") is None


def _destaque(cliente, did, pagina, x):
    r = cliente.post(f"/api/documentos/{did}/destaques",
                     json={"pagina": pagina, "trecho": "trecho", "retangulos": [[x, 0.3, 0.2, 0.02]]})
    assert r.status_code == 201, r.text
    return r.json()


def test_local_editorial_dos_destaques(cliente, doc):
    antes = _destaque(cliente, doc, 5, 0.1)
    # sem paginação confirmada: desconhecida (o rótulo declarado é só informativo)
    assert antes["local_editorial"]["origem"] == "desconhecida"
    assert antes["local_editorial"]["rotulo_declarado"] == "3"
    cliente.put(f"/api/documentos/{doc}/paginacao/5", json={"inicio": "108", "fim": "109"})
    esq = cliente.get(f"/api/documentos/{doc}/destaques").json()[0]
    loc = esq["local_editorial"]
    # intervalo: ambígua; só SUGERE pela posição, sem gravar
    assert loc["origem"] == "ambigua" and loc["sugestao"]["inicio"] == "108"
    assert esq["pagina_editorial_inicio"] is None
    dir_ = _destaque(cliente, doc, 5, 0.7)
    assert dir_["local_editorial"]["sugestao"]["inicio"] == "109"
    # o pesquisador indica a página editorial do destaque
    r = cliente.put(f"/api/destaques/{esq['id']}", json={"alterar_pagina_editorial": True, "pagina_editorial_inicio": "108"})
    assert r.json()["local_editorial"] == {"inicio": "108", "fim": None, "origem": "destaque", "sugestao": None}
    # intervalo editorial num destaque
    r = cliente.put(f"/api/destaques/{dir_['id']}", json={"alterar_pagina_editorial": True,
                                                            "pagina_editorial_inicio": "108", "pagina_editorial_fim": "109"})
    assert (r.json()["pagina_editorial_inicio"], r.json()["pagina_editorial_fim"]) == ("108", "109")
    # página confirmada simples: localização derivada, sem gravar no destaque
    cliente.put(f"/api/documentos/{doc}/paginacao/3", json={"inicio": "105"})
    h3 = _destaque(cliente, doc, 3, 0.4)
    assert h3["local_editorial"]["origem"] == "paginacao_confirmada" and h3["local_editorial"]["inicio"] == "105"
    assert h3["pagina_editorial_inicio"] is None
    # cor continua alterável sem mexer na página editorial
    r = cliente.put(f"/api/destaques/{esq['id']}", json={"cor": "verde"})
    assert r.json()["cor"] == "verde" and r.json()["pagina_editorial_inicio"] == "108"


def test_paginacao_nao_e_aplicada_retroativamente_ao_mudar(cliente, doc):
    cliente.put(f"/api/documentos/{doc}/paginacao/3", json={"inicio": "105"})
    h = _destaque(cliente, doc, 3, 0.4)
    assert h["local_editorial"]["inicio"] == "105"
    cliente.delete(f"/api/documentos/{doc}/paginacao")
    h2 = cliente.get(f"/api/documentos/{doc}/destaques").json()[0]
    assert h2["pagina_editorial_inicio"] is None and h2["local_editorial"]["origem"] == "desconhecida"
