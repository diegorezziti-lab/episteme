"""Fluxo de ponta a ponta da v0.3.0 com navegador real (somente dados sintéticos).

Cobre: destino explícito da importação, estado "Não pesquisável — requer OCR", fila de
trabalho no rodapé (pausar/continuar), fichamento criado a partir de um trecho selecionado no
visualizador com conferência automática da citação, matriz de evidências com linha vinda do
fichamento e fonte por célula, revisão centralizada de metadados e menu em modo ícones.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from corpus_sintetico import sem_texto
from pdf_sintetico import gerar_pdf
from servidor_teste import PORTA, Servidor
from test_fluxo_navegador import _abrir_navegador, capturas  # noqa: F401  (fixture reutilizada)

pytestmark = pytest.mark.e2e


def test_fluxo_v030(tmp_path, capturas):  # noqa: F811
    from playwright.sync_api import expect, sync_playwright

    pdfs = tmp_path / "pdfs"
    pdfs.mkdir()
    (pdfs / "artigo-sintetico-fichamento.pdf").write_bytes(gerar_pdf(
        [["DOCUMENTO SINTÉTICO, não é uma publicação real.",
          "O acompanhamento psicológico contínuo reduz afastamentos.",
          "Esta frase existe apenas para o teste automatizado."]],
        titulo_info="Artigo sintético para fichamento",
    ))
    (pdfs / "livro-sem-texto.pdf").write_bytes(sem_texto(2))

    srv = Servidor(tmp_path / "home")
    token = srv.iniciar()
    try:
        with sync_playwright() as pw:
            nav = _abrir_navegador(pw)
            ctx = nav.new_context(viewport={"width": 1600, "height": 900}, locale="pt-BR", color_scheme="light")
            p = ctx.new_page()
            erros_console = []
            p.on("console", lambda m: erros_console.append(m.text) if m.type == "error" else None)
            base = f"http://127.0.0.1:{PORTA}"
            p.goto(f"{base}/entrar?t={token}")

            # Projeto
            p.goto(f"{base}/#/projetos/novo")
            p.get_by_role("dialog").get_by_label("Título").fill("Projeto sintético v0.3.0")
            p.get_by_role("dialog").get_by_role("button", name="Criar projeto").click()
            expect(p.locator("#seletor-projeto option:checked")).to_have_text("Projeto sintético v0.3.0")

            # BIB-012: o destino é mostrado antes de confirmar; padrão = somente biblioteca central
            p.get_by_role("link", name="Biblioteca").click()
            p.locator("#entrada-pdf").set_input_files([str(f) for f in sorted(pdfs.iterdir())])
            dialogo = p.get_by_role("dialog")
            expect(dialogo.get_by_label("Somente a biblioteca central")).to_be_checked()
            # 006-A: o resumo do destino foi reescrito (texto alterado, mesma regra)
            expect(dialogo).to_contain_text("Sem vínculo com projeto")
            dialogo.get_by_label("Biblioteca central e projeto ativo").check()
            expect(dialogo).to_contain_text("Vínculo com o projeto “Projeto sintético v0.3.0”")
            capturas(p, "30-destino-da-importacao")
            dialogo.get_by_role("button", name="Importar", exact=True).click()
            linhas = p.locator("table[aria-label=Documentos] tbody tr")
            # INT-007: documento sem nenhuma página com texto não recebe cor de sucesso
            expect(linhas.filter(has_text="livro-sem-texto.pdf")).to_contain_text("Não pesquisável — requer OCR", timeout=20000)
            expect(linhas.filter(has_text="livro-sem-texto.pdf").locator(".chip.sucesso")).to_have_count(0)
            expect(linhas.filter(has_text="artigo-sintetico-fichamento.pdf").locator(".chip.sucesso", has_text="Pesquisável")).to_be_visible(timeout=20000)

            # SIS-002: fila no rodapé, pausa persistente e retomada
            p.get_by_role("button", name="Indexação: em dia").click()
            fila = p.get_by_role("dialog")
            fila.get_by_role("button", name="Pausar indexação").click()
            expect(fila.get_by_role("button", name="Continuar indexação")).to_be_visible()
            capturas(p, "31-fila-de-trabalho")
            fila.get_by_role("button", name="Continuar indexação").click()
            expect(fila.get_by_role("button", name="Pausar indexação")).to_be_visible()
            p.keyboard.press("Escape")
            if fila.is_visible():
                fila.get_by_role("button", name="Fechar").first.click()

            # FIC-001/004: fichar um trecho selecionado no visualizador
            linhas.filter(has_text="artigo-sintetico-fichamento.pdf").get_by_role("link", name="Abrir").click()
            p.get_by_role("button", name="Página inteira").click()
            alvo = p.locator(".textLayer span", has_text="reduz afastamentos")
            expect(alvo).to_be_visible()
            p.wait_for_timeout(300)
            caixa = alvo.bounding_box()
            p.mouse.move(caixa["x"] + 2, caixa["y"] + caixa["height"] / 2)
            p.mouse.down()
            p.mouse.move(caixa["x"] + caixa["width"] - 2, caixa["y"] + caixa["height"] / 2, steps=6)
            p.mouse.up()
            p.get_by_role("toolbar", name="Ações para o trecho selecionado").get_by_role("button", name="Fichar").click()
            novo = p.get_by_role("dialog")
            novo.get_by_label("Modalidade ou modelo").select_option(label="Fichamento de citações")
            expect(novo.get_by_label("O trecho selecionado entra como")).to_have_value("citacao_direta")
            novo.get_by_role("button", name="Criar fichamento").click()
            expect(p.get_by_role("heading", name="Itens do fichamento (1)")).to_be_visible()
            item = p.locator(".item-trecho").first
            expect(item).to_contain_text("Localizada no texto extraído")
            expect(item).to_contain_text("pág. física 1")
            expect(item).to_contain_text("não conferido")
            # 006-A: a caixa "Conferi no original" virou a conferência humana com resultado explícito
            item.get_by_role("button", name="Conferir no original").click()
            item.get_by_role("button", name="Confere com o original").click()
            expect(item).to_contain_text("conferido no original")
            expect(p.get_by_role("button", name="DOCX").first).to_be_visible()  # exportação passou a ser botão (bloqueio/rascunho)
            capturas(p, "32-fichamento-com-citacao-conferida")

            # EVI-001/002/007: matriz com linha a partir do fichamento e fontes por célula
            p.get_by_role("link", name="Evidências").click()
            p.get_by_role("button", name="Nova matriz").click()
            nm = p.get_by_role("dialog")
            nm.get_by_label("Título").fill("Caracterização dos estudos (sintético)")
            nm.get_by_role("button", name="Criar").click()
            expect(p.locator(".grade-matriz")).to_be_visible()
            p.get_by_role("button", name="Linha", exact=True).click()
            p.get_by_role("dialog").get_by_role("button", name="Fichamento de citações", exact=False).first.click()
            # 006-A: prévia do mapeamento antes de criar a linha
            p.get_by_role("dialog").get_by_role("button", name="Criar linha").click()
            expect(p.locator(".grade-matriz tbody tr")).to_have_count(1)
            capturas(p, "33-matriz-de-evidencias")
            p.locator(".grade-matriz tbody td.celula").nth(1).click()
            editor = p.get_by_role("complementary", name="Célula", exact=False)
            expect(editor).to_be_visible()

            # BIB-014: revisão centralizada
            p.get_by_role("link", name="Revisão de metadados").click()
            expect(p.get_by_role("heading", name="Revisão de metadados")).to_be_visible()
            p.get_by_role("button", name="livro-sem-texto", exact=False).first.click()
            expect(p.get_by_text("nunca é usado como título")).to_be_visible()
            capturas(p, "34-revisao-de-metadados")

            # UX-013: menu em modo ícones e de volta
            p.get_by_role("button", name="Recolher o menu para ícones").click()
            expect(p.locator(".menu.compacto")).to_be_visible()
            p.get_by_role("button", name="Expandir o menu").click()
            expect(p.locator(".menu.compacto")).to_have_count(0)

            ctx.close()
            nav.close()
            assert [e for e in erros_console if "401" not in e] == []
    finally:
        srv.parar()
