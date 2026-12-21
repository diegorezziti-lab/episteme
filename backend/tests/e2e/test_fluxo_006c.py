"""Fluxo de ponta a ponta da etapa 006-C com navegador real (dados sintéticos, SEM modelo instalado).

Cobre: paginação completa dos resultados (mais de 100 páginas encontradas); seção "Desempenho e
busca semântica" nas Configurações informando que não há modelo e sem baixar nada; mecanismo
semântico listado como indisponível no editor de estratégia, com a busca lexical funcionando.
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
from test_fluxo_navegador import (
    _abrir_navegador,
    capturas,
)

pytestmark = pytest.mark.e2e
H = {"X-Episteme": "1"}


def test_fluxo_006c(tmp_path, capturas):
    from playwright.sync_api import expect, sync_playwright

    pdf = gerar_pdf([["DOCUMENTO SINTÉTICO.", f"Página {i}: o policial registrou a ocorrência."] for i in range(1, 131)])
    srv = Servidor(tmp_path / "home")
    token = srv.iniciar()
    try:
        with sync_playwright() as pw:
            nav = _abrir_navegador(pw)
            ctx = nav.new_context(viewport={"width": 1366, "height": 800}, locale="pt-BR", color_scheme="light")
            p = ctx.new_page()
            erros = []
            p.on("console", lambda m: erros.append(m.text) if m.type == "error" else None)
            base = f"http://127.0.0.1:{PORTA}"
            p.goto(f"{base}/entrar?t={token}")
            api = p.request
            pid = api.post(f"{base}/api/projetos", headers=H, data={"titulo": "Projeto 006-C", "tipo": "livre"}).json()["id"]
            did = api.post(f"{base}/api/documentos/importar", headers=H, multipart={
                "arquivos": {"name": "longo.pdf", "mimeType": "application/pdf", "buffer": pdf}}).json()["resultados"][0]["documento_id"]
            api.put(f"{base}/api/projetos/{pid}/documentos/{did}", headers=H)
            for _ in range(300):
                if api.get(f"{base}/api/documentos/{did}").json().get("estado_indexacao") == "indexado":
                    break
                time.sleep(0.2)
            p.evaluate("pid => localStorage.setItem('episteme.projetoAtivo', pid)", pid)

            # 1. Configurações: seção nova, sem modelo, nada é baixado
            p.goto(f"{base}/#/configuracoes")
            p.reload()
            secao = p.get_by_role("region", name="Desempenho e busca semântica")
            expect(secao).to_be_visible()
            expect(secao.locator("dt:has-text('Modelos instalados') + dd")).to_have_text("nenhum")  # 007: situações separadas
            expect(secao.get_by_text("O Episteme não baixa modelos sozinho")).to_be_visible()
            expect(secao.get_by_label("Busca semântica ativada")).to_be_disabled()
            expect(secao.get_by_role("radio", name="Equilibrado")).to_be_checked()
            capturas(p, "60-configuracoes-desempenho-semantica")

            # 2. Investigação: mecanismo semântico indisponível; lexical executa
            iid = api.post(f"{base}/api/projetos/{pid}/investigacoes", headers=H, data={"titulo": "Escala"}).json()["id"]
            api.post(f"{base}/api/investigacoes/{iid}/estrategias", headers=H, data={"nome": "E", "expressao": "policial"})
            p.goto(f"{base}/#/investigacoes/{iid}")
            p.reload()
            p.get_by_role("tab", name="Estratégias de busca").click()
            mec = p.get_by_label("Mecanismo de recuperação")
            expect(mec.locator("option", has_text="Semântico (modelo local) (indisponível)")).to_have_count(1)
            mec.select_option("semantico")
            expect(p.get_by_role("note").filter(has_text="indisponível")).to_be_visible()
            capturas(p, "61-estrategia-mecanismo-indisponivel")
            mec.select_option("lexical")
            p.get_by_role("button", name="Executar e registrar").click()

            # 3. Resultados: 130 páginas, todas acessíveis com paginação
            expect(p.get_by_role("tab", name="Resultados")).to_have_attribute("aria-selected", "true")
            p.get_by_text("Relevância global", exact=True).click()  # 007: alternância documento × relevância global
            nav_pag = p.get_by_role("navigation", name="Paginação dos resultados").first
            expect(nav_pag.get_by_role("status")).to_have_text("1–100 de 130 página(s)")
            expect(p.locator(".resultados-busca > li")).to_have_count(100)
            nav_pag.get_by_role("button", name="Próximos").click()
            expect(nav_pag.get_by_role("status")).to_have_text("101–130 de 130 página(s)")
            expect(p.locator(".resultados-busca > li")).to_have_count(30)
            capturas(p, "62-resultados-paginados")
            assert not [e for e in erros if "favicon" not in e], erros
    finally:
        srv.parar()
