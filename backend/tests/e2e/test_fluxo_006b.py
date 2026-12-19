"""Fluxo de ponta a ponta da etapa 006-B (módulo de Investigação) com navegador real.

Somente dados sintéticos. Cobre: criação de investigação pela interface; expressão inválida com
mensagem compreensível; expressão de homologação com parênteses executada e registrada;
resultados esperados (gabarito definido antes); classificação com justificativa obrigatória para
exclusão; registro derivado (fichamento) a partir de um resultado; área de trabalho; exportação;
ausência de controles de busca semântica nos resultados de uma execução lexical.
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from pdf_sintetico import gerar_pdf
from servidor_teste import PORTA, Servidor
from test_fluxo_navegador import (  # noqa: F401  (fixture reutilizada)
    _abrir_navegador,
    capturas,
)

pytestmark = pytest.mark.e2e

H = {"X-Episteme": "1"}
EXEMPLO = '("saúde mental" OR "mental health") AND (policial OR police)'


def test_fluxo_006b(tmp_path, capturas):  # noqa: F811
    from playwright.sync_api import expect, sync_playwright

    docs = {
        "a": (gerar_pdf([["DOCUMENTO SINTÉTICO, não é publicação real.", "A saúde mental do policial militar exige acompanhamento."],
                         ["O estresse ocupacional afeta bombeiros."]]), "Estudo sintético A", "2019"),
        "b": (gerar_pdf([["DOCUMENTO SINTÉTICO.", "Mental health of police officers was assessed."]]), "Estudo sintético B", "2021"),
        "c": (gerar_pdf([["DOCUMENTO SINTÉTICO.", "Saude mental de professores da rede publica."]]), "Estudo sintético C", "2020"),
    }
    srv = Servidor(tmp_path / "home")
    token = srv.iniciar()
    try:
        with sync_playwright() as pw:
            nav = _abrir_navegador(pw)
            ctx = nav.new_context(viewport={"width": 1366, "height": 800}, locale="pt-BR", color_scheme="light", accept_downloads=True)
            p = ctx.new_page()
            erros_console = []
            p.on("console", lambda m: erros_console.append(m.text) if m.type == "error" else None)
            base = f"http://127.0.0.1:{PORTA}"
            p.goto(f"{base}/entrar?t={token}")
            api = p.request

            pid = api.post(f"{base}/api/projetos", headers=H, data={"titulo": "Projeto sintético 006-B", "tipo": "livre"}).json()["id"]
            ids = {}
            for k, (pdf, titulo, ano) in docs.items():
                r = api.post(f"{base}/api/documentos/importar", headers=H,
                             multipart={"arquivos": {"name": f"sintetico-{k}.pdf", "mimeType": "application/pdf", "buffer": pdf}})
                ids[k] = r.json()["resultados"][0]["documento_id"]
                api.put(f"{base}/api/documentos/{ids[k]}/metadados", headers=H,
                        data={"titulo": titulo, "autores": ["Souza, Ana"], "ano": ano, "tipo_documento": "artigo"})
                api.put(f"{base}/api/projetos/{pid}/documentos/{ids[k]}", headers=H)
            for _ in range(150):
                if all(api.get(f"{base}/api/documentos/{d}").json().get("estado_indexacao") == "indexado" for d in ids.values()):
                    break
                time.sleep(0.2)
            p.evaluate("pid => localStorage.setItem('episteme.projetoAtivo', pid)", pid)

            # 1. menu: o módulo deixou de ser "Planejado"
            p.goto(f"{base}/#/investigacoes")
            p.reload()
            expect(p.get_by_role("heading", name="Investigação", exact=True)).to_be_visible()
            p.get_by_role("button", name="Nova investigação").click()
            dlg = p.get_by_role("dialog")
            dlg.get_by_label("Título").fill("Saúde mental policial (sintético)")
            dlg.get_by_label("Modelo de registro").select_option("integrativa")
            dlg.get_by_label("Questão de pesquisa (opcional)").fill("Como a literatura sintética descreve o acompanhamento?")
            dlg.get_by_role("button", name="Criar").click()
            expect(p.get_by_role("heading", name="Saúde mental policial (sintético)")).to_be_visible()
            expect(p.get_by_text("não certifica")).to_be_visible()
            capturas(p, "50-investigacao-delimitacao")

            # 2. estratégia: erro de sintaxe compreensível; depois a expressão de homologação
            p.get_by_role("tab", name="Estratégias de busca").click()
            p.get_by_role("button", name="Nova estratégia").click()
            expr = p.get_by_label("Expressão de busca")
            expr.fill('("saúde mental" OR "mental health" AND (policial')
            expect(p.get_by_role("alert")).to_contain_text("Parêntese aberto e não fechado")
            expect(p.get_by_role("button", name="Executar e registrar")).to_be_disabled()
            capturas(p, "51-expressao-invalida")
            expr.fill(EXEMPLO)
            expect(p.get_by_text("Interpretação:")).to_be_visible()
            p.get_by_role("button", name="Executar e registrar").click()

            # 3. resultados: gabarito = A p.1 e B p.1 (C fala de professores, sem policial/police)
            expect(p.get_by_role("tab", name="Resultados")).to_have_attribute("aria-selected", "true")
            expect(p.locator(".resultados-busca > li")).to_have_count(2)
            expect(p.get_by_text("Estudo sintético C")).to_have_count(0)
            corpo = p.locator("body")
            for proibido in ("semântic", "Semântic", "híbrid", "Híbrid"):
                assert proibido not in corpo.inner_text().split("Como escrever")[0], proibido
            capturas(p, "52-resultados-classificacao")

            # 4. classificação: excluir exige justificativa
            itens = p.locator(".resultados-busca > li")
            b = itens.filter(has_text="Mental health of police")
            b.get_by_label("Classificação da página 1").select_option("excluido")
            expect(b.get_by_role("button", name="Registrar classificação")).to_be_disabled()
            b.get_by_label("Justificativa da exclusão").fill("Fora do recorte (sintético)")
            b.get_by_role("button", name="Registrar classificação").click()
            a = itens.filter(has_text="exige acompanhamento")
            a.get_by_label("Classificação da página 1").select_option("relevante")
            a.get_by_role("button", name="Registrar classificação").click()
            expect(p.get_by_text("Relevante: 1")).to_be_visible()

            # 5. registro derivado: novo fichamento (citação direta) a partir do resultado
            a.get_by_role("button", name="Usar este resultado…").click()
            dlg = p.get_by_role("dialog")
            expect(dlg.get_by_label("Trecho do documento")).to_have_value("A saúde mental do policial militar exige acompanhamento.")
            capturas(p, "53-usar-resultado")
            dlg.get_by_role("button", name="Criar e vincular").click()
            expect(dlg).to_have_count(0)
            fichs = api.get(f"{base}/api/fichamentos?projeto_id={pid}").json()
            assert len(fichs) == 1

            # 6. área de trabalho
            p.get_by_role("tab", name="Área de trabalho").click()
            expect(p.get_by_text("Como a literatura sintética descreve o acompanhamento?")).to_be_visible()
            expect(p.get_by_text("Excluídos (1) e justificativas")).to_be_visible()
            p.get_by_label("Tipo de nota").select_option("contraponto")
            p.get_by_label("Texto da nota").fill("Estudo sintético B usa outra população.")
            p.get_by_role("button", name="Adicionar nota").click()
            expect(p.get_by_text("Estudo sintético B usa outra população.")).to_be_visible()
            expect(p.locator(".cartao").filter(has_text="Registros vinculados").get_by_role("link")).to_have_count(1)
            capturas(p, "54-area-de-trabalho")

            # 7. exportação (Markdown) e histórico
            iid = p.url.split("/investigacoes/")[1].split("/")[0]
            md = api.get(f"{base}/api/investigacoes/{iid}/exportar?formato=md")
            assert md.status == 200
            t = md.text()
            assert EXEMPLO in t and "Fora do recorte (sintético)" in t and "Estudo sintético B usa outra população." in t
            with p.expect_download() as dl:
                p.get_by_role("button", name="Exportar (DOCX)").click()
            assert dl.value.suggested_filename.endswith(".docx")
            p.get_by_role("tab", name="Histórico").click()
            p.get_by_role("button", name="Reexecutar").click()
            expect(p.locator("table.tabela tbody tr")).to_have_count(2)
            capturas(p, "55-historico")

            ctx.close()
            nav.close()
            assert [e for e in erros_console if "401" not in e] == []
    finally:
        srv.parar()
