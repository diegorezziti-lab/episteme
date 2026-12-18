"""INT-003: busca por expressão exata, contagem de ocorrências coerente com a modalidade."""

from __future__ import annotations

import pytest
from conftest import importar, indexar
from pdf_sintetico import gerar_pdf

from episteme.servicos.busca import contar_ocorrencias, contexto, traduzir


@pytest.fixture
def biblioteca(cliente):
    paginas = [
        ["A saúde mental do policial."],  # 1: expressão exata
        ["Saúde ocupacional e questão", "mental separadas."],  # 2: só as palavras, separadas
        ["Programa de saúde", "mental distribuída entre linhas."],  # 3: expressão atravessa a linha
        ["O bem-estar policial e o bem estar geral."],  # 4: composto com hífen e sem hífen
        ["Avaliação psicológica, avaliacao sem acento."],  # 5: acentos
        ["Saúde mental, SAÚDE MENTAL e saude mental."],  # 6: três ocorrências exatas
    ]
    did = importar(cliente, "b.pdf", gerar_pdf(paginas))["documento_id"]
    indexar(cliente)
    return did


def _buscar(cliente, q, **kw):
    r = cliente.post("/api/busca", json={"consulta": q, "escopo": "biblioteca", **kw})
    assert r.status_code == 200, r.text
    return r.json()


def test_sem_aspas_recupera_paginas_com_as_palavras(cliente, biblioteca):
    r = _buscar(cliente, "saúde mental", ordem="pagina")
    assert r["modo"] == "palavras"
    assert [x["pagina"] for x in r["resultados"]] == [1, 2, 3, 6]
    por_pagina = {x["pagina"]: x for x in r["resultados"]}
    # palavras: cada palavra conta; a sequência exata é informada à parte
    assert por_pagina[2]["ocorrencias"] == 2 and por_pagina[2]["sequencia_exata"] == 0
    assert por_pagina[1]["sequencia_exata"] == 1


def test_com_aspas_recupera_somente_a_expressao_exata(cliente, biblioteca):
    r = _buscar(cliente, '"Saúde mental"', ordem="pagina")
    assert r["modo"] == "exata"
    assert [x["pagina"] for x in r["resultados"]] == [1, 3, 6]  # página 2 (palavras isoladas) fica fora
    oc = {x["pagina"]: x["ocorrencias"] for x in r["resultados"]}
    assert oc == {1: 1, 3: 1, 6: 3}
    assert r["total_ocorrencias"] == 5 and r["total_paginas"] == 3 and r["total_documentos"] == 1


def test_trecho_realca_a_expressao_completa(cliente, biblioteca):
    r = _buscar(cliente, '"saúde mental"', ordem="pagina")
    p1 = r["resultados"][0]
    realcados = [s["texto"] for s in p1["trecho"] if s["realce"]]
    assert " ".join(realcados).lower().split() == ["saúde", "mental"]
    ctx = contexto("A saúde e a mental. A saúde mental aqui.", traduzir('"saúde mental"').itens)
    assert [s["texto"] for s in ctx[0] if s["realce"]] == ["saúde mental"]


def test_expressao_entre_linhas(cliente, biblioteca):
    r = _buscar(cliente, '"saúde mental distribuída"')
    assert [x["pagina"] for x in r["resultados"]] == [3]


def test_acentos_e_maiusculas_sao_ignorados(cliente, biblioteca):
    r = _buscar(cliente, '"avaliacao psicologica"')
    assert [x["pagina"] for x in r["resultados"]] == [5]
    r = _buscar(cliente, "avaliação")
    assert r["resultados"][0]["ocorrencias"] == 2


def test_operadores_booleanos(cliente, biblioteca):
    assert [x["pagina"] for x in _buscar(cliente, '"saúde mental" NÃO policial', ordem="pagina")["resultados"]] == [3, 6]
    assert {x["pagina"] for x in _buscar(cliente, "ocupacional OU distribuída")["resultados"]} == {2, 3}
    r = _buscar(cliente, '"saúde mental" E programa')
    assert [x["pagina"] for x in r["resultados"]] == [3] and r["modo"] == "misto"


def test_termo_composto_com_hifen(cliente, biblioteca):
    r = _buscar(cliente, "bem-estar")
    assert [x["pagina"] for x in r["resultados"]] == [4]
    assert r["resultados"][0]["ocorrencias"] == 2  # "bem-estar" e "bem estar" têm os mesmos tokens
    r = _buscar(cliente, '"bem-estar policial"')
    assert r["resultados"][0]["ocorrencias"] == 1


def test_agrupamento_por_documento(cliente, biblioteca):
    outro = importar(cliente, "c.pdf", gerar_pdf([["Nada aqui."], ["Saúde mental em outro texto."]]))["documento_id"]
    indexar(cliente)
    r = _buscar(cliente, '"saúde mental"', agrupar=True)
    assert r["total_documentos"] == 2 and r["resultados"] == []
    grupos = {g["documento_id"]: g for g in r["grupos"]}
    assert grupos[biblioteca]["paginas_encontradas"] == 3 and grupos[biblioteca]["ocorrencias"] == 5
    assert [p["pagina"] for p in grupos[biblioteca]["paginas"]] == [1, 3, 6]  # em ordem de página
    assert grupos[outro]["paginas_encontradas"] == 1


def test_contexto_ampliado(cliente, biblioteca):
    r = cliente.get(f"/api/busca/contexto?documento_id={biblioteca}&pagina=6&q=%22sa%C3%BAde%20mental%22").json()
    realces = [s["texto"] for t in r["trechos"] for s in t if s["realce"]]
    assert len(realces) == 3


def test_busca_no_documento_informa_ocorrencias_por_pagina(cliente, biblioteca):
    r = cliente.get(f"/api/documentos/{biblioteca}/busca?q=%22sa%C3%BAde%20mental%22").json()
    assert r["modo"] == "exata" and r["total_ocorrencias"] == 5
    assert [(p["pagina"], p["ocorrencias"]) for p in r["paginas"]] == [(1, 1), (3, 1), (6, 3)]
    assert r["itens"][0] == {"tipo": "expressao", "texto": "saúde mental", "palavras": ["saúde", "mental"], "prefixo": False}


def test_contagem_unitaria():
    itens = traduzir('"saúde mental" polícia*').itens
    r = contar_ocorrencias("Saúde mental, policiais e polícia. saúde\nmental", itens)
    assert [t["ocorrencias"] for t in r["por_termo"]] == [2, 2]
