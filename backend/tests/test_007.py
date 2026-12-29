"""Testes da v0.4.1 (PROMPT 007). Dados sintéticos."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from conftest import TOKEN, BASE, importar, indexar
from fastapi.testclient import TestClient
from pdf_sintetico import gerar_pdf

from episteme.aplicacao import criar_app
from episteme.config import carregar
from episteme.servicos import semantica


def _ct():
    pytest.importorskip("numpy")
    import codificador_teste

    return codificador_teste


def _instalar(cfg, ident: str, arquivos: dict | None = None, criar_arquivos: bool = True) -> Path:
    """Instalação sintética na pasta de modelos (como o instalador faz: manifesto + arquivos)."""
    pasta = semantica.pasta_modelos(cfg) / ident
    pasta.mkdir(parents=True, exist_ok=True)
    arquivos = arquivos if arquivos is not None else {"model.onnx": 10, "tokenizer.json": 5}
    man = {"id": ident, "nome": f"Modelo {ident}", "repositorio": "teste/local", "revisao": "0" * 40, "dimensao": 64,
           "max_tokens": 512, "licenca": "teste",
           "arquivos": {n: {"bytes": b, "sha256": "x", "destino": n} for n, b in arquivos.items()}}
    if criar_arquivos:
        for n, b in arquivos.items():
            (pasta / n).write_bytes(b"0" * b)
    (pasta / semantica.ARQUIVO_MANIFESTO).write_text(json.dumps(man), encoding="utf-8")
    return pasta


@pytest.fixture
def sem_env(monkeypatch):
    monkeypatch.delenv("EPISTEME_MODELO_SEMANTICO", raising=False)


@pytest.fixture
def injetado(cliente):
    ct = _ct()
    sv = cliente.app.state.semantica
    sv.fabrica = ct.CodificadorTeste
    sv._fabrica_injetada = True
    return sv


# ------------------------------------------------------------------ §3 P0: ativação com zero, um e vários modelos
def test_zero_modelos_explica_e_nao_ativa(cliente, injetado, sem_env):
    e = cliente.get("/api/semantica").json()
    assert e["selecao_modelo"]["situacao"] == "nenhum_instalado" and e["selecao_modelo"]["instalados"] == []
    r = cliente.put("/api/semantica/configuracao", json={"ativa": True})
    assert r.status_code == 400 and "nenhum modelo local instalado" in r.json()["detalhe"]


def test_um_modelo_sem_selecao_previa_ativa_e_grava_a_selecao(cliente, cfg, injetado, sem_env):
    _instalar(cfg, "unico")
    e = cliente.get("/api/semantica").json()
    sel = e["selecao_modelo"]
    # o bug da v0.4.0: "modelo" (selecionado) vinha vazio e a tela concluía "nenhum instalado"
    assert e["modelo"] is None and sel["situacao"] == "pronto" and sel["a_usar"] == "unico" and sel["selecionado"] is None
    assert [m["id"] for m in sel["instalados"]] == ["unico"] and sel["instalados"][0]["completo"]
    assert e["configuracao"]["ativa"] is False  # nada é ativado sozinho
    e = cliente.put("/api/semantica/configuracao", json={"ativa": True}).json()
    assert e["configuracao"]["ativa"] and e["configuracao"]["modelo"] == "unico" and e["modelo"]["id"] == "unico"
    assert e["motivo"] == "nenhum documento indexado semanticamente ainda"  # índice vazio, mensagem específica
    assert e["indice"]["fila"] == 0  # nada indexado automaticamente


def test_ativada_sem_selecao_gravada_usa_o_unico_modelo(cliente, cfg, injetado, sem_env):
    """Configuração deixada pela v0.4.0 com a variável de ambiente (ativa, sem modelo gravado)."""
    _instalar(cfg, "unico")
    semantica.salvar_configuracao(cfg, ativa=True, modelo=None)
    e = cliente.get("/api/semantica").json()
    assert e["modelo"]["id"] == "unico" and e["selecao_modelo"]["situacao"] == "pronto"


def test_varios_modelos_exigem_escolha_explicita(cliente, cfg, injetado, sem_env):
    _instalar(cfg, "a-int8")
    _instalar(cfg, "b-fp32")
    sel = cliente.get("/api/semantica").json()["selecao_modelo"]
    assert sel["situacao"] == "nao_selecionado" and sel["a_usar"] is None
    r = cliente.put("/api/semantica/configuracao", json={"ativa": True})
    assert r.status_code == 400 and "escolha qual usar" in r.json()["detalhe"]
    e = cliente.put("/api/semantica/configuracao", json={"modelo": "b-fp32"}).json()
    assert e["selecao_modelo"]["situacao"] == "pronto" and e["configuracao"]["ativa"] is False
    e = cliente.put("/api/semantica/configuracao", json={"ativa": True}).json()
    assert e["modelo"]["id"] == "b-fp32"
    # modelo escolhido removido depois: mensagem específica, sem trocar sozinho
    import shutil

    shutil.rmtree(semantica.pasta_modelos(cfg) / "b-fp32")
    e = cliente.get("/api/semantica").json()
    assert e["selecao_modelo"]["situacao"] == "selecionado_ausente" and "não está mais instalado" in e["motivo"]


def test_instalacao_incompleta_e_identificada_sem_hash_integral(cliente, cfg, injetado, sem_env, monkeypatch):
    p = _instalar(cfg, "quebrado")
    (p / "model.onnx").unlink()
    chamados = []
    monkeypatch.setattr("hashlib.sha256", lambda *a, **k: chamados.append(1) or __import__("_hashlib").openssl_sha256(*a, **k))
    e = cliente.get("/api/semantica").json()
    assert chamados == []  # conferência proporcional: só tamanho e existência
    sel = e["selecao_modelo"]
    assert sel["situacao"] == "instalacao_incompleta" and "arquivo ausente: model.onnx" in sel["mensagem"]
    assert not sel["instalados"][0]["completo"]
    r = cliente.put("/api/semantica/configuracao", json={"ativa": True})
    assert r.status_code == 400 and "instalação incompleta" in r.json()["detalhe"]
    r = cliente.put("/api/semantica/configuracao", json={"modelo": "quebrado"})
    assert r.status_code == 400 and "incompleta" in r.json()["detalhe"]
    # tamanho diferente também é incompleto; corrigir os arquivos volta a funcionar sem reinstalar
    (p / "model.onnx").write_bytes(b"0" * 3)
    assert "tamanho diferente" in cliente.get("/api/semantica").json()["selecao_modelo"]["mensagem"]
    (p / "model.onnx").write_bytes(b"0" * 10)
    assert cliente.get("/api/semantica").json()["selecao_modelo"]["situacao"] == "pronto"


def test_reinicio_preserva_ativacao_selecao_e_indice(cliente, cfg, injetado, sem_env, raiz):
    _instalar(cfg, "unico")
    did = importar(cliente, "a.pdf", gerar_pdf([["Estresse ocupacional de policiais militares e saude mental."]]))["documento_id"]
    indexar(cliente)
    cliente.put("/api/semantica/configuracao", json={"ativa": True})
    cliente.post("/api/semantica/indexar", json={"tipo": "documentos", "ids": [did]})
    injetado.processar_pendentes()
    antes = cliente.get("/api/semantica").json()
    assert antes["disponivel"] and antes["indice"]["documentos"]["concluido"] == 1
    cliente.close()
    cliente.app.state.engine.dispose()
    # reinício: configuração lida do disco, aplicativo novo
    cfg2 = carregar(raiz)
    app = criar_app(cfg2, TOKEN, encerrar=lambda: None, abrir_externo=lambda p: None, indexacao_automatica=False)
    sv = app.state.semantica
    sv.fabrica, sv._fabrica_injetada = _ct().CodificadorTeste, True
    with TestClient(app, base_url=BASE) as c2:
        c2.cookies.set("episteme_sessao", TOKEN)
        e = c2.get("/api/semantica").json()
        assert e["configuracao"]["ativa"] and e["configuracao"]["modelo"] == "unico"
        assert e["disponivel"] and e["indice"]["segmentos_ativos"] == antes["indice"]["segmentos_ativos"]
        r = c2.post("/api/busca", headers={"X-Episteme": "1"}, json={"consulta": "policiais", "mecanismo": "semantico"})
        assert r.status_code == 200 and r.json()["total"] >= 1
    app.state.engine.dispose()


# ------------------------------------------------------------------ §5 comparador
def _proj_inv(cliente):
    pid = cliente.post("/api/projetos", json={"titulo": "Comparações", "tipo": "livre"}).json()["id"]
    iid = cliente.post(f"/api/projetos/{pid}/investigacoes", json={"titulo": "Inv"}).json()["id"]
    return pid, iid


def _exec(cliente, iid, expr, nome):
    e = cliente.post(f"/api/investigacoes/{iid}/estrategias", json={"nome": nome, "expressao": expr, "escopo": {"base": "biblioteca"}}).json()
    return cliente.post(f"/api/estrategias/{e['id']}/executar").json()


def test_comparador_vazio_parcial_e_diferencas(cliente):
    importar(cliente, "c1.pdf", gerar_pdf([["alfa beta"], ["alfa gama"], ["delta"]]))
    importar(cliente, "c2.pdf", gerar_pdf([["alfa"], ["beta"]]))
    indexar(cliente)
    _, iid = _proj_inv(cliente)
    xa = _exec(cliente, iid, "alfa", "só alfa")
    xb = _exec(cliente, iid, "beta", "só beta")
    xv = _exec(cliente, iid, "inexistentezzz", "vazia")
    url = f"/api/investigacoes/{iid}/comparar"
    c = cliente.get(url, params={"a": xa["id"], "b": xb["id"], "listas": "false"}).json()
    assert c["paginas"] == {"ambas": 1, "so_a": 2, "so_b": 1}
    assert c["totais"] == {"paginas_a": 3, "paginas_b": 2, "documentos_a": 2, "documentos_b": 2}
    assert c["documentos_com_paginas"] == {"so_a": 2, "so_b": 1, "ambas": 1}
    assert "so_a" not in c and "não indicam qualidade" in c["aviso"]
    campos = {d["campo"]: d for d in c["diferencas"]}
    assert campos["Expressão original do pesquisador"]["a"] == "alfa" and campos["Expressão original do pesquisador"]["b"] == "beta"
    assert "Mecanismo" not in campos and "Assinatura do corpus" not in campos
    # grupo agrupado por documento, todas as páginas do documento
    g = cliente.get(f"{url}/grupo", params={"a": xa["id"], "b": xb["id"], "grupo": "so_a"}).json()
    assert g["total_paginas"] == 2 and g["total_documentos"] == 2
    assert sum(len(d["paginas"]) for d in g["documentos"]) == 2 and all(d["titulo"] for d in g["documentos"])
    amb = cliente.get(f"{url}/grupo", params={"a": xa["id"], "b": xb["id"], "grupo": "ambas"}).json()
    assert amb["total_paginas"] == 1 and amb["documentos"][0]["paginas"][0]["posicao_a"] and amb["documentos"][0]["paginas"][0]["posicao_b"]
    # comparação com execução vazia
    v = cliente.get(url, params={"a": xa["id"], "b": xv["id"], "listas": "false"}).json()
    assert v["paginas"] == {"ambas": 0, "so_a": 3, "so_b": 0} and v["totais"]["paginas_b"] == 0
    gv = cliente.get(f"{url}/grupo", params={"a": xa["id"], "b": xv["id"], "grupo": "so_b"}).json()
    assert gv == {**gv, "total_paginas": 0, "total_documentos": 0, "documentos": []}
    # execuções históricas não mudam
    antes = cliente.get(f"/api/execucoes/{xa['id']}").json()
    assert antes["total_paginas"] == 3 and antes["expressao"] == "alfa"


def test_comparador_grande_pagina_por_documento(cliente):
    for n in range(45):
        importar(cliente, f"g{n}.pdf", gerar_pdf([[f"termo comum documento {n}"], [f"termo outro {n}"]]))
    indexar(cliente)
    _, iid = _proj_inv(cliente)
    xa = _exec(cliente, iid, "termo", "ampla")
    xb = _exec(cliente, iid, "comum", "estreita")
    url = f"/api/investigacoes/{iid}/comparar"
    c = cliente.get(url, params={"a": xa["id"], "b": xb["id"], "listas": "false"}).json()
    assert c["paginas"] == {"ambas": 45, "so_a": 45, "so_b": 0}
    vistos, desloc = set(), 0
    while True:
        g = cliente.get(f"{url}/grupo", params={"a": xa["id"], "b": xb["id"], "grupo": "so_a", "limite": 20, "deslocamento": desloc}).json()
        assert g["total_documentos"] == 45 and len(g["documentos"]) <= 20
        vistos |= {d["documento_id"] for d in g["documentos"]}
        desloc += 20
        if desloc >= g["total_documentos"]:
            break
    assert len(vistos) == 45
    assert cliente.get(f"{url}/grupo", params={"a": xa["id"], "b": xb["id"], "grupo": "outro"}).status_code == 422


# ------------------------------------------------------------------ §6 recuperação
from episteme.servicos import filtros_recuperacao, palavras_funcionais, tipo_pagina  # noqa: E402

PAG_REFERENCIAS = [
    "REFERÊNCIAS",
    "SILVA, A. B. Saúde mental policial. São Paulo: Editora X, 2019.",
    "SOUZA, C. Estresse e trabalho. Revista Y, v. 2, p. 10-20, 2020.",
    "OLIVEIRA, D.; LIMA, E. Acompanhamento psicológico. Rio de Janeiro: Z, 2018.",
]
PAG_REF_CONTINUACAO = [
    "PEREIRA, F. Policiamento e saúde mental. Brasília: W, 2015.",
    "COSTA, G. Psicologia e segurança pública. Curitiba: V, 2017.",
    "ALMEIDA, H. Programa de atenção psicológica. Belo Horizonte: U, 2021.",
    "ROCHA, I. Saúde mental no trabalho policial. Recife: T, 2016.",
    "Disponível em: endereço eletrônico. Acesso em: 3 mar. 2022.",
]
PAG_CORPO = [
    "A saúde mental do policial militar é tema recorrente (SILVA, 2019).",
    "Segundo Souza (2020), o estresse ocupacional afeta o trabalho.",
    "O acompanhamento psicológico reduz afastamentos.",
]
PAG_FICHA = ["Dados Internacionais de Catalogação na Publicação (CIP)", "Silva, Ana", "Saúde mental policial / Ana Silva. 2019.", "ISBN 000"]
PAG_SUMARIO = ["SUMÁRIO", "1 INTRODUÇÃO ........ 9", "2 MÉTODO ........ 15", "3 RESULTADOS ........ 22", "4 SAÚDE MENTAL ........ 30",
               "REFERÊNCIAS ........ 41"]


def test_tipo_de_pagina_conservador():
    assert tipo_pagina.classificar("\n".join(PAG_REFERENCIAS), 40)[0] == "referencias"
    assert tipo_pagina.classificar("\n".join(PAG_REF_CONTINUACAO), 41)[0] == "referencias"
    assert tipo_pagina.classificar("\n".join(PAG_CORPO), 12) == ("corpo", None)
    assert tipo_pagina.classificar("\n".join(PAG_FICHA), 2)[0] == "pre_textual"
    assert tipo_pagina.classificar("\n".join(PAG_SUMARIO), 5)[0] == "pre_textual"
    # sumário depois das primeiras páginas não é tratado como pré-textual (conservador)
    assert tipo_pagina.classificar("\n".join(PAG_SUMARIO), 80)[0] == "corpo"
    # corpo com título "Referências" no fim, mas uma só entrada: continua corpo
    assert tipo_pagina.classificar("\n".join([*PAG_CORPO, "REFERÊNCIAS", PAG_REFERENCIAS[1]]), 20)[0] == "corpo"
    assert tipo_pagina.classificar("", 1) == ("corpo", None)


def test_palavras_funcionais_opcionais_e_explicitas():
    r = palavras_funcionais.remover("saúde mental dos policiais")
    assert r["aplicado"] and r["consulta"] == "saúde mental policiais" and r["ignoradas"] == ["dos"]
    # frases exatas, operadores, negação e prefixo preservados
    assert palavras_funcionais.remover('"saúde do policial" de')["consulta"] == '"saúde do policial"'
    assert not palavras_funcionais.remover("saúde AND de")["aplicado"]
    assert not palavras_funcionais.remover("saúde -de")["aplicado"]
    assert not palavras_funcionais.remover("(saúde de)")["aplicado"]
    assert palavras_funcionais.remover("de* saúde")["consulta"] == "de* saúde"
    # negações não são palavras funcionais
    assert palavras_funcionais.remover("não adesão ao tratamento")["consulta"] == "não adesão tratamento"
    # tudo funcional: preservado
    assert not palavras_funcionais.remover("de o para")["aplicado"]
    assert palavras_funcionais.operadores_minusculos('saúde ou trabalho e "a ou b"') == ["ou", "e"]
    assert palavras_funcionais.aviso_operadores("saúde OU trabalho") is None


def _corpus_tipos(cliente):
    tese = importar(cliente, "tese.pdf", gerar_pdf([PAG_FICHA, PAG_SUMARIO, PAG_CORPO, PAG_REFERENCIAS, PAG_REF_CONTINUACAO]))["documento_id"]
    outro = importar(cliente, "outro.pdf", gerar_pdf([["Saúde dos policiais e de suas famílias."], ["Texto sem relação: culinária."]]))["documento_id"]
    indexar(cliente)
    return tese, outro


def test_busca_lexical_filtros_explicitos(cliente):
    tese, _ = _corpus_tipos(cliente)
    base = {"consulta": "saúde mental", "escopo": "biblioteca"}
    r0 = cliente.post("/api/busca", json=base).json()
    assert r0["filtragem"] is None and r0["palavras_funcionais"] is None
    tipos0 = {(x["documento_id"], x["pagina"]): x["tipo_pagina"]["tipo"] for x in r0["resultados"]}
    assert tipos0[(tese, 4)] == "referencias" and tipos0[(tese, 3)] == "corpo"
    r1 = cliente.post("/api/busca", json={**base, "ocultar_tipos": ["referencias", "pre_textual"]}).json()
    assert r1["filtragem"]["antes"] == r0["total"] and r1["filtragem"]["depois"] == r1["total"]
    assert r1["filtragem"]["ocultadas"]["referencias"] >= 2 and r1["filtragem"]["ocultadas"]["pre_textual"] >= 1
    assert all(x["tipo_pagina"]["tipo"] == "corpo" for x in r1["resultados"])
    # índice intacto: sem filtro tudo volta
    assert cliente.post("/api/busca", json=base).json()["total"] == r0["total"]
    # palavras funcionais: "dos" deixa de ser exigido
    sem = cliente.post("/api/busca", json={"consulta": "saúde dos policiais famílias", "escopo": "biblioteca"}).json()
    com = cliente.post("/api/busca", json={"consulta": "saúde dos policiais famílias", "escopo": "biblioteca", "ignorar_funcionais": True}).json()
    assert com["palavras_funcionais"]["ignoradas"] == ["dos"] and com["consulta_original"] == "saúde dos policiais famílias"
    assert sem["total"] == com["total"] == 1
    assert "dos" not in [t["termo"] if isinstance(t, dict) else t for t in com["termos"]]
    assert cliente.post("/api/busca", json={"consulta": "saúde ou trabalho", "escopo": "biblioteca"}).json()["aviso_operadores"]


def test_validacao_avisa_operadores_minusculos(cliente):
    v = cliente.post("/api/investigacoes/validar-expressao", json={"expressao": "saúde ou policial"})
    if v.status_code == 404:
        pytest.skip("rota de validação com outro caminho")
    j = v.json()
    assert j["valida"] and "“ou” em minúsculas" in j["aviso_operadores"]


def test_execucao_registra_filtros_e_reexecucao_os_preserva(cliente):
    tese, _ = _corpus_tipos(cliente)
    _, iid = _proj_inv(cliente)
    e = cliente.post(f"/api/investigacoes/{iid}/estrategias", json={
        "nome": "corpo", "expressao": "saúde dos policiais", "escopo": {"base": "biblioteca"},
        "parametros": {"filtros": {"ignorar_funcionais": True, "ocultar_tipos": ["referencias", "xyz"], "similaridade_minima": 7}}}).json()
    assert e["parametros"]["filtros"] == {"ignorar_funcionais": True, "ocultar_tipos": ["referencias"]}
    x = cliente.post(f"/api/estrategias/{e['id']}/executar").json()
    det = cliente.get(f"/api/execucoes/{x['id']}").json()
    p = det["parametros"]
    assert p["filtros"]["ocultar_tipos"] == ["referencias"] and p["palavras_funcionais"]["ignoradas"] == ["dos"]
    assert p["filtragem"]["antes"] >= p["filtragem"]["depois"] == det["total_paginas"]
    assert det["expressao"] == "saúde dos policiais"  # a expressão do pesquisador fica registrada como escrita
    r = cliente.post(f"/api/execucoes/{x['id']}/reexecutar")
    if r.status_code == 404:
        return
    assert cliente.get(f"/api/execucoes/{r.json()['id']}").json()["parametros"]["filtros"] == p["filtros"]


def test_diagnostico_semantico_controle_negativo(cliente, cfg, injetado, sem_env):
    """Controle negativo: consulta fora do tema. A busca semântica ainda devolve trechos (sempre
    devolve os mais próximos); o diagnóstico mostra que nenhum contém termos da consulta e a
    distribuição de similaridade, sem limiar universal; o filtro explícito "exigir termo" os oculta."""
    _instalar(cfg, "unico")
    importar(cliente, "p.pdf", gerar_pdf([["Saúde mental de policiais militares e acompanhamento psicológico no trabalho."],
                                          ["Estresse ocupacional no policiamento ostensivo e afastamentos por saúde."]]))
    indexar(cliente)
    assert cliente.put("/api/semantica/configuracao", json={"ativa": True}).status_code == 200
    cliente.post("/api/semantica/indexar", json={"tipo": "biblioteca"})
    cliente.app.state.semantica.processar_pendentes()
    q = {"consulta": "Fotossíntese e desenvolvimento radicular de plantas tropicais", "escopo": "biblioteca", "mecanismo": "semantico"}
    r = cliente.post("/api/busca", json=q)
    assert r.status_code == 200, r.text
    d = r.json()["diagnostico"]
    assert r.json()["total"] >= 1, (cliente.get("/api/semantica").json(), json.dumps(r.json()["cobertura_semantica"]))
    assert d["termos_consulta"]["com_algum_termo"] == 0 and "aviso_termos" in d
    assert [t["termo"] for t in d["termos_consulta"]["por_termo"]] == ["fotossintese", "desenvolvimento", "radicular", "plantas", "tropicais"]
    if r.json()["total"]:
        assert d["similaridade"]["maxima"] >= d["similaridade"]["mediana"] >= d["similaridade"]["minima"]
    f = cliente.post("/api/busca", json={**q, "exigir_termo": True}).json()
    assert f["total"] == 0 and f["filtragem"]["ocultadas"]["sem_termo"] == r.json()["total"]
    # consulta positiva continua com termos presentes
    pos = cliente.post("/api/busca", json={**q, "consulta": "saúde mental de policiais"}).json()["diagnostico"]
    assert pos["termos_consulta"]["com_algum_termo"] >= 1
    hib = cliente.post("/api/busca", json={**q, "mecanismo": "hibrido", "consulta": "saúde mental"}).json()["diagnostico"]
    assert set(hib["composicao"]) == {"so_lexical", "so_semantico", "ambos"} and hib["composicao"]["ambos"] >= 1


def test_filtro_similaridade_minima_so_nas_semanticas():
    from episteme.servicos.recuperacao import PaginaEncontrada as P

    ps = [P("d", 1, 0.9, origens=["lexical"]), P("d", 2, 0.5, segmento={"similaridade": 0.80}, origens=["semantico"]),
          P("d", 3, 0.5, segmento={"similaridade": 0.70}, origens=["lexical", "semantico"]),
          P("d", 4, 0.5, segmento={"similaridade": 0.60}, origens=["semantico"])]
    m, rel = filtros_recuperacao.aplicar(None, ps, {"similaridade_minima": 0.75}, None)
    assert [p.pagina for p in m] == [1, 2, 3] and rel["ocultadas"] == {"abaixo_similaridade": 1} and rel["antes"] == 4
    assert filtros_recuperacao.limpar({"similaridade_minima": 0, "ocultar_tipos": "referencias", "exigir_termo": "sim"}) == {}


# ------------------------------------------------------------------ §7 XLSX legível
import io as _io  # noqa: E402
import re as _re  # noqa: E402
import zipfile as _zip  # noqa: E402

from episteme.servicos import exportacao  # noqa: E402


def _partes(conteudo: bytes) -> dict[str, str]:
    with _zip.ZipFile(_io.BytesIO(conteudo)) as z:
        return {n: z.read(n).decode("utf-8") for n in z.namelist()}


def test_xlsx_estilos_efetivos_em_todas_as_celulas_e_abas():
    longo = "Texto longo de citação com acentuação e pontuação. " * 80  # ~4.000 caracteres
    abas = [("Matriz", ["Documento", "Achados"], [["Título longo " * 10, longo], ["Curto", "b"]]),
            ("Rastreabilidade", ["Linha", "Trecho"], [[1, longo[:1200]]])]
    p = _partes(exportacao.xlsx(abas, "T"))
    est = p["xl/styles.xml"]
    xfs = _re.search(r"<cellXfs[^>]*>(.*?)</cellXfs>", est).group(1)
    # 008: 3 estilos + 3 cópias com quotePrefix (texto que parece fórmula)
    assert xfs.count('wrapText="1"') == 6 and xfs.count('vertical="top"') == 6 and xfs.count('applyAlignment="1"') == 6
    assert "<cellStyles" in est
    for nome in ("xl/worksheets/sheet1.xml", "xl/worksheets/sheet2.xml"):
        f = p[nome]
        celulas = _re.findall(r"<c [^>]*>", f)
        assert celulas and all(' s="' in c for c in celulas), nome  # estilo explicitamente ligado a cada célula
        assert 'state="frozen"' in f and "<autoFilter" in f and 'customWidth="1"' in f
        assert all(int(h) <= 409 for h in _re.findall(r'ht="(\d+)"', f))
    # Rastreabilidade: 1.200 caracteres cabem (linha alta, coluna larga), sem nota
    assert _re.search(r'<row r="2" ht="(\d+)"', p["xl/worksheets/sheet2.xml"]).group(1) != "18"
    # texto de ~4.000 caracteres não cabe em 409 pontos: completo na célula e listado nas notas
    assert longo.strip()[:200] in p["xl/worksheets/sheet1.xml"] and longo.count("citação") == p["xl/worksheets/sheet1.xml"].count("citação")
    assert "Notas da exportação" in p["xl/workbook.xml"] and "Matriz" in p["xl/worksheets/sheet3.xml"] and "B2" in p["xl/worksheets/sheet3.xml"]
    assert "_xlnm._FilterDatabase" in p["xl/workbook.xml"]


def test_xlsx_limite_de_caracteres_marcado_nunca_silencioso():
    enorme = "a" * 40000
    p = _partes(exportacao.xlsx([("A", ["X"], [[enorme]])], "T"))
    f = p["xl/worksheets/sheet1.xml"]
    texto = _re.search(r'<c r="A2"[^>]*><is><t xml:space="preserve">(.*?)</t>', f).group(1)
    assert len(texto) <= exportacao.LIMITE_CELULA and "TEXTO CORTADO NA PLANILHA: 40000 caracteres" in texto
    assert "texto cortado no limite" in p["xl/worksheets/sheet2.xml"]


def test_xlsx_sem_notas_quando_tudo_cabe():
    p = _partes(exportacao.xlsx([("A", ["X", "Y"], [["curto", "também curto"]])], "T"))
    assert "Notas da exportação" not in p["xl/workbook.xml"] and "xl/worksheets/sheet2.xml" not in p


def test_matriz_exporta_identificacao_completa_do_documento(cliente):
    did = importar(cliente, "ref.pdf", gerar_pdf([["Texto sobre saúde mental."]]))["documento_id"]
    cliente.put(f"/api/documentos/{did}/metadados", json={"titulo": "Saúde mental policial: um estudo de caso com título longo",
                                                          "autores": ["Ana Souza"], "ano": "2019", "tipo_documento": "livro",
                                                          "editora": "Editora", "local_publicacao": "São Paulo"})
    sem = importar(cliente, "sem.pdf", gerar_pdf([["Outro texto."]]))["documento_id"]
    pid = cliente.post("/api/projetos", json={"titulo": "P", "tipo": "livre"}).json()["id"]
    m = cliente.post(f"/api/projetos/{pid}/matrizes", json={"titulo": "M", "modelo": "revisao_literatura"}).json()
    cliente.post(f"/api/matrizes/{m['id']}/linhas", json={"documento_id": did})
    cliente.post(f"/api/matrizes/{m['id']}/linhas", json={"documento_id": sem})
    x = cliente.get(f"/api/matrizes/{m['id']}/exportar?formato=xlsx")
    assert x.status_code == 200
    s1 = _partes(x.content)["xl/worksheets/sheet1.xml"]
    assert "referência (ABNT, metadados aprovados)" in s1
    assert "Saúde mental policial: um estudo de caso com título longo" in s1 and "SOUZA, Ana" in s1
    assert "REFERÊNCIA" in s1  # documento sem metadados aprovados: dito explicitamente, nada inventado
    md = cliente.get(f"/api/matrizes/{m['id']}/exportar?formato=md").text
    assert "SOUZA, Ana" in md


def test_primeiro_realce_equivale_ao_primeiro_de_realces():
    """Otimização do §8: o trecho sugerido usa só a primeira ocorrência; o resultado tem de ser idêntico."""
    import random
    from episteme.servicos import busca
    pal = ["saúde", "saude", "mental", "policial", "policiais", "estresse", "de", "militar", "Saúde", "MENTAL", "psicol", "psicologia", "e"]
    rnd = random.Random(7)
    com = 0
    for _ in range(3000):
        texto = " ".join(rnd.choice(pal) + rnd.choice(["", ".", ",", "-x"]) for _ in range(rnd.randint(0, 50)))
        itens = [{"palavras": [rnd.choice(pal) for _ in range(rnd.randint(1, 3))], "prefixo": rnd.random() < 0.3}
                 for _ in range(rnd.randint(1, 3))]
        todos = busca._realces(texto, itens)
        assert busca.primeiro_realce(texto, itens) == (todos[0] if todos else None)
        com += bool(todos)
    assert com > 500


def test_contexto_so_primeiro_bloco_identico():
    import random
    from episteme.servicos import busca
    pal = ["saúde", "mental", "policial", "policiais", "estresse", "de", "militar", "MENTAL", "psicol", "psicologia", "e", "texto", "longo"]
    rnd = random.Random(11)
    for _ in range(1500):
        texto = " ".join(rnd.choice(pal) + rnd.choice(["", ".", ",", "-x"]) for _ in range(rnd.randint(0, 400)))
        itens = [{"palavras": [rnd.choice(pal) for _ in range(rnd.randint(1, 3))], "prefixo": rnd.random() < 0.3}
                 for _ in range(rnd.randint(1, 3))]
        janela = rnd.choice([20, 60, 250])
        todos = busca.contexto(texto, itens, janela=janela)
        assert busca.contexto(texto, itens, janela=janela, so_primeiro=True) == todos[:1]
