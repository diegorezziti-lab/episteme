"""Testes da v0.3.0 (PROMPT 005, seção 13, itens 1–22). Dados sintéticos apenas."""

from __future__ import annotations

import hashlib
import io
import shutil
import threading
import time
import zipfile

import pytest
from conftest import importar, indexar
from corpus_sintetico import _fluxo_coluna, _pdf, digitalizado, livro, sem_texto
from pdf_sintetico import gerar_pdf

from episteme.servicos import autores, normalizacao, ocr

TEM_TESSERACT = ocr.diagnosticar(renovar=True).disponivel and "por" in ocr.diagnosticar().idiomas


def _doc(cliente, nome, paginas, **kw):
    r = importar(cliente, nome, gerar_pdf(paginas, **kw))
    indexar(cliente)
    return r["documento_id"]


def _projeto(cliente, titulo="Projeto A"):
    return cliente.post("/api/projetos", json={"titulo": titulo, "tipo": "livre"}).json()["id"]


PAG_A = ["Saude mental policial e um tema central.", "O acompanhamento psicologico reduz o sofrimento."]
PAG_B = ["A avaliacao psicologica exige instrumentos validados.", "Os resultados indicam efeito moderado."]
PAG_C = ["Pagina dupla: o estresse ocupacional aparece aqui.", "Conclusao provisoria do capitulo."]


# 1 ---------------------------------------------------------------- página editorial nos resultados
def test_01_pagina_editorial_nos_resultados(cliente):
    did = _doc(cliente, "a.pdf", [PAG_A, PAG_B, PAG_C])
    cliente.put(f"/api/documentos/{did}/paginacao/2", json={"inicio": "108"})
    cliente.put(f"/api/documentos/{did}/paginacao/3", json={"inicio": "110", "fim": "111"})
    r = cliente.post("/api/busca", json={"consulta": "p*", "limite": 50}).json()
    por_pag = {x["pagina"]: x["pagina_editorial"] for x in r["resultados"]}
    assert por_pag[2] == {"inicio": "108", "fim": None, "origem": "pesquisador", "confirmada": True}
    assert por_pag[3]["origem"] == "ambigua" and por_pag[3]["confirmada"] is False
    assert por_pag[1]["origem"] == "nao_identificada" and por_pag[1]["inicio"] is None
    g = cliente.post("/api/busca", json={"consulta": "p*", "agrupar": True}).json()
    assert g["grupos"][0]["paginas"][0]["pagina_editorial"] is not None


# 2 ---------------------------------------------------------------- páginas duplas e ambiguidade
def test_02_pagina_dupla_nao_e_presumida_e_pode_ser_confirmada(cliente):
    did = _doc(cliente, "a.pdf", [PAG_A, PAG_B, PAG_C])
    cliente.put(f"/api/documentos/{did}/paginacao/3", json={"inicio": "110", "fim": "111"})
    cliente.put(f"/api/documentos/{did}/metadados", json={"titulo": "Obra", "autores": ["Souza, Ana"], "ano": "2019"})
    f = cliente.post("/api/fichamentos", json={"modalidade": "citacoes", "documento_id": did, "trechos": [
        {"tipo": "citacao_direta", "fonte": {"documento_id": did, "pagina": 3, "trecho": "o estresse ocupacional aparece aqui"}}]}).json()
    t = f["trechos"][0]
    assert t["fonte"]["pagina_editorial"] == "110–111" and t["fonte"]["pagina_editorial_origem"] == "ambigua"
    assert t["fonte"]["pagina"] == 3  # a localização física é preservada
    assert "não confirmada" in t["chamada"]["texto"] and t["chamada"]["pendencias"]
    fo = cliente.put(f"/api/fontes/{t['fonte']['id']}/editorial", json={"pagina_editorial": "111"}).json()
    assert fo["pagina_editorial"] == "111" and fo["pagina_editorial_origem"] == "pesquisador_trecho"
    f2 = cliente.get(f"/api/fichamentos/{f['id']}").json()
    assert ", p. 111)" in f2["trechos"][0]["chamada"]["texto"]


# 3 ---------------------------------------------------------------- normalização conservadora
def test_03_normalizacao_conservadora_variantes_para_recuperacao():
    r = normalizacao.normalizar("avaliacao psico-\nlogica do grupo")
    assert r.texto == "avaliacao psicologica do grupo"  # união presumida (sem evidência no documento)
    assert r.variantes == ["psico-logica"] and r.ajustes.hifens_unidos_presumidos == 1
    amb = normalizacao.normalizar("bem-estar e bemestar e bem-\nestar")
    assert "bem-estar" in amb.texto
    comp = normalizacao.normalizar("saude e doenca; saude-\ndoenca")
    assert comp.texto.endswith("saude-doenca") and comp.variantes == ["saudedoenca"]  # mantido por presunção
    ing = normalizacao.normalizar("the police offi-\ncers reported")
    assert ing.texto == "the police officers reported" and ing.variantes == ["offi-cers"]


def test_03b_busca_encontra_pela_forma_alternativa_e_avisa(cliente):
    did = _doc(cliente, "h.pdf", [["A avaliacao psico-", "logica dos policiais foi feita."]])
    pg = cliente.get(f"/api/documentos/{did}/paginas/1").json()
    assert "psicologica" in pg["texto"] and "\ufffe" in (pg["texto_extraido"] or "") or "-" in pg["texto_extraido"]
    r = cliente.post("/api/busca", json={"consulta": "psicologica"}).json()
    assert r["total"] == 1 and r["resultados"][0]["somente_variante"] is False
    r2 = cliente.post("/api/busca", json={"consulta": "\"psico logica\""}).json()
    assert r2["total"] == 1 and r2["resultados"][0]["somente_variante"] is True


def test_03c_duas_colunas_e_ingles_ficam_pesquisaveis(cliente):
    from corpus_sintetico import duas_colunas  # noqa: PLC0415
    importar(cliente, "en.pdf", duas_colunas(2, ingles=True))
    indexar(cliente)
    docs = cliente.get("/api/documentos").json()
    assert docs[0]["pesquisabilidade"]["estado"] == "pesquisavel"


# 4 ---------------------------------------------------------------- documentos sem camada de texto
def test_04_documento_sem_texto_nao_aparece_como_pesquisavel(cliente):
    importar(cliente, "vetorial.pdf", sem_texto(3))
    misto = _pdf([_fluxo_coluna(["Texto real da primeira pagina com conteudo suficiente."], 60), b"0.8 g 60 60 475 722 re f"])
    importar(cliente, "misto.pdf", misto)
    indexar(cliente)
    docs = {d["nome_original"]: d for d in cliente.get("/api/documentos").json()}
    p = docs["vetorial.pdf"]["pesquisabilidade"]
    assert p["estado"] == "requer_ocr" and p["rotulo"] == "Não pesquisável — requer OCR"
    assert p["total_paginas"] == 3 and p["paginas_pesquisaveis"] == 0 and p["paginas_sem_texto"] == 3
    m = docs["misto.pdf"]["pesquisabilidade"]
    assert m["estado"] == "parcial" and m["paginas_pesquisaveis"] == 1 and m["paginas_sem_texto"] == 1


# 5 ---------------------------------------------------------------- OCR
def test_05a_ocr_sem_tesseract_informa_e_nao_baixa_nada(cliente, monkeypatch):
    monkeypatch.setattr(ocr, "localizar", lambda caminho=None: None)
    ocr._cache.clear()
    importar(cliente, "scan.pdf", sem_texto(1))
    indexar(cliente)
    did = cliente.get("/api/documentos").json()[0]["id"]
    d = cliente.get("/api/ocr/diagnostico?renovar=true").json()
    assert d["disponivel"] is False and "não baixa" in d["instrucoes"]
    r = cliente.post(f"/api/documentos/{did}/ocr", json={"modo": "sem_texto"})
    assert r.status_code == 400 and "Tesseract" in r.json()["detalhe"]
    ocr._cache.clear()


@pytest.mark.skipif(not TEM_TESSERACT, reason="Tesseract com idioma por não instalado neste ambiente")
def test_05b_ocr_preserva_original_e_identifica_origem(cliente, cfg):
    ocr._cache.clear()
    conteudo = digitalizado([["Saude mental policial", "avaliacao psicologica"]], dpi=200)
    r = importar(cliente, "scan.pdf", conteudo)
    did = r["documento_id"]
    indexar(cliente)
    antes = cliente.get(f"/api/documentos/{did}").json()
    assert antes["pesquisabilidade"]["estado"] == "requer_ocr"
    sha = antes["sha256"]
    t = cliente.post(f"/api/documentos/{did}/ocr", json={"modo": "sem_texto", "idioma": "por"}).json()
    assert t["total"] == 1 and t["estado"] == "pendente"
    cliente.app.state.tarefas.processar_pendentes()
    info = cliente.get(f"/api/documentos/{did}/ocr").json()
    pg = info["paginas"][0]
    assert pg["ferramenta"] == "tesseract" and pg["versao_ferramenta"] and pg["idioma"] == "por"
    assert pg["parametros"]["dpi"] == 300 and pg["usado_na_busca"] is True and pg["confianca_media"] is not None
    assert info["tarefas"][0]["estado"] == "concluida" and info["tarefas"][0]["processadas"] == 1
    texto = cliente.get(f"/api/documentos/{did}/ocr/1").json()
    assert "mental" in texto["texto"].lower() and "OCR" in texto["aviso"]
    pagina = cliente.get(f"/api/documentos/{did}/paginas/1").json()
    assert pagina["origem"] == "ocr" and pagina["extrator"].startswith("tesseract")
    busca = cliente.post("/api/busca", json={"consulta": "policial"}).json()
    assert busca["total"] == 1 and busca["resultados"][0]["origem_texto"] == "ocr"
    depois = cliente.get(f"/api/documentos/{did}").json()
    assert depois["sha256"] == sha and depois["pesquisabilidade"]["paginas_ocr"] == 1
    assert depois["pesquisabilidade"]["estado"] == "pesquisavel"
    original = next(cfg.pasta_originais.rglob(f"{sha}.pdf"))
    assert hashlib.sha256(original.read_bytes()).hexdigest() == sha  # original intacto
    f = cliente.post("/api/fichamentos", json={"modalidade": "citacoes", "trechos": [
        {"tipo": "citacao_direta", "fonte": {"documento_id": did, "pagina": 1, "trecho": "Saude mental policial"}}]}).json()
    assert f["trechos"][0]["fonte"]["origem_texto"] == "ocr" and f["trechos"][0]["fonte"]["verificacao"] == "ocr"
    # reindexar não perde o OCR: ele é reaplicado à página sem texto
    cliente.post(f"/api/documentos/{did}/reindexar")
    indexar(cliente)
    assert cliente.get(f"/api/documentos/{did}/paginas/1").json()["origem"] == "ocr"


# 6 ---------------------------------------------------------------- interrupção e retomada
def test_06a_pausa_da_indexacao_e_persistente_e_retomavel(cliente, novo_cliente):
    importar(cliente, "livro.pdf", livro(30))
    cliente.post("/api/indexacao/pausar")
    assert cliente.app.state.indexador.processar_proximo() is True
    fila = cliente.get("/api/indexacao/fila").json()
    assert fila["pausado"] is True and fila["fila"][0]["estado"] == "pendente"
    c2 = novo_cliente()  # reinício: a pausa continua valendo
    assert c2.app.state.indexador._ler_pausa() is True
    c2.post("/api/indexacao/continuar")
    c2.app.state.indexador.processar_pendentes()
    assert c2.get("/api/documentos").json()[0]["indexacao"]["estado"] == "concluido"


@pytest.mark.skipif(not TEM_TESSERACT, reason="Tesseract com idioma por não instalado neste ambiente")
def test_06b_tarefa_de_ocr_pausa_retoma_e_sobrevive_ao_reinicio(cliente, novo_cliente):
    ocr._cache.clear()
    did = importar(cliente, "scan.pdf", digitalizado([["Primeira pagina"], ["Segunda pagina"]], dpi=150))["documento_id"]
    indexar(cliente)
    t = cliente.post(f"/api/documentos/{did}/ocr", json={"modo": "todas", "idioma": "por"}).json()
    assert cliente.post(f"/api/tarefas/{t['id']}/pausar").status_code == 200
    assert cliente.app.state.tarefas.processar_pendentes() == 0  # pausada não é processada
    c2 = novo_cliente()
    c2.app.state.tarefas.iniciar()
    c2.app.state.tarefas.parar()
    assert c2.get("/api/tarefas").json()["tarefas"][0]["estado"] == "pausada"
    c2.post(f"/api/tarefas/{t['id']}/retomar")
    c2.app.state.tarefas.processar_pendentes()
    info = c2.get(f"/api/documentos/{did}/ocr").json()
    assert info["tarefas"][0]["estado"] == "concluida" and len(info["paginas"]) == 2


# 7 ---------------------------------------------------------------- acesso interativo durante a indexação
def test_07_acoes_interativas_respondem_durante_a_indexacao(cliente):
    from episteme.servicos.indexador import Prioridade  # noqa: PLC0415

    p = Prioridade(folga=0.02, max_espera=0.3)
    p.entrar()
    assert p.aguardar() >= 0.25  # o indexador cede enquanto há requisição interativa
    p.sair()
    time.sleep(0.03)
    assert p.aguardar() < 0.05
    pronto = _doc(cliente, "pronto.pdf", [PAG_A])
    importar(cliente, "grande.pdf", livro(400, semente=3))
    idx = cliente.app.state.indexador
    th = threading.Thread(target=idx.processar_pendentes)
    th.start()
    piores = []
    try:
        for _ in range(15):
            t0 = time.perf_counter()
            assert cliente.get("/api/documentos").status_code == 200
            assert cliente.put(f"/api/documentos/{pronto}/leitura", json={"pagina": 1, "zoom": "largura"}).status_code == 200
            assert cliente.post("/api/busca", json={"consulta": "saude"}).status_code == 200
            piores.append(time.perf_counter() - t0)
            time.sleep(0.05)
    finally:
        th.join(120)
    assert max(piores) < 3, piores  # documento já indexado continua acessível e pesquisável


# 8 ---------------------------------------------------------------- contagem hierárquica sem duplicidade
def test_08_colecao_pai_conta_documentos_distintos_das_subcolecoes(cliente):
    d1, d2, d3 = (_doc(cliente, f"{i}.pdf", [[f"Documento {i} com texto"]]) for i in range(3))
    pai = cliente.post("/api/colecoes", json={"nome": "Saúde"}).json()["id"]
    filho = cliente.post("/api/colecoes", json={"nome": "Saúde mental", "pai_id": pai}).json()["id"]
    neto = cliente.post("/api/colecoes", json={"nome": "Policiais", "pai_id": filho}).json()["id"]
    for c, d in ((pai, d1), (filho, d1), (filho, d2), (neto, d3), (neto, d2)):
        cliente.put(f"/api/colecoes/{c}/documentos/{d}")
    cont = cliente.get("/api/colecoes/contagens").json()
    assert cont[pai] == {"diretos": 1, "com_subcolecoes": 3, "subcolecoes": 2}
    assert cont[filho]["com_subcolecoes"] == 3 and cont[neto]["com_subcolecoes"] == 2
    lista = cliente.get(f"/api/documentos?colecao_id={pai}").json()
    assert sorted(d["id"] for d in lista) == sorted([d1, d2, d3])
    assert [d["id"] for d in cliente.get(f"/api/documentos?colecao_id={pai}&somente_diretos=true").json()] == [d1]
    assert len(cliente.get("/api/colecoes").json()) == 3  # nenhum vínculo novo foi criado


# 9 ---------------------------------------------------------------- etiquetas com filtros ativos
def test_09_unificacao_de_etiquetas_com_filtro_ativo(cliente):
    d1, d2, d3 = (_doc(cliente, f"{i}.pdf", [[f"Documento {i} com texto"]]) for i in range(3))
    a = cliente.post("/api/etiquetas", json={"nome": "estresse"}).json()["id"]
    b = cliente.post("/api/etiquetas", json={"nome": "Estresse ocupacional"}).json()["id"]
    for e, d in ((a, d1), (b, d2), (a, d3), (b, d3)):
        cliente.put(f"/api/etiquetas/{e}/documentos/{d}")
    assert len(cliente.get(f"/api/documentos?etiqueta_id={b}").json()) == 2  # filtro ativo por B
    previa = cliente.post("/api/etiquetas/unificar", json={"origens": [b], "destino": a, "simular": True}).json()
    assert previa["destino"]["nome"] == "estresse" and previa["origens"][0]["nome"] == "Estresse ocupacional"
    assert previa["documentos_resultantes"] == 3 and len(previa["documentos_envolvidos"]) == 3
    assert previa["documentos_excluidos"] == 0
    feito = cliente.post("/api/etiquetas/unificar", json={"origens": [b], "destino": a, "simular": False}).json()
    assert feito["destino"]["num_documentos"] == 3
    r = cliente.get(f"/api/documentos?etiqueta_id={b}")  # filtro antigo agora aponta para etiqueta inexistente
    assert r.status_code == 404 and "Limpe o filtro" in r.json()["detalhe"]
    assert len(cliente.get(f"/api/documentos?etiqueta_id={a}").json()) == 3
    etqs = {e["id"]: e for e in cliente.get("/api/etiquetas").json()}
    assert list(etqs) == [a] and etqs[a]["num_documentos"] == 3
    assert len(cliente.get("/api/documentos").json()) == 3  # nenhum documento excluído


# 10 --------------------------------------------------------------- destino da importação
def test_10_destino_explicito_da_importacao(cliente):
    pid = _projeto(cliente)
    col = cliente.post("/api/colecoes", json={"nome": "Entrada"}).json()["id"]
    etq = cliente.post("/api/etiquetas", json={"nome": "a ler"}).json()["id"]
    so_central = importar(cliente, "c.pdf", gerar_pdf([["central"]]))
    com_proj = importar(cliente, "p.pdf", gerar_pdf([["projeto"]]), projeto_id=pid)
    r = cliente.post("/api/documentos/importar", files=[("arquivos", ("k.pdf", gerar_pdf([["classificado"]]), "application/pdf"))],
                     data={"colecoes": col, "etiquetas": etq}).json()["resultados"][0]
    docs = {d["id"]: d for d in cliente.get("/api/documentos").json()}
    assert docs[so_central["documento_id"]]["projetos"] == []
    assert docs[com_proj["documento_id"]]["projetos"] == [pid]
    assert docs[r["documento_id"]]["colecoes"] == [col] and docs[r["documento_id"]]["etiquetas"] == [etq]
    assert docs[r["documento_id"]]["projetos"] == []


# 11 --------------------------------------------------------------- vínculo e desvínculo em lote
def test_11_vinculo_e_desvinculo_em_lote_sem_perder_nada(cliente):
    pid = _projeto(cliente)
    ids = [_doc(cliente, f"{i}.pdf", [[f"Documento {i} com texto"]]) for i in range(3)]
    r = cliente.post(f"/api/projetos/{pid}/documentos/lote", json={"documentos": ids, "acao": "adicionar"}).json()
    assert r["novos_vinculos"] == 3
    cliente.post(f"/api/documentos/{ids[0]}/destaques", json={"projeto_id": pid, "pagina": 1, "trecho": "Documento",
                                                              "retangulos": [[0.1, 0.1, 0.2, 0.02]]})
    prev = cliente.post(f"/api/projetos/{pid}/documentos/lote", json={"documentos": ids[:2], "acao": "remover", "simular": True}).json()
    assert prev["vinculos_removidos"] == 2 and prev["destaques_do_projeto_mantidos"] == 1 and prev["simulacao"]
    assert len(cliente.get(f"/api/documentos?projeto_id={pid}").json()) == 3
    cliente.post(f"/api/projetos/{pid}/documentos/lote", json={"documentos": ids[:2], "acao": "remover"})
    assert [d["id"] for d in cliente.get(f"/api/documentos?projeto_id={pid}").json()] == [ids[2]]
    assert len(cliente.get("/api/documentos").json()) == 3
    assert len(cliente.get(f"/api/documentos/{ids[0]}/destaques?projeto_id={pid}").json()) == 1


# 12 --------------------------------------------------------------- autoria e metadados incompletos
def test_12_comparacao_de_autorias():
    assert autores.comparar_listas(["Violanti, John M."], ["John M. Violanti"])["classe"] == "apresentacao"
    assert autores.comparar_listas(["Silva, Ana", "Souza, Beto"], ["Souza, Beto", "Silva, Ana"])["classe"] == "ordem"
    assert autores.comparar_listas(["Silva, Ana"], ["Silva, Ana", "Souza, Beto"])["classe"] == "faltam_autores"
    assert autores.comparar_listas(["Silva, Ana", "Souza, Beto"], ["Silva, Ana"])["classe"] == "autores_extras"
    assert autores.comparar_listas(["Silva, A."], ["Silva, Ana"])["classe"] == "informacao_insuficiente"
    assert autores.comparar_listas(["Silva, Ana"], ["Pereira, Carla"])["classe"] == "autoria_diferente"
    assert autores.comparar_listas([], ["Silva, Ana"])["classe"] == "informacao_insuficiente"
    assert autores.sobrenome_primeiro("João da Silva Filho") == "Silva Filho, João da"
    assert autores.abnt("João da Silva Filho") == "SILVA FILHO, João da"
    assert autores.sobrenome_primeiro("Polícia Militar do Estado de São Paulo") == "Polícia Militar do Estado de São Paulo"
    assert autores.abnt("Maria Fernanda Lima-Costa") == "LIMA-COSTA, Maria Fernanda"


def test_12b_revisao_central_nome_provisorio_e_paginas_de_livro(cliente):
    did = _doc(cliente, "Relatorio_2021.pdf", [["texto"]])
    d = cliente.get(f"/api/documentos/{did}").json()
    assert d["nome_exibicao"] == "Relatorio_2021.pdf" and d["titulo_provisorio"] is True
    assert d["metadados"]["titulo"] is None  # o nome do arquivo nunca vira título
    cliente.put(f"/api/documentos/{did}/metadados", json={"titulo": "Relatório", "tipo_documento": "livro", "paginas": "320"})
    d = cliente.get(f"/api/documentos/{did}").json()
    assert d["titulo_provisorio"] is False and d["metadados"]["paginas"] == "320"  # nada convertido
    assert any("Número de páginas" in a for a in d["alertas"])
    rev = cliente.get("/api/revisao-metadados").json()
    item = next(x for x in rev["documentos"] if x["id"] == did)
    assert "autores" in item["campos_faltantes"] and item["alertas"]


# 13 --------------------------------------------------------------- fichamento: criar, editar, versionar
def test_13_fichamento_criacao_edicao_e_versoes(cliente):
    pid = _projeto(cliente)
    did = _doc(cliente, "a.pdf", [PAG_A, PAG_B])
    h = cliente.post(f"/api/documentos/{did}/destaques", json={"projeto_id": pid, "pagina": 1, "trecho": "Saude mental policial",
                                                                "retangulos": [[0.1, 0.1, 0.2, 0.02]]}).json()
    a = cliente.post(f"/api/documentos/{did}/anotacoes", json={"projeto_id": pid, "pagina": 2, "texto": "Comparar com o PAAPM."}).json()
    f = cliente.post("/api/fichamentos", json={
        "projeto_id": pid, "modalidade": "critico", "campos": {"sintese": "Síntese minha.", "limitacoes": ""},
        "temas": ["saúde mental", "saúde mental", " "], "de_destaques": [h["id"]], "de_anotacoes": [a["id"]],
        "trechos": [{"tipo": "hipotese", "texto": "Hipótese: efeito maior em praças."}]}).json()
    assert f["documento_id"] == did and f["versao"] == 1 and f["temas"] == ["saúde mental"]
    assert f["campos"] == {"sintese": "Síntese minha."}
    tipos = [(t["tipo"], t["autoral"]) for t in f["trechos"]]
    assert tipos == [("citacao_direta", False), ("comentario_critico", True), ("hipotese", True)]
    assert f["trechos"][0]["fonte"]["verificacao"] == "localizada" and f["trechos"][0]["fonte"]["destaque_id"] == h["id"]
    sem_fonte = cliente.post("/api/fichamentos", json={"modalidade": "citacoes", "trechos": [{"tipo": "citacao_direta", "texto": "x"}]})
    assert sem_fonte.status_code == 400  # citação direta exige origem
    e = cliente.put(f"/api/fichamentos/{f['id']}", json={"titulo": "Novo título", "estado_revisao": "revisado"}).json()
    assert e["versao"] == 2 and e["titulo"] == "Novo título"
    cliente.put(f"/api/fichamentos/trechos/{f['trechos'][2]['id']}", json={"tipo": "questao"})
    v = cliente.get(f"/api/fichamentos/{f['id']}/versoes").json()
    assert v["versao_atual"] == 3 and [x["versao"] for x in v["versoes"]] == [2, 1]
    assert v["versoes"][-1]["dados"]["titulo"].startswith("Fichamento crítico")
    lista = cliente.get(f"/api/fichamentos?projeto_id={pid}&modalidade=critico&estado=revisado&tema=saude").json()
    assert [x["id"] for x in lista] == [f["id"]]
    assert cliente.get(f"/api/fichamentos?projeto_id={pid}&q=PAAPM").json()[0]["id"] == f["id"]


def test_13b_reordenar_itens_do_fichamento_por_posicao(cliente):
    f = cliente.post("/api/fichamentos", json={"modalidade": "conteudo", "trechos": [
        {"tipo": "sintese", "texto": "A"}, {"tipo": "sintese", "texto": "B"}, {"tipo": "sintese", "texto": "C"}]}).json()
    ids = [t["id"] for t in f["trechos"]]
    r = cliente.put(f"/api/fichamentos/trechos/{ids[2]}", json={"ordem": 0}).json()  # C sobe para o início
    assert [t["texto"] for t in r["trechos"]] == ["C", "A", "B"]
    r = cliente.put(f"/api/fichamentos/trechos/{ids[2]}", json={"ordem": 1}).json()  # C desce uma posição
    assert [t["texto"] for t in r["trechos"]] == ["A", "C", "B"]
    assert [t["ordem"] for t in r["trechos"]] == [0, 1, 2]


# 14 --------------------------------------------------------------- conferência de citações
def test_14_correspondencia_de_citacoes(cliente):
    did = _doc(cliente, "a.pdf", [PAG_A, ["O estudo mostrou efeti-", "vidade moderada na amostra."], PAG_C])

    def verif(pagina, trecho):
        f = cliente.post("/api/fichamentos", json={"modalidade": "citacoes", "trechos": [
            {"tipo": "citacao_direta", "fonte": {"documento_id": did, "pagina": pagina, "trecho": trecho}}]}).json()
        return f["trechos"][0]["fonte"]

    assert verif(1, "Saude mental policial e um tema central.")["verificacao"] == "localizada"
    assert verif(2, "efetividade moderada na amostra")["verificacao"] == "localizada_normalizada"
    assert verif(1, "SAUDE MENTAL, policial")["verificacao"] == "ambigua"
    cruz = verif(1, "reduz o sofrimento. O estudo mostrou")
    assert cruz["verificacao"] == "ambigua" and "quebra" in cruz["verificacao_detalhe"]
    outra = verif(1, "o estresse ocupacional aparece aqui")
    assert outra["verificacao"] == "ambigua" and "3" in outra["verificacao_detalhe"]
    nao = verif(1, "frase que nao existe no documento")
    assert nao["verificacao"] == "nao_localizada" and nao["conferido_em"] is None
    # 006-A: aceitar como conferido um trecho que a conferência automática não sustenta exige justificativa
    r = cliente.put(f"/api/fontes/{nao['id']}/conferencia", json={"conferida": True, "nota": "conferido no PDF"})
    assert r.status_code == 400 and "justificativa" in r.json()["detalhe"]
    c = cliente.put(f"/api/fontes/{nao['id']}/conferencia", json={"conferida": True, "nota": "conferido no PDF",
                                                                  "justificativa": "texto em imagem na página"}).json()
    assert c["conferido_em"] is not None
    cit = cliente.get(f"/api/fontes/{c['id']}/citacao").json()
    assert cit["citacao"].startswith("“frase") and any("metadados" in a or "referência" in a for a in cit["avisos"])


# 15 --------------------------------------------------------------- rastreabilidade por célula
def test_15_rastreabilidade_por_celula(cliente):
    pid = _projeto(cliente)
    did = _doc(cliente, "a.pdf", [PAG_A, PAG_B])
    m = cliente.post(f"/api/projetos/{pid}/matrizes", json={"titulo": "Estudos", "modelo": "caracterizacao_estudos"}).json()
    assert any(c["tipo"] == "selecao" for c in m["colunas"])
    m = cliente.post(f"/api/matrizes/{m['id']}/linhas", json={"documento_id": did}).json()
    lid = m["linhas"][0]["id"]
    assert m["linhas"][0]["celulas"]["documento"]["valor"] == did
    m = cliente.put(f"/api/matrizes/linhas/{lid}/celulas/participantes", json={"valor": "120 policiais"}).json()
    assert m["linhas"][0]["celulas"]["participantes"]["natureza"] == "autoral"
    m = cliente.put(f"/api/matrizes/linhas/{lid}/celulas/metodo", json={"valor": "Survey", "natureza": "documental"}).json()
    assert m["linhas"][0]["celulas"]["metodo"]["sem_suporte_documental"] is True
    m = cliente.post(f"/api/matrizes/linhas/{lid}/celulas/resultados/fontes", json={
        "fonte": {"documento_id": did, "pagina": 2, "trecho": "Os resultados indicam efeito moderado."}, "nota": "principal"}).json()
    m = cliente.post(f"/api/matrizes/linhas/{lid}/celulas/resultados/fontes", json={
        "fonte": {"documento_id": did, "pagina": 1, "trecho": "O acompanhamento psicologico reduz o sofrimento."}}).json()
    cel = m["linhas"][0]["celulas"]["resultados"]
    assert cel["natureza"] == "documental" and len(cel["fontes"]) == 2 and not cel["sem_suporte_documental"]
    fo = cel["fontes"][0]
    assert {fo["pagina"], cel["fontes"][1]["pagina"]} == {1, 2} and fo["verificacao"] == "localizada" and fo["arquivo_sha256"]
    r = cliente.put(f"/api/matrizes/linhas/{lid}/celulas/delineamento", json={"valor": "Inventado"})
    assert r.status_code == 400
    cliente.put(f"/api/matrizes/linhas/{lid}/celulas/participantes", json={"valor": "130 policiais"})
    v = cliente.get(f"/api/matrizes/celulas/{cel['id'].replace(cel['id'], m['linhas'][0]['celulas']['participantes']['id'])}/versoes").json()
    assert v["versao_atual"] == 2 and v["versoes"][0]["dados"]["valor"] == "120 policiais"


# 16 --------------------------------------------------------------- reutilização explícita
def test_16_reutilizacao_com_origem_e_independencia(cliente):
    pa, pb = _projeto(cliente, "A"), _projeto(cliente, "B")
    did = _doc(cliente, "a.pdf", [PAG_A])
    f = cliente.post("/api/fichamentos", json={"projeto_id": pa, "modalidade": "conteudo", "campos": {"sintese": "original"},
                                               "trechos": [{"tipo": "citacao_direta", "fonte": {"documento_id": did, "pagina": 1, "trecho": "Saude mental policial"}}]}).json()
    copia = cliente.post(f"/api/fichamentos/{f['id']}/reutilizar", json={"projeto_id": pb}).json()
    assert copia["origem"]["id"] == f["id"] and copia["projeto_id"] == pb
    cliente.put(f"/api/fichamentos/{copia['id']}", json={"campos": {"sintese": "alterada na cópia"}})
    cliente.put(f"/api/fontes/{copia['trechos'][0]['fonte']['id']}/editorial", json={"pagina_editorial": "9"})
    orig = cliente.get(f"/api/fichamentos/{f['id']}").json()
    assert orig["campos"]["sintese"] == "original" and orig["trechos"][0]["fonte"]["pagina_editorial"] is None
    c = cliente.post(f"/api/projetos/{pa}/conceitos", json={"nome": "Estresse"}).json()
    c = cliente.post(f"/api/conceitos/{c['id']}/definicoes", json={"natureza": "citacao_direta", "autor": "Autor X", "ano": "2020",
                                                                   "fonte": {"documento_id": did, "pagina": 1, "trecho": "um tema central"}}).json()
    c = cliente.post(f"/api/conceitos/{c['id']}/definicoes", json={"natureza": "autoral", "texto": "Minha definição operacional."}).json()
    assert len(c["definicoes"]) == 2  # várias definições, nenhuma consolidação
    c = cliente.post(f"/api/conceitos/{c['id']}/relacoes", json={"origem_id": c["definicoes"][0]["id"], "destino_id": c["definicoes"][1]["id"], "tipo": "divergencia"}).json()
    cc = cliente.post(f"/api/conceitos/{c['id']}/reutilizar", json={"projeto_id": pb}).json()
    assert cc["origem_conceito_id"] == c["id"] and len(cc["definicoes"]) == 2 and len(cc["relacoes"]) == 1
    a = cliente.post(f"/api/projetos/{pa}/argumentos", json={"enunciado": "O PAAPM reduz afastamentos."}).json()
    a = cliente.post(f"/api/argumentos/{a['id']}/evidencias", json={"relacao": "favoravel", "fonte": {"documento_id": did, "pagina": 1, "trecho": "Saude mental"}}).json()
    a = cliente.post(f"/api/argumentos/{a['id']}/evidencias", json={"relacao": "limitadora", "fonte": {"documento_id": did, "pagina": 1, "trecho": "tema"}}).json()
    a = cliente.post(f"/api/argumentos/{a['id']}/notas", json={"tipo": "lacuna", "texto": "Faltam dados longitudinais."}).json()
    assert a["contagens"] == {"favoravel": 1, "contraria": 0, "contextual": 0, "limitadora": 1}
    assert "grau de verdade" in a["aviso_contagem"] and a["notas"][0]["tipo"] == "lacuna"
    ac = cliente.post(f"/api/argumentos/{a['id']}/reutilizar", json={"projeto_id": pb}).json()
    assert ac["origem_argumento_id"] == a["id"] and ac["contagens"] == a["contagens"]


# 17 --------------------------------------------------------------- independência dos projetos
def test_17_independencia_dos_projetos(cliente):
    pa, pb = _projeto(cliente, "A"), _projeto(cliente, "B")
    did = _doc(cliente, "a.pdf", [PAG_A])
    fa = cliente.post("/api/fichamentos", json={"projeto_id": pa, "modalidade": "bibliografico", "documento_id": did}).json()
    cliente.post("/api/fichamentos", json={"projeto_id": pb, "modalidade": "tematico", "documento_id": did})
    cliente.post(f"/api/fichamentos/{fa['id']}/reutilizar", json={"projeto_id": pb})
    cliente.post(f"/api/projetos/{pa}/matrizes", json={"titulo": "M", "modelo": "livre"})
    assert len(cliente.get(f"/api/fichamentos?projeto_id={pa}").json()) == 1
    assert len(cliente.get(f"/api/fichamentos?projeto_id={pb}").json()) == 2
    assert cliente.get(f"/api/projetos/{pb}/matrizes").json() == []
    cliente.delete(f"/api/projetos/{pa}?confirmar=true")
    restantes = cliente.get(f"/api/fichamentos?projeto_id={pb}").json()
    assert len(restantes) == 2  # a cópia reutilizada sobrevive à exclusão do projeto de origem
    assert len(cliente.get("/api/documentos").json()) == 1


# 18 --------------------------------------------------------------- exportações
def test_18_exportacoes_docx_xlsx_markdown(cliente):
    pid = _projeto(cliente)
    did = _doc(cliente, "a.pdf", [PAG_A, PAG_B])
    cliente.put(f"/api/documentos/{did}/metadados", json={"titulo": "Saúde mental: “ação” & reação", "autores": ["Maria Fernanda Lima-Costa"],
                                                          "ano": "2021", "tipo_documento": "livro", "editora": "Editora Ç"})
    cliente.post(f"/api/documentos/{did}/sugestoes/gerar")  # sugestões nunca entram na referência
    cliente.put(f"/api/documentos/{did}/paginacao/1", json={"inicio": "15"})
    f = cliente.post("/api/fichamentos", json={"projeto_id": pid, "modalidade": "critico", "documento_id": did,
                                               "campos": {"sintese": "Síntese com acentuação: coração, pão."},
                                               "trechos": [{"tipo": "citacao_direta", "fonte": {"documento_id": did, "pagina": 1, "trecho": "Saude mental policial"}},
                                                           {"tipo": "interpretacao", "texto": "Interpretação <minha> & sua"}]}).json()
    r = cliente.get(f"/api/fichamentos/{f['id']}/exportar?formato=docx")
    assert r.status_code == 200 and "wordprocessingml" in r.headers["content-type"]
    with zipfile.ZipFile(io.BytesIO(r.content)) as z:
        xml = z.read("word/document.xml").decode("utf-8")
        assert {"[Content_Types].xml", "word/styles.xml", "_rels/.rels"} <= set(z.namelist())
    assert "coração, pão" in xml and "Interpretação &lt;minha&gt; &amp; sua" in xml
    # 006-A: chamada em maiúsculas e minúsculas (NBR 10520:2023); a referência segue em SOBRENOME (NBR 6023)
    assert "LIMA-COSTA, Maria Fernanda" in xml and "(Lima-Costa, 2021, p. 15)" in xml
    assert "Conteúdo autoral do pesquisador" in xml and "Citação direta" in xml
    assert "Referência incompleta" in xml and "local de publicação" in xml  # local ausente: sinalizado, não inventado
    md = cliente.get(f"/api/fichamentos/{f['id']}/exportar?formato=md").content.decode("utf-8")
    # 006-A: citação curta (até três linhas) fica no parágrafo, entre aspas (NBR 10520:2023)
    assert "“Saude mental policial” (Lima-Costa, 2021, p. 15)." in md and "**Saúde mental: “ação” & reação**" in md.replace("\\&", "&")
    m = cliente.post(f"/api/projetos/{pid}/matrizes", json={"titulo": "Matriz: teste/1", "modelo": "revisao_literatura"}).json()
    m = cliente.post(f"/api/matrizes/{m['id']}/linhas", json={"documento_id": did}).json()
    lid = m["linhas"][0]["id"]
    cliente.post(f"/api/matrizes/linhas/{lid}/celulas/achados/fontes", json={"fonte": {"documento_id": did, "pagina": 2, "trecho": "efeito moderado"}})
    cliente.put(f"/api/matrizes/linhas/{lid}/celulas/lacunas", json={"valor": "Sem grupo controle", "natureza": "documental"})
    x = cliente.get(f"/api/matrizes/{m['id']}/exportar?formato=xlsx")
    with zipfile.ZipFile(io.BytesIO(x.content)) as z:
        wb = z.read("xl/workbook.xml").decode()
        s1, s2, s3 = (z.read(f"xl/worksheets/sheet{i}.xml").decode() for i in (1, 2, 3))
    assert "Rastreabilidade" in wb and "Matriz  teste 1" in wb
    assert "efeito moderado" in s1 and "Saúde mental" in s1
    assert "SEM SUPORTE DOCUMENTAL" in s2 and "Localizada no texto extraído" in s2
    assert "LIMA-COSTA, Maria Fernanda" in s3
    mmd = cliente.get(f"/api/matrizes/{m['id']}/exportar?formato=md").content.decode("utf-8")
    assert "| Documento |" in mmd and "Rastreabilidade por célula" in mmd
    for rota in (f"/api/projetos/{pid}/fichamentos/exportar", f"/api/projetos/{pid}/conceitos/exportar", f"/api/projetos/{pid}/argumentos/exportar"):
        assert cliente.get(rota + "?formato=docx").status_code == 200 and cliente.get(rota + "?formato=md").status_code == 200


# 19 / 22 ---------------------------------------------------------- migração a partir da v0.2.1 com preservação
def test_19_migracao_da_v021_preserva_dados_e_reconstroi_indice(cfg, tmp_path):
    import sqlite3

    from episteme.banco import migrar
    from episteme.servicos.indexador import Indexador

    banco = tmp_path / "v021.db"
    migrar(banco, "0003")
    con = sqlite3.connect(banco)
    con.executescript("""
        INSERT INTO arquivo_original VALUES ('aa', 1, 'application/pdf', 'x.pdf', 'originais/aa/aa.pdf', 2, '2026-01-01');
        INSERT INTO documento VALUES ('d1', 'aa', '2026-01-01');
        INSERT INTO indexacao (documento_id, arquivo_sha256, estado, total_paginas, paginas_processadas, paginas_sem_texto,
            paginas_problema, atualizado_em) VALUES ('d1', 'aa', 'concluido', 2, 2, 0, 0, '2026-01-01');
        INSERT INTO pagina (documento_id, arquivo_sha256, numero, texto, texto_extraido, normalizacao, origem, estado,
            num_caracteres, extrator, extraido_em)
            VALUES ('d1', 'aa', 1, 'avaliacao psicologica do grupo', 'avaliacao psico' || char(65534) || 'logica do grupo', 'n1',
                    'camada_texto', 'ok', 30, 'pypdfium2', '2026-01-01'),
                   ('d1', 'aa', 2, 'segunda pagina', 'segunda pagina', 'n1', 'camada_texto', 'ok', 14, 'pypdfium2', '2026-01-01');
        INSERT INTO pagina_editorial (documento_id, pagina_fisica, inicio, fim, sem_numero, atualizado_em)
            VALUES ('d1', 1, '56', NULL, 0, '2026-01-01');
        INSERT INTO destaque (id, projeto_id, documento_id, arquivo_sha256, pagina, cor, trecho, retangulos, criado_em)
            VALUES ('h1', NULL, 'd1', 'aa', 1, 'amarelo', 'avaliacao', '[[0.1,0.1,0.1,0.1]]', '2026-01-01');
    """)
    con.commit()
    antes = {t: con.execute(f"SELECT count(*) FROM {t}").fetchone()[0] for t in ("documento", "pagina", "pagina_editorial", "destaque")}
    # O backup automático pré-migração (banco 0003) registra só as chaves que a v0.2.1 confere na
    # restauração; uma chave a mais faria a v0.2.1 acusar divergência falsa (achado do teste cruzado).
    from episteme.servicos.backup import _contagens
    assert set(_contagens(con)) == {"projetos", "notas", "documentos", "arquivos_originais", "vinculos_projeto_documento",
                                    "versoes_de_metadados", "paginas_indexadas", "sugestoes_de_metadados", "colecoes",
                                    "etiquetas", "destaques", "anotacoes"}
    con.close()
    migrar(banco)
    con = sqlite3.connect(banco)
    depois = {t: con.execute(f"SELECT count(*) FROM {t}").fetchone()[0] for t in antes}
    assert antes == depois
    assert con.execute("SELECT texto FROM pagina WHERE numero = 1").fetchone()[0] == "avaliacao psicologica do grupo"
    assert con.execute("SELECT count(*) FROM pagina_fts WHERE pagina_fts MATCH 'psicologica'").fetchone()[0] == 1
    assert con.execute("SELECT count(*) FROM pagina WHERE variantes IS NULL").fetchone()[0] == 2
    assert _contagens(con)["paginacoes_editoriais"] == 1 and _contagens(con)["fichamentos"] == 0
    con.close()
    from episteme.banco import criar_engine
    eng = criar_engine(banco)
    idx = Indexador(cfg, eng)
    assert idx.completar_variantes() is True and idx.completar_variantes() is False
    eng.dispose()
    con = sqlite3.connect(banco)
    assert con.execute("SELECT variantes FROM pagina WHERE numero = 1").fetchone()[0] == "psico-logica"
    assert con.execute("SELECT count(*) FROM pagina_fts WHERE pagina_fts MATCH '\"psico logica\"'").fetchone()[0] == 1
    assert con.execute("SELECT texto FROM pagina WHERE numero = 1").fetchone()[0] == "avaliacao psicologica do grupo"
    con.close()


# 20 --------------------------------------------------------------- backup e restauração isolada
def test_20_backup_e_restauracao_incluem_os_novos_registros(cliente, cfg, tmp_path):
    from episteme.servicos import backup

    pid = _projeto(cliente)
    did = _doc(cliente, "a.pdf", [PAG_A])
    cliente.post("/api/fichamentos", json={"projeto_id": pid, "modalidade": "citacoes", "trechos": [
        {"tipo": "citacao_direta", "fonte": {"documento_id": did, "pagina": 1, "trecho": "Saude mental"}}]})
    m = cliente.post(f"/api/projetos/{pid}/matrizes", json={"titulo": "M", "modelo": "livre"}).json()
    cliente.post(f"/api/matrizes/{m['id']}/linhas", json={"documento_id": did})
    nome = cliente.post("/api/backups").json()["nome"]
    man = backup.ler_manifesto(cfg.pasta_backups / nome)
    assert man["contagens"]["fichamentos"] == 1 and man["contagens"]["fontes_documentais"] == 1
    assert man["contagens"]["matrizes"] == 1 and man["contagens"]["celulas_de_matriz"] == 1
    rel = backup.restaurar_backup(cfg.pasta_backups / nome, tmp_path / "restaurada")
    assert rel["contagens_conferem"] is True
    assert cliente.get("/api/fichamentos").json()  # restaurar em pasta separada não toca os dados atuais


# 21 --------------------------------------------------------------- encerramento e reinício
def test_21_reinicio_preserva_fichamentos_e_retoma_tarefas(cliente, novo_cliente):
    from sqlalchemy.orm import Session

    from episteme.modelos import Tarefa

    pid = _projeto(cliente)
    did = _doc(cliente, "a.pdf", [PAG_A])
    f = cliente.post("/api/fichamentos", json={"projeto_id": pid, "modalidade": "conteudo", "documento_id": did,
                                               "campos": {"sintese": "persistente"}}).json()
    with Session(cliente.app.state.engine) as s:
        s.add(Tarefa(tipo="ocr", documento_id=did, parametros={"paginas": [1], "idioma": "por", "dpi": 300, "psm": 3},
                     estado="processando", total=1))
        s.commit()
    c2 = novo_cliente()
    c2.app.state.tarefas._processar = lambda tid: None  # não executa OCR aqui; só verifica a retomada do estado
    c2.app.state.tarefas.iniciar()
    c2.app.state.tarefas.parar()
    assert c2.get(f"/api/fichamentos/{f['id']}").json()["campos"]["sintese"] == "persistente"
    assert c2.get("/api/tarefas").json()["tarefas"][0]["mensagem"] == "Retomada após encerramento do programa."


# extra -------------------------------------------------------------- EVI-007, sumário e leitura formatada
def test_evi007_fichamento_vira_linha_da_matriz_sem_redigitar(cliente):
    pid = _projeto(cliente)
    did = _doc(cliente, "a.pdf", [PAG_A, PAG_B])
    f = cliente.post("/api/fichamentos", json={"projeto_id": pid, "modalidade": "metodologico", "documento_id": did,
                                               "campos": {"participantes": "120 policiais", "limitacoes": "Amostra pequena"},
                                               "trechos": [{"tipo": "citacao_direta", "fonte": {"documento_id": did, "pagina": 2, "trecho": "Os resultados indicam efeito moderado."}}]}).json()
    m = cliente.post(f"/api/projetos/{pid}/matrizes", json={"titulo": "Estudos", "modelo": "caracterizacao_estudos"}).json()
    mid = m["id"]
    m = cliente.post(f"/api/matrizes/{mid}/de-fichamento", json={"fichamento_id": f["id"]}).json()
    ln = m["linhas"][0]
    assert ln["fichamento_id"] == f["id"] and ln["documento_id"] == did
    assert ln["celulas"]["participantes"]["valor"] == "120 policiais" and ln["celulas"]["participantes"]["natureza"] == "autoral"
    # 006-A (homologação da v0.3.0): sem escolha do pesquisador, uma citação NÃO vai sozinha para "Resultados"
    assert "resultados" not in ln["celulas"]
    item = f["trechos"][0]["id"]
    m = cliente.post(f"/api/matrizes/{mid}/de-fichamento", json={"fichamento_id": f["id"], "mapeamento": {
        "resultados": {"origem": f"item:{item}"}, "limitacoes": {"estado": "nao_informado"}}}).json()
    res = m["linhas"][1]["celulas"]["resultados"]
    assert res["natureza"] == "documental" and res["fontes"][0]["pagina"] == 2 and res["fontes"][0]["verificacao"] == "localizada"
    assert m["linhas"][1]["celulas"]["limitacoes"]["estado_preenchimento"] == "nao_informado"


def test_ux015_marcadores_tecnicos_e_ajuste_local(cliente):
    did = _doc(cliente, "s.pdf", [["um"], ["dois"]], sumario=[("_Toc123456", 0), ("Capítulo 1", 1)])
    r = cliente.get(f"/api/documentos/{did}/marcadores").json()
    assert [m["tecnico"] for m in r["marcadores"]] == [True, False]
    r = cliente.put(f"/api/documentos/{did}/marcadores/0", json={"titulo": "Introdução"}).json()
    assert r["marcadores"][0]["titulo"] == "Introdução" and r["marcadores"][0]["titulo_original"] == "_Toc123456"
    r = cliente.post(f"/api/documentos/{did}/marcadores", json={"titulo": "Método", "pagina": 2}).json()
    assert r["marcadores"][-1]["manual"] is True
    r = cliente.delete(f"/api/documentos/{did}/marcadores/0").json()
    assert r["marcadores"][0]["titulo"] == "_Toc123456"


def test_ux017_contexto_formatado_para_leitura(cliente):
    did = _doc(cliente, "c.pdf", [["O acompanhamento psicologico", "reduz o sofrimento dos policiais.", "Outra frase aqui."]])
    bruto = cliente.get(f"/api/busca/contexto?documento_id={did}&pagina=1&q=sofrimento").json()
    leitura = cliente.get(f"/api/busca/contexto?documento_id={did}&pagina=1&q=sofrimento&leitura=true").json()
    junta = lambda r: "".join(s["texto"] for t in r["trechos"] for s in t)  # noqa: E731
    assert "psicologico\nreduz" in junta(bruto)
    assert "psicologico reduz" in junta(leitura) and "policiais.\nOutra" in junta(leitura)
    assert leitura["aviso"] and junta(leitura).replace(" ", "").replace("\n", "") == junta(bruto).replace(" ", "").replace("\n", "")


def test_ux016_ordenacao_dos_grupos(cliente):
    d1 = _doc(cliente, "b.pdf", [["saude saude saude"]])
    d2 = _doc(cliente, "a.pdf", [["saude"]])
    cliente.put(f"/api/documentos/{d1}/metadados", json={"titulo": "Zeta", "ano": "2001"})
    cliente.put(f"/api/documentos/{d2}/metadados", json={"titulo": "Alfa", "ano": "2020"})
    def ordem(o):
        return [g["documento_id"] for g in cliente.post("/api/busca", json={"consulta": "saude", "agrupar": True, "ordenar_grupos": o}).json()["grupos"]]
    assert ordem("titulo") == [d2, d1] and ordem("ano") == [d2, d1] and ordem("ocorrencias") == [d1, d2]


def test_tesseract_ausente_nao_impede_inicio(cfg, monkeypatch, estado):
    from conftest import _cliente

    monkeypatch.setattr(shutil, "which", lambda *_a, **_k: None)
    ocr._cache.clear()
    c = _cliente(cfg, estado)
    assert c.get("/api/sistema/estado").status_code == 200
    c.close()
    ocr._cache.clear()
