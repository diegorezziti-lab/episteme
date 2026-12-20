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
