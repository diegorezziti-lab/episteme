"""Fluxo de ponta a ponta da etapa 006-A (v0.4.0 em desenvolvimento) com navegador real.

Somente dados sintéticos. Cobre: citação direta adulterada sem cópia/exportação válidas (só
rascunho marcado); correção da natureza de uma definição de conceito sem excluí-la; rótulo
"Favorável" (antes "Favorávei"); rotação de visualização persistida sem alterar o PDF; e
responsividade dos principais formulários em janela pequena (sem rolagem horizontal, ações
visíveis).
"""

from __future__ import annotations

import hashlib
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from pdf_sintetico import gerar_pdf
from servidor_teste import PORTA, Servidor
from test_fluxo_navegador import _abrir_navegador, capturas  # noqa: F401  (fixture reutilizada)

pytestmark = pytest.mark.e2e

H = {"X-Episteme": "1"}


def _sem_rolagem_horizontal(p, seletor: str) -> None:
    larguras = p.eval_on_selector(seletor, "el => [el.scrollWidth, el.clientWidth]")
    assert larguras[0] <= larguras[1] + 1, f"{seletor}: rolagem horizontal ({larguras})"


def _acoes_visiveis(p, dialogo) -> None:
    caixa = dialogo.locator(".acoes").last.bounding_box()
    vp = p.viewport_size
    assert caixa is not None and caixa["y"] + caixa["height"] <= vp["height"] + 1, "ações do modal fora da tela"


def test_fluxo_006a(tmp_path, capturas):  # noqa: F811
    from playwright.sync_api import expect, sync_playwright

    pdf = gerar_pdf([
        ["DOCUMENTO SINTÉTICO, não é uma publicação real.", "Saude mental policial e um tema central."],
        ["Segunda página sintética para a rotação."],
    ], titulo_info="Documento sintético 006-A")
    sha_original = hashlib.sha256(pdf).hexdigest()

    srv = Servidor(tmp_path / "home")
    token = srv.iniciar()
    try:
        with sync_playwright() as pw:
            nav = _abrir_navegador(pw)
            ctx = nav.new_context(viewport={"width": 1280, "height": 650}, locale="pt-BR", color_scheme="light")
            p = ctx.new_page()
            erros_console = []
            p.on("console", lambda m: erros_console.append(m.text) if m.type == "error" else None)
            base = f"http://127.0.0.1:{PORTA}"
            p.goto(f"{base}/entrar?t={token}")
            api = p.request

            # Preparação pela API (mesma sessão do navegador)
            pid = api.post(f"{base}/api/projetos", headers=H, data={"titulo": "Projeto sintético 006-A", "tipo": "livre"}).json()["id"]
            r = api.post(f"{base}/api/documentos/importar", headers=H,
                         multipart={"arquivos": {"name": "sintetico-006a.pdf", "mimeType": "application/pdf", "buffer": pdf}})
            did = r.json()["resultados"][0]["documento_id"]
            api.put(f"{base}/api/documentos/{did}/metadados", headers=H, data={
                "titulo": "Estudo sintético", "autores": ["Souza, Ana"], "ano": "2020", "tipo_documento": "livro",
                "editora": "Editora Sintética", "local_publicacao": "São Paulo"})
            for _ in range(100):
                if api.get(f"{base}/api/documentos/{did}").json().get("estado_indexacao") == "indexado":
                    break
                time.sleep(0.2)
            fich = api.post(f"{base}/api/fichamentos", headers=H, data={
                "projeto_id": pid, "modalidade": "citacoes", "documento_id": did, "titulo": "Fichamento 006-A",
                "trechos": [{"tipo": "citacao_direta", "texto": "",
                             "fonte": {"documento_id": did, "pagina": 1, "trecho": "Saude mental policial e um tema central e já resolvido."}}]}).json()
            assert fich["trechos"][0]["integridade"]["estado"] == "bloqueada"
            p.evaluate("pid => localStorage.setItem('episteme.projetoAtivo', pid)", pid)
            p.reload()

            # §2: citação adulterada → sem cópia válida; exportação definitiva recusada com pendências
            p.goto(f"{base}/#/fichamentos/{fich['id']}")
            item = p.locator(".item-trecho").first
            expect(item).to_contain_text("Não localizada")
            expect(item.get_by_role("button", name="Copiar citação (ABNT)")).to_have_count(0)
            expect(item.get_by_role("button", name="Copiar como rascunho")).to_be_visible()
            p.get_by_role("button", name="DOCX").first.click()
            pend = p.get_by_role("dialog")
            expect(pend).to_contain_text("Exportar como rascunho")
            capturas(p, "40-exportacao-bloqueada-com-pendencias")
            _acoes_visiveis(p, pend)
            pend.get_by_role("button", name="Voltar e conferir").click()
            # conferência com divergência exige justificativa
            item.get_by_role("button", name="Conferir no original").click()
            expect(item.get_by_role("button", name="Confere com o original")).to_be_disabled()

            # §9: conceito com definição digitada como citação direta corrigida para paráfrase
            con = api.post(f"{base}/api/projetos/{pid}/conceitos", headers=H, data={"nome": "Saúde mental policial"}).json()
            api.post(f"{base}/api/conceitos/{con['id']}/definicoes", headers=H, data={
                "natureza": "citacao_direta", "texto": "Saude mental policial e um tema central.", "autor": "Souza", "ano": "2020",
                "fonte": {"documento_id": did, "pagina": 1, "trecho": "Saude mental policial e um tema central."}})
            p.goto(f"{base}/#/evidencias/conceitos")
            p.get_by_role("button", name="Saúde mental policial").click()
            p.get_by_role("button", name="Editar definição").click()
            ed = p.get_by_role("dialog", name="Editar definição")
            _sem_rolagem_horizontal(p, ".modal")
            _acoes_visiveis(p, ed)
            ed.get_by_label("Natureza").select_option("parafrase")
            ed.get_by_label("Sua redação").fill("O tema da saúde mental do policial ocupa posição central (síntese do pesquisador).")
            capturas(p, "41-editar-definicao")
            ed.get_by_role("button", name="Salvar", exact=True).click()
            expect(p.locator(".item-trecho").first).to_contain_text("Paráfrase")
            expect(p.get_by_text("versão 3")).to_be_visible()  # criação da definição (2) e correção (3)

            # §10: rótulo singular correto
            arg = api.post(f"{base}/api/projetos/{pid}/argumentos", headers=H, data={"enunciado": "Argumento sintético"}).json()
            p.goto(f"{base}/#/evidencias/argumentos")
            p.get_by_role("button", name="Argumento sintético").click()
            p.get_by_text("Vincular evidência").click()
            opcoes = p.get_by_label("Relação com o argumento").locator("option").all_inner_texts()
            assert "Favorável" in opcoes and not any("Favorávei" in o for o in opcoes)
            assert arg["id"]

            # §4: responsividade dos formulários principais em 1280×650
            p.goto(f"{base}/#/evidencias/matrizes")
            p.get_by_role("button", name="Nova matriz").click()
            nm = p.get_by_role("dialog")
            _sem_rolagem_horizontal(p, ".modal")
            _acoes_visiveis(p, nm)
            nm.get_by_label("Título").fill("Matriz sintética com um título deliberadamente longo para verificar a quebra de linha")
            nm.get_by_role("button", name="Criar").click()
            p.get_by_role("button", name="Linha", exact=True).click()
            al = p.get_by_role("dialog")
            _sem_rolagem_horizontal(p, ".modal")
            al.get_by_role("button", name="Fichamento 006-A", exact=False).first.click()
            expect(al.get_by_role("button", name="Criar linha")).to_be_visible()
            _sem_rolagem_horizontal(p, ".modal")
            _acoes_visiveis(p, al)
            capturas(p, "42-previa-mapeamento")
            al.get_by_role("button", name="Criar linha").click()
            expect(p.locator(".grade-matriz tbody tr")).to_have_count(1)

            # §11: rotação de visualização, persistida, sem alterar o PDF
            p.goto(f"{base}/#/documentos/{did}")
            canvas = p.locator(".pagina-pdf canvas")
            expect(canvas).to_be_visible()
            p.get_by_role("button", name="Página inteira").click()
            p.wait_for_timeout(400)
            antes = canvas.bounding_box()
            p.get_by_role("button", name="Girar 90° à direita").click()
            p.wait_for_timeout(600)
            depois = canvas.bounding_box()
            assert (antes["width"] > antes["height"]) != (depois["width"] > depois["height"]), (antes, depois)
            capturas(p, "43-rotacao-de-visualizacao")
            p.wait_for_timeout(1200)  # gravação com atraso
            p.reload()
            expect(p.get_by_text("90°")).to_be_visible()
            p.get_by_role("button", name="Restaurar orientação original").click()
            p.wait_for_timeout(1200)
            assert api.get(f"{base}/api/documentos/{did}/leitura").json()["rotacao"] == 0
            original = api.get(f"{base}/api/documentos/{did}/arquivo").body()
            assert hashlib.sha256(original).hexdigest() == sha_original

            ctx.close()
            nav.close()
            assert [e for e in erros_console if "401" not in e and "409" not in e] == []
    finally:
        srv.parar()
