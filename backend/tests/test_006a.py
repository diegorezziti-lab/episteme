"""Testes da etapa 006-A da v0.4.0 (integridade das citações, fontes reutilizáveis, edição de
conceitos e argumentos, mapeamento fichamento → matriz, rotação, compatibilidade). Dados sintéticos."""

from __future__ import annotations

import hashlib
import io
import sqlite3
import zipfile

from conftest import importar, indexar
from pdf_sintetico import gerar_pdf

PAG_A = ["Saude mental policial e um tema central.", "O acompanhamento psicologico reduz o sofrimento."]
PAG_B = ["A avaliacao psicologica exige instrumentos validados.", "Os resultados indicam efeito moderado."]


def _doc(cliente, nome, paginas, metadados=None):
    did = importar(cliente, nome, gerar_pdf(paginas))["documento_id"]
    indexar(cliente)
    if metadados:
        cliente.put(f"/api/documentos/{did}/metadados", json=metadados)
    return did


def _projeto(cliente, titulo="Projeto"):
    return cliente.post("/api/projetos", json={"titulo": titulo, "tipo": "livre"}).json()["id"]


META = {"titulo": "Estudo", "autores": ["Ana Souza"], "ano": "2020", "tipo_documento": "livro",
        "editora": "Ed", "local_publicacao": "São Paulo"}


def _fich(cliente, did, trecho, pid=None, tipo="citacao_direta", texto=""):
    return cliente.post("/api/fichamentos", json={"projeto_id": pid, "modalidade": "citacoes", "documento_id": did, "trechos": [
        {"tipo": tipo, "texto": texto, "fonte": {"documento_id": did, "pagina": 1, "trecho": trecho}}]}).json()


# ------------------------------------------------------------------ citação direta adulterada
def test_citacao_adulterada_nao_pode_ser_copiada_nem_exportada_como_valida(cliente):
    did = _doc(cliente, "a.pdf", [PAG_A], META)
    f = _fich(cliente, did, "Saude mental policial e um tema central e comprovadamente resolvido.")
    item = f["trechos"][0]
    assert item["fonte"]["verificacao"] == "nao_localizada"
    assert item["integridade"]["estado"] == "bloqueada"
    fid = item["fonte"]["id"]
    # cópia definitiva recusada pelo servidor, mesmo chamando a rota diretamente
    r = cliente.get(f"/api/fontes/{fid}/citacao")
    assert r.status_code == 409 and r.json()["pendencias"][0]["fonte_id"] == fid
    # rascunho: permitido, com a marca inequívoca
    r = cliente.get(f"/api/fontes/{fid}/citacao?modo=rascunho").json()
    assert r["rascunho"] is True and r["citacao"].startswith("[RASCUNHO — CITAÇÃO NÃO VERIFICADA")
    # exportação final recusada (DOCX e Markdown); rascunho exporta com cabeçalho e alerta
    for fmt in ("docx", "md"):
        r = cliente.get(f"/api/fichamentos/{f['id']}/exportar?formato={fmt}")
        assert r.status_code == 409 and len(r.json()["pendencias"]) == 1
    md = cliente.get(f"/api/fichamentos/{f['id']}/exportar?formato=md&modo=rascunho").content.decode()
    assert "RASCUNHO DE TRABALHO" in md and "CITAÇÃO NÃO VERIFICADA" in md
    docx = cliente.get(f"/api/fichamentos/{f['id']}/exportar?formato=docx&modo=rascunho")
    assert docx.status_code == 200 and "rascunho" in docx.headers["content-disposition"]
    with zipfile.ZipFile(io.BytesIO(docx.content)) as z:
        assert "CITAÇÃO NÃO VERIFICADA" in z.read("word/document.xml").decode()


def test_citacao_localizada_literalmente_e_valida_sem_conferencia_humana(cliente):
    did = _doc(cliente, "a.pdf", [PAG_A], META)
    f = _fich(cliente, did, "Saude mental policial e um tema central.")
    item = f["trechos"][0]
    assert item["integridade"]["estado"] == "valida" and item["fonte"]["conferido_em"] is None
    r = cliente.get(f"/api/fontes/{item['fonte']['id']}/citacao").json()
    assert r["citacao"] == "“Saude mental policial e um tema central.” (Souza, 2020, p. [página editorial não confirmada])."
    assert r["rascunho"] is False and any("página editorial" in a for a in r["avisos"])
    assert cliente.get(f"/api/fichamentos/{f['id']}/exportar?formato=md").status_code == 200


def test_normalizada_exige_conferencia_mas_nao_justificativa(cliente):
    did = _doc(cliente, "a.pdf", [["O estudo mostrou efeti-", "vidade moderada na amostra."]])
    f = _fich(cliente, did, "efetividade moderada na amostra")
    fo = f["trechos"][0]["fonte"]
    assert fo["verificacao"] == "localizada_normalizada" and f["trechos"][0]["integridade"]["estado"] == "bloqueada"
    c = cliente.put(f"/api/fontes/{fo['id']}/conferencia", json={"conferida": True}).json()
    assert c["conferencia_resultado"] == "confere"
    assert cliente.get(f"/api/fichamentos/{f['id']}").json()["trechos"][0]["integridade"]["estado"] == "valida"


def test_divergencia_exige_justificativa_e_pesquisador_pode_registrar_que_nao_confere(cliente):
    did = _doc(cliente, "a.pdf", [PAG_A], META)
    f = _fich(cliente, did, "frase que nao existe")
    fid = f["trechos"][0]["fonte"]["id"]
    r = cliente.put(f"/api/fontes/{fid}/conferencia", json={"conferida": True})
    assert r.status_code == 400 and "justificativa" in r.json()["detalhe"]
    c = cliente.put(f"/api/fontes/{fid}/conferencia", json={"conferida": True, "justificativa": "texto em figura"}).json()
    assert c["conferencia_justificativa"] == "texto em figura" and c["conferencia_verificacao"] == "nao_localizada"
    assert cliente.get(f"/api/fichamentos/{f['id']}").json()["trechos"][0]["integridade"]["estado"] == "valida"
    # o pesquisador confere e conclui que NÃO confere: bloqueado mesmo com localização literal
    g = _fich(cliente, did, "Saude mental policial")
    gid = g["trechos"][0]["fonte"]["id"]
    cliente.put(f"/api/fontes/{gid}/conferencia", json={"conferida": True, "resultado": "diverge"})
    it = cliente.get(f"/api/fichamentos/{g['id']}").json()["trechos"][0]
    assert it["integridade"]["estado"] == "bloqueada" and "NÃO confere" in it["integridade"]["motivos"][0]


def test_conferencia_manual_e_alternativa_legitima_sem_camada_de_texto(cliente):
    did = _doc(cliente, "img.pdf", [[]])  # página sem texto
    f = _fich(cliente, did, "Trecho lido no original digitalizado.")
    fo = f["trechos"][0]["fonte"]
    assert fo["verificacao"] == "nao_verificada" and fo["divergente"] is False
    c = cliente.put(f"/api/fontes/{fo['id']}/conferencia", json={"conferida": True}).json()  # sem justificativa
    assert c["conferido_em"] is not None
    assert cliente.get(f"/api/fichamentos/{f['id']}").json()["trechos"][0]["integridade"]["estado"] == "valida"


# ------------------------------------------------------------------ alteração de citação conferida
def test_alterar_citacao_conferida_invalida_a_conferencia_e_gera_versao(cliente):
    did = _doc(cliente, "a.pdf", [PAG_A, PAG_B], META)
    f = _fich(cliente, did, "Saude mental policial")
    item, fid = f["trechos"][0], f["trechos"][0]["fonte"]["id"]
    cliente.put(f"/api/fontes/{fid}/conferencia", json={"conferida": True})
    # trecho alterado pela edição do item
    r = cliente.put(f"/api/fichamentos/trechos/{item['id']}", json={"texto": "Saude mental policial e um tema central."}).json()
    fo = r["trechos"][0]["fonte"]
    assert fo["conferido_em"] is None and fo["versao"] == 2 and fo["verificacao"] == "localizada"
    # localização alterada pela rota da fonte (página 2): conferência refeita e texto do item sincronizado
    cliente.put(f"/api/fontes/{fid}/conferencia", json={"conferida": True})
    fo = cliente.put(f"/api/fontes/{fid}", json={"pagina": 2}).json()
    assert fo["conferido_em"] is None and fo["verificacao"] == "ambigua" and fo["versao"] == 3
    # página editorial alterada também invalida
    cliente.put(f"/api/fontes/{fid}", json={"pagina": 1})
    cliente.put(f"/api/fontes/{fid}/conferencia", json={"conferida": True})
    fo = cliente.put(f"/api/fontes/{fid}/editorial", json={"pagina_editorial": "45"}).json()
    assert fo["conferido_em"] is None and fo["pagina_editorial"] == "45" and fo["pagina_editorial_origem"] == "pesquisador_trecho"
    v = cliente.get(f"/api/fontes/{fid}/versoes").json()
    assert v["versao_atual"] == 5 and [x["versao"] for x in v["versoes"]] == [4, 3, 2, 1]
    assert v["versoes"][-1]["dados"]["trecho"] == "Saude mental policial"  # histórico preservado
    # trocar o documento também invalida
    outro = _doc(cliente, "b.pdf", [PAG_A])
    cliente.put(f"/api/fontes/{fid}/conferencia", json={"conferida": True})
    fo = cliente.put(f"/api/fontes/{fid}", json={"documento_id": outro}).json()
    assert fo["conferido_em"] is None and fo["documento_id"] == outro


def test_paragrafo_passa_a_citacao_direta_e_refaz_conferencia(cliente):
    did = _doc(cliente, "a.pdf", [PAG_A], META)
    f = cliente.post("/api/fichamentos", json={"modalidade": "citacoes", "trechos": [
        {"tipo": "parafrase", "texto": "Para o autor, o tema e central.", "fonte": {"documento_id": did, "pagina": 1}}]}).json()
    it = f["trechos"][0]
    assert it["integridade"]["estado"] == "nao_se_aplica"  # sem teste literal em paráfrase
    r = cliente.get(f"/api/fontes/{it['fonte']['id']}/citacao?tipo=indireta").json()
    assert r["citacao"].startswith("(Souza, 2020") and "Para o autor" not in r["citacao"]
    r = cliente.put(f"/api/fichamentos/trechos/{it['id']}", json={"tipo": "citacao_direta"}).json()
    it = r["trechos"][0]
    assert it["fonte"]["trecho"] == "Para o autor, o tema e central." and it["integridade"]["estado"] == "bloqueada"


# ------------------------------------------------------------------ exportação com pendências (todos os módulos)
def test_exportacoes_dos_bancos_e_matriz_respeitam_a_integridade(cliente):
    pid = _projeto(cliente)
    did = _doc(cliente, "a.pdf", [PAG_A], META)
    c = cliente.post(f"/api/projetos/{pid}/conceitos", json={"nome": "Estresse"}).json()
    cliente.post(f"/api/conceitos/{c['id']}/definicoes", json={"natureza": "citacao_direta", "texto": "definicao inventada",
                                                                "fonte": {"documento_id": did, "pagina": 1}})
    a = cliente.post(f"/api/projetos/{pid}/argumentos", json={"enunciado": "Arg"}).json()
    cliente.post(f"/api/argumentos/{a['id']}/evidencias", json={"relacao": "favoravel",
                 "fonte": {"documento_id": did, "pagina": 1, "trecho": "trecho inexistente no texto"}})
    m = cliente.post(f"/api/projetos/{pid}/matrizes", json={"titulo": "M", "modelo": "livre"}).json()
    m = cliente.post(f"/api/matrizes/{m['id']}/linhas", json={"documento_id": did}).json()
    col = next(x["id"] for x in m["colunas"] if x["tipo"] != "documento")
    cliente.post(f"/api/matrizes/linhas/{m['linhas'][0]['id']}/celulas/{col}/fontes",
                 json={"fonte": {"documento_id": did, "pagina": 1, "trecho": "nao esta no documento"}})
    rotas = [f"/api/projetos/{pid}/conceitos/exportar?formato=docx", f"/api/projetos/{pid}/argumentos/exportar?formato=md",
             f"/api/matrizes/{m['id']}/exportar?formato=xlsx", f"/api/matrizes/{m['id']}/exportar?formato=md"]
    for r in rotas:
        assert cliente.get(r).status_code == 409, r
        assert cliente.get(r + "&modo=rascunho").status_code == 200, r
    x = cliente.get(f"/api/matrizes/{m['id']}/exportar?formato=xlsx&modo=rascunho")
    with zipfile.ZipFile(io.BytesIO(x.content)) as z:
        wb = z.read("xl/workbook.xml").decode()
        rastreio = z.read("xl/worksheets/sheet3.xml").decode()
    assert "RASCUNHO - pendências" in wb and "Integridade da citação" in rastreio and "NÃO VERIFICADA" in rastreio


def test_citacao_longa_recuada_e_curta_entre_aspas_no_docx(cliente):
    longo = ("A saude mental policial envolve fatores organizacionais, individuais e sociais que se combinam ao "
             "longo da carreira e exigem acompanhamento continuo por equipes qualificadas, com protocolos claros "
             "e avaliacao periodica dos resultados obtidos em cada unidade.")
    palavras = longo.split()
    terco = len(palavras) // 3
    linhas = [" ".join(palavras[:terco]), " ".join(palavras[terco:2 * terco]), " ".join(palavras[2 * terco:])]
    did = _doc(cliente, "a.pdf", [linhas], META)
    f = cliente.post("/api/fichamentos", json={"modalidade": "citacoes", "trechos": [
        {"tipo": "citacao_direta", "fonte": {"documento_id": did, "pagina": 1, "trecho": longo}}]}).json()
    assert f["trechos"][0]["integridade"]["estado"] == "valida", f["trechos"][0]["fonte"]["verificacao"]
    md = cliente.get(f"/api/fichamentos/{f['id']}/exportar?formato=md").content.decode()
    assert "> A saude mental policial" in md and "“A saude" not in md  # longa: recuada, sem aspas
    with zipfile.ZipFile(io.BytesIO(cliente.get(f"/api/fichamentos/{f['id']}/exportar?formato=docx").content)) as z:
        assert 'w:pStyle w:val="CitacaoLonga"' in z.read("word/document.xml").decode()


# ------------------------------------------------------------------ reutilização de fontes
def test_reutilizar_fonte_registrada_preserva_tudo_e_e_independente(cliente):
    pid = _projeto(cliente)
    did = _doc(cliente, "a.pdf", [PAG_A], META)
    f = _fich(cliente, did, "Saude mental policial", pid)
    orig = f["trechos"][0]["fonte"]
    cliente.put(f"/api/fontes/{orig['id']}/editorial", json={"pagina_editorial": "12"})
    cliente.put(f"/api/fontes/{orig['id']}/conferencia", json={"conferida": True, "nota": "ok"})
    lista = cliente.get(f"/api/fontes?documento_id={did}").json()
    assert any(x["id"] == orig["id"] and x["usos"] for x in lista["fontes"])
    # reutilizada em uma matriz, num conceito e num argumento, sem redigitar
    m = cliente.post(f"/api/projetos/{pid}/matrizes", json={"titulo": "M", "modelo": "livre"}).json()
    m = cliente.post(f"/api/matrizes/{m['id']}/linhas", json={"documento_id": did}).json()
    col = next(x["id"] for x in m["colunas"] if x["tipo"] != "documento")
    m = cliente.post(f"/api/matrizes/linhas/{m['linhas'][0]['id']}/celulas/{col}/fontes",
                     json={"fonte": {"reutilizar_fonte_id": orig["id"]}}).json()
    copia = m["linhas"][0]["celulas"][col]["fontes"][0]
    for k in ("documento_id", "arquivo_sha256", "pagina", "pagina_editorial", "pagina_editorial_origem", "trecho",
              "origem_texto", "verificacao", "conferencia_resultado"):
        assert copia[k] == cliente.get(f"/api/fontes/{orig['id']}").json()[k], k
    assert copia["origem_fonte_id"] == orig["id"] and copia["id"] != orig["id"] and copia["conferido_em"]
    c = cliente.post(f"/api/projetos/{pid}/conceitos", json={"nome": "X"}).json()
    c = cliente.post(f"/api/conceitos/{c['id']}/definicoes", json={"natureza": "citacao_direta",
                     "fonte": {"reutilizar_fonte_id": orig["id"]}}).json()
    assert c["definicoes"][0]["texto"] == "Saude mental policial" and c["definicoes"][0]["fonte"]["origem_fonte_id"] == orig["id"]
    a = cliente.post(f"/api/projetos/{pid}/argumentos", json={"enunciado": "A"}).json()
    a = cliente.post(f"/api/argumentos/{a['id']}/evidencias", json={"relacao": "contextual",
                     "fonte": {"reutilizar_fonte_id": orig["id"]}}).json()
    assert a["evidencias"]["contextual"][0]["fonte"]["origem_fonte_id"] == orig["id"]
    # alterar a original é explícito e versionado; as cópias NÃO mudam silenciosamente
    cliente.put(f"/api/fontes/{orig['id']}", json={"trecho": "Saude mental policial e um tema central."})
    assert cliente.get(f"/api/fontes/{copia['id']}").json()["trecho"] == "Saude mental policial"
    assert cliente.get(f"/api/fontes/{orig['id']}/versoes").json()["versao_atual"] == 3  # editorial + trecho


# ------------------------------------------------------------------ conceitos e argumentos
def test_editar_conceito_e_definicao_inclusive_natureza_com_historico(cliente):
    pid = _projeto(cliente)
    did = _doc(cliente, "a.pdf", [PAG_A], META)
    c = cliente.post(f"/api/projetos/{pid}/conceitos", json={"nome": "Estrese"}).json()
    c = cliente.post(f"/api/conceitos/{c['id']}/definicoes", json={"natureza": "citacao_direta", "texto": "Saude mental policial",
                     "autor": "Souza", "fonte": {"documento_id": did, "pagina": 1}}).json()
    d = c["definicoes"][0]
    c = cliente.put(f"/api/conceitos/{c['id']}", json={"nome": "Estresse"}).json()
    assert c["nome"] == "Estresse"
    # registrada por engano como citação direta: corrige para paráfrase sem excluir
    c = cliente.put(f"/api/definicoes/{d['id']}", json={"natureza": "parafrase", "texto": "Para Souza, o tema e central.",
                                                       "ano": "2020", "referencial": "Psicodinâmica"}).json()
    d2 = c["definicoes"][0]
    assert d2["id"] == d["id"] and d2["natureza"] == "parafrase" and d2["texto"] == "Para Souza, o tema e central."
    assert d2["ano"] == "2020" and d2["referencial"] == "Psicodinâmica" and d2["integridade"]["estado"] == "nao_se_aplica"
    assert d2["fonte"]["trecho"] == "Saude mental policial"  # fonte preservada
    c = cliente.post(f"/api/conceitos/{c['id']}/definicoes", json={"natureza": "sintese", "texto": "Síntese minha."}).json()
    r = c["definicoes"][1]
    c = cliente.post(f"/api/conceitos/{c['id']}/relacoes", json={"origem_id": d["id"], "destino_id": r["id"], "tipo": "convergencia"}).json()
    c = cliente.put(f"/api/relacoes-definicao/{c['relacoes'][0]['id']}", json={"tipo": "divergencia", "nota": "revisto"}).json()
    assert c["relacoes"][0]["tipo"] == "divergencia" and c["relacoes"][0]["nota"] == "revisto"
    v = cliente.get(f"/api/conceitos/{c['id']}/versoes").json()
    assert v["versao_atual"] == len(v["versoes"]) + 1 >= 6
    assert any(x["dados"]["definicoes"] and x["dados"]["definicoes"][0]["natureza"] == "citacao_direta" for x in v["versoes"])
    # citação direta exige fonte
    assert cliente.put(f"/api/definicoes/{r['id']}", json={"natureza": "citacao_direta"}).status_code == 400


def test_editar_argumento_evidencia_e_notas_com_historico(cliente):
    pid = _projeto(cliente)
    did = _doc(cliente, "a.pdf", [PAG_A])
    a = cliente.post(f"/api/projetos/{pid}/argumentos", json={"enunciado": "Primeira forma"}).json()
    a = cliente.post(f"/api/argumentos/{a['id']}/evidencias", json={"relacao": "favoravel",
                     "fonte": {"documento_id": did, "pagina": 1, "trecho": "Saude mental"}}).json()
    eid = a["evidencias"]["favoravel"][0]["id"]
    a = cliente.post(f"/api/argumentos/{a['id']}/notas", json={"tipo": "lacuna", "texto": "falta"}).json()
    nid = a["notas"][0]["id"]
    a = cliente.put(f"/api/argumentos/{a['id']}", json={"enunciado": "Forma revista"}).json()
    a = cliente.put(f"/api/argumentos/evidencias/{eid}", json={"relacao": "limitadora", "nota": "O estudo é transversal."}).json()
    assert not a["evidencias"]["favoravel"] and a["evidencias"]["limitadora"][0]["nota"] == "O estudo é transversal."
    a = cliente.put(f"/api/argumentos/notas/{nid}", json={"texto": "faltam dados longitudinais", "tipo": "observacao"}).json()
    assert a["notas"][0] == {**a["notas"][0], "texto": "faltam dados longitudinais", "tipo": "observacao"}
    assert a["rotulos_relacao"]["favoravel"] == "Favorável" and "não expressam" in a["aviso_contagem"]
    v = cliente.get(f"/api/argumentos/{a['id']}/versoes").json()
    assert [x["dados"]["enunciado"] for x in v["versoes"]][-1] == "Primeira forma"
    assert any("favoravel → limitadora" in (x["motivo"] or "") for x in v["versoes"])


# ------------------------------------------------------------------ fichamento → matriz
def test_previa_do_mapeamento_e_autor_ano_dos_metadados(cliente):
    pid = _projeto(cliente)
    did = _doc(cliente, "a.pdf", [PAG_A, PAG_B], {**META, "autores": ["Ana Souza", "Bruno Lima"]})
    f = cliente.post("/api/fichamentos", json={"projeto_id": pid, "modalidade": "conteudo", "documento_id": did,
                     "trechos": [{"tipo": "citacao_direta", "fonte": {"documento_id": did, "pagina": 1, "trecho": "Saude mental policial"}},
                                 {"tipo": "interpretacao", "texto": "Discussão teórica do autor."}]}).json()
    m = cliente.post(f"/api/projetos/{pid}/matrizes", json={"titulo": "Estudos", "modelo": "caracterizacao_estudos"}).json()
    p = cliente.get(f"/api/matrizes/{m['id']}/de-fichamento/previa?fichamento_id={f['id']}").json()
    sug = {c["id"]: c["sugestao"] for c in p["colunas"]}
    assert sug["autor_ano"]["origem"] == "metadado:autor_ano" and sug["documento"]["origem"] == "metadado:documento"
    assert sug["resultados"] is None  # trecho teórico nunca vira "resultado" automaticamente
    chaves = {c["chave"]: c for c in p["conteudos"]}
    assert chaves["metadado:autor_ano"]["valor"] == "Souza; Lima, 2020"
    assert {c["natureza"] for c in p["conteudos"] if c["chave"].startswith("item:")} == {"documental", "autoral"}
    m2 = cliente.post(f"/api/matrizes/{m['id']}/de-fichamento", json={"fichamento_id": f["id"]}).json()
    cel = m2["linhas"][0]["celulas"]
    assert cel["autor_ano"]["valor"] == "Souza; Lima, 2020" and cel["autor_ano"]["natureza"] == "metadado"
    assert cel["autor_ano"]["sem_suporte_documental"] is False and "resultados" not in cel
    # escolha do pesquisador: interpretação para "Objetivo" mantém a natureza autoral; não se aplica é distinto de vazio
    interp = next(c["chave"] for c in p["conteudos"] if c.get("tipo_item") == "interpretacao")
    m3 = cliente.post(f"/api/matrizes/{m['id']}/de-fichamento", json={"fichamento_id": f["id"], "mapeamento": {
        "objetivo": {"origem": interp}, "participantes": {"estado": "nao_aplicavel"}}}).json()
    cel = m3["linhas"][1]["celulas"]
    assert cel["objetivo"]["natureza"] == "autoral" and cel["participantes"]["estado_preenchimento"] == "nao_aplicavel"
    assert "instrumentos" not in cel  # vazia: nada gravado
    md = cliente.get(f"/api/matrizes/{m['id']}/exportar?formato=md").content.decode()
    assert "\\[não se aplica\\]" in md


def test_estados_de_preenchimento_da_celula_e_versoes(cliente):
    pid = _projeto(cliente)
    m = cliente.post(f"/api/projetos/{pid}/matrizes", json={"titulo": "M", "modelo": "livre"}).json()
    m = cliente.post(f"/api/matrizes/{m['id']}/linhas", json={}).json()
    lid, col = m["linhas"][0]["id"], next(c["id"] for c in m["colunas"] if c["tipo"] == "texto")
    m = cliente.put(f"/api/matrizes/linhas/{lid}/celulas/{col}", json={"valor": "algo"}).json()
    m = cliente.put(f"/api/matrizes/linhas/{lid}/celulas/{col}", json={"estado_preenchimento": "nao_informado"}).json()
    cel = m["linhas"][0]["celulas"][col]
    assert cel["estado_preenchimento"] == "nao_informado" and cel["valor"] is None and not cel["sem_suporte_documental"]
    v = cliente.get(f"/api/matrizes/celulas/{cel['id']}/versoes").json()
    assert v["versoes"][0]["dados"]["valor"] == "algo"
    m = cliente.put(f"/api/matrizes/{m['id']}", json={"colunas": [{**c, "largura": 320} if c["id"] == col else c for c in m["colunas"]]}).json()
    assert next(c for c in m["colunas"] if c["id"] == col)["largura"] == 320


# ------------------------------------------------------------------ páginas física e editorial
def test_pagina_fisica_e_editorial_continuam_distintas(cliente):
    did = _doc(cliente, "a.pdf", [PAG_A, PAG_B], META)
    cliente.put(f"/api/documentos/{did}/paginacao/2", json={"inicio": "108", "fim": "109"})
    f = cliente.post("/api/fichamentos", json={"modalidade": "citacoes", "trechos": [
        {"tipo": "citacao_direta", "fonte": {"documento_id": did, "pagina": 2, "trecho": "Os resultados indicam efeito moderado."}}]}).json()
    it = f["trechos"][0]
    assert it["fonte"]["pagina"] == 2 and it["fonte"]["pagina_editorial_origem"] == "ambigua"
    assert "não confirmada" in it["chamada"]["texto"] and it["integridade"]["estado"] == "valida"  # pendência ≠ bloqueio
    fo = cliente.put(f"/api/fontes/{it['fonte']['id']}/editorial", json={"pagina_editorial": "109"}).json()
    assert fo["pagina"] == 2 and fo["pagina_editorial"] == "109"
    assert "p. 109)" in cliente.get(f"/api/fontes/{fo['id']}/citacao").json()["citacao"]


# ------------------------------------------------------------------ rotação de visualização
def test_rotacao_salva_por_documento_e_pagina_sem_alterar_o_pdf(cliente, cfg):
    did = _doc(cliente, "r.pdf", [["a"], ["b"]])
    sha = cliente.get(f"/api/documentos/{did}").json()["sha256"]
    r = cliente.put(f"/api/documentos/{did}/leitura", json={"pagina": 1, "zoom": "largura", "rotacao": 90, "rotacoes": {"2": 270}}).json()
    assert r["rotacao"] == 90 and r["rotacoes"] == {"2": 270}
    assert cliente.put(f"/api/documentos/{did}/leitura", json={"pagina": 1, "zoom": "largura", "rotacao": 45}).status_code == 422
    r = cliente.put(f"/api/documentos/{did}/leitura", json={"pagina": 1, "zoom": "largura", "rotacao": 0, "rotacoes": {}}).json()
    assert r["rotacao"] == 0 and r["rotacoes"] == {}  # restaurar a orientação original
    # página na orientação original com o documento girado: o 0 por página é preservado
    r = cliente.put(f"/api/documentos/{did}/leitura", json={"pagina": 1, "zoom": "largura", "rotacao": 90, "rotacoes": {"3": 0}}).json()
    assert r["rotacao"] == 90 and r["rotacoes"] == {"3": 0}
    from episteme.servicos.ocr import rotacao_da_pagina
    assert rotacao_da_pagina({"documento": 90, "paginas": {"3": 0}}, 3) == 0
    assert rotacao_da_pagina({"documento": 90, "paginas": {"3": 0}}, 2) == 90
    pdf = cliente.get(f"/api/documentos/{did}/arquivo").content
    assert hashlib.sha256(pdf).hexdigest() == sha


def test_rotacao_considerada_no_ocr_quando_pedido():
    from episteme.servicos import ocr

    rot = {"documento": 90, "paginas": {"3": 180}}
    assert ocr.rotacao_da_pagina(rot, 1) == 90 and ocr.rotacao_da_pagina(rot, 3) == 180 and ocr.rotacao_da_pagina(None, 1) == 0


# ------------------------------------------------------------------ responsáveis pela obra
def test_organizadores_separados_dos_autores_na_referencia(cliente):
    did = _doc(cliente, "o.pdf", [PAG_A], {"titulo": "Coletânea", "organizadores": ["Carla Dias"], "ano": "2019",
                                           "tipo_documento": "livro", "editora": "Ed", "local_publicacao": "Rio de Janeiro"})
    f = _fich(cliente, did, "Saude mental policial")
    assert f["referencia"]["texto"].startswith("DIAS, Carla (org.).")
    assert "(Dias, 2019" in f["trechos"][0]["chamada"]["texto"]
    meta = cliente.get(f"/api/documentos/{did}").json()
    assert "Carla Dias" in str(meta)


# ------------------------------------------------------------------ compatibilidade com dados da v0.3.0
def test_migracao_da_v030_preserva_conferencias_e_celulas(tmp_path):
    from episteme.banco import migrar

    banco = tmp_path / "v030.db"
    migrar(banco, "0004")
    con = sqlite3.connect(banco)
    con.executescript("""
        INSERT INTO projeto (id, titulo, tipo, arquivado, criado_em, atualizado_em) VALUES ('p1', 'P', 'livre', 0, '2026-01-01', '2026-01-01');
        INSERT INTO fonte_documental (id, pagina_editorial_origem, trecho, origem_texto, verificacao, conferido_em, conferencia_nota, criado_em)
            VALUES ('f1', 'nao_identificada', 'x', 'manual', 'nao_localizada', '2026-01-02', 'conferido', '2026-01-01'),
                   ('f2', 'nao_identificada', 'y', 'manual', 'localizada', NULL, NULL, '2026-01-01');
        INSERT INTO matriz (id, projeto_id, titulo, colunas, versao, criado_em, atualizado_em)
            VALUES ('m1', 'p1', 'M', '[]', 1, '2026-01-01', '2026-01-01');
        INSERT INTO matriz_linha (id, matriz_id, ordem, criado_em) VALUES ('l1', 'm1', 1, '2026-01-01');
        INSERT INTO matriz_celula (id, linha_id, coluna_id, valor, natureza, versao, atualizado_em)
            VALUES ('c1', 'l1', 'a', '"texto"', 'autoral', 1, '2026-01-01'), ('c2', 'l1', 'b', NULL, 'nao_informada', 1, '2026-01-01');
    """)
    con.commit()
    con.close()
    migrar(banco)
    con = sqlite3.connect(banco)
    assert con.execute("SELECT conferencia_resultado, conferencia_verificacao, conferencia_nota, versao FROM fonte_documental WHERE id='f1'").fetchone() == (
        "confere", "nao_localizada", "conferido", 1)
    assert con.execute("SELECT conferencia_resultado FROM fonte_documental WHERE id='f2'").fetchone() == (None,)
    assert dict(con.execute("SELECT id, estado_preenchimento FROM matriz_celula").fetchall()) == {"c1": "preenchida", "c2": "vazia"}
    assert con.execute("SELECT valor FROM matriz_celula WHERE id='c1'").fetchone() == ('"texto"',)
    con.close()


def test_conferencia_da_v030_sem_justificativa_aparece_como_pendente(cliente):
    """Uma conferência humana antiga sobre trecho não localizado (aceita sem justificativa na v0.3.0)
    não é apagada, mas a citação fica bloqueada até o pesquisador registrar a justificativa."""
    did = _doc(cliente, "a.pdf", [PAG_A], META)
    f = _fich(cliente, did, "frase inexistente")
    fid = f["trechos"][0]["fonte"]["id"]
    eng = cliente.app.state.engine
    with eng.begin() as con:
        con.exec_driver_sql("UPDATE fonte_documental SET conferido_em = '2026-01-02', conferencia_resultado = 'confere' WHERE id = ?", (fid,))
    it = cliente.get(f"/api/fichamentos/{f['id']}").json()["trechos"][0]
    assert it["fonte"]["conferido_em"] and it["integridade"]["estado"] == "bloqueada"
    assert "falta a justificativa" in it["integridade"]["motivos"][0]


# ------------------------------------------------------------------ backup e restauração isolada
def test_backup_restaurado_em_pasta_isolada_preserva_campos_da_006a(cliente, cfg, tmp_path):
    from episteme.servicos import backup

    pid = _projeto(cliente)
    did = _doc(cliente, "a.pdf", [PAG_A], META)
    f = _fich(cliente, did, "Saude mental policial e um tema central e já resolvido.", pid)
    fo = f["trechos"][0]["fonte"]
    cliente.put(f"/api/fontes/{fo['id']}/conferencia", json={"conferida": True, "resultado": "diverge", "nota": "não confere"})
    cliente.put(f"/api/fontes/{fo['id']}", json={"trecho": "Saude mental policial e um tema central.", "motivo": "corrigido"})
    m = cliente.post(f"/api/projetos/{pid}/matrizes", json={"titulo": "M", "modelo": "livre"}).json()
    m = cliente.post(f"/api/matrizes/{m['id']}/linhas", json={"documento_id": did}).json()
    cliente.put(f"/api/documentos/{did}/leitura", json={"pagina": 1, "zoom": "largura", "rotacao": 90, "rotacoes": {"1": 0}})
    antes = cliente.get("/api/fichamentos").json()
    nome = cliente.post("/api/backups").json()["nome"]
    rel = backup.restaurar_backup(cfg.pasta_backups / nome, tmp_path / "restaurada")
    assert rel["contagens_conferem"] is True
    con = sqlite3.connect(tmp_path / "restaurada" / "episteme.db")
    try:
        versao, verif = con.execute("SELECT versao, verificacao FROM fonte_documental WHERE id = ?", (fo["id"],)).fetchone()
        rot = con.execute("SELECT rotacao, rotacoes FROM estado_leitura WHERE documento_id = ?", (did,)).fetchone()
        rev = con.execute("SELECT version_num FROM alembic_version").fetchone()[0]
    finally:
        con.close()
    assert versao == 2 and verif == "localizada" and rot[0] == 90 and '"1": 0' in rot[1] and rev == "0008"
    assert cliente.get("/api/fichamentos").json() == antes  # a base em uso não é tocada
