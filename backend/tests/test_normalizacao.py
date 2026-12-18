"""INT-002: qualidade da extração textual e normalização conservadora (n1)."""

from __future__ import annotations

import pytest
from conftest import importar, indexar
from pdf_sintetico import gerar_pdf
from sqlalchemy import select
from sqlalchemy.orm import Session

from episteme.modelos import Pagina
from episteme.servicos import extracao
from episteme.servicos.normalizacao import normalizar, normalizar_documento, trecho_original, vocabulario


def test_pdfium_marca_hifen_de_fim_de_linha_com_nao_caractere(tmp_path):
    """Comportamento real do motor que causava os 'caracteres corrompidos'."""
    pdf = tmp_path / "h.pdf"
    pdf.write_bytes(gerar_pdf([["A avalia-", "ção psicológica"]]))
    pg = next(extracao.extrair_paginas(pdf))
    assert "\ufffe" in pg.texto_extraido  # texto extraído original preservado como veio
    assert "\ufffe" not in pg.texto and "avaliação psicológica" in pg.texto
    assert pg.estado == "ok"


@pytest.mark.parametrize(
    ("bruto", "esperado"),
    [
        ("avalia\ufffeção", "avaliação"),  # hifenização tipográfica (presumida)
        ("pre-\nvenção", "prevenção"),  # hífen comum + quebra de linha
        ("Encontra\ufffese", "Encontra-se"),  # pronome oblíquo
        ("COVID\ufffe19", "COVID-19"),  # segunda parte com algarismo
        ("Sars\ufffeCoV", "Sars-CoV"),  # segunda parte com maiúscula
        ("pós\ufffegraduação", "pós-graduação"),  # prefixo com hífen
        ("pré\ufffeteste", "pré-teste"),
        ("sem\ufffepre", "sempre"),  # "sem" não é tratado como prefixo
        ("pró\ufffeprio", "próprio"),
        ("ex\ufffeterno", "externo"),
        ("well\ufffebeing", "well-being"),
        ("bem-estar no meio da linha", "bem-estar no meio da linha"),  # hífen legítimo intocado
        ("auto-estima e saúde-doença", "auto-estima e saúde-doença"),
    ],
)
def test_hifenizacao(bruto, esperado):
    assert normalizar(bruto).texto == esperado


def test_evidencia_do_documento_decide_hifen():
    # "saúde-doença" aparece hifenizado em outra página: o fim de linha mantém o hífen
    paginas = ["modelo saúde\ufffedoença", "o modelo saúde-doença é discutido"]
    assert normalizar_documento(paginas)[0].texto == "modelo saúde-doença"
    # "avaliação" aparece inteira em outra página: unir não é presunção
    r = normalizar_documento(["a avalia\ufffeção", "outra avaliação"])[0]
    assert r.texto == "a avaliação"
    assert r.ajustes.hifens_unidos == 1 and r.ajustes.hifens_unidos_presumidos == 0
    # as duas formas aparecem: mantém o hífen e conta como ambígua
    r = normalizar_documento(["co\ufffeautoria", "coautoria e co-autoria"])[0]
    assert r.texto == "co-autoria" and r.ajustes.hifens_ambiguos == 1
    # duas palavras do documento (>= 4 letras) unidas por hífen de fim de linha: mantém
    r = normalizar_documento(["relação polícia\ufffecomunidade", "a polícia e a comunidade"])[0]
    assert r.texto == "relação polícia-comunidade"


def test_caracteres_invisiveis_controle_ligaduras_e_espacos():
    bruto = "a \ufb01gura\u00a0\u00a0com\u200b\u00adtexto\x07  \r\nﬂuxo \ufb03\t fim   \r\n"
    r = normalizar(bruto)
    assert r.texto == "a figura comtexto\nfluxo ffi fim"
    a = r.ajustes
    assert a.ligaduras == 3 and a.invisiveis == 2 and a.controles == 1 and a.espacos == 2


def test_unicode_nfc_compoe_acentos_decompostos():
    assert normalizar("sau\u0301de mental").texto == "saúde mental"


def test_nao_altera_simbolos_cientificos():
    # NFKC trocaria "m²" por "m2" e "½" por "1/2"; a n1 não faz isso
    bruto = "Área de 3 m² (p < 0,05; ½ amostra; α = 0,8; µg)"
    assert normalizar(bruto).texto == bruto


def test_mapa_para_o_texto_extraido_original():
    bruto = "A \ufb01gura da avalia\ufffeção\r\nfinal"
    r = normalizar(bruto, com_mapa=True)
    assert len(r.mapa) == len(r.texto)
    i = r.texto.index("figura")
    assert trecho_original(bruto, i, i + len("figura")) == "\ufb01gura"
    j = r.texto.index("avaliação")
    assert trecho_original(bruto, j, j + len("avaliação")) == "avalia\ufffeção"


def test_normalizacao_reproduzivel():
    textos = ["Saúde\ufffemental e bem\ufffeestar\r\n", "outra página com saúde"]
    assert [r.texto for r in normalizar_documento(textos)] == [r.texto for r in normalizar_documento(list(textos))]
    assert vocabulario(textos) == vocabulario(textos)


def test_caracteres_suspeitos_sinalizam_problema():
    r = normalizar("\ufffd\ufffd\ufffd ab")
    assert r.ajustes.suspeitos == 3
    assert extracao.avaliar(r.texto) == "problema"


def test_indexacao_grava_tres_representacoes_e_busca_palavra_hifenizada(cliente):
    pdf = gerar_pdf([
        ["Programa de avalia-", "ção psicológica do bem-", "estar policial."],
        ["Uma avaliação contínua."],
    ])
    did = importar(cliente, "h.pdf", pdf)["documento_id"]
    indexar(cliente)
    with Session(cliente.app.state.engine) as s:
        pg = s.scalar(select(Pagina).where(Pagina.documento_id == did, Pagina.numero == 1))
        assert "\ufffe" in pg.texto_extraido
        assert pg.normalizacao == "n1"
        assert "avaliação psicológica do bem-estar policial" in pg.texto.replace("\n", " ")
        assert pg.ajustes["hifens_unidos"] == 1 and pg.ajustes["hifens_mantidos"] == 1
    r = cliente.post("/api/busca", json={"consulta": "avaliação", "escopo": "biblioteca"}).json()
    assert {x["pagina"] for x in r["resultados"]} == {1, 2}
    r = cliente.post("/api/busca", json={"consulta": '"bem-estar"', "escopo": "biblioteca"}).json()
    assert [x["pagina"] for x in r["resultados"]] == [1]
    # a API expõe as duas versões do texto da página
    p = cliente.get(f"/api/documentos/{did}/paginas/1").json()
    assert "\ufffe" in p["texto_extraido"] and "avaliação" in p["texto"]
    assert p["normalizacao"] == "n1"
