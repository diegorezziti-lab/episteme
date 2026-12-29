"""Testes da v0.4.3 (PROMPT 008). Dados sintéticos."""

from __future__ import annotations

import io
import re
import zipfile

from conftest import importar, indexar
from pdf_sintetico import gerar_pdf
from sqlalchemy import update
from sqlalchemy.orm import Session

from episteme.modelos import ExecucaoBusca
from episteme.servicos import registro_execucao as regx


def _proj_inv(cliente):
    pid = cliente.post("/api/projetos", json={"titulo": "P008", "tipo": "livre"}).json()["id"]
    iid = cliente.post(f"/api/projetos/{pid}/investigacoes", json={"titulo": "Inv 008"}).json()["id"]
    return pid, iid


def _estrategia(cliente, iid, expr, nome, parametros=None):
    corpo = {"nome": nome, "expressao": expr, "escopo": {"base": "biblioteca"}}
    if parametros:
        corpo["parametros"] = parametros
    return cliente.post(f"/api/investigacoes/{iid}/estrategias", json=corpo).json()


def _md(cliente, iid) -> str:
    r = cliente.get(f"/api/investigacoes/{iid}/exportar?formato=md")
    assert r.status_code == 200
    return r.text


def _docx_texto(cliente, iid) -> str:
    r = cliente.get(f"/api/investigacoes/{iid}/exportar?formato=docx")
    assert r.status_code == 200
    xml = zipfile.ZipFile(io.BytesIO(r.content)).read("word/document.xml").decode()
    return xml


def _corpus(cliente):
    importar(cliente, "a.pdf", gerar_pdf([["saúde mental dos policiais e estresse"], ["policiais bombeiros"], ["REFERÊNCIAS\nSILVA, A. Título. 2020.\nSOUZA, B. Outro. 2019."]]))
    importar(cliente, "b.pdf", gerar_pdf([["estresse ocupacional de policiais"]]))
    indexar(cliente)


# ------------------------------------------------------------------ §4 P0: exportação do histórico de execuções
def test_exportacao_usa_registro_da_execucao_e_nao_a_estrategia_atual(cliente):
    _corpus(cliente)
    _, iid = _proj_inv(cliente)
    e = _estrategia(cliente, iid, "policiais", "Ampla", {"filtros": {"ignorar_funcionais": True, "ocultar_tipos": ["referencias"]}})
    x1 = cliente.post(f"/api/estrategias/{e['id']}/executar").json()
    # a estratégia muda DEPOIS da execução: o histórico deve continuar mostrando o que foi executado
    cliente.put(f"/api/estrategias/{e['id']}", json={"expressao": "estresse", "motivo": "teste"})
    x2 = cliente.post(f"/api/estrategias/{e['id']}/executar").json()
    md = _md(cliente, iid)
    hist = md[md.index("### Histórico de execuções"):]
    assert "Execução 1: Ampla (versão 1)" in hist and "Execução 2: Ampla (versão 2)" in hist
    bloco1 = hist[hist.index("Execução 1:"):hist.index("Execução 2:")]
    assert "**Expressão original do pesquisador:** policiais" in bloco1
    assert "estresse" not in bloco1.split("#### Resultados")[0].split("#### Consulta")[1].split("#### Escopo")[0]
    assert x1["id"] in bloco1 and x2["id"] not in bloco1
    # opções registradas, inclusive as desligadas e as que não se aplicam ao mecanismo
    assert "**Ignorar palavras funcionais:**" in bloco1
    assert "**Ocultar tipos de página:** prováveis listas de referências" in bloco1
    assert "**Exigir termo da consulta nas páginas só semânticas:** não se aplica a este mecanismo" in bloco1
    assert "**Páginas antes das opções:**" in bloco1 and "**Páginas depois das opções:**" in bloco1
    assert "**Expressão interna \\(FTS5\\):**" in bloco1 or "**Expressão interna (FTS5):**" in bloco1
    assert "**Assinatura do corpus:** " + x1["corpus"]["assinatura"] in bloco1
    assert "**Versão do Episteme:**" in bloco1 and "**Revisão do esquema do banco:**" in bloco1
    assert "UTC" in bloco1  # fuso horário explícito
    assert "não certificam relevância" in hist
    # tabela-resumo antes dos detalhes
    assert hist.index("| Nº | Data | Estratégia") < hist.index("Execução 1:")
    # o DOCX usa a mesma representação (tabela real do Word)
    xml = _docx_texto(cliente, iid)
    assert "<w:tbl>" in xml and "Expressão original do pesquisador" in xml and x1["id"] in xml
    assert "Ocultar tipos de página" in xml


def test_execucao_legada_mostra_nao_registrado_sem_inferir(cliente):
    _corpus(cliente)
    _, iid = _proj_inv(cliente)
    e = _estrategia(cliente, iid, "policiais", "Legada")
    x = cliente.post(f"/api/estrategias/{e['id']}/executar").json()
    # simula um registro gravado por versão antiga: sem opções, sem corpus de cobertura, sem esquema
    with Session(cliente.app.state.engine) as s:
        s.execute(update(ExecucaoBusca).where(ExecucaoBusca.id == x["id"]).values(
            parametros={}, versao_episteme="0.4.0", revisao_esquema=None, cobertura={}, corpus={}))
        s.commit()
    md = _md(cliente, iid)
    bloco = md[md.index("Execução 1:"):]
    assert "**Opções de recuperação:** opções de recuperação não existiam na versão 0.4.0" in bloco
    assert f"**Revisão do esquema do banco:** {regx.NAO_REGISTRADO}" in bloco
    assert f"**Assinatura do corpus:** {regx.NAO_REGISTRADO}" in bloco
    assert f"**Cobertura textual:** {regx.NAO_REGISTRADO}" in bloco
    assert "gravado pela versão 0.4.0" in bloco
    # versão 0.4.1/0.4.2 sem "filtros" significa "nenhuma opção ativa" (era só gravado quando ativo)
    with Session(cliente.app.state.engine) as s:
        s.execute(update(ExecucaoBusca).where(ExecucaoBusca.id == x["id"]).values(versao_episteme="0.4.2"))
        s.commit()
    bloco = _md(cliente, iid)
    assert "só gravava opções ativas; nenhuma estava ativa" in bloco
    assert "**Ocultar tipos de página:** desligado" in bloco


def test_registro_novo_grava_opcoes_desligadas_e_consulta_lexical(cliente):
    _corpus(cliente)
    _, iid = _proj_inv(cliente)
    e = _estrategia(cliente, iid, "os policiais", "Sem opções")
    x = cliente.post(f"/api/estrategias/{e['id']}/executar").json()
    p = x["parametros"]
    assert p["registro"] == regx.REGISTRO_VERSAO and p["filtros"] == {} and p["consulta_lexical"] == "os policiais"
    assert p["filtragem"]["antes"] == p["filtragem"]["depois"] == x["total_paginas"]
    e2 = _estrategia(cliente, iid, "os policiais", "Com funcionais", {"filtros": {"ignorar_funcionais": True}})
    x2 = cliente.post(f"/api/estrategias/{e2['id']}/executar").json()
    assert x2["parametros"]["consulta_lexical"] == "policiais"
    # API devolve o mesmo registro legível usado na exportação
    secoes = {s["titulo"]: {c["rotulo"]: c["valor"] for c in s["campos"]} for s in x2["registro"]}
    assert secoes["Consulta"]["Consulta lexical efetivamente executada"] == "policiais"
    assert secoes["Opções de recuperação"]["Ignorar palavras funcionais"].startswith("ligada; ignoradas: os")


def test_comparador_diferencas_rotuladas_e_agrupadas(cliente):
    _corpus(cliente)
    _, iid = _proj_inv(cliente)
    a = _estrategia(cliente, iid, "policiais", "A")
    b = _estrategia(cliente, iid, "policiais", "B", {"filtros": {"ocultar_tipos": ["referencias", "pre_textual"]}})
    xa = cliente.post(f"/api/estrategias/{a['id']}/executar").json()
    xb = cliente.post(f"/api/estrategias/{b['id']}/executar").json()
    c = cliente.get(f"/api/investigacoes/{iid}/comparar", params={"a": xa["id"], "b": xb["id"], "listas": "false"}).json()
    d = {x["campo"]: x for x in c["diferencas"]}
    assert d["Ocultar tipos de página"]["a"] == "desligado"
    assert d["Ocultar tipos de página"]["b"] == "prováveis listas de referências; prováveis páginas pré-textuais"
    assert d["Ocultar tipos de página"]["tipo"] == "configuracao"
    # nenhuma chave interna aparece como rótulo
    assert not any(re.search(r"[a-z]_[a-z]", x["campo"]) for x in c["diferencas"])
    # mudança de corpus aparece separada da configuração
    importar(cliente, "c.pdf", gerar_pdf([["policiais militares"]]))
    indexar(cliente)
    xc = cliente.post(f"/api/estrategias/{a['id']}/executar").json()
    c2 = cliente.get(f"/api/investigacoes/{iid}/comparar", params={"a": xa["id"], "b": xc["id"], "listas": "false"}).json()
    tipos = {x["campo"]: x["tipo"] for x in c2["diferencas"]}
    assert tipos["Assinatura do corpus"] == "corpus" and tipos["Documentos no escopo"] == "corpus"
    assert all(t != "configuracao" for t in tipos.values())


# ------------------------------------------------------------------ §4 P0: matriz XLSX/MD
def _matriz_exemplo(cliente):
    did = importar(cliente, "m.pdf", gerar_pdf([["O estresse ocupacional afeta a saude mental dos policiais militares."],
                                                ["Segunda pagina com outro trecho literal de apoio."]]))["documento_id"]
    indexar(cliente)
    pid = cliente.post("/api/projetos", json={"titulo": "PM", "tipo": "livre"}).json()["id"]
    m = cliente.post(f"/api/projetos/{pid}/matrizes", json={"titulo": "Matriz 008", "modelo": "livre"}).json()
    m = cliente.post(f"/api/matrizes/{m['id']}/linhas", json={"documento_id": did}).json()
    lid = m["linhas"][0]["id"]
    url = f"/api/matrizes/linhas/{lid}/celulas/observacao"
    cliente.put(url, json={"valor": "=HYPERLINK(\"http://x\",\"clique\")", "natureza": "documental"})
    f1 = cliente.post(f"{url}/fontes", json={"fonte": {"documento_id": did, "pagina": 1, "trecho": "afeta a saude mental dos policiais"}}).json()
    f2 = cliente.post(f"{url}/fontes", json={"fonte": {"documento_id": did, "pagina": 2, "trecho": "outro trecho literal"}}).json()
    return m, did, f1, f2


def _xlsx(conteudo: bytes) -> dict[str, str]:
    with zipfile.ZipFile(io.BytesIO(conteudo)) as z:
        return {n: z.read(n).decode() for n in z.namelist() if n.endswith(".xml")}


def test_matriz_estados_de_verificacao_papel_da_celula_e_varias_fontes(cliente):
    m, did, f1, f2 = _matriz_exemplo(cliente)
    fid2 = next(fo["id"] for c in [cliente.get(f"/api/matrizes/{m['id']}").json()["linhas"][0]["celulas"]["observacao"]]
                for fo in c["fontes"] if fo["pagina"] == 2)
    r = cliente.put(f"/api/fontes/{fid2}/conferencia", json={"conferida": True, "resultado": "confere"})
    assert r.status_code == 200, r.text
    md = cliente.get(f"/api/matrizes/{m['id']}/exportar?formato=md").text
    rastreio = md[md.index("Rastreabilidade por célula"):]
    assert "Verificada automaticamente (localização literal)" in rastreio
    assert "Conferida no original pelo pesquisador" in rastreio
    assert "1 de 2" in rastreio and "2 de 2" in rastreio
    assert "Camada de texto do PDF" in rastreio and "camada\\_texto" not in rastreio and "camada_texto" not in rastreio
    assert "Conteúdo documental (exige fonte)" in rastreio
    x = _xlsx(cliente.get(f"/api/matrizes/{m['id']}/exportar?formato=xlsx").content)
    folha = x["xl/worksheets/sheet2.xml"]
    assert "Estado de verificação" in folha and "Papel da célula" in folha


def test_matriz_celula_identificadora_e_pendente(cliente):
    did = importar(cliente, "n.pdf", gerar_pdf([["texto qualquer de apoio"]]))["documento_id"]
    indexar(cliente)
    pid = cliente.post("/api/projetos", json={"titulo": "PN", "tipo": "livre"}).json()["id"]
    m = cliente.post(f"/api/projetos/{pid}/matrizes", json={"titulo": "N", "modelo": "livre"}).json()
    m = cliente.post(f"/api/matrizes/{m['id']}/linhas", json={"documento_id": did}).json()
    lid = m["linhas"][0]["id"]
    cliente.put(f"/api/matrizes/linhas/{lid}/celulas/documento", json={"valor": did})
    cliente.put(f"/api/matrizes/linhas/{lid}/celulas/observacao", json={"valor": "afirmação sem fonte", "natureza": "documental"})
    md = cliente.get(f"/api/matrizes/{m['id']}/exportar?formato=md").text
    rastreio = md[md.index("Rastreabilidade por célula"):]
    linha_doc = next(ln for ln in rastreio.splitlines() if "Identifica o documento da linha" in ln)
    assert "SEM SUPORTE" not in linha_doc and "não exige fonte" in linha_doc
    linha_obs = next(ln for ln in rastreio.splitlines() if "afirmação" in ln or "Conteúdo documental" in ln)
    assert "SEM SUPORTE DOCUMENTAL" in linha_obs
    # fonte com trecho que não está no documento: pendente e bloqueia a exportação final
    cliente.post(f"/api/matrizes/linhas/{lid}/celulas/observacao/fontes",
                 json={"fonte": {"documento_id": did, "pagina": 1, "trecho": "frase inexistente no texto"}})
    assert cliente.get(f"/api/matrizes/{m['id']}/exportar?formato=md").status_code == 409
    md = cliente.get(f"/api/matrizes/{m['id']}/exportar?formato=md&modo=rascunho").text
    assert "Verificação pendente — conferência automática: não localizada" in md


def test_xlsx_texto_que_parece_formula_continua_texto(cliente):
    m, *_ = _matriz_exemplo(cliente)
    x = _xlsx(cliente.get(f"/api/matrizes/{m['id']}/exportar?formato=xlsx").content)
    folha = x["xl/worksheets/sheet1.xml"]
    assert "<f>" not in folha and "<f " not in folha  # nenhuma fórmula gravada
    cel = re.search(r'<c r="[A-Z]+\d+" s="(\d+)" t="inlineStr"><is><t xml:space="preserve">=HYPERLINK', folha)
    assert cel and int(cel.group(1)) >= 3  # estilo com quotePrefix
    assert 'quotePrefix="1"' in x["xl/styles.xml"]
    from episteme.servicos import exportacao
    b = exportacao.xlsx([("T", ["A"], [["=1+1"], ["+SOMA(A1)"], ["-2+3"], ["@x"], ["normal"], [5]])])
    f = _xlsx(b)["xl/worksheets/sheet1.xml"]
    assert f.count('t="inlineStr"') == 6 and "<v>5</v>" in f and "<f>" not in f


# ------------------------------------------------------------------ §5.4: diagnóstico de palavras funcionais e operadores
def test_palavras_funcionais_situacoes_distintas():
    from episteme.servicos import palavras_funcionais as pf

    r = pf.remover('"saúde mental dos policiais"')
    assert r["situacao"] == "preservadas_sintaxe" and not r["aplicado"]
    assert r["preservadas"] == [{"palavra": "dos", "motivo": "dentro de frase entre aspas"}]
    assert "nenhuma palavra funcional" not in r["motivo"]
    r = pf.remover('"saúde mental" AND policiais NOT bombeiros')
    assert r["situacao"] == "nenhuma" and r["consulta"] == '"saúde mental" AND policiais NOT bombeiros'
    r = pf.remover('policiais AND saúde OR "estresse do trabalho"')
    assert r["situacao"] == "preservadas_sintaxe" and {"palavra": "do", "motivo": "dentro de frase entre aspas"} in r["preservadas"]
    r = pf.remover("saúde mental dos policiais")
    assert r["situacao"] == "removidas" and r["ignoradas"] == ["dos"] and r["consulta"] == "saúde mental policiais"
    r = pf.remover("estresse policial")
    assert r["situacao"] == "nenhuma" and r["preservadas"] == []
    r = pf.remover('"saúde dos policiais" e estresse')
    assert r["situacao"] == "removidas" and r["ignoradas"] == ["e"] and r["preservadas"][0]["palavra"] == "dos"


def _busca(cliente, q, **kw):
    r = cliente.post("/api/busca", json={"consulta": q, "escopo": "biblioteca", **kw})
    assert r.status_code == 200, r.text
    return r.json()


def _paginas(resp) -> set[tuple[str, int]]:
    return {(x["documento_id"], x["pagina"]) for x in resp["resultados"]}


def test_operadores_booleanos_contra_conjunto_conhecido(cliente):
    """Conjunto conhecido: cada página tem um conteúdo controlado; as respostas são comparadas página a página."""
    paginas = [
        ["A saúde mental dos policiais militares exige cuidado."],               # 1: frase + policiais
        ["Saúde mental de bombeiros e de policiais em ocorrências."],            # 2: frase + policiais + bombeiros
        ["Policiais relatam estresse; a saúde é tema, mas não a mental."],       # 3: policiais, sem a frase
        ["Bombeiros e saúde mental no atendimento pré-hospitalar."],             # 4: frase + bombeiros
        ["Texto sem relação com o tema pesquisado."],                            # 5
    ]
    did = importar(cliente, "booleano.pdf", gerar_pdf(paginas))["documento_id"]
    indexar(cliente)
    t = did

    def conj(q, **kw):
        return {pg for tt, pg in _paginas(_busca(cliente, q, **kw)) if tt == t}
    assert conj('"saúde mental" AND policiais NOT bombeiros') == {1}
    assert conj('"saúde mental" AND policiais') == {1, 2}
    assert conj('"saúde mental" OR estresse') == {1, 2, 3, 4}
    assert conj('policiais NOT bombeiros') == {1, 3}
    assert conj('"saúde mental" NOT (policiais OR bombeiros)') == set()
    assert conj('"saude mental" E policiais NAO bombeiros') == {1}  # operadores em português, sem acento
    # com "ignorar palavras funcionais" ligado, a expressão booleana fica idêntica e o resultado também
    r = _busca(cliente, '"saúde mental" AND policiais NOT bombeiros', ignorar_funcionais=True)
    assert {pg for tt, pg in _paginas(r) if tt == t} == {1}
    assert r["palavras_funcionais"]["situacao"] == "nenhuma"
    r = _busca(cliente, '"saúde mental dos policiais"', ignorar_funcionais=True)
    assert {pg for tt, pg in _paginas(r) if tt == t} == {1}
    assert r["palavras_funcionais"]["situacao"] == "preservadas_sintaxe"


# ------------------------------------------------------------------ §5.3: ordenação real na semântica/híbrida
from test_007 import _instalar, injetado, sem_env  # noqa: E402,F401  (fixtures reutilizadas)


def _semantica_pronta(cliente, cfg, paginas_por_doc):
    _instalar(cfg, "unico")
    for n, pags in enumerate(paginas_por_doc):
        importar(cliente, f"s{n}.pdf", gerar_pdf([[t] for t in pags]))
    indexar(cliente)
    assert cliente.put("/api/semantica/configuracao", json={"ativa": True}).status_code == 200
    cliente.post("/api/semantica/indexar", json={"tipo": "biblioteca"})
    cliente.app.state.semantica.processar_pendentes()


def test_ordenacao_por_pagina_na_hibrida(cliente, cfg, injetado, sem_env):  # noqa: F811
    _semantica_pronta(cliente, cfg, [["saúde mental de policiais", "estresse policial", "apoio psicológico a policiais"],
                                     ["policiais e saúde", "saúde mental no trabalho"]])
    for mec in ("hibrido", "semantico"):
        rel = _busca(cliente, "saúde mental de policiais", mecanismo=mec)
        pag = _busca(cliente, "saúde mental de policiais", mecanismo=mec, ordem="pagina")
        assert rel["ordem"] == "relevancia" and pag["ordem"] == "pagina"
        chaves = [(x["documento_id"], x["pagina"]) for x in pag["resultados"]]
        assert chaves == sorted(chaves) and len(chaves) == rel["total"]
        assert {(x["documento_id"], x["pagina"]) for x in rel["resultados"]} == set(chaves)
        # a posição por relevância continua informada, igual nas duas ordens
        pos = {(x["documento_id"], x["pagina"]): x["posicao"] for x in rel["resultados"]}
        assert all(pos[(x["documento_id"], x["pagina"])] == x["posicao"] for x in pag["resultados"])


# ------------------------------------------------------------------ §6.1: classificador de tipo de página, versão 2
from episteme.servicos import tipo_pagina as tp  # noqa: E402

CORPO_LONGO = [
    "The present meta-analysis examined the effects of psychological interventions on police officers.",
    "Results indicate small to moderate effects on stress and burnout, with substantial heterogeneity across studies.",
    "Future research should include longer follow-up periods and active control groups in organizational settings.",
    "In conclusion, interventions appear promising but the quality of the evidence remains limited at present.",
]
APA_QUEBRADA = [  # entradas APA quebradas em várias linhas (PDF em duas colunas)
    "Arble, E., Daugherty, A. M., & Arnetz, B. (2018). Differential effects of physiological",
    "arousal following acute stress on police officer performance in a simulated critical",
    "incident. Frontiers in Psychology, 9, 759. https://doi.org/10.3389/fpsyg.2018.00759",
    "Christopher, M. S., Goerling, R. J., & Rogers, B. S. (2016). Mindfulness-based resilience",
    "training to reduce health risk, stress reactivity, and aggression among law enforcement",
    "officers: A feasibility and preliminary efficacy trial. Psychiatry Research, 264, 104-115.",
    "Patterson, G. T., Chung, I. W., & Swan, P. W. (2014). Stress management interventions for",
    "police officers and recruits: A meta-analysis. Journal of Experimental Criminology, 10, 487-513.",
    "doi:10.1007/s11292-014-9214-7",
]


def test_pagina_mista_corpo_e_inicio_das_referencias():
    t = "\n".join([*CORPO_LONGO, "References", *APA_QUEBRADA[:6]])
    tipo, motivo = tp.classificar(t, 17)
    assert tipo == "mista" and "antes do título “References”" in motivo


def test_continuacao_de_referencias_quebradas_em_colunas():
    # sem título, entradas quebradas: só a densidade + continuação identificam
    t = "\n".join(APA_QUEBRADA)
    assert tp.classificar(t, 18)[0] == "referencias"
    # continuação com poucas entradas no topo, depois de página mista
    curta = "\n".join([APA_QUEBRADA[0], APA_QUEBRADA[1], APA_QUEBRADA[3], APA_QUEBRADA[4]])
    assert tp.classificar(curta, 18)[0] == "corpo"
    tipo, motivo = tp.classificar(curta, 18, tipo_anterior="mista")
    assert tipo == "referencias" and "continuação" in motivo and "página 17" in motivo


def test_estilo_numerico_e_corpo_com_citacoes_continua_corpo():
    num = ["[1] Silva AB, Souza C. Saúde mental policial. Rev Psicol. 2019;12:1-9.",
           "[2] Lima D, Costa E. Estresse ocupacional. Cad Saude. 2020;3:20-30.",
           "[3] Rocha F. Burnout em policiais. J Police. 2018;5:44-50.",
           "[4] Alves G, Nunes H. Intervenções. Psychol Res. 2021;8:100-9."]
    assert tp.classificar("\n".join(num), 30)[0] == "referencias"
    corpo = ["Estudos recentes (SILVA, 2019; SOUZA, 2020; LIMA, 2018) apontam o estresse como fator central.",
             "Segundo Patterson, Chung e Swan (2014), intervenções têm efeito moderado em 2014 e 2016.",
             "Arble et al. (2018) observaram desempenho pior sob estresse agudo em simulação de 2018.",
             "Essas evidências sustentam o acompanhamento psicológico contínuo dos policiais militares."]
    assert tp.classificar("\n".join(corpo), 9) == ("corpo", None)


def test_cabecalho_repetido_nao_conta_como_linha():
    cab = "Journal of Police and Criminal Psychology (2019) 34:110-121"
    rod = "Página 12 de 20"
    pag = "\n".join([cab, *CORPO_LONGO, rod])
    viz = "\n".join([cab.replace("110", "112"), "Outra página com texto diferente sobre o mesmo estudo e seus achados.", rod.replace("12", "13")])
    tipo, _ = tp.classificar(pag, 12, viz, viz)
    assert tipo == "corpo"
    linhas, n = tp.remover_repetidas(pag.splitlines(), [viz])
    assert n == 2 and linhas == CORPO_LONGO
    # referências com cabeçalho repetido: o motivo declara o que foi desconsiderado
    refs = "\n".join([cab, "REFERÊNCIAS", "SILVA, A. Título. 2019.", "SOUZA, B. Outro. 2020."])
    tipo, motivo = tp.classificar(refs, 15, viz, None)
    assert tipo == "referencias" and "cabeçalho/rodapé" in motivo


def test_classificador_no_banco_usa_paginas_vizinhas_e_nao_altera_indice(cliente):
    paginas = [["Introduction to the review of interventions for police officers and their outcomes in practice."],
               [*CORPO_LONGO, "References", *APA_QUEBRADA[:6]],
               [*APA_QUEBRADA[6:9], "Violanti, J. M., & Burchfiel, C. M. (2017). Police stress and health outcomes.",
                "Annual Review of Public Health, 38, 45-60."]]
    did = importar(cliente, "meta.pdf", gerar_pdf(paginas))["documento_id"]
    indexar(cliente)
    from sqlalchemy import text as sql
    with Session(cliente.app.state.engine) as s:
        ids = [r[0] for r in s.execute(sql("SELECT id FROM pagina WHERE documento_id = :d ORDER BY numero"), {"d": did})]
        antes = s.execute(sql("SELECT COUNT(*) FROM pagina_fts")).scalar()
        tipos = tp.classificar_paginas(s, ids)
        assert [tipos[i][0] for i in ids] == ["corpo", "mista", "referencias"]
        assert "continuação" in tipos[ids[2]][1]
        assert s.execute(sql("SELECT COUNT(*) FROM pagina_fts")).scalar() == antes
    # ocultar referências: some só a página de referências; a mista (tem texto do corpo) continua
    r = _busca(cliente, "police OR officers OR Psychology", ocultar_tipos=["referencias"])
    assert {pg for d, pg in _paginas(r) if d == did} == {1, 2}
    _, iid = _proj_inv(cliente)
    e = _estrategia(cliente, iid, "police OR officers OR Psychology", "Refs", {"filtros": {"ocultar_tipos": ["referencias"]}})
    x = cliente.post(f"/api/estrategias/{e['id']}/executar").json()
    assert x["parametros"]["heuristica_tipo_pagina"] == tp.VERSAO_REGRAS == 2


# ------------------------------------------------------------------ §6.2: termos discriminativos (opção explícita)
def test_termos_discriminativos_diagnostico_e_opcao(cliente, cfg, injetado, sem_env):  # noqa: F811
    comum = "O desenvolvimento institucional dos policiais e o desenvolvimento das equipes."
    pags = [[comum]] * 30 + [["Raízes de plantas e fotossíntese em clima tropical."], ["Saúde mental dos policiais militares."]]
    _instalar(cfg, "unico")
    importar(cliente, "acervo.pdf", gerar_pdf(pags))
    indexar(cliente)
    assert cliente.put("/api/semantica/configuracao", json={"ativa": True}).status_code == 200
    cliente.post("/api/semantica/indexar", json={"tipo": "biblioteca"})
    cliente.app.state.semantica.processar_pendentes()
    q = "Fotossíntese e desenvolvimento radicular de plantas tropicais"
    base = _busca(cliente, q, mecanismo="semantico", k=200)
    tc = base["diagnostico"]["termos_consulta"]
    por = {t["termo"]: t for t in tc["por_termo"]}
    assert tc["paginas_biblioteca"] == 32
    assert por["desenvolvimento"]["paginas_biblioteca"] == 30 and not por["desenvolvimento"]["discriminativo"]
    assert por["fotossintese"]["paginas_biblioteca"] == 1 and por["fotossintese"]["discriminativo"] and por["fotossintese"]["idf"] > 3
    # só o diagnóstico não oculta nada
    assert base["filtragem"] is None
    exigir = _busca(cliente, q, mecanismo="semantico", k=200, exigir_termo=True)
    disc = _busca(cliente, q, mecanismo="semantico", k=200, termos_discriminativos=True)
    # "exigir termo" aceita a palavra comum; "discriminativo" só aceita as raras
    assert exigir["total"] > disc["total"]
    assert disc["filtragem"]["termos_discriminativos"] == ["fotossintese", "plantas"] or set(disc["filtragem"]["termos_discriminativos"]) >= {"fotossintese"}
    assert disc["total"] <= 1
    assert disc["filtragem"]["ocultadas"]["sem_termo_discriminativo"] == base["total"] - disc["total"]
    # consulta só com palavras comuns: a opção não oculta nada e diz por quê
    r = _busca(cliente, "desenvolvimento dos policiais", mecanismo="semantico", k=200, termos_discriminativos=True)
    assert "aviso_discriminativos" in r["filtragem"] and r["total"] == r["filtragem"]["antes"]
