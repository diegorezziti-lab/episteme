"""Testes da etapa 006-D (consolidação da v0.4.0): independência da IA, processo auxiliar do modelo,
autoverificação, histórico além das 2.000 páginas, busca semântica na tela Busca e pendências.

Dados sintéticos. Os testes que precisam do extra "semantica" (numpy) são ignorados sem ele; os de
independência da IA rodam sempre (e foram executados também num ambiente sem o extra e sem rede)."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest
from conftest import importar, indexar
from pdf_sintetico import gerar_pdf

from episteme.servicos import semantica

TESTES = Path(__file__).resolve().parent
BACKEND = TESTES.parent

DOC = [["O estresse ocupacional de policiais militares e a saude mental no trabalho das equipes."],
       ["Coping e estrategias de enfrentamento diante de eventos criticos vividos por policiais."]]


def _ct():
    pytest.importorskip("numpy")
    import codificador_teste

    return codificador_teste


@pytest.fixture
def base(cliente):
    did = importar(cliente, "a.pdf", gerar_pdf(DOC))["documento_id"]
    indexar(cliente)
    pid = cliente.post("/api/projetos", json={"titulo": "Projeto", "tipo": "livre"}).json()["id"]
    cliente.put(f"/api/projetos/{pid}/documentos/{did}")
    return {"did": did, "pid": pid}


# ------------------------------------------------------------------ §2 independência da IA
def test_programa_inicia_sem_nenhuma_biblioteca_opcional(tmp_path):
    """Processo novo com numpy, onnxruntime e tokenizers BLOQUEADOS: cria o aplicativo, migra, busca."""
    codigo = f"""
import sys
for m in ("numpy", "onnxruntime", "tokenizers", "huggingface_hub"):
    sys.modules[m] = None  # qualquer import desses módulos falha
sys.path.insert(0, {str(TESTES)!r})
from fastapi.testclient import TestClient
from episteme.aplicacao import criar_app
from episteme.banco import migrar
from episteme.config import carregar
from pdf_sintetico import gerar_pdf
cfg = carregar(__import__('pathlib').Path({str(tmp_path / 'home')!r})); cfg.garantir_pastas(); migrar(cfg.banco)
app = criar_app(cfg, "t" * 24, encerrar=lambda: None, abrir_externo=lambda p: None, indexacao_automatica=False)
c = TestClient(app, base_url="http://127.0.0.1:8765"); c.cookies.set("episteme_sessao", "t" * 24); c.headers.update({{"X-Episteme": "1"}})
with c:
    r = c.post("/api/documentos/importar", files=[("arquivos", ("a.pdf", gerar_pdf([["policial e estresse no trabalho"]]), "application/pdf"))])
    did = r.json()["resultados"][0]["documento_id"]
    app.state.indexador.processar_pendentes()
    s = c.get("/api/semantica").json()
    b = c.post("/api/busca", json={{"consulta": "policial"}}).json()
    m = c.get("/api/investigacoes/modelos").json()
    print("RESULTADO", s["disponivel"], s["dependencias"], s["motivo_dependencias"], b["total"],
          sorted((x["nome"], x["disponivel"]) for x in m["mecanismos"]))
    assert "numpy" not in [k for k, v in sys.modules.items() if v is not None]
"""
    r = subprocess.run([sys.executable, "-c", codigo], capture_output=True, text=True, cwd=BACKEND, timeout=180,
                       env={**os.environ, "EPISTEME_HOME": str(tmp_path / "home")})
    assert r.returncode == 0, r.stderr[-3000:]
    linha = next(x for x in r.stdout.splitlines() if x.startswith("RESULTADO"))
    assert "False False dependências opcionais não instaladas (numpy) 1" in linha
    assert "('lexical', True)" in linha and "('semantico', False)" in linha and "('hibrido', False)" in linha


def test_sem_extra_a_semantica_explica_e_o_resto_funciona(cliente, base, monkeypatch):
    monkeypatch.setattr(semantica, "dependencias", lambda: (False, "dependências opcionais não instaladas (numpy)"))
    e = cliente.get("/api/semantica").json()
    assert e["disponivel"] is False and e["dependencias"] is False
    r = cliente.put("/api/semantica/configuracao", json={"ativa": True})
    assert r.status_code >= 400 and "Não é possível ativar" in r.json()["detalhe"]
    # busca simples lexical, nas três formas
    for corpo in ({"consulta": "policiais"}, {"consulta": "estresse AND policiais"}, {"consulta": '"saude mental"'}):
        assert cliente.post("/api/busca", json=corpo).json()["total"] >= 1
    # busca semântica pedida explicitamente na tela Busca: erro compreensível, sem quebrar nada
    r = cliente.post("/api/busca", json={"consulta": "policiais", "mecanismo": "semantico"})
    assert r.status_code == 409 and "indisponível" in r.json()["detalhe"]
    # investigação lexical executa; estratégia semântica é recusada com o motivo
    iid = cliente.post(f"/api/projetos/{base['pid']}/investigacoes", json={"titulo": "I"}).json()["id"]
    lex = cliente.post(f"/api/investigacoes/{iid}/estrategias", json={"nome": "L", "expressao": "policiais"}).json()
    assert cliente.post(f"/api/estrategias/{lex['id']}/executar").status_code == 201
    se = cliente.post(f"/api/investigacoes/{iid}/estrategias", json={"nome": "S", "expressao": "policiais", "mecanismo": "semantico"}).json()
    r = cliente.post(f"/api/estrategias/{se['id']}/executar")
    assert r.status_code >= 400 and "indisponível" in r.json()["detalhe"]


# ------------------------------------------------------------------ §3/§4 processo auxiliar e autoverificação
def _processo(ct, tmp_path, monkeypatch):
    monkeypatch.setenv("PYTHONPATH", os.pathsep.join([str(TESTES), os.environ.get("PYTHONPATH", "")]))
    pasta = ct.instalar_modelo_teste(tmp_path / "modelo")
    return pasta, lambda p, th: semantica.CodificadorProcesso(p, th, classe="codificador_teste:CodificadorTeste")


def test_processo_auxiliar_codifica_igual_e_encerra(tmp_path, monkeypatch):
    ct = _ct()
    pasta, fab = _processo(ct, tmp_path, monkeypatch)
    cod = fab(pasta, 1)
    try:
        textos = ["policiais e estresse", "coping and care"]
        import numpy as np

        assert np.allclose(cod.codificar(textos, "passagem"), ct.CodificadorTeste().codificar(textos, "passagem"))
        assert cod.autoverificacao == {"executada": False, "motivo": "modelo sem vetores de referência"}
        pid = cod.pid
    finally:
        cod.encerrar()
    assert cod._proc.poll() is not None and pid > 0


def test_falha_do_processo_do_modelo_nao_derruba_e_nao_marca_documentos(cliente, base, tmp_path, monkeypatch):
    ct = _ct()
    pasta, fab = _processo(ct, tmp_path, monkeypatch)
    monkeypatch.setenv("EPISTEME_MODELO_SEMANTICO", str(pasta))
    sv = cliente.app.state.semantica
    sv.fabrica = fab
    sv._fabrica_injetada = True
    assert cliente.put("/api/semantica/configuracao", json={"ativa": True}).status_code == 200
    assert cliente.post("/api/semantica/indexar", json={"tipo": "biblioteca"}).status_code == 200
    sv.processar_pendentes()
    assert cliente.get("/api/semantica").json()["indice"]["segmentos_ativos"] > 0
    # um processo que morre entre consultas é recriado na próxima
    sv._cod._proc.kill()
    sv._cod._proc.wait(5)
    assert cliente.post("/api/busca", json={"consulta": "policiais", "mecanismo": "semantico"}).status_code == 200
    # o modelo derruba o próprio processo ao codificar (simula instrução não suportada ou falta de memória)
    sv.descarregar()
    sv.fabrica = lambda p, th: semantica.CodificadorProcesso(p, th, classe="codificador_teste:CodificadorQueCai")
    r = cliente.post("/api/busca", json={"consulta": "policiais", "mecanismo": "semantico"})
    assert r.status_code == 409 and "encerrado inesperadamente (código 3)" in r.json()["detalhe"]
    e = cliente.get("/api/semantica").json()
    assert e["disponivel"] is False and "encerrado inesperadamente" in e["falha_modelo"]
    assert cliente.post("/api/busca", json={"consulta": "policiais"}).json()["total"] >= 1  # lexical intacta
    # durante a indexação, a falha do modelo não marca o documento com erro: ele volta para a fila
    cliente.post("/api/semantica/retomar")
    importar(cliente, "b.pdf", gerar_pdf([["Outro documento sobre policiais e estresse no trabalho."]]))
    indexar(cliente)
    cliente.post("/api/semantica/indexar", json={"tipo": "biblioteca"})
    sv.processar_pendentes()
    e = cliente.get("/api/semantica").json()
    assert e["falha_modelo"] and e["indice"]["documentos"].get("erro", 0) == 0 and e["indice"]["fila"] >= 1
    # nova tentativa explícita (retomar) com um modelo que funciona: a semântica volta
    sv.descarregar()
    sv.fabrica = fab
    assert cliente.post("/api/semantica/retomar").status_code == 200
    sv.processar_pendentes()
    assert cliente.get("/api/semantica").json()["indice"]["fila"] == 0
    assert cliente.post("/api/busca", json={"consulta": "policiais", "mecanismo": "semantico"}).status_code == 200
    sv.descarregar()
    assert sv._cod is None


def test_falha_ao_carregar_o_modelo_vira_mensagem(cliente, base, tmp_path, monkeypatch):
    _ct()
    pasta = tmp_path / "modelo-quebrado"
    pasta.mkdir()
    (pasta / "episteme-modelo.json").write_text(json.dumps({
        "id": "quebrado", "repositorio": "x/y", "revisao": "1", "dimensao": 8, "max_tokens": 16,
        "arquivos": {"model.onnx": {"destino": "model.onnx"}, "tokenizer.json": {"destino": "tokenizer.json"}}}), encoding="utf-8")
    (pasta / "model.onnx").write_bytes(b"isto nao e um modelo")
    (pasta / "tokenizer.json").write_text("{}", encoding="utf-8")
    monkeypatch.setenv("EPISTEME_MODELO_SEMANTICO", str(pasta))
    sv = cliente.app.state.semantica
    monkeypatch.setattr(semantica, "modelos_instalados", lambda cfg: [{"id": "quebrado"}])
    pytest.importorskip("onnxruntime")
    assert cliente.put("/api/semantica/configuracao", json={"ativa": True}).status_code == 200
    cliente.post("/api/semantica/indexar", json={"tipo": "biblioteca"})
    sv.processar_pendentes()
    e = cliente.get("/api/semantica").json()
    assert e["falha_modelo"] and "não pôde ser carregado" in e["falha_modelo"]
    assert e["indice"]["documentos"].get("erro", 0) == 0  # documentos não foram marcados com erro
    assert cliente.post("/api/busca", json={"consulta": "policiais"}).json()["total"] >= 1


def test_autoverificacao_reprovada_bloqueia_indexacao(cliente, base, tmp_path, monkeypatch):
    ct = _ct()
    pasta = ct.instalar_modelo_teste(tmp_path / "modelo")
    ref = json.loads(semantica.ARQUIVO_REFERENCIA.read_text(encoding="utf-8"))
    # referência "errada" para o codificador de teste: vetores constantes, distantes dos produzidos
    ref["referencias"] = {"teste/local@" + "0" * 40: [[1.0] + [0.0] * 63 for _ in ref["sondas"]]}
    arq = tmp_path / "ref.json"
    arq.write_text(json.dumps(ref), encoding="utf-8")
    monkeypatch.setattr(semantica, "ARQUIVO_REFERENCIA", arq)

    class ComManifesto(ct.CodificadorTeste):
        manifesto = {"repositorio": "teste/local", "revisao": "0" * 40}

        def __init__(self, p=None, t=1):
            super().__init__(p, t)
            self.autoverificacao = semantica.autoverificar(self)

    monkeypatch.setenv("EPISTEME_MODELO_SEMANTICO", str(pasta))
    sv = cliente.app.state.semantica
    sv.fabrica = ComManifesto
    sv._fabrica_injetada = True
    cliente.put("/api/semantica/configuracao", json={"ativa": True})
    cliente.post("/api/semantica/indexar", json={"tipo": "biblioteca"})
    sv.processar_pendentes()
    e = cliente.get("/api/semantica").json()
    assert "divergentes da referência" in e["falha_modelo"] and e["autoverificacao"]["aprovada"] is False
    assert e["indice"]["segmentos_ativos"] == 0 and e["indice"]["fila"] == 1  # nada indexado, nada perdido


def test_referencias_cobrem_os_modelos_do_catalogo():
    ref = json.loads(semantica.ARQUIVO_REFERENCIA.read_text(encoding="utf-8"))
    for m in semantica.CATALOGO.values():
        vs = ref["referencias"][f"{m['repositorio']}@{m['revisao']}"]
        assert len(vs) == len(ref["sondas"]) and all(len(v) == m["dimensao"] for v in vs)
    assert 0.9 < ref["limiar_cosseno_minimo"] < 1


def test_descarregar_por_inatividade_encerra_o_processo(tmp_path, monkeypatch, cliente):
    ct = _ct()
    pasta, fab = _processo(ct, tmp_path, monkeypatch)
    monkeypatch.setenv("EPISTEME_MODELO_SEMANTICO", str(pasta))
    sv = cliente.app.state.semantica
    sv.fabrica = fab
    sv._fabrica_injetada = True
    cliente.put("/api/semantica/configuracao", json={"ativa": True, "descarregar_minutos": 1})
    cod = sv.codificador()
    proc = cod._proc
    sv._ultimo_uso = time.monotonic() - 120
    sv._talvez_descarregar()
    assert sv._cod is None and proc.wait(5) is not None


# ------------------------------------------------------------------ §5 histórico além do instantâneo
@pytest.fixture
def sem(cliente, tmp_path, monkeypatch):
    ct = _ct()
    pasta = ct.instalar_modelo_teste(tmp_path / "modelo-teste")
    monkeypatch.setenv("EPISTEME_MODELO_SEMANTICO", str(pasta))
    sv = cliente.app.state.semantica
    sv.fabrica = ct.CodificadorTeste
    sv._fabrica_injetada = True
    assert cliente.put("/api/semantica/configuracao", json={"ativa": True}).status_code == 200
    return sv


@pytest.fixture
def varios(cliente):
    paginas_a = [[f"Pagina {i}: estresse de policiais militares e saude mental no trabalho de patrulha numero {i}."] for i in range(1, 9)]
    paginas_b = [["Police officers report stress and mental health problems after critical incidents."],
                 ["Care practices and coping among police officers in institutional programs."]]
    a = importar(cliente, "a.pdf", gerar_pdf(paginas_a))["documento_id"]
    b = importar(cliente, "b.pdf", gerar_pdf(paginas_b))["documento_id"]
    indexar(cliente)
    pid = cliente.post("/api/projetos", json={"titulo": "P", "tipo": "livre"}).json()["id"]
    for d in (a, b):
        cliente.put(f"/api/projetos/{pid}/documentos/{d}")
    return {"A": a, "B": b, "P": pid}


def test_hibrida_alem_do_instantaneo_preserva_mecanismos_e_trecho_semantico(cliente, varios, sem, monkeypatch):
    from episteme.servicos import investigacao as inv

    cliente.post("/api/semantica/indexar", json={"tipo": "biblioteca"})
    sem.processar_pendentes()
    monkeypatch.setattr(inv, "LIMITE_INSTANTANEO", 1)
    iid = cliente.post(f"/api/projetos/{varios['P']}/investigacoes", json={"titulo": "I"}).json()["id"]
    e = cliente.post(f"/api/investigacoes/{iid}/estrategias", json={
        "nome": "H", "expressao": "estresse OR stress", "mecanismo": "hibrido", "escopo": {"base": "projeto"},
        "parametros": {"consulta_semantica": "policiais estresse saude"}}).json()
    x = cliente.post(f"/api/estrategias/{e['id']}/executar").json()
    res = cliente.get(f"/api/execucoes/{x['id']}/resultados?agrupar=false&limite=100").json()["resultados"]
    assert res[0]["instantaneo"] is True and len(res) == x["total_paginas"] > 3
    fora = res[1:]
    assert all(o["instantaneo"] is False and o["trecho_recuperado_agora"] is True and o["comparacao_texto"] == "página" for o in fora)
    assert all(o["posicao_na_execucao"] == n for n, o in enumerate(res, start=1) if not o["instantaneo"])
    origens = {tuple(o["recuperacao"]["origens"]) for o in fora}
    assert ("lexical", "semantico") in origens or ("semantico",) in origens  # mecanismos preservados além do instantâneo
    com_seg = [o for o in fora if o["recuperacao"]["segmento"]]
    assert com_seg and all(o["trecho"][0]["texto"] and o["recuperacao"]["segmento"]["similaridade"] is not None for o in com_seg)
    # o trecho semântico refeito é literal: recorte do texto atual da página
    with cliente.app.state.engine.connect() as c:
        o = com_seg[0]
        texto = c.exec_driver_sql("SELECT texto FROM pagina WHERE documento_id = ? AND numero = ?", (o["documento_id"], o["pagina"])).scalar()
    sg = o["recuperacao"]["segmento"]
    if sg["pagina_fim"] == o["pagina"]:
        assert o["trecho"][0]["texto"] == texto[sg["inicio"]:sg["fim_na_pagina_final"]]

    # selecionar uma página fora do instantâneo preserva o trecho nesse momento, marcado como tal
    alvo = com_seg[0]
    c = cliente.put(f"/api/investigacoes/{iid}/classificacoes", json={
        "documento_id": alvo["documento_id"], "pagina": alvo["pagina"], "classe": "relevante", "execucao_id": x["id"]})
    assert c.status_code == 200
    depois = {(o["documento_id"], o["pagina"]): o for o in
              cliente.get(f"/api/execucoes/{x['id']}/resultados?agrupar=false&limite=100").json()["resultados"]}
    p = depois[(alvo["documento_id"], alvo["pagina"])]
    assert p["preservado_apos_execucao"] is True and p["instantaneo"] is False and p["id"]
    assert p["trecho"] == alvo["trecho"] and p["recuperacao"]["origens"] == alvo["recuperacao"]["origens"]
    assert p["posicao_na_execucao"] == alvo["posicao_na_execucao"]
    # a execução continua com o mesmo conjunto e a mesma ordem (nada substituído)
    assert [(o["documento_id"], o["pagina"]) for o in depois.values()] == [(o["documento_id"], o["pagina"]) for o in res]
    # exportação diferencia trecho preservado depois
    md = cliente.get(f"/api/investigacoes/{iid}/exportar?formato=md").text
    assert "preservado em" in md


def test_lista_compacta_versao_1_continua_legivel():
    import struct
    import zlib

    from episteme.servicos import recuperacao
    from episteme.servicos.recuperacao import PaginaEncontrada as P

    v1 = zlib.compress(struct.pack("<IIf", 0, 3, -1.5) + struct.pack("<IIf", 1, 7, float("nan")))
    assert recuperacao.descompactar(v1, ["d1", "d2"]) == [("d1", 3, -1.5), ("d2", 7, None)]
    assert recuperacao.descompactar_detalhes(v1, ["d1", "d2"]) == {}
    blob, docs = recuperacao.compactar([P("d1", 3, -1.5, pagina_id=10, origens=["lexical"]),
                                        P("d2", 7, 0.9, pagina_id=11, origens=["lexical", "semantico"],
                                          segmento={"inicio": 5, "fim": 40, "pagina_fim": 8, "fim_na_pagina_final": 12, "similaridade": 0.81})],
                                       {10: "00ff00ff00ff00ff", 11: "abcdefabcdefabcd"})
    assert recuperacao.descompactar(blob, docs)[0] == ("d1", 3, -1.5)
    det = recuperacao.descompactar_detalhes(blob, docs)
    assert det[("d1", 3)] == {"posicao": 1, "origens": ["lexical"], "segmento": None, "impressao_pagina": "00ff00ff00ff00ff"}
    assert det[("d2", 7)]["segmento"] == {"inicio": 5, "fim_na_pagina_final": 12, "pagina_fim": 8, "similaridade": 0.81}
    assert det[("d2", 7)]["origens"] == ["lexical", "semantico"]


def test_migracao_0008_calcula_impressoes_e_volta(cfg, cliente, varios):
    import sqlite3

    from alembic import command

    from episteme.banco import _alembic_cfg, migrar
    from episteme.modelos import impressao_texto

    cliente.close()
    cliente.app.state.engine.dispose()
    command.downgrade(_alembic_cfg(cfg.banco), "0007")
    con = sqlite3.connect(cfg.banco)
    assert "impressao" not in {r[1] for r in con.execute("PRAGMA table_info(pagina)")}
    n = con.execute("SELECT COUNT(*) FROM pagina").fetchone()[0]
    con.close()
    migrar(cfg.banco)
    con = sqlite3.connect(cfg.banco)
    linhas = con.execute("SELECT texto, impressao FROM pagina").fetchall()
    fts = con.execute("SELECT COUNT(*) FROM pagina_fts WHERE pagina_fts MATCH 'policiais'").fetchone()[0]
    con.close()
    assert len(linhas) == n == 10 and all(h == impressao_texto(t) for t, h in linhas)
    assert fts >= 8  # índice de texto intacto


# ------------------------------------------------------------------ §6 busca semântica na tela Busca
def test_busca_rapida_semantica_e_hibrida(cliente, varios, sem):
    # sem indexação semântica: indisponível com motivo, lexical normal
    r = cliente.post("/api/busca", json={"consulta": "policiais", "mecanismo": "semantico"})
    assert r.status_code == 409 and "nenhum documento indexado" in r.json()["detalhe"]
    cliente.post("/api/semantica/indexar", json={"tipo": "biblioteca"})
    sem.processar_pendentes()
    lex = cliente.post("/api/busca", json={"consulta": "policiais"}).json()
    assert "mecanismo" not in lex or lex.get("mecanismo") in (None, "lexical")  # padrão inalterado
    s = cliente.post("/api/busca", json={"consulta": "police officers stress", "mecanismo": "semantico", "k": 5}).json()
    assert s["mecanismo"] == "semantico" and s["parametros"]["k"] == 5 and s["parametros"]["modelo"] == "teste-deterministico"
    assert "não representa confiabilidade científica" in s["aviso"] and s["cobertura_semantica"]["documentos_indexados"] == 2
    assert 1 <= s["total"] <= 5 and all(o["trecho_semantico"] and o["similaridade"] is not None for o in s["resultados"])
    assert all(o["origens"] == ["semantico"] for o in s["resultados"])
    # escopo de projeto e de documentos selecionados; agrupamento e paginação
    sd = cliente.post("/api/busca", json={"consulta": "police", "mecanismo": "semantico", "escopo": "documentos",
                                          "documentos": [varios["B"]]}).json()
    assert {o["documento_id"] for o in sd["resultados"]} == {varios["B"]}
    sp = cliente.post("/api/busca", json={"consulta": "policiais", "mecanismo": "semantico", "escopo": "projeto",
                                          "projeto_id": varios["P"], "agrupar": True, "limite": 1}).json()
    assert sp["agrupado"] and len(sp["grupos"]) == 1 and sp["total_documentos"] == 2
    h = cliente.post("/api/busca", json={"consulta": "estresse OR stress", "mecanismo": "hibrido", "limite": 3}).json()
    chaves = [(o["documento_id"], o["pagina"]) for o in h["resultados"]]
    assert len(chaves) == len(set(chaves)) and h["parametros"]["fusao"]["metodo"] == "RRF"
    assert all(o["origens"] for o in h["resultados"]) and all(o["trecho"] for o in h["resultados"])
    h2 = cliente.post("/api/busca", json={"consulta": "estresse OR stress", "mecanismo": "hibrido", "limite": 3, "deslocamento": 3}).json()
    assert not set(chaves) & {(o["documento_id"], o["pagina"]) for o in h2["resultados"]}
    assert cliente.post("/api/busca", json={"consulta": "x", "mecanismo": "outro"}).status_code == 422


# ------------------------------------------------------------------ §7 vínculos a partir de resultados da investigação
def _resultado_inv(cliente, varios, expressao="officers"):
    iid = cliente.post(f"/api/projetos/{varios['P']}/investigacoes", json={"titulo": "I"}).json()["id"]
    e = cliente.post(f"/api/investigacoes/{iid}/estrategias", json={"nome": "E", "expressao": expressao}).json()
    x = cliente.post(f"/api/estrategias/{e['id']}/executar").json()
    rs = cliente.get(f"/api/execucoes/{x['id']}/resultados").json()
    r = next(r for r in (rs["resultados"] if isinstance(rs, dict) else rs) if r["documento_id"] == varios["B"] and r["pagina"] == 1)
    return iid, x, r


def test_resultado_da_investigacao_vira_fonte_de_celula_com_rastreabilidade(cliente, varios):
    iid, x, r = _resultado_inv(cliente, varios)
    m = cliente.post(f"/api/projetos/{varios['P']}/matrizes", json={"titulo": "M", "modelo": "caracterizacao_estudos"}).json()
    m = cliente.post(f"/api/matrizes/{m['id']}/linhas", json={"documento_id": varios["B"]}).json()
    lid, col = m["linhas"][0]["id"], m["colunas"][-1]["id"]
    literal = "Police officers report stress"
    m = cliente.post(f"/api/matrizes/linhas/{lid}/celulas/{col}/fontes",
                     json={"fonte": {"documento_id": varios["B"], "pagina": 1, "trecho": literal}}).json()
    cel = m["linhas"][0]["celulas"][col]
    fo = cel["fontes"][0]
    assert fo["documento_id"] == varios["B"] and fo["pagina"] == 1 and fo["trecho"] == literal
    assert fo["verificacao"].startswith("localizada")
    v = cliente.post(f"/api/investigacoes/{iid}/vinculos", json={"tipo": "celula", "registro_id": cel["id"], "resultado_id": r["id"]})
    assert v.status_code == 201
    v = v.json()
    assert v["execucao_id"] == x["id"] and (v["documento_id"], v["pagina"]) == (varios["B"], 1)
    assert v["registro"]["matriz_id"] == m["id"] and v["registro"]["coluna_id"] == col
    # trecho adulterado na célula continua bloqueado, mesmo vindo de um resultado
    m = cliente.post(f"/api/matrizes/linhas/{lid}/celulas/{col}/fontes",
                     json={"fonte": {"documento_id": varios["B"], "pagina": 1, "trecho": "Police officers never report stress"}}).json()
    adult = next(f for f in m["linhas"][0]["celulas"][col]["fontes"] if "never" in f["trecho"])
    assert adult["verificacao"] == "nao_localizada", adult


def test_resultado_vira_definicao_preservando_natureza_documental_e_autoral(cliente, varios):
    iid, x, r = _resultado_inv(cliente, varios)
    c = cliente.post(f"/api/projetos/{varios['P']}/conceitos", json={"nome": "Estresse policial"}).json()
    fonte = {"documento_id": varios["B"], "pagina": 1, "trecho": "report stress and mental health problems"}
    c = cliente.post(f"/api/conceitos/{c['id']}/definicoes", json={"natureza": "citacao_direta", "texto": fonte["trecho"], "fonte": fonte}).json()
    c = cliente.post(f"/api/conceitos/{c['id']}/definicoes", json={"natureza": "parafrase", "texto": "Os policiais relatam estresse.",
                                                                   "fonte": {**fonte, "trecho": ""}}).json()
    c = cliente.post(f"/api/conceitos/{c['id']}/definicoes", json={"natureza": "autoral", "texto": "Minha leitura do conjunto."}).json()
    d = {x["natureza"]: x for x in c["definicoes"]}
    assert d["citacao_direta"]["integridade"]["estado"] == "valida"
    assert d["parafrase"]["integridade"]["estado"] == "nao_se_aplica" and d["parafrase"]["fonte"]["pagina"] == 1
    assert d["autoral"]["fonte"] is None
    for nat in ("citacao_direta", "parafrase", "autoral"):
        v = cliente.post(f"/api/investigacoes/{iid}/vinculos", json={"tipo": "definicao", "registro_id": d[nat]["id"], "resultado_id": r["id"]}).json()
        assert v["registro"]["natureza"] == nat and v["resultado_id"] == r["id"]
    # editar a natureza documental para autoral e de volta não perde a fonte nem os vínculos
    c = cliente.put(f"/api/definicoes/{d['parafrase']['id']}", json={"natureza": "sintese"}).json()
    sint = next(x for x in c["definicoes"] if x["id"] == d["parafrase"]["id"])
    assert sint["natureza"] == "sintese" and sint["fonte"]["pagina"] == 1
    area = cliente.get(f"/api/investigacoes/{iid}/area").json()["vinculos"]
    assert {v["registro"]["natureza"] for v in area["conceitos"] if v["tipo"] == "definicao"} == {"citacao_direta", "sintese", "autoral"}


def test_restaurar_estrategia_cria_nova_versao_sem_apagar_historico(cliente, varios):
    iid = cliente.post(f"/api/projetos/{varios['P']}/investigacoes", json={"titulo": "I"}).json()["id"]
    e = cliente.post(f"/api/investigacoes/{iid}/estrategias", json={"nome": "Original", "expressao": "officers"}).json()
    x1 = cliente.post(f"/api/estrategias/{e['id']}/executar").json()
    cliente.put(f"/api/estrategias/{e['id']}", json={"nome": "Revista", "expressao": "policiais AND estresse"})
    v = cliente.get(f"/api/estrategias/{e['id']}/versoes").json()
    assert v["versao_atual"] == 2 and v["versoes"][0]["dados"]["expressao"] == "officers"
    r = cliente.post(f"/api/estrategias/{e['id']}/restaurar?versao=1")
    assert r.status_code == 200
    r = r.json()
    assert r["versao"] == 3 and r["expressao"] == "officers" and r["nome"] == "Original"
    v = cliente.get(f"/api/estrategias/{e['id']}/versoes").json()
    assert [x["versao"] for x in v["versoes"]] == [2, 1] and v["versoes"][0]["dados"]["expressao"] == "policiais AND estresse"
    assert "restauração da versão 1" in v["versoes"][0]["motivo"]
    assert cliente.get(f"/api/execucoes/{x1['id']}").json()["expressao"] == "officers"  # execução antiga intacta
    assert cliente.post(f"/api/estrategias/{e['id']}/restaurar?versao=9").status_code == 404


# ------------------------------------------------------------------ §7 citação curta/longa (NBR 10520:2023)
def test_formato_da_citacao_faixa_limitrofe_e_decisao_do_pesquisador(cliente):
    from episteme.servicos import abnt

    assert abnt.formato_citacao("x" * 150, None)["longa"] is False and not abnt.formato_citacao("x" * 150, None)["limitrofe"]
    assert abnt.formato_citacao("x" * 400, None)["longa"] is True
    lim = abnt.formato_citacao("x" * 260, None)
    assert lim["limitrofe"] and lim["criterio"] != "pesquisador"
    assert abnt.formato_citacao("x" * 260, "curta")["longa"] is False and abnt.formato_citacao("x" * 400, "curta")["longa"] is False
    # fonte com trecho limítrofe: aviso, escolha versionada, conferência preservada
    frase = ("Os policiais militares relatam estresse ocupacional persistente, associado a jornadas longas, a eventos criticos "
             "frequentes e a escassez de apoio institucional, o que compromete a saude mental das equipes ao longo da carreira toda.")
    assert 201 <= len(frase) <= 319
    did = importar(cliente, "c.pdf", gerar_pdf([[frase]]))["documento_id"]
    indexar(cliente)
    pid = cliente.post("/api/projetos", json={"titulo": "P", "tipo": "livre"}).json()["id"]
    f = cliente.post("/api/fichamentos", json={"projeto_id": pid, "modalidade": "conteudo", "documento_id": did, "trechos": [
        {"tipo": "citacao_direta", "fonte": {"documento_id": did, "pagina": 1, "trecho": frase}}]}).json()
    fid = f["trechos"][0]["fonte"]["id"]
    fo = cliente.get(f"/api/fontes/{fid}").json()
    assert fo["formato"]["limitrofe"] and fo["formato_citacao"] is None
    cit = cliente.get(f"/api/fontes/{fid}/citacao").json()
    assert any("limítrofe" in a or "confirmar" in a for a in cit["avisos"])
    v0 = cliente.get(f"/api/fontes/{fid}/versoes").json()["versao_atual"]
    integ0 = cliente.get(f"/api/fichamentos/{f['id']}").json()["trechos"][0]["integridade"]["estado"]
    fo = cliente.put(f"/api/fontes/{fid}", json={"formato_citacao": "longa"}).json()
    assert fo["formato_citacao"] == "longa" and fo["formato"]["longa"] and fo["formato"]["criterio"] == "pesquisador"
    assert cliente.get(f"/api/fontes/{fid}/versoes").json()["versao_atual"] == v0 + 1
    assert cliente.get(f"/api/fichamentos/{f['id']}").json()["trechos"][0]["integridade"]["estado"] == integ0
    cit = cliente.get(f"/api/fontes/{fid}/citacao").json()
    assert not any("limítrofe" in a for a in cit["avisos"])
    fo = cliente.put(f"/api/fontes/{fid}", json={"formato_citacao": ""}).json()
    assert fo["formato_citacao"] is None and fo["formato"]["limitrofe"]


# ------------------------------------------------------------------ §7 estrutura das exportações DOCX/XLSX/MD
def _validar_ooxml(conteudo: bytes) -> dict[str, str]:
    """Pacote OOXML coerente: todo XML bem-formado, todo alvo de relação existe, tipos de conteúdo cobrem as partes,
    e (DOCX) todo estilo de parágrafo usado está definido."""
    import io
    import posixpath
    import re
    import zipfile
    from xml.etree import ElementTree as ET

    with zipfile.ZipFile(io.BytesIO(conteudo)) as z:
        assert z.testzip() is None
        partes = {n: z.read(n).decode("utf-8") for n in z.namelist()}
    for nome, xml in partes.items():
        if nome.endswith((".xml", ".rels")):
            ET.fromstring(xml.encode("utf-8"))
    ct = partes["[Content_Types].xml"]
    padroes = set(re.findall(r'Extension="([^"]+)"', ct))
    explicitos = set(re.findall(r'PartName="/([^"]+)"', ct))
    for nome in partes:
        assert nome in explicitos or nome.rsplit(".", 1)[-1] in padroes, f"sem tipo de conteúdo: {nome}"
    for nome, xml in partes.items():
        if nome.endswith(".rels"):
            base = posixpath.dirname(posixpath.dirname(nome))
            for alvo in re.findall(r'Target="([^"]+)"', xml):
                caminho = alvo.lstrip("/") if alvo.startswith("/") else posixpath.normpath(posixpath.join(base, alvo))
                assert caminho in partes, f"{nome} aponta para parte inexistente {caminho}"
    if "word/document.xml" in partes:
        usados = set(re.findall(r'<w:pStyle w:val="([^"]+)"', partes["word/document.xml"]))
        definidos = set(re.findall(r'w:styleId="([^"]+)"', partes["word/styles.xml"]))
        assert usados <= definidos, usados - definidos
    return partes


def test_exportacoes_docx_xlsx_md_estruturalmente_validas(cliente, varios):
    iid, x, r = _resultado_inv(cliente, varios)
    cliente.put(f"/api/investigacoes/{iid}/classificacoes", json={"documento_id": varios["B"], "pagina": 1, "classe": "relevante",
                                                                 "justificativa": "Trata do tema <central> & atual."})
    f = cliente.post("/api/fichamentos", json={"projeto_id": varios["P"], "modalidade": "conteudo", "documento_id": varios["B"], "trechos": [
        {"tipo": "citacao_direta", "fonte": {"documento_id": varios["B"], "pagina": 1, "trecho": "Police officers report stress"}},
        {"tipo": "interpretacao", "texto": "Leitura do pesquisador: \"aspas\", <sinais> & acentuação."}]}).json()
    m = cliente.post(f"/api/projetos/{varios['P']}/matrizes", json={"titulo": "Matriz: estudos/2026", "modelo": "caracterizacao_estudos"}).json()
    cliente.post(f"/api/matrizes/{m['id']}/linhas", json={"documento_id": varios["B"]})
    c = cliente.post(f"/api/projetos/{varios['P']}/conceitos", json={"nome": "Estresse"}).json()
    cliente.post(f"/api/conceitos/{c['id']}/definicoes", json={"natureza": "autoral", "texto": "Definição minha."})
    a = cliente.post(f"/api/projetos/{varios['P']}/argumentos", json={"enunciado": "O estresse é frequente."}).json()
    cliente.post(f"/api/argumentos/{a['id']}/evidencias", json={"relacao": "favoravel",
                 "fonte": {"documento_id": varios["B"], "pagina": 1, "trecho": "report stress"}})
    urls = {
        "fichamento": f"/api/fichamentos/{f['id']}/exportar",
        "fichamentos": f"/api/projetos/{varios['P']}/fichamentos/exportar",
        "investigacao": f"/api/investigacoes/{iid}/exportar",
        "conceitos": f"/api/projetos/{varios['P']}/conceitos/exportar",
        "argumentos": f"/api/projetos/{varios['P']}/argumentos/exportar",
    }
    for nome, url in urls.items():
        d = cliente.get(url + "?formato=docx&modo=rascunho")
        assert d.status_code == 200, (nome, d.text[:300])
        assert d.headers["content-type"].startswith("application/vnd.openxmlformats-officedocument.wordprocessingml")
        assert "attachment" in d.headers.get("content-disposition", "")
        partes = _validar_ooxml(d.content)
        assert "<w:pStyle w:val=\"Title\"/>" in partes["word/document.xml"], nome
        md = cliente.get(url + "?formato=md&modo=rascunho")
        assert md.status_code == 200 and md.text.lstrip().startswith("# "), (nome, md.text[:120])
        assert "\x00" not in md.text and "<sinais>" not in md.text  # caracteres especiais não viram marcação
    for modo in ("rascunho", "final"):
        xl = cliente.get(f"/api/matrizes/{m['id']}/exportar?formato=xlsx&modo={modo}")
        assert xl.status_code == 200
        partes = _validar_ooxml(xl.content)
        abas = [n for n in partes if n.startswith("xl/worksheets/sheet")]
        assert len(abas) >= 2 and "Matriz" in partes["xl/workbook.xml"]
    assert cliente.get(f"/api/matrizes/{m['id']}/exportar?formato=md").text.lstrip().startswith("# ")


# ------------------------------------------------------------------ §7 OCR de página digitalizada girada (Tesseract real)
def _digitalizado_girado(linhas: list[str], dpi: int = 200) -> bytes:
    """Página digitalizada de cabeça para baixo (imagem girada 180°), como livros escaneados invertidos. Sem camada
    de texto. Observado no Tesseract 5.3.4 com segmentação automática: texto a 90° ainda é lido, mas a 180° e a
    270° sai ilegível (confiança ~40–48) sem a rotação de visualização."""
    import pypdfium2 as pdfium
    from corpus_sintetico import _fluxo_coluna, _pdf

    fonte = _pdf([_fluxo_coluna(linhas, 60, 780, 14, 20)])
    pdf = pdfium.PdfDocument(fonte)
    try:
        pg = pdf[0]
        bmp = pg.render(scale=dpi / 72, grayscale=True, rotation=180)
        w, h, st, buf = bmp.width, bmp.height, bmp.stride, bytes(bmp.buffer)
        px = b"".join(buf[r * st: r * st + w] for r in range(h))
        bmp.close()
        pg.close()
    finally:
        pdf.close()
    return _pdf([b"q 595 0 0 842 0 0 cm /Im1 Do Q"], [(w, h, px)])


def test_ocr_de_pagina_girada_usa_a_rotacao_de_visualizacao(cliente, cfg):
    import hashlib

    from episteme.servicos import ocr

    ocr._cache.clear()
    diag = ocr.diagnosticar(renovar=True)
    if not (diag.disponivel and "por" in diag.idiomas):
        pytest.skip("Tesseract com idioma por não instalado neste ambiente")
    conteudo = _digitalizado_girado(["A saude mental dos policiais militares depende de apoio",
                                     "institucional continuo e de acompanhamento psicologico."])
    did = importar(cliente, "deitado.pdf", conteudo)["documento_id"]
    indexar(cliente)
    sha = cliente.get(f"/api/documentos/{did}").json()["sha256"]
    caminho = next(p for p in cfg.raiz.rglob("*.pdf") if hashlib.sha256(p.read_bytes()).hexdigest() == sha)
    # controle: sem girar, o OCR não reconhece o texto invertido
    sem_girar = ocr.reconhecer(diag.caminho, ocr.renderizar_pgm(caminho, 1, rotacao=0), "por")
    assert "mental" not in sem_girar.texto.lower()
    # o pesquisador gira a visualização (o PDF não muda) e pede OCR considerando a rotação
    cliente.put(f"/api/documentos/{did}/leitura", json={"pagina": 1, "zoom": "largura", "rotacao": 180})
    t = cliente.post(f"/api/documentos/{did}/ocr", json={"modo": "sem_texto", "idioma": "por", "considerar_rotacao": True}).json()
    assert t["total"] == 1
    cliente.app.state.tarefas.processar_pendentes()
    texto = cliente.get(f"/api/documentos/{did}/ocr/1").json()["texto"].lower()
    assert "saude mental dos policiais" in texto
    info = cliente.get(f"/api/documentos/{did}/ocr").json()["paginas"][0]
    assert info["parametros"].get("rotacao") == 180
    assert cliente.get(f"/api/documentos/{did}").json()["sha256"] == sha
    assert hashlib.sha256(caminho.read_bytes()).hexdigest() == sha  # original preservado
    assert cliente.post("/api/busca", json={"consulta": "policiais"}).json()["total"] == 1
