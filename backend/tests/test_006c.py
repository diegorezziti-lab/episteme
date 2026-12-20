"""Testes da etapa 006-C da v0.4.0: escala (fim do limite de 2.000 páginas, escopos sem corte
silencioso) e busca semântica local opcional. Dados sintéticos; codificador determinístico de teste
(não é um modelo de linguagem: testa a mecânica, não a qualidade semântica)."""

from __future__ import annotations

import sqlite3

import pytest
from conftest import importar, indexar
from pdf_sintetico import gerar_pdf

from episteme.servicos import investigacao as inv
from episteme.servicos import semantica
from episteme.servicos.semantica import IndiceVetorial, fundir_rrf, segmentar


def _numpy():
    """Os testes da busca semântica precisam do extra opcional "semantica" (numpy); sem ele, são
    ignorados e os testes de escala continuam rodando."""
    pytest.importorskip("numpy")
    import codificador_teste

    return codificador_teste

DOC_A = [
    ["O estresse ocupacional de policiais militares e a saude mental no trabalho cotidiano das equipes de patrulha."],
    ["A produção do cuidado em saude mental inclui acolhimento e escuta qualificada dos trabalhadores da seguranca."],
    ["Coping e estrategias de enfrentamento diante de eventos criticos vividos por policiais em servico."],
]
DOC_B = [
    ["Police officers report occupational stress and mental health problems after critical incidents."],
    ["Care practices in institutional health programs for public safety workers are described."],
]
DOC_C = [["Receitas de bolo de cenoura com cobertura de chocolate e dicas de forno domestico para iniciantes."]]
DOC_D = [[]]  # página sem texto


@pytest.fixture
def base(cliente):
    ids = {}
    for nome, pags in (("A", DOC_A), ("B", DOC_B), ("C", DOC_C), ("D", DOC_D)):
        ids[nome] = importar(cliente, f"{nome}.pdf", gerar_pdf(pags))["documento_id"]
    indexar(cliente)
    ids["P"] = cliente.post("/api/projetos", json={"titulo": "Projeto", "tipo": "livre"}).json()["id"]
    for d in ("A", "B", "C", "D"):
        cliente.put(f"/api/projetos/{ids['P']}/documentos/{ids[d]}")
    return ids


@pytest.fixture
def sem(cliente, tmp_path, monkeypatch):
    """Busca semântica ativa com o codificador de teste e um 'modelo' instalado em pasta temporária."""
    ct = _numpy()
    pasta = ct.instalar_modelo_teste(tmp_path / "modelo-teste")
    monkeypatch.setenv("EPISTEME_MODELO_SEMANTICO", str(pasta))
    sv = cliente.app.state.semantica
    sv.fabrica = ct.CodificadorTeste
    sv._fabrica_injetada = True
    r = cliente.put("/api/semantica/configuracao", json={"ativa": True, "perfil": "economico"})
    assert r.status_code == 200, r.text
    return sv


def _inv(cliente, pid):
    return cliente.post(f"/api/projetos/{pid}/investigacoes", json={"titulo": "Investigação"}).json()


def _estrategia(cliente, iid, expressao, mecanismo="lexical", parametros=None):
    e = cliente.post(f"/api/investigacoes/{iid}/estrategias", json={"nome": "E", "expressao": expressao, "mecanismo": mecanismo,
                                                                    "parametros": parametros or {}, "escopo": {"base": "projeto"}})
    assert e.status_code == 201, e.text
    return e.json()


def _executar(cliente, eid):
    x = cliente.post(f"/api/estrategias/{eid}/executar")
    assert x.status_code == 201, x.text
    return x.json()


# ------------------------------------------------------------------ segmentação
def test_segmentacao_literal_com_ponte_entre_paginas_e_paginas_sem_texto():
    p1 = " ".join(f"palavra{i}" for i in range(200)) + " frase que continua"
    p2 = "na pagina seguinte. " + " ".join(f"termo{i}" for i in range(40)) + "."
    segs, sem_texto = segmentar([(1, p1), (2, p2), (3, "   "), (4, "curto demais")])
    assert sem_texto == [3, 4]
    textos = {1: p1, 2: p2}
    for sg in segs:
        assert semantica.texto_segmento(textos, sg.pag_ini, sg.ini, sg.pag_fim, sg.fim) == sg.texto  # recorte literal
    pontes = [sg for sg in segs if sg.pag_ini != sg.pag_fim]
    assert len(pontes) == 1 and pontes[0].pag_ini == 1 and pontes[0].pag_fim == 2
    assert "frase que continua\nna pagina seguinte." in pontes[0].texto
    dentro_p1 = [sg for sg in segs if sg.pag_ini == sg.pag_fim == 1]
    # 203 palavras sem pontuação: janelas de no máximo 160 palavras, com sobreposição, cobrindo tudo
    assert len(dentro_p1) == 2 and all(len(sg.texto.split()) <= 160 for sg in dentro_p1)
    assert dentro_p1[0].ini == 0 and dentro_p1[-1].fim == len(p1) and dentro_p1[1].ini < dentro_p1[0].fim
    assert [sg.ordem for sg in segs] == list(range(len(segs)))


def test_fusao_rrf_sem_duplicatas_e_reprodutivel():
    from episteme.servicos.recuperacao import PaginaEncontrada as P

    lex = [P("d1", 1, -3.0), P("d2", 5, -2.0), P("d3", 1, -1.0)]
    sem = [P("d2", 5, 0.9, trecho="x"), P("d4", 2, 0.8, trecho="y")]
    f = fundir_rrf(lex, sem)
    assert [(p.documento_id, p.pagina) for p in f] == [("d2", 5), ("d1", 1), ("d4", 2), ("d3", 1)]
    assert f[0].origens == ["lexical", "semantico"] and f[0].trecho == "x"
    assert f == fundir_rrf(lex, sem)


# ------------------------------------------------------------------ escala: fim do limite de 2.000 páginas
def test_execucao_guarda_todas_as_paginas_e_monta_as_de_fora_do_instantaneo(cliente, base, monkeypatch):
    monkeypatch.setattr(inv, "LIMITE_INSTANTANEO", 2)
    i = _inv(cliente, base["P"])
    e = _estrategia(cliente, i["id"], "saude OR health OR policiais OR police OR care")
    x = _executar(cliente, e["id"])
    assert x["truncada"] is False and x["resultados_guardados"] == 2 and x["total_paginas"] >= 4
    assert x["paginas_acessiveis"] == x["total_paginas"] and x["instantaneo_parcial"] is True
    tudo = cliente.get(f"/api/execucoes/{x['id']}/resultados?limite=100&agrupar=false").json()
    assert tudo["total"] == x["total_paginas"] and len(tudo["resultados"]) == x["total_paginas"]
    assert [r["instantaneo"] for r in tudo["resultados"][:2]] == [True, True]
    fora = tudo["resultados"][2:]
    assert all(r["instantaneo"] is False and r["id"] is None and r["texto_igual_ao_da_execucao"] is True for r in fora)
    assert all(r["trecho"] for r in fora)  # trecho montado com realce, do texto atual
    pag2 = cliente.get(f"/api/execucoes/{x['id']}/resultados?limite=2&deslocamento=2&agrupar=false").json()
    assert [(r["documento_id"], r["pagina"]) for r in pag2["resultados"]] == [(r["documento_id"], r["pagina"]) for r in fora[:2]]
    g = cliente.get(f"/api/execucoes/{x['id']}/resultados?agrupar=true&paginas_por_documento=1").json()
    assert sum(gr["paginas_encontradas"] for gr in g["grupos"]) == x["total_paginas"]
    assert any(gr["paginas_omitidas"] > 0 for gr in g["grupos"])

    # classificar e vincular uma página que está fora do instantâneo
    alvo = fora[0]
    c = cliente.put(f"/api/investigacoes/{i['id']}/classificacoes", json={
        "documento_id": alvo["documento_id"], "pagina": alvo["pagina"], "classe": "relevante", "execucao_id": x["id"]})
    assert c.status_code == 200, c.text
    area = cliente.get(f"/api/investigacoes/{i['id']}/area").json()
    sel = [r for r in area["selecionados"] if (r["documento_id"], r["pagina"]) == (alvo["documento_id"], alvo["pagina"])]
    # 006-D: a página selecionada fora do instantâneo tem o trecho preservado no momento da seleção, marcado como tal
    assert sel and sel[0]["instantaneo"] is False and sel[0]["preservado_apos_execucao"] is True and sel[0]["trecho"]
    assert sel[0]["texto_igual_ao_da_execucao"] is True and sel[0]["preservado_em"]
    f = cliente.post("/api/fichamentos", json={"projeto_id": base["P"], "modalidade": "citacoes", "titulo": "F"}).json()
    v = cliente.post(f"/api/investigacoes/{i['id']}/vinculos", json={"tipo": "fichamento", "registro_id": f["id"], "execucao_id": x["id"],
                                                                     "documento_id": alvo["documento_id"], "pagina": alvo["pagina"]})
    assert v.status_code == 201, v.text
    assert v.json()["execucao_id"] == x["id"] and v.json()["pagina"] == alvo["pagina"]
    ruim = cliente.post(f"/api/investigacoes/{i['id']}/vinculos", json={"tipo": "fichamento", "registro_id": f["id"], "execucao_id": x["id"],
                                                                        "documento_id": base["C"], "pagina": 1})
    assert ruim.status_code == 400  # página que a execução não encontrou

    # comparação usa o conjunto completo
    x2 = _executar(cliente, e["id"])
    cmp = cliente.get(f"/api/investigacoes/{i['id']}/comparar?a={x['id']}&b={x2['id']}").json()
    assert cmp["paginas"]["ambas"] == x["total_paginas"] and len(cmp["ambas"]) == x["total_paginas"]


def test_texto_alterado_depois_da_execucao_e_indicado(cliente, base, monkeypatch):
    monkeypatch.setattr(inv, "LIMITE_INSTANTANEO", 1)
    i = _inv(cliente, base["P"])
    x = _executar(cliente, _estrategia(cliente, i["id"], "saude OR health")["id"])
    from sqlalchemy import select
    from sqlalchemy.orm import Session

    from episteme.modelos import Pagina

    r0 = cliente.get(f"/api/execucoes/{x['id']}/resultados?agrupar=false").json()["resultados"]
    alvo = r0[1]
    with Session(cliente.app.state.engine) as s:  # o texto muda como mudaria por OCR ou reindexação (pelo ORM)
        pg = s.execute(select(Pagina).where(Pagina.documento_id == alvo["documento_id"], Pagina.numero == alvo["pagina"])).scalar_one()
        pg.texto = pg.texto + " (texto refeito)"
        s.commit()
    r = cliente.get(f"/api/execucoes/{x['id']}/resultados?agrupar=false").json()["resultados"]
    mudou = {(o["documento_id"], o["pagina"]): o for o in r[1:]}
    assert mudou[(alvo["documento_id"], alvo["pagina"])]["texto_igual_ao_da_execucao"] is False
    assert mudou[(alvo["documento_id"], alvo["pagina"])]["comparacao_texto"] == "página"
    # as demais páginas, inclusive do mesmo documento, continuam iguais (comparação página a página)
    assert all(o["texto_igual_ao_da_execucao"] is True for k, o in mudou.items() if k != (alvo["documento_id"], alvo["pagina"]))


def test_busca_com_mais_de_200_documentos_selecionados_nao_corta_em_silencio(cliente, base):
    ids = [f"inexistente-{i:04d}" for i in range(299)] + [base["B"]]
    r = cliente.post("/api/busca", json={"consulta": "police", "escopo": "documentos", "documentos": ids})
    assert r.status_code == 200, r.text
    assert r.json()["total"] >= 1  # antes: só os 200 primeiros eram considerados, e o B ficava de fora


# ------------------------------------------------------------------ busca semântica
def test_semantica_indisponivel_nao_simula_e_lexical_segue(cliente, base):
    i = _inv(cliente, base["P"])
    e = _estrategia(cliente, i["id"], "estresse de policiais", mecanismo="semantico")
    r = cliente.post(f"/api/estrategias/{e['id']}/executar")
    assert r.status_code == 400 and "indisponível" in r.json()["detalhe"] and "lexical continua" in r.json()["detalhe"]
    m = {x["nome"]: x for x in cliente.get("/api/investigacoes/modelos").json()["mecanismos"]}
    assert m["lexical"]["disponivel"] is True and m["semantico"]["disponivel"] is False and m["hibrido"]["disponivel"] is False
    assert cliente.put("/api/semantica/configuracao", json={"ativa": True}).status_code == 400  # sem modelo instalado
    assert _executar(cliente, _estrategia(cliente, i["id"], "police")["id"])["total_paginas"] >= 1


def test_indexacao_semantica_incremental_por_escopo_e_busca_rastreavel(cliente, base, sem):
    est = cliente.get("/api/semantica").json()
    assert est["disponivel"] is False and "nenhum documento" in est["motivo"]
    r = cliente.post("/api/semantica/indexar", json={"tipo": "documentos", "ids": [base["A"], base["D"]]})
    assert r.status_code == 200 and r.json()["enfileirados"] == 2
    assert sem.processar_pendentes() == 2
    est = cliente.get("/api/semantica").json()
    assert est["indice"]["documentos"] == {"concluido": 2} and est["disponivel"] is True
    ix = sem.indice()
    assert ix.con.execute("SELECT paginas_sem_texto, segmentos_total FROM documento WHERE documento_id = ?", (base["D"],)).fetchone() == (1, 0)
    n_seg = est["indice"]["segmentos_ativos"]
    # pedir de novo não reprocessa o que já está indexado
    cod_antes = sem.codificador().chamadas
    cliente.post("/api/semantica/indexar", json={"tipo": "projeto", "ids": [base["P"]]})
    sem.processar_pendentes()
    est = cliente.get("/api/semantica").json()
    assert est["indice"]["documentos"] == {"concluido": 4}
    assert est["indice"]["segmentos_ativos"] > n_seg
    assert sem.codificador().chamadas > cod_antes

    i = _inv(cliente, base["P"])
    e = _estrategia(cliente, i["id"], "stress among police officers", mecanismo="semantico", parametros={"k": 5})
    x = _executar(cliente, e["id"])
    assert x["mecanismo"] == "semantico"
    p = x["parametros"]
    assert p["modelo"] == "teste-deterministico" and p["k"] == 5 and p["segmentacao"]["versao"] == 1 and p["quantizacao"] == "int8"
    assert p["cobertura_semantica"]["documentos_indexados"] == 4 and "limite_operacional" in p
    res = cliente.get(f"/api/execucoes/{x['id']}/resultados?agrupar=false").json()["resultados"]
    assert res and len(res) <= 5
    docs = {r["documento_id"] for r in res}
    assert base["C"] not in [r["documento_id"] for r in res[:2]]  # receita de bolo não vem antes
    for r in res:
        assert -1.0 <= r["pontuacao"] <= 1.0
        txt = cliente.get(f"/api/documentos/{r['documento_id']}/paginas/{r['pagina']}").json()["texto"]
        trecho = "".join(s["texto"] for s in r["trecho"])
        assert trecho and trecho in txt  # trecho LITERAL da página
    assert base["A"] in docs or base["B"] in docs
    # o registro é imutável e reproduzível: reexecutar dá a mesma ordem
    x2 = cliente.post(f"/api/execucoes/{x['id']}/reexecutar").json()
    res2 = cliente.get(f"/api/execucoes/{x2['id']}/resultados?agrupar=false").json()["resultados"]
    assert [(r["documento_id"], r["pagina"]) for r in res2] == [(r["documento_id"], r["pagina"]) for r in res]

    h = _estrategia(cliente, i["id"], "(estresse OR stress) AND (policiais OR police)", mecanismo="hibrido")
    xh = _executar(cliente, h["id"])
    assert xh["parametros"]["fusao"]["metodo"] == "RRF" and xh["parametros"]["consulta_semantica"] == "estresse stress policiais police"
    rh = cliente.get(f"/api/execucoes/{xh['id']}/resultados?agrupar=false").json()["resultados"]
    chaves = [(r["documento_id"], r["pagina"]) for r in rh]
    assert len(chaves) == len(set(chaves))  # sem duplicatas
    md = cliente.get(f"/api/investigacoes/{i['id']}/exportar?formato=md")
    assert md.status_code == 200 and "teste-deterministico" in md.text and "fusão RRF" in md.text  # modelo e método registrados


def test_trecho_com_texto_alterado_nao_e_mostrado(cliente, base, sem):
    cliente.post("/api/semantica/indexar", json={"tipo": "biblioteca"})
    sem.processar_pendentes()
    with cliente.app.state.engine.begin() as c:
        c.exec_driver_sql("UPDATE pagina SET texto = 'texto trocado depois da indexacao semantica' WHERE documento_id = ?", (base["B"],))
    from sqlalchemy.orm import Session

    with Session(cliente.app.state.engine) as s:
        pags, cob = sem.buscar(s, "police stress", [base["A"], base["B"]], 50)
    assert base["B"] not in {p.documento_id for p in pags}
    assert cob["trechos_divergentes_ignorados"] >= 1


def test_pausar_cancelar_retomar_e_recuperar_interrupcao(cliente, base, sem):
    cliente.post("/api/semantica/indexar", json={"tipo": "biblioteca"})
    cliente.post("/api/semantica/pausar")
    assert sem.processar_proximo() is False and cliente.get("/api/semantica").json()["pausado"] is True
    cliente.post("/api/semantica/retomar")
    assert sem.processar_proximo() is True
    c = cliente.post("/api/semantica/cancelar").json()
    assert c["removidos_da_fila"] == 3 and sem.processar_pendentes() == 0
    assert c["indice"]["documentos"] == {"concluido": 1}  # o que já foi indexado permanece

    # interrupção no meio da gravação: o arquivo de vetores ficou menor que os metadados
    cliente.post("/api/semantica/indexar", json={"tipo": "biblioteca"})
    sem.processar_pendentes()
    ix = sem.indice()
    total = ix.linhas_arquivo()
    with open(ix.arq_vetores, "r+b") as f:
        f.truncate((total - 1) * ix.dimensao)
    sem.parar()  # "fecha o programa"
    sem2 = semantica.ServicoSemantico(sem.cfg, sem.engine, fabrica_codificador=_numpy().CodificadorTeste)  # "abre de novo"
    ix2 = sem2.indice()  # reabre e confere
    assert ix2.con.execute("SELECT COUNT(*) FROM fila").fetchone()[0] == 1
    assert sem2.processar_pendentes() == 1
    assert ix2.estatisticas()["documentos"] == {"concluido": 4}
    assert ix2.estatisticas()["segmentos_ativos"] == total


def test_indice_de_outro_modelo_e_recusado(tmp_path):
    _numpy()
    IndiceVetorial(tmp_path / "ix", "modelo-a", 64, "r1").fechar()
    with pytest.raises(Exception, match="outro modelo"):
        IndiceVetorial(tmp_path / "ix", "modelo-a", 128, "r1")


def test_perfis_controlam_parametros_reais_e_descarregar(cliente, base, sem):
    assert sem.perfil()["lote"] == 8 and sem.perfil()["threads"] == 2
    cliente.post("/api/semantica/indexar", json={"tipo": "biblioteca"})
    sem.processar_pendentes()
    assert sem.modelo_carregado()
    r = cliente.put("/api/semantica/configuracao", json={"perfil": "alto"}).json()
    assert r["configuracao"]["perfil"] == "alto" and r["modelo_carregado"] is False  # recarrega com mais núcleos
    sem.codificador()
    assert sem._cod.threads == semantica.PERFIS["alto"]["threads"]
    assert cliente.post("/api/semantica/descarregar").json()["modelo_carregado"] is False


def test_desativar_bloqueia_semantica_mas_nao_a_lexical_nem_os_dados(cliente, base, sem):
    cliente.post("/api/semantica/indexar", json={"tipo": "biblioteca"})
    sem.processar_pendentes()
    i = _inv(cliente, base["P"])
    xs = _executar(cliente, _estrategia(cliente, i["id"], "cuidado em saude", mecanismo="semantico")["id"])
    cliente.put("/api/semantica/configuracao", json={"ativa": False})
    e = _estrategia(cliente, i["id"], "cuidado", mecanismo="semantico")
    assert cliente.post(f"/api/estrategias/{e['id']}/executar").status_code == 400
    assert cliente.get(f"/api/execucoes/{xs['id']}/resultados").status_code == 200  # histórico intacto
    assert _executar(cliente, _estrategia(cliente, i["id"], "cuidado")["id"])["total_paginas"] >= 1
    # reconstruir apaga só o índice semântico
    cliente.put("/api/semantica/configuracao", json={"ativa": True})
    assert cliente.post("/api/semantica/reconstruir").json()["indice"]["segmentos_ativos"] == 0
    assert cliente.get(f"/api/execucoes/{xs['id']}/resultados").status_code == 200


def test_migracao_0007_ida_e_volta(cfg):
    from alembic import command

    from episteme.banco import _alembic_cfg, criar_engine, migrar, revisao_atual

    command.downgrade(_alembic_cfg(cfg.banco), "0006")
    con = sqlite3.connect(cfg.banco)
    cols = {r[1] for r in con.execute("PRAGMA table_info(execucao_busca)")}
    con.close()
    assert "paginas_compactadas" not in cols
    migrar(cfg.banco)
    eng = criar_engine(cfg.banco)
    assert revisao_atual(eng) == "0008"
    eng.dispose()
    con = sqlite3.connect(cfg.banco)
    assert {"mecanismo", "parametros"} <= {r[1] for r in con.execute("PRAGMA table_info(estrategia_busca)")}
    assert "execucao_id" in {r[1] for r in con.execute("PRAGMA table_info(classificacao_resultado)")}
    con.close()


def test_estado_consultado_enquanto_a_thread_indexa(cliente, base, sem):
    """A conexão do índice é compartilhada entre a thread de indexação e as requisições."""
    import time

    sem.iniciar()
    try:
        cliente.post("/api/semantica/indexar", json={"tipo": "biblioteca"})
        fim = time.monotonic() + 20
        while time.monotonic() < fim:
            r = cliente.get("/api/semantica")
            assert r.status_code == 200, r.text
            if r.json()["indice"]["fila"] == 0 and not r.json()["atual"]:
                break
        assert cliente.get("/api/semantica").json()["indice"]["documentos"] == {"concluido": 4}
    finally:
        sem.parar()


def test_instalador_confere_sha256_e_recusa_arquivo_diferente(tmp_path, monkeypatch):
    import hashlib

    from episteme import instalar_modelo

    origem = tmp_path / "origem"
    origem.mkdir()
    (origem / "model.onnx").write_bytes(b"modelo")
    (origem / "tokenizer.json").write_bytes(b"{}")

    def arq(nome, dados):
        return {"origem": nome, "bytes": len(dados), "sha256": hashlib.sha256(dados).hexdigest()}

    cat = {"teste": {"nome": "t", "repositorio": "x/y", "revisao": "a" * 40, "licenca": "MIT", "dimensao": 4, "max_tokens": 8,
                     "arquivos": {"model.onnx": arq("model.onnx", b"modelo"), "tokenizer.json": arq("tokenizer.json", b"{}")}}}
    monkeypatch.setattr(instalar_modelo, "CATALOGO", cat)
    final = instalar_modelo.instalar("teste", origem, confirmar=False, raiz=tmp_path / "home")
    man = semantica.ler_manifesto(final)
    assert man["id"] == "teste" and man["revisao"] == "a" * 40 and man["arquivos"]["model.onnx"]["destino"] == "model.onnx"
    (origem / "model.onnx").write_bytes(b"adulterado")
    with pytest.raises(SystemExit, match="SHA-256"):
        instalar_modelo.instalar("teste", origem, confirmar=False, raiz=tmp_path / "home2")
    assert not (tmp_path / "home2" / "modelos" / "teste").exists()
