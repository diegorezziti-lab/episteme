"""Testes da etapa 006-B da v0.4.0 (módulo de Investigação). Dados sintéticos.

O corpus abaixo tem resultados esperados DEFINIDOS PREVIAMENTE (conjuntos de páginas), para que o
mecanismo não seja validado apenas por suas próprias contagens.
"""

from __future__ import annotations

import io
import sqlite3
import zipfile

import pytest
from conftest import importar, indexar
from pdf_sintetico import gerar_pdf

from episteme.servicos.consulta_booleana import validar

# ------------------------------------------------------------------ corpus sintético com gabarito
D1 = [  # artigo de 2019
    ["A saúde mental do policial militar exige acompanhamento."],
    ["Mental health of police officers in urban areas."],
    ["O estresse ocupacional afeta a saude e a vida mental de bombeiros."],
]
D2 = [  # artigo de 2021
    ["Police work and mental health outcomes were assessed."],
    ["Saude mental de professores da rede publica."],
]
D3 = [  # livro de 2015
    ["O policial militar e a saude mental no trabalho."],
    ["Policial civil e investigacao criminal."],
]
D4 = [["Saude mental policial em revisao."]]  # sem metadados aprovados (sem ano, sem tipo)
D5 = [[]]  # página sem camada de texto

EXEMPLO = '("saúde mental" OR "mental health") AND (policial OR police)'


@pytest.fixture
def corpus(cliente):
    def doc(nome, paginas, meta=None):
        did = importar(cliente, nome, gerar_pdf(paginas))["documento_id"]
        if meta:
            cliente.put(f"/api/documentos/{did}/metadados", json=meta)
        return did

    c = {
        "D1": doc("d1.pdf", D1, {"titulo": "Saude do policial", "autores": ["Ana Souza"], "ano": "2019", "tipo_documento": "artigo"}),
        "D2": doc("d2.pdf", D2, {"titulo": "Police and health", "autores": ["John Smith"], "ano": "2021", "tipo_documento": "artigo"}),
        "D3": doc("d3.pdf", D3, {"titulo": "Policia militar", "autores": ["Rui Lima"], "ano": "2015", "tipo_documento": "livro",
                                 "editora": "Ed", "local_publicacao": "São Paulo"}),
        "D4": doc("d4.pdf", D4),
        "D5": doc("d5.pdf", D5),
    }
    indexar(cliente)
    c["P"] = cliente.post("/api/projetos", json={"titulo": "Projeto P", "tipo": "livre"}).json()["id"]
    c["Q"] = cliente.post("/api/projetos", json={"titulo": "Projeto Q", "tipo": "livre"}).json()["id"]
    for d in ("D1", "D2"):
        assert cliente.put(f"/api/projetos/{c['P']}/documentos/{c[d]}").status_code == 200
    cliente.put(f"/api/projetos/{c['Q']}/documentos/{c['D3']}")
    c["C"] = cliente.post("/api/colecoes", json={"nome": "Policia"}).json()["id"]
    c["C2"] = cliente.post("/api/colecoes", json={"nome": "Revisoes", "pai_id": c["C"]}).json()["id"]
    c["T"] = cliente.post("/api/etiquetas", json={"nome": "internacional"}).json()["id"]
    cliente.post("/api/lote/classificacao", json={"documentos": [c["D3"]], "acao": "adicionar", "colecoes": [c["C"]]})
    cliente.post("/api/lote/classificacao", json={"documentos": [c["D4"]], "acao": "adicionar", "colecoes": [c["C2"]]})
    cliente.post("/api/lote/classificacao", json={"documentos": [c["D2"]], "acao": "adicionar", "etiquetas": [c["T"]]})
    return c


def _inv(cliente, pid, **kw):
    r = cliente.post(f"/api/projetos/{pid}/investigacoes", json={"titulo": "Investigação", **kw})
    assert r.status_code == 201, r.text
    return r.json()


def _executar(cliente, iid, expressao, escopo=None, nome="E"):
    e = cliente.post(f"/api/investigacoes/{iid}/estrategias", json={"nome": nome, "expressao": expressao, "escopo": escopo or {}})
    assert e.status_code == 201, e.text
    x = cliente.post(f"/api/estrategias/{e.json()['id']}/executar")
    assert x.status_code == 201, x.text
    return e.json(), x.json()


def _paginas(cliente, xid, c):
    nomes = {v: k for k, v in c.items()}
    r = cliente.get(f"/api/execucoes/{xid}/resultados?limite=2000").json()
    return {(nomes[x["documento_id"]], x["pagina"]) for x in r["resultados"]}


BIB = {"base": "biblioteca"}


# ------------------------------------------------------------------ 1. criação e edição
def test_criar_editar_versionar_e_arquivar_investigacao(cliente, corpus):
    i = _inv(cliente, corpus["P"], modelo="sistematica", questao="Q?", hipoteses="H1", conceitos_centrais=["estresse", " ", "estresse"])
    assert i["conceitos_centrais"] == ["estresse"] and i["estado"] == "planejamento" and i["versao"] == 1
    assert {c["id"] for c in i["campos_protocolo"]} >= {"criterios_inclusao", "criterios_exclusao", "sintese_autoral"}
    r = cliente.put(f"/api/investigacoes/{i['id']}", json={"questao": "Nova questão?", "estado": "busca",
                                                          "protocolo": {"criterios_inclusao": "estudos empíricos", "inventado": "x"}}).json()
    assert r["questao"] == "Nova questão?" and r["versao"] == 2 and r["protocolo"] == {"criterios_inclusao": "estudos empíricos"}
    v = cliente.get(f"/api/investigacoes/{i['id']}/versoes").json()
    assert v["versao_atual"] == 2 and v["versoes"][0]["dados"]["questao"] == "Q?"
    assert cliente.post(f"/api/investigacoes/{i['id']}/arquivar", json={"arquivada": True}).json()["arquivada"] is True
    assert cliente.get(f"/api/projetos/{corpus['P']}/investigacoes").json() == []
    assert len(cliente.get(f"/api/projetos/{corpus['P']}/investigacoes?arquivadas=true").json()) == 1
    assert cliente.post(f"/api/projetos/{corpus['P']}/investigacoes", json={"titulo": "x", "modelo": "inventado"}).status_code == 422


# ------------------------------------------------------------------ 2. separação entre projetos e reutilização
def test_investigacoes_separadas_por_projeto_e_reutilizacao_explicita(cliente, corpus):
    a = _inv(cliente, corpus["P"], titulo="Da P")
    _executar(cliente, a["id"], "policial")
    cliente.post(f"/api/investigacoes/{a['id']}/notas", json={"tipo": "duvida", "texto": "Conferir amostra"})
    assert [x["titulo"] for x in cliente.get(f"/api/projetos/{corpus['Q']}/investigacoes").json()] == []
    copia = cliente.post(f"/api/investigacoes/{a['id']}/reutilizar", json={"projeto_id": corpus["Q"]}).json()
    assert copia["projeto_id"] == corpus["Q"] and copia["origem_investigacao_id"] == a["id"]
    assert len(copia["estrategias"]) == 1 and copia["num_execucoes"] == 0  # execuções não são copiadas
    # a mesma estratégia, no outro projeto, pesquisa o corpus DO OUTRO projeto (escopo padrão = projeto)
    x = cliente.post(f"/api/estrategias/{copia['estrategias'][0]['id']}/executar").json()
    assert _paginas(cliente, x["id"], corpus) == {("D3", 1), ("D3", 2)}
    assert {n["texto"] for n in cliente.get(f"/api/investigacoes/{copia['id']}/area").json()["notas"]} == {"Conferir amostra"}


# ------------------------------------------------------------------ 3–6. sintaxe booleana (gabarito)
@pytest.mark.parametrize("expressao, esperado", [
    (EXEMPLO, {("D1", 1), ("D1", 2), ("D2", 1), ("D3", 1), ("D4", 1)}),
    ("policial NOT militar", {("D3", 2), ("D4", 1)}),
    ("policial -militar", {("D3", 2), ("D4", 1)}),
    ('"saude mental"', {("D1", 1), ("D2", 2), ("D3", 1), ("D4", 1)}),
    ("saude AND mental", {("D1", 1), ("D1", 3), ("D2", 2), ("D3", 1), ("D4", 1)}),
    ("saude mental", {("D1", 1), ("D1", 3), ("D2", 2), ("D3", 1), ("D4", 1)}),  # AND implícito
    ("bombeiros AND (estresse OR civil)", {("D1", 3)}),
    ("(bombeiros AND estresse) OR civil", {("D1", 3), ("D3", 2)}),
    ("bombeiros AND estresse OR civil", {("D1", 3), ("D3", 2)}),  # AND tem precedência sobre OR
    ("police OR policial", {("D1", 1), ("D1", 2), ("D2", 1), ("D3", 1), ("D3", 2), ("D4", 1)}),
    ("polic*", {("D1", 1), ("D1", 2), ("D2", 1), ("D3", 1), ("D3", 2), ("D4", 1)}),
    ("SAÚDE E MENTAL NÃO professores", {("D1", 1), ("D1", 3), ("D3", 1), ("D4", 1)}),
])
def test_expressoes_booleanas_contra_gabarito(cliente, corpus, expressao, esperado):
    i = _inv(cliente, corpus["P"])
    _, x = _executar(cliente, i["id"], expressao, BIB)
    assert _paginas(cliente, x["id"], corpus) == esperado
    assert x["total_paginas"] == len(esperado) and x["mecanismo"] == "lexical"


def test_exemplo_de_homologacao_traduzido_com_parenteses():
    v = validar(EXEMPLO)
    assert v["valida"] is True
    assert v["expressao_fts"] == '(("saúde mental" OR "mental health") AND ("policial" OR "police"))'


@pytest.mark.parametrize("expressao, trecho_erro", [
    ('"saude mental', "Aspas abertas"),
    ("(policial OR police", "Parêntese aberto"),
    ("policial OR police)", "Parêntese fechado sem abertura"),
    ("policial AND", "sem termo depois"),
    ("OR policial", "sem termo antes"),
    ("policial AND OR police", "Dois operadores seguidos"),
    ("NOT militar", "NOT precisa de um termo positivo"),
    ("policial OR NOT militar", "NOT não pode ser alternativa de OR"),
    ("()", "Parênteses vazios"),
    ("   ", "vazia"),
])
def test_sintaxe_invalida_tem_mensagem_compreensivel_e_nao_executa(cliente, corpus, expressao, trecho_erro):
    v = cliente.post("/api/investigacoes/validar-expressao", json={"expressao": expressao}).json()
    assert v["valida"] is False and trecho_erro in v["erro"]
    i = _inv(cliente, corpus["P"])
    e = cliente.post(f"/api/investigacoes/{i['id']}/estrategias", json={"nome": "E", "expressao": expressao}).json()
    r = cliente.post(f"/api/estrategias/{e['id']}/executar")
    assert r.status_code == 400 and cliente.get(f"/api/investigacoes/{i['id']}/execucoes").json() == []


def test_busca_simples_homologada_continua_igual_e_aceita_parenteses(cliente, corpus):
    r = cliente.post("/api/busca", json={"consulta": "saude mental", "escopo": "biblioteca", "limite": 50}).json()
    assert {(x["documento_id"], x["pagina"]) for x in r["resultados"]} == {
        (corpus[d], p) for d, p in {("D1", 1), ("D1", 3), ("D2", 2), ("D3", 1), ("D4", 1)}}
    r = cliente.post("/api/busca", json={"consulta": "bombeiros AND (estresse OR civil)", "escopo": "biblioteca"}).json()
    assert {(x["documento_id"], x["pagina"]) for x in r["resultados"]} == {(corpus["D1"], 3)}


# ------------------------------------------------------------------ 7. escopo documental
@pytest.mark.parametrize("escopo, esperado", [
    ({}, {("D1", 1), ("D1", 2), ("D2", 1)}),  # padrão: documentos do projeto P (D1, D2)
    ({"base": "biblioteca", "colecoes": ["C"]}, {("D3", 1), ("D4", 1)}),  # com subcoleções
    ({"base": "biblioteca", "colecoes": ["C"], "incluir_subcolecoes": False}, {("D3", 1)}),
    ({"base": "biblioteca", "etiquetas": ["T"]}, {("D2", 1)}),
    ({"base": "biblioteca", "documentos": ["D1"]}, {("D1", 1), ("D1", 2)}),
    ({"base": "biblioteca", "tipos": ["livro"]}, {("D3", 1)}),
    ({"base": "biblioteca", "ano_inicio": "2018", "ano_fim": "2022"}, {("D1", 1), ("D1", 2), ("D2", 1)}),
    ({"base": "projeto", "etiquetas": ["T"]}, {("D2", 1)}),  # interseção
    ({"base": "projeto", "tipos": ["livro"]}, set()),
])
def test_escopo_documental_contra_gabarito(cliente, corpus, escopo, esperado):
    esc = {k: ([corpus[x] for x in v] if k in ("colecoes", "etiquetas", "documentos") else v) for k, v in escopo.items()}
    i = _inv(cliente, corpus["P"])
    _, x = _executar(cliente, i["id"], EXEMPLO, esc)
    assert _paginas(cliente, x["id"], corpus) == esperado
    assert x["escopo"]["definicao"]["base"] == (escopo.get("base") or "projeto")  # escopo registrado na execução


def test_escopo_conta_documentos_sem_ano_e_relata_corpus_nao_pesquisavel(cliente, corpus):
    i = _inv(cliente, corpus["P"])
    e = cliente.post(f"/api/investigacoes/{i['id']}/estrategias",
                     json={"nome": "E", "expressao": EXEMPLO, "escopo": {"base": "biblioteca", "ano_inicio": "2010"}}).json()
    p = cliente.post(f"/api/estrategias/{e['id']}/escopo/previa").json()
    assert p["documentos_no_escopo"] == 3 and p["excluidos_sem_ano"] == 2  # D4 e D5 sem ano aprovado
    # biblioteca inteira: D5 tem página sem texto e D6 está pendente de indexação
    importar(cliente, "d6.pdf", gerar_pdf([["Saude mental policial pendente."]]))
    _, x = _executar(cliente, i["id"], EXEMPLO, BIB)
    assert x["cobertura"]["paginas_sem_texto"] >= 1
    assert "A ausência de resultados não significa ausência de evidências" in x["aviso_cobertura"]
    assert x["documentos_no_escopo"] == 6 and x["cobertura"]["documentos_indexados"] < 6


# ------------------------------------------------------------------ 8. classificação manual
def test_classificacao_manual_exige_justificativa_para_excluir_e_e_versionada(cliente, corpus):
    i = _inv(cliente, corpus["P"])
    _, x = _executar(cliente, i["id"], EXEMPLO, BIB)
    res = cliente.get(f"/api/execucoes/{x['id']}/resultados").json()
    assert all(r["classificacao"]["classe"] == "pendente" for r in res["resultados"])  # nada é classificado pelo sistema
    r1 = next(r for r in res["resultados"] if r["documento_id"] == corpus["D1"] and r["pagina"] == 1)
    url = f"/api/investigacoes/{i['id']}/classificacoes"
    r = cliente.put(url, json={"documento_id": corpus["D4"], "pagina": 1, "classe": "excluido"})
    assert r.status_code == 400 and "justificativa" in r.json()["detalhe"]
    cliente.put(url, json={"documento_id": corpus["D4"], "pagina": 1, "classe": "excluido", "justificativa": "sem método"})
    cliente.put(url, json={"documento_id": corpus["D1"], "pagina": 1, "classe": "contextual", "resultado_id": r1["id"]})
    c = cliente.put(url, json={"documento_id": corpus["D1"], "pagina": 1, "classe": "aprofundar", "nota": "ler o capítulo"}).json()
    assert c["classe"] == "aprofundar" and c["versao"] == 2
    res = cliente.get(f"/api/execucoes/{x['id']}/resultados?agrupar=true").json()
    assert res["contagem_classes"] == {"pendente": 3, "excluido": 1, "aprofundar": 1} and "não indicam relevância" in res["aviso_contagens"]
    grupos = {g["documento_id"]: g for g in res["grupos"]}
    assert grupos[corpus["D1"]]["paginas_encontradas"] == 2 and len(grupos) == 4
    so_exc = cliente.get(f"/api/execucoes/{x['id']}/resultados?classe=excluido").json()["resultados"]
    assert [(r["documento_id"], r["classificacao"]["justificativa"]) for r in so_exc] == [(corpus["D4"], "sem método")]
    area = cliente.get(f"/api/investigacoes/{i['id']}/area").json()
    assert [s["pagina"] for s in area["selecionados"]] == [1] and area["excluidos"][0]["classificacao"]["justificativa"] == "sem método"


def test_resultado_preserva_trecho_paginas_origem_e_acesso_ao_pdf(cliente, corpus):
    i = _inv(cliente, corpus["P"])
    _, x = _executar(cliente, i["id"], EXEMPLO, {"base": "biblioteca", "documentos": [corpus["D1"]]})
    r = next(r for r in cliente.get(f"/api/execucoes/{x['id']}/resultados").json()["resultados"] if r["pagina"] == 1)
    assert r["trecho_sugerido"] == "A saúde mental do policial militar exige acompanhamento."
    assert r["origem_texto"] and r["pagina_editorial"] is not None and r["arquivo_sha256"]
    assert any(seg.get("realce") for seg in r["trecho"]) and r["titulo"] == "Saude do policial"
    assert cliente.get(f"/api/documentos/{r['documento_id']}/arquivo").status_code == 200


# ------------------------------------------------------------------ comparação entre estratégias
def test_comparacao_entre_estrategias_por_conjuntos(cliente, corpus):
    i = _inv(cliente, corpus["P"])
    _, a = _executar(cliente, i["id"], '"saude mental"', BIB, "frase")
    _, b = _executar(cliente, i["id"], "saude AND mental", BIB, "termos")
    c = cliente.get(f"/api/investigacoes/{i['id']}/comparar", params={"a": a["id"], "b": b["id"]}).json()
    assert c["paginas"] == {"ambas": 4, "so_a": 0, "so_b": 1}
    assert [(r["documento_id"], r["pagina"]) for r in c["so_b"]] == [(corpus["D1"], 3)]
    assert "não torna uma estratégia melhor" in c["aviso"]


# ------------------------------------------------------------------ 9. reutilização de fontes nos módulos existentes
def test_registros_derivados_reutilizam_fonte_e_rastreiam_origem(cliente, corpus):
    pid = corpus["P"]
    i = _inv(cliente, pid)
    est, x = _executar(cliente, i["id"], EXEMPLO)
    r = next(r for r in cliente.get(f"/api/execucoes/{x['id']}/resultados").json()["resultados"]
             if r["documento_id"] == corpus["D1"] and r["pagina"] == 1)
    fonte = {"documento_id": r["documento_id"], "pagina": r["pagina"], "trecho": r["trecho_sugerido"]}
    f = cliente.post("/api/fichamentos", json={"projeto_id": pid, "modalidade": "citacoes", "documento_id": r["documento_id"],
                                               "trechos": [{"tipo": "citacao_direta", "texto": "", "fonte": fonte}]}).json()
    item = f["trechos"][0]
    assert item["fonte"]["verificacao"] == "localizada" and item["integridade"]["estado"] == "valida"
    c = cliente.post(f"/api/projetos/{pid}/conceitos", json={"nome": "Saúde mental policial"}).json()
    c = cliente.post(f"/api/conceitos/{c['id']}/definicoes", json={"natureza": "parafrase", "texto": "Def. do pesquisador", "fonte": fonte})
    assert c.status_code in (200, 201), c.text
    a = cliente.post(f"/api/projetos/{pid}/argumentos", json={"enunciado": "Acompanhamento é necessário"}).json()
    ev = cliente.post(f"/api/argumentos/{a['id']}/evidencias", json={"relacao": "favoravel", "fonte": fonte}).json()
    evid = ev["evidencias"]["favoravel"][0]["id"]
    an = cliente.post(f"/api/documentos/{r['documento_id']}/anotacoes", json={"pagina": 1, "texto": "Ver acompanhamento"}).json()
    url = f"/api/investigacoes/{i['id']}/vinculos"
    for tipo, rid in (("fichamento_trecho", item["id"]), ("evidencia", evid), ("anotacao", an["id"])):
        v = cliente.post(url, json={"tipo": tipo, "registro_id": rid, "resultado_id": r["id"]})
        assert v.status_code == 201, v.text
        v = v.json()
        assert (v["execucao_id"], v["estrategia_id"], v["documento_id"], v["pagina"]) == (x["id"], est["id"], corpus["D1"], 1)
    assert cliente.post(url, json={"tipo": "conceito", "registro_id": "inexistente"}).status_code == 404
    outra = _inv(cliente, pid, titulo="Outra")
    assert cliente.post(f"/api/investigacoes/{outra['id']}/vinculos",
                        json={"tipo": "anotacao", "registro_id": an["id"], "resultado_id": r["id"]}).status_code == 400
    area = cliente.get(f"/api/investigacoes/{i['id']}/area").json()["vinculos"]
    assert len(area["fichamentos"]) == 1 and len(area["argumentos"]) == 1 and len(area["destaques_anotacoes"]) == 1
    assert area["argumentos"][0]["registro"]["titulo"] == "Acompanhamento é necessário"


# ------------------------------------------------------------------ 10–11. histórico e reprodutibilidade
def test_execucoes_historicas_sao_imutaveis_e_podem_ser_reexecutadas(cliente, corpus):
    i = _inv(cliente, corpus["P"])
    est, x1 = _executar(cliente, i["id"], EXEMPLO)
    antes = cliente.get(f"/api/execucoes/{x1['id']}/resultados").json()["resultados"]
    assert x1["corpus"]["documentos"] == 2 and len(x1["corpus"]["assinatura"]) == 64 and x1["revisao_esquema"] == "0007"
    # a estratégia muda (versionada), o título de um documento muda e um documento novo entra no projeto
    cliente.put(f"/api/estrategias/{est['id']}", json={"expressao": "policial", "motivo": "ampliar"})
    assert cliente.get(f"/api/estrategias/{est['id']}/versoes").json()["versoes"][0]["dados"]["expressao"] == EXEMPLO
    cliente.put(f"/api/documentos/{corpus['D1']}/metadados", json={"titulo": "Titulo alterado depois"})
    d6 = importar(cliente, "d6.pdf", gerar_pdf([["Mental health and police stress."]]), projeto_id=corpus["P"])["documento_id"]
    indexar(cliente)
    h = cliente.get(f"/api/execucoes/{x1['id']}").json()
    assert h["expressao"] == EXEMPLO and h["corpus_mudou"] is True and h["total_paginas"] == 3
    assert cliente.get(f"/api/execucoes/{x1['id']}/resultados").json()["resultados"] == antes  # nada retroativo
    assert {r["titulo"] for r in antes} >= {"Saude do policial"}
    # reexecução da MESMA expressão e definição de escopo: novo registro, apontando para o anterior
    x2 = cliente.post(f"/api/execucoes/{x1['id']}/reexecutar").json()
    assert x2["id"] != x1["id"] and x2["expressao"] == EXEMPLO and x2["reexecucao_de"] == x1["id"]
    assert x2["total_paginas"] == 4 and x2["corpus"]["assinatura"] != x1["corpus"]["assinatura"]
    novos = cliente.get(f"/api/execucoes/{x2['id']}/resultados").json()["resultados"]
    assert d6 in {r["documento_id"] for r in novos} and "Titulo alterado depois" in {r["titulo"] for r in novos}
    # a estratégia atual (editada) gera um terceiro registro; os anteriores continuam listados
    x3 = cliente.post(f"/api/estrategias/{est['id']}/executar").json()
    assert x3["expressao"] == "policial" and x3["estrategia_versao"] == 2
    assert [e["id"] for e in cliente.get(f"/api/investigacoes/{i['id']}/execucoes").json()] == [x3["id"], x2["id"], x1["id"]]
    # excluir a estratégia não apaga o histórico
    cliente.delete(f"/api/estrategias/{est['id']}")
    hist = cliente.get(f"/api/investigacoes/{i['id']}/execucoes").json()
    assert len(hist) == 3 and hist[-1]["estrategia_nome"] == "E" and hist[-1]["estrategia_id"] is None
    assert cliente.get(f"/api/execucoes/{x1['id']}/resultados").json()["resultados"] == antes


# ------------------------------------------------------------------ 12. modelos de revisão
def test_modelos_de_revisao_sao_estruturas_editaveis_sem_julgamentos_automaticos(cliente, corpus):
    m = cliente.get("/api/investigacoes/modelos").json()
    assert {x["id"] for x in m["modelos"]} == {"narrativa", "integrativa", "sistematica", "escopo", "teorica", "documental", "livre"}
    assert "não certifica" in m["aviso_modelo"] and [x["nome"] for x in m["mecanismos"] if x.get("disponivel", True)] == ["lexical"]  # 006-C: semântica opcional, indisponível
    for mod in m["modelos"]:
        i = _inv(cliente, corpus["P"], modelo=mod["id"])
        assert i["protocolo"] == {} and [c["id"] for c in i["campos_protocolo"]] == mod["campos"]  # nada preenchido
    i = _inv(cliente, corpus["P"], modelo="livre")
    r = cliente.put(f"/api/investigacoes/{i['id']}", json={"modelo": "escopo", "protocolo": {"criterios_inclusao": "x"}}).json()
    assert r["modelo"] == "escopo" and r["protocolo"] == {"criterios_inclusao": "x"}


# ------------------------------------------------------------------ 13. exportação
def _md(cliente, iid, modo="final"):
    return cliente.get(f"/api/investigacoes/{iid}/exportar?formato=md&modo={modo}")


def test_exportacao_distingue_documento_e_pesquisador_e_respeita_integridade(cliente, corpus):
    pid = corpus["P"]
    i = _inv(cliente, pid, modelo="integrativa", questao="Como o PAAPM acompanha?", hipoteses="Hipótese do pesquisador",
             protocolo={"sintese_autoral": "Síntese escrita pelo pesquisador", "limitacoes": "Corpus pequeno"})
    _, x = _executar(cliente, i["id"], EXEMPLO, BIB)
    res = cliente.get(f"/api/execucoes/{x['id']}/resultados").json()["resultados"]
    r = next(r for r in res if r["documento_id"] == corpus["D1"] and r["pagina"] == 1)
    url = f"/api/investigacoes/{i['id']}/classificacoes"
    cliente.put(url, json={"documento_id": corpus["D1"], "pagina": 1, "classe": "relevante", "nota": "comentário meu"})
    cliente.put(url, json={"documento_id": corpus["D4"], "pagina": 1, "classe": "excluido", "justificativa": "duplicado"})
    fonte = {"documento_id": r["documento_id"], "pagina": 1, "trecho": r["trecho_sugerido"]}
    f = cliente.post("/api/fichamentos", json={"projeto_id": pid, "modalidade": "citacoes", "documento_id": r["documento_id"],
                                               "trechos": [{"tipo": "citacao_direta", "texto": "", "fonte": fonte}]}).json()
    cliente.post(f"/api/investigacoes/{i['id']}/vinculos", json={"tipo": "fichamento_trecho", "registro_id": f["trechos"][0]["id"], "resultado_id": r["id"]})
    cliente.post(f"/api/investigacoes/{i['id']}/notas", json={"tipo": "contraponto", "texto": "Estudo X diverge"})
    cliente.post(f"/api/investigacoes/{i['id']}/notas", json={"tipo": "pendencia", "texto": "Obter versão impressa"})
    md = _md(cliente, i["id"])
    assert md.status_code == 200, md.text
    t = md.content.decode()
    for esperado in ("Como o PAAPM acompanha?", "Hipóteses ou pressupostos do pesquisador (não verificados pelo sistema)",
                     EXEMPLO, "Trecho localizado pela busca no texto extraído (não é citação conferida)",
                     "A saúde mental do policial militar exige acompanhamento.", "Comentário do pesquisador", "comentário meu",
                     "Justificativas de exclusão", "duplicado", "Contraponto", "Estudo X diverge", "Síntese escrita pelo pesquisador",
                     "Pendência em aberto: Obter versão impressa", "página editorial não confirmada", "Corpus pequeno",
                     "SOUZA, Ana", "O sistema não produziu conclusões", "não indicam relevância"):
        assert esperado in t, esperado
    assert "RASCUNHO" not in t
    docx = cliente.get(f"/api/investigacoes/{i['id']}/exportar?formato=docx")
    assert docx.status_code == 200
    with zipfile.ZipFile(io.BytesIO(docx.content)) as z:
        assert "Síntese escrita pelo pesquisador" in z.read("word/document.xml").decode()
    # uma citação direta derivada que não confere bloqueia a exportação final (regra da 006-A)
    c = cliente.post(f"/api/projetos/{pid}/conceitos", json={"nome": "Estresse"}).json()
    c = cliente.post(f"/api/conceitos/{c['id']}/definicoes", json={"natureza": "citacao_direta", "texto": "x",
                     "fonte": {"documento_id": corpus["D1"], "pagina": 1, "trecho": "frase que não existe no documento"}}).json()
    cliente.post(f"/api/investigacoes/{i['id']}/vinculos", json={"tipo": "definicao", "registro_id": c["definicoes"][0]["id"]})
    for fmt in ("md", "docx"):
        r = cliente.get(f"/api/investigacoes/{i['id']}/exportar?formato={fmt}")
        assert r.status_code == 409 and len(r.json()["pendencias"]) == 1
    t = _md(cliente, i["id"], "rascunho").content.decode()
    assert "RASCUNHO DE TRABALHO" in t and "CITAÇÃO NÃO VERIFICADA" in t


# ------------------------------------------------------------------ 14. persistência
def test_investigacao_persiste_apos_reinicio(cliente, corpus, novo_cliente):
    i = _inv(cliente, corpus["P"], questao="Persistente?")
    _, x = _executar(cliente, i["id"], EXEMPLO)
    cliente.put(f"/api/investigacoes/{i['id']}/classificacoes", json={"documento_id": corpus["D2"], "pagina": 1, "classe": "relevante"})
    cliente.post(f"/api/investigacoes/{i['id']}/notas", json={"tipo": "lacuna", "texto": "Faltam estudos brasileiros"})
    antes = cliente.get(f"/api/execucoes/{x['id']}/resultados").json()
    cliente.close()
    cliente.app.state.engine.dispose()
    c2 = novo_cliente()
    d = c2.get(f"/api/investigacoes/{i['id']}").json()
    assert d["questao"] == "Persistente?" and d["num_execucoes"] == 1
    assert c2.get(f"/api/execucoes/{x['id']}/resultados").json()["resultados"] == antes["resultados"]
    area = c2.get(f"/api/investigacoes/{i['id']}/area").json()
    assert area["contagem_classes"] == {"relevante": 1} and area["notas"][0]["texto"] == "Faltam estudos brasileiros"


# ------------------------------------------------------------------ 15. compatibilidade com a base da 006-A
def test_migracao_0006_ida_e_volta_preserva_dados_da_006a(cliente, cfg, corpus):
    from episteme.banco import criar_engine, migrar, revisao_atual

    pid = corpus["P"]
    f = cliente.post("/api/fichamentos", json={"projeto_id": pid, "modalidade": "citacoes", "documento_id": corpus["D1"],
                                               "trechos": [{"tipo": "citacao_direta", "texto": "", "fonte": {
                                                   "documento_id": corpus["D1"], "pagina": 1, "trecho": "A saúde mental do policial militar"}}]}).json()
    i = _inv(cliente, pid)
    _executar(cliente, i["id"], EXEMPLO)
    cliente.close()
    cliente.app.state.engine.dispose()
    from alembic import command

    from episteme.banco import _alembic_cfg

    command.downgrade(_alembic_cfg(cfg.banco), "0005")
    con = sqlite3.connect(cfg.banco)
    try:
        tabelas = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        n_fontes = con.execute("SELECT COUNT(*) FROM fonte_documental").fetchone()[0]
    finally:
        con.close()
    assert "investigacao" not in tabelas and "fonte_documental" in tabelas and n_fontes >= 1
    migrar(cfg.banco)
    eng = criar_engine(cfg.banco)
    assert revisao_atual(eng) == "0007"
    eng.dispose()
    con = sqlite3.connect(cfg.banco)
    try:
        assert con.execute("SELECT COUNT(*) FROM investigacao").fetchone()[0] == 0  # tabelas recriadas vazias
        assert con.execute("SELECT COUNT(*) FROM fichamento WHERE id = ?", (f["id"],)).fetchone()[0] == 1
    finally:
        con.close()
