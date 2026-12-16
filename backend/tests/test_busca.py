"""Incremento B — busca FTS5: acentos, frases, operadores, escopos, isolamento e páginas de origem."""

from __future__ import annotations

import pytest
from conftest import importar, indexar
from pdf_sintetico import gerar_pdf

from episteme.servicos.busca import traduzir
from episteme.servicos.erros import ErroEpisteme


@pytest.fixture
def biblioteca(cliente):
    """Três documentos sintéticos; A e B no projeto P1, C no projeto P2."""
    p1 = cliente.post("/api/projetos", json={"titulo": "Projeto Um"}).json()["id"]
    p2 = cliente.post("/api/projetos", json={"titulo": "Projeto Dois"}).json()["id"]
    a = importar(
        cliente,
        "a.pdf",
        gerar_pdf(
            [
                ["Introdução geral ao tema"],
                ["A Saúde Mental do policial militar exige atenção."],
                ["Estresse ocupacional e ansiedade em serviço."],
            ]
        ),
        p1,
    )["documento_id"]
    b = importar(
        cliente,
        "b.pdf",
        gerar_pdf([["Avaliação psicológica de candidatos"], ["saude mental e bem-estar no trabalho"]]),
        p1,
    )["documento_id"]
    c = importar(
        cliente,
        "c.pdf",
        gerar_pdf([["Capítulo isolado"], ["O termo SAÚDE aparece aqui; mental aparece longe."]]),
        p2,
    )["documento_id"]
    indexar(cliente)
    return {"p1": p1, "p2": p2, "a": a, "b": b, "c": c}


def _hits(cliente, **corpo):
    r = cliente.post("/api/busca", json=corpo)
    assert r.status_code == 200, r.text
    return {(x["documento_id"], x["pagina"]) for x in r.json()["resultados"]}


def test_busca_ignora_acentos_e_maiusculas(cliente, biblioteca):
    b = biblioteca
    esperado = {(b["a"], 2), (b["b"], 2), (b["c"], 2)}
    assert _hits(cliente, consulta="saúde") == esperado
    assert _hits(cliente, consulta="SAUDE") == esperado
    assert _hits(cliente, consulta="Saúde") == esperado


def test_frase_exata(cliente, biblioteca):
    b = biblioteca
    assert _hits(cliente, consulta='"saúde mental"') == {(b["a"], 2), (b["b"], 2)}
    # sem aspas: as duas palavras na mesma página, em qualquer posição
    assert (b["c"], 2) in _hits(cliente, consulta="saúde mental")


def test_operadores_booleanos(cliente, biblioteca):
    b = biblioteca
    assert _hits(cliente, consulta="estresse OU avaliação") == {(b["a"], 3), (b["b"], 1)}
    assert _hits(cliente, consulta="saúde NÃO policial") == {(b["b"], 2), (b["c"], 2)}
    assert _hits(cliente, consulta="saúde -policial") == {(b["b"], 2), (b["c"], 2)}
    assert _hits(cliente, consulta="psicol*") == {(b["b"], 1)}


def test_resultado_aponta_para_pagina_original_com_trecho_realcado(cliente, biblioteca):
    b = biblioteca
    r = cliente.post("/api/busca", json={"consulta": "ansiedade"}).json()
    assert r["total"] == 1
    x = r["resultados"][0]
    assert (x["documento_id"], x["pagina"], x["origem_texto"]) == (b["a"], 3, "camada_texto")
    realcados = [s["texto"] for s in x["trecho"] if s["realce"]]
    assert realcados == ["ansiedade"]
    # o texto da página de origem realmente contém o termo (vínculo verificável)
    pagina = cliente.get(f"/api/documentos/{b['a']}/paginas/3").json()
    assert "ansiedade" in pagina["texto"]
    assert x["titulo"] == "a.pdf"  # sem título aprovado, mostra o nome do arquivo


def test_escopo_projeto_isola_resultados(cliente, biblioteca):
    b = biblioteca
    so_p1 = _hits(cliente, consulta="saúde", escopo="projeto", projeto_id=b["p1"])
    assert so_p1 == {(b["a"], 2), (b["b"], 2)}
    so_p2 = _hits(cliente, consulta="saúde", escopo="projeto", projeto_id=b["p2"])
    assert so_p2 == {(b["c"], 2)}
    assert cliente.post("/api/busca", json={"consulta": "x", "escopo": "projeto"}).status_code == 400


def test_escopo_documentos_selecionados(cliente, biblioteca):
    b = biblioteca
    assert _hits(cliente, consulta="saúde", escopo="documentos", documentos=[b["c"]]) == {(b["c"], 2)}


def test_busca_dentro_do_documento_em_ordem_de_pagina(cliente, biblioteca):
    b = biblioteca
    r = cliente.get(f"/api/documentos/{b['a']}/busca", params={"q": "serviço OU policial"}).json()
    assert [p["pagina"] for p in r["paginas"]] == [2, 3]
    assert r["indexado"] is True
    assert r["termos"] == ["serviço", "policial"]


def test_documentos_nao_indexados_sao_informados(cliente, biblioteca):
    novo = importar(cliente, "novo.pdf", gerar_pdf([["saúde ainda não indexada"]]))["documento_id"]
    r = cliente.post("/api/busca", json={"consulta": "saúde"}).json()
    cob = r["cobertura"]
    assert cob["documentos_no_escopo"] == 4 and cob["documentos_indexados"] == 3
    assert [d["documento_id"] for d in cob["nao_indexados"]] == [novo]
    assert novo not in {x["documento_id"] for x in r["resultados"]}
    # no escopo do projeto 1 todos estão indexados
    r1 = cliente.post("/api/busca", json={"consulta": "saúde", "escopo": "projeto", "projeto_id": biblioteca["p1"]}).json()
    assert r1["cobertura"]["nao_indexados"] == []


def test_paginas_sem_texto_sao_contadas_na_cobertura(cliente):
    importar(cliente, "digitalizado.pdf", gerar_pdf([[], [], ["única página com texto"]]))
    indexar(cliente)
    cob = cliente.post("/api/busca", json={"consulta": "texto"}).json()["cobertura"]
    assert cob["paginas_sem_texto"] == 2


@pytest.mark.parametrize(
    "consulta",
    ['"', "(", "NEAR(a b)", "a AND", "OR", "* ", "col:valor", "a\" OR \"b", "'; DROP TABLE pagina; --", "^início"],
)
def test_consultas_malformadas_nao_quebram(cliente, biblioteca, consulta):
    r = cliente.post("/api/busca", json={"consulta": consulta})
    assert r.status_code in (200, 400), r.text
    assert cliente.post("/api/busca", json={"consulta": "saúde"}).json()["total"] == 3  # índice intacto


def test_tradutor_sempre_usa_aspas():
    assert traduzir('policial "saúde mental" OU estresse').expressao == '"policial" AND "saúde mental" OR "estresse"'
    with pytest.raises(ErroEpisteme):
        traduzir("NÃO policial")
    with pytest.raises(ErroEpisteme):
        traduzir("   ")
