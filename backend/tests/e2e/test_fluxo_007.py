"""Fluxo de ponta a ponta da v0.4.1 (PROMPT 007) com navegador real (dados sintéticos).

Cobre: ativação da busca semântica pela tela com UM modelo instalado na pasta de modelos (sem
variável de ambiente; P0); barras de busca nas três modalidades (Enter executa; trocar a modalidade
não busca sozinho; consulta e escopo preservados); opções de recuperação explícitas com o resumo do
que ocultaram; Investigação com seletor de execuções, registro técnico expansível, alternância
documento × relevância global e comparador agrupado por documento (inclusive grupo vazio); e ausência
de rolagem horizontal em várias larguras de janela (equivalentes a zoom de 100% a 200%).

Sem numpy/onnxruntime ou sem o modelo real em /tmp/mhome/modelos, a parte semântica é pulada.
"""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from pdf_sintetico import gerar_pdf
from servidor_teste import PORTA, Servidor
from test_fluxo_006d import MODELO_PADRAO, _sem_rolagem_horizontal
from test_fluxo_navegador import _abrir_navegador, capturas  # noqa: F401  (fixture reutilizada)

pytestmark = pytest.mark.e2e
H = {"X-Episteme": "1"}
TITULO_LONGO = ("Estresse ocupacional, saúde mental e programas institucionais de atenção psicológica em policiais militares: "
                "revisão integrativa com análise de instrumentos, desfechos e lacunas metodológicas")


def _modelo_disponivel() -> bool:
    if os.environ.get("EPISTEME_E2E_SEM_MODELO") == "1" or not MODELO_PADRAO.is_dir():
        return False
    try:
        import numpy  # noqa: F401
        import onnxruntime  # noqa: F401
    except ImportError:
        return False
    return True


def _instalar_modelo(home: Path) -> None:
    """Instala o modelo real na pasta de modelos do Episteme como o instalador deixa (manifesto +
    arquivos), por ligação física para não copiar 130 MB."""
    destino = home / "modelos" / MODELO_PADRAO.name
    destino.mkdir(parents=True)
    for f in MODELO_PADRAO.iterdir():
        if f.is_file():
            try:
                os.link(f, destino / f.name)
            except OSError:
                import shutil

                shutil.copy2(f, destino / f.name)


def test_fluxo_007(tmp_path, capturas, monkeypatch):  # noqa: F811
    from playwright.sync_api import expect, sync_playwright

    monkeypatch.delenv("EPISTEME_MODELO_SEMANTICO", raising=False)
    com_modelo = _modelo_disponivel()
    home = tmp_path / "home"
    if com_modelo:
        _instalar_modelo(home)
    pdf_a = gerar_pdf([[f"Pagina {i}: estresse ocupacional de policiais militares e saude mental no trabalho de patrulha numero {i}, "
                        "com acompanhamento psicologico e apoio institucional ao longo da carreira."] for i in range(1, 7)]
                      + [["REFERENCIAS", "SILVA, A. Saude mental policial. Sao Paulo: Editora, 2019.",
                          "SOUZA, B. Estresse ocupacional. Revista, v. 1, p. 1-9, 2020.", "LIMA, C. Policiais e saude. Rio: Ed., 2018."]])
    pdf_b = gerar_pdf([["Police officers report occupational stress and mental health problems after critical incidents in patrol work."],
                       ["Care practices and coping strategies among police officers in institutional support programs."]])
    srv = Servidor(home)
    token = srv.iniciar()
    try:
        with sync_playwright() as pw:
            nav = _abrir_navegador(pw)
            ctx = nav.new_context(viewport={"width": 1280, "height": 800}, locale="pt-BR", color_scheme="light")
            p = ctx.new_page()
            erros = []
            p.on("console", lambda m: erros.append(m.text) if m.type == "error" else None)
            base = f"http://127.0.0.1:{PORTA}"
            p.goto(f"{base}/entrar?t={token}")
            api = p.request
            pid = api.post(f"{base}/api/projetos", headers=H, data={"titulo": "Projeto 007", "tipo": "livre"}).json()["id"]
            docs = []
            for nome, pdf in (("a.pdf", pdf_a), ("b.pdf", pdf_b)):
                did = api.post(f"{base}/api/documentos/importar", headers=H, multipart={
                    "arquivos": {"name": nome, "mimeType": "application/pdf", "buffer": pdf}}).json()["resultados"][0]["documento_id"]
                api.put(f"{base}/api/projetos/{pid}/documentos/{did}", headers=H)
                docs.append(did)
            for did in docs:
                for _ in range(300):
                    if api.get(f"{base}/api/documentos/{did}").json().get("estado_indexacao") == "indexado":
                        break
                    time.sleep(0.2)
            a, b = docs
            api.put(f"{base}/api/documentos/{a}/metadados", headers=H, data={"titulo": TITULO_LONGO})
            p.evaluate("pid => localStorage.setItem('episteme.projetoAtivo', pid)", pid)

            # 1. P0: um único modelo instalado, nenhuma seleção prévia, ativação pela tela
            if com_modelo:
                p.goto(f"{base}/#/configuracoes")
                p.reload()
                secao = p.get_by_role("region", name="Desempenho e busca semântica")
                expect(secao.locator("dt:has-text('Modelos instalados') + dd")).to_contain_text("multilingual-e5-small")
                expect(secao.locator("dt:has-text('Modelo em uso') + dd")).to_contain_text("será usado ao ativar")
                caixa = secao.get_by_label("Busca semântica ativada")
                expect(caixa).to_be_enabled()
                expect(caixa).not_to_be_checked()
                e0 = api.get(f"{base}/api/semantica").json()  # nada indexado sozinho antes da ativação
                assert not e0["configuracao"]["ativa"] and not ((e0.get("indice") or {}).get("documentos") or {})
                caixa.click()  # caixa controlada: o estado muda após a resposta do servidor
                expect(caixa).to_be_checked()
                expect(secao.locator("dt:has-text('Modelo em uso') + dd")).to_contain_text("intfloat/multilingual-e5-small")
                expect(secao.get_by_text("o índice ainda está vazio", exact=False).first).to_be_visible()
                capturas(p, "80-ativacao-com-um-modelo")
                conf = api.get(f"{base}/api/semantica").json()["configuracao"]
                assert conf["ativa"] and conf["modelo"] == MODELO_PADRAO.name
                assert api.post(f"{base}/api/semantica/indexar", headers=H, data={"tipo": "biblioteca"}).ok
                for _ in range(600):
                    e = api.get(f"{base}/api/semantica").json()
                    ix = e.get("indice") or {}
                    if e.get("disponivel") and ix.get("fila") == 0 and (ix.get("documentos") or {}).get("concluido") == 2:
                        break
                    assert not e.get("falha_modelo"), e.get("falha_modelo")
                    time.sleep(0.5)
                else:
                    raise AssertionError(f"indexação semântica não terminou: {e}")
                # reinício: ativação, seleção e índice preservados, sem variável de ambiente
                srv.parar()
                token = srv.iniciar()
                p.goto(f"{base}/entrar?t={token}")
                e = api.get(f"{base}/api/semantica").json()
                assert e["configuracao"]["ativa"] and e["disponivel"] and e["indice"]["documentos"]["concluido"] == 2

            # 2. Barras de busca: Enter executa; trocar a modalidade não busca sozinho
            p.goto(f"{base}/#/busca")
            p.reload()
            campo = p.get_by_label("Termos da busca")
            campo.fill("estresse policiais")
            campo.press("Enter")
            expect(p.locator(".resultados-busca > li").first).to_be_visible()
            pedidos = []
            p.on("request", lambda r: pedidos.append(r.url) if r.url.endswith("/api/busca") else None)
            mec = p.get_by_label("Modalidade de busca")
            mec.select_option("semantico")
            expect(p.get_by_text("Modalidade alterada: clique em Buscar para aplicar.")).to_be_visible()
            p.wait_for_timeout(500)
            assert pedidos == [], "trocar a modalidade não deve executar a busca"
            expect(campo).to_have_value("estresse policiais")  # consulta preservada
            expect(p.get_by_label("Onde buscar")).to_have_value("projeto")  # escopo preservado
            botao = p.locator(".barra-busca-consulta button[type=submit]")
            caixa_campo, caixa_botao = campo.bounding_box(), botao.bounding_box()
            assert abs(caixa_campo["y"] - caixa_botao["y"]) < 12, "Buscar fica na mesma linha da consulta"
            assert caixa_campo["width"] > 400, "campo de consulta largo"
            if com_modelo:
                botao.click()
                expect(p.locator(".resultados-busca").get_by_text("similaridade").first).to_be_visible()
                expect(p.get_by_text("Similaridade nas").first).to_be_visible()
                capturas(p, "81-busca-semantica-diagnostico")
                mec.select_option("hibrido")
                campo.press("Enter")
                expect(p.get_by_text("Composição da híbrida").first).to_be_visible()
                capturas(p, "82-busca-hibrida-composicao")
                mec.select_option("lexical")
                expect(p.get_by_text("Modalidade alterada: clique em Buscar para aplicar.")).to_be_visible()
            # opções de recuperação: explícitas, aplicadas só ao buscar, com contagem do que ocultaram
            campo.fill("saude mental")
            campo.press("Enter")
            p.locator(".opcoes-recuperacao > summary").click()
            p.get_by_label("Ocultar prováveis listas de referências").check()
            expect(p.get_by_text("Opções alteradas: clique em Buscar para aplicar.")).to_be_visible()
            botao.click()
            expect(p.locator(".resumo-recuperacao")).to_contain_text("prováveis referências ocultada")
            capturas(p, "83-busca-opcoes-de-recuperacao")
            p.get_by_label("Ocultar prováveis listas de referências").uncheck()
            botao.click()
            expect(p.locator(".resultados-busca li .chip", has_text="provável lista de referências").first).to_be_visible()

            # 3. Investigação: execuções, registro técnico, alternância e comparador
            iid = api.post(f"{base}/api/projetos/{pid}/investigacoes", headers=H, data={"titulo": "Investigação 007"}).json()["id"]
            xs = []
            for nome, expr in (("Ampla", "policiais OR police"), ("Estreita", '"saude mental"'), ("Vazia", "inexistentezzz")):
                e = api.post(f"{base}/api/investigacoes/{iid}/estrategias", headers=H, data={"nome": nome, "expressao": expr}).json()
                xs.append(api.post(f"{base}/api/estrategias/{e['id']}/executar", headers=H).json())
            p.goto(f"{base}/#/investigacoes/{iid}")
            p.reload()
            p.get_by_role("tab", name="Resultados").click()
            sel = p.get_by_label("Execução", exact=True)
            sel.select_option(xs[0]["id"])
            expect(p.locator(".resumo-execucao")).to_contain_text("policiais OR police")
            tecnico = p.get_by_text("Registro técnico da execução")
            expect(tecnico).to_be_visible()
            expect(p.locator(".resumo-execucao").get_by_text("Expressão interna (FTS5)")).to_be_hidden()
            tecnico.click()
            expect(p.locator(".resumo-execucao").get_by_text("Expressão interna (FTS5)")).to_be_visible()
            p.get_by_text("Relevância global", exact=True).click()
            expect(p.locator(".resultados-busca > li").first).to_be_visible()
            p.get_by_text("Agrupar por documento", exact=True).click()
            expect(p.locator(".grupo-busca").first).to_be_visible()
            p.get_by_label("Comparar com").select_option(xs[1]["id"])
            cmp = p.get_by_role("region", name="Comparação entre execuções")
            expect(cmp).to_contain_text("Expressão original do pesquisador")  # diferenças de parâmetros (rótulo PT-BR)
            expect(cmp.get_by_role("tab", name="Só na execução A", exact=False)).to_have_attribute("aria-selected", "true")
            cmp.locator(".lista-comparacao summary").first.click()
            expect(cmp.locator(".lista-comparacao a.chip").first).to_be_visible()
            capturas(p, "84-comparador-agrupado")
            p.get_by_label("Comparar com").select_option(xs[2]["id"])
            cmp.get_by_role("tab", name="Só na execução B", exact=False).click()
            expect(cmp.get_by_role("status")).to_contain_text("Nenhuma página aparece só na execução B")
            # execuções históricas intactas
            assert api.get(f"{base}/api/execucoes/{xs[0]['id']}").json()["total_paginas"] == xs[0]["total_paginas"]

            # 4. Responsividade: larguras equivalentes a zoom de 100% a 200% numa tela de 1366 px
            for largura in (1366, 1100, 910, 683, 480):
                p.set_viewport_size({"width": largura, "height": 800})
                for rota in ("#/busca?q=saude", "#/configuracoes", f"#/investigacoes/{iid}"):
                    p.goto(f"{base}/{rota}")
                    p.wait_for_timeout(350)
                    _sem_rolagem_horizontal(p, "main")
                if largura == 910:
                    p.goto(f"{base}/#/configuracoes")
                    p.wait_for_timeout(350)
                    capturas(p, "85-configuracoes-zoom-150")
                    p.goto(f"{base}/#/busca?q=saude")
                    p.wait_for_timeout(350)
                    capturas(p, "86-busca-zoom-150")
            assert not [x for x in erros if "favicon" not in x and "401" not in x], erros
            ctx.close()
            nav.close()
    finally:
        srv.parar()
