"""Fluxo de ponta a ponta da v0.2.1 (consolidação da biblioteca) com navegador real.

Cobre: árvore de coleções na lateral, classificação em lote, etiqueta criada pelo
autocompletar, abas do painel, transparência da indexação, paginação editorial com página
dupla, busca por frase exata atravessando quebra de linha (servidor e visualizador),
hifenização de fim de linha, página editorial do destaque e significado das cores.
Somente dados sintéticos.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from pdf_sintetico import gerar_pdf
from servidor_teste import PORTA, Servidor
from test_fluxo_navegador import _abrir_navegador, capturas  # noqa: F401  (fixture reutilizada)

pytestmark = pytest.mark.e2e


def test_fluxo_v021(tmp_path, capturas):  # noqa: F811
    from playwright.sync_api import expect, sync_playwright

    pdfs = tmp_path / "pdfs"
    pdfs.mkdir()
    (pdfs / "artigo-sintetico-hifenizado.pdf").write_bytes(gerar_pdf(
        [
            ["CAPA (sem número) — DOCUMENTO SINTÉTICO, não é uma publicação real"],
            ["Texto fictício para testes. A atenção à saúde",
             "mental do profissional exige ações de pre-",
             "venção e acompanhamento contínuo.",
             "O bem-estar é citado aqui apenas como exemplo."],
            ["Nesta página a expressão saúde mental aparece em uma só linha."],
            ["Página final, sem a expressão procurada."],
        ],
        titulo_info="Artigo sintético hifenizado",
    ))
    (pdfs / "segundo-documento-sintetico.pdf").write_bytes(gerar_pdf(
        [["Segundo documento sintético para a classificação em lote."]],
        titulo_info="Segundo documento sintético",
    ))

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

            p.get_by_role("link", name="Biblioteca").click()
            p.locator("#entrada-pdf").set_input_files([str(f) for f in sorted(pdfs.iterdir())])
            # v0.3.0 (BIB-012): destino explícito; padrão = somente a biblioteca central
            p.get_by_role("dialog").get_by_role("button", name="Importar", exact=True).click()
            linhas = p.locator("table[aria-label=Documentos] tbody tr")
            expect(linhas.filter(has_text="Pesquisável")).to_have_count(2, timeout=20000)

            # BIB-001/002: coleção e subcoleção na árvore lateral
            lateral = p.get_by_role("navigation", name="Organização da biblioteca")
            lateral.get_by_role("button", name="Nova coleção").click()
            lateral.get_by_label("Nome da nova coleção").fill("Revisão de literatura")
            lateral.get_by_label("Nome da nova coleção").press("Enter")
            lateral.get_by_role("button", name="Revisão de literatura").hover()
            lateral.get_by_role("button", name="Nova subcoleção em Revisão de literatura").click()
            lateral.get_by_label("Nome da nova coleção").fill("Métodos")
            lateral.get_by_label("Nome da nova coleção").press("Enter")
            expect(lateral.get_by_role("button", name="Métodos")).to_be_visible()

            # BIB-003: classificação em lote (coleção + etiqueta nova), com resumo do resultado
            p.get_by_label("Selecionar todos os documentos desta visualização").check()
            barra = p.get_by_role("toolbar", name="Ações para os documentos selecionados")
            expect(barra).to_contain_text("2 selecionado(s)")
            barra.get_by_role("button", name="Adicionar a coleções / etiquetas").click()
            dialogo = p.get_by_role("dialog")
            dialogo.get_by_label("Métodos").check()
            dialogo.get_by_label("Etiqueta").fill("lote-teste")
            dialogo.get_by_role("option", name="Criar etiqueta").click()
            capturas(p, "21-classificacao-em-lote")
            dialogo.get_by_role("button", name="Adicionar em 2 documento(s)").click()
            expect(dialogo).to_contain_text("4 vínculo(s) novo(s)")
            dialogo.get_by_role("button", name="Fechar").click()
            lateral.get_by_role("button", name="Métodos").click()
            expect(linhas).to_have_count(2)
            expect(lateral.get_by_role("button", name="lote-teste")).to_contain_text("2")
            capturas(p, "20-lateral-colecoes-etiquetas")
            lateral.get_by_role("button", name="Todos os documentos").click()

            # UX-009 / INT-004: abas do painel e transparência da indexação
            p.get_by_role("row", name="artigo-sintetico-hifenizado.pdf").click()
            painel = p.get_by_role("complementary", name="Painel de propriedades")
            painel.get_by_role("tab", name="Detalhes técnicos").click()
            expect(painel).to_contain_text("4 no arquivo · 4 processadas · 4 pesquisáveis")
            expect(painel).to_contain_text("unidas por presunção")
            capturas(p, "22-detalhes-tecnicos-indexacao")

            # INT-001: paginação editorial — capa sem número, depois página dupla (10–11, 12–13)
            painel.get_by_role("tab", name="Metadados").click()
            painel.get_by_text("Paginação editorial").click()
            form = painel.get_by_role("form", name="Cadastrar paginação por intervalo")
            form.get_by_label("Tipo").select_option("sem_numero")
            form.get_by_role("button", name="Aplicar").click()
            expect(painel.locator(".tabela-paginacao tbody tr").first).to_contain_text("sem número")
            form.get_by_label("Da página física").fill("2")
            form.get_by_label("Até a página física").fill("3")
            form.get_by_label("Tipo").select_option("sequencia")
            form.get_by_label("Página editorial inicial").fill("10")
            form.get_by_label("Páginas editoriais por página física").select_option("2")
            form.get_by_role("button", name="Aplicar").click()
            expect(painel.locator(".tabela-paginacao tbody tr").nth(1)).to_contain_text("p. 10–11")
            expect(painel.locator(".tabela-paginacao tbody tr").nth(2)).to_contain_text("p. 12–13")
            expect(painel.locator(".tabela-paginacao tbody tr").nth(3)).to_contain_text("Não identificada")
            capturas(p, "23-paginacao-editorial")

            # INT-002/003: hifenização unida e frase exata atravessando quebra de linha
            p.get_by_label("Buscar no texto dos documentos").fill("prevenção")
            p.get_by_label("Buscar no texto dos documentos").press("Enter")
            expect(p.locator(".totais-busca")).to_contain_text("1 página(s)")
            p.get_by_label("Termos da busca").fill('"saúde mental"')
            p.get_by_label("Termos da busca").press("Enter")
            expect(p.get_by_text("Busca por frase exata")).to_be_visible()
            expect(p.locator(".totais-busca")).to_contain_text("1 documento(s)")
            expect(p.locator(".totais-busca")).to_contain_text("2 página(s)")
            expect(p.locator(".totais-busca")).to_contain_text("2 ocorrência(s)")
            p.get_by_label("Agrupar por documento").click()
            expect(p.get_by_label("Agrupar por documento")).to_be_checked()
            expect(p.locator(".grupo-busca")).to_have_count(1)
            expect(p.locator(".grupo-busca")).to_contain_text("2 página(s) · 2 ocorrência(s)")
            p.get_by_role("button", name="Mais contexto").first.click()
            expect(p.locator(".texto-pagina").first).to_be_visible()
            capturas(p, "24-busca-frase-exata-agrupada")
            p.reload()
            expect(p.get_by_label("Agrupar por documento")).to_be_checked()  # opção preservada no endereço
            p.locator(".grupo-busca .chip", has_text="pág. física 2").click()  # v0.3.0 (INT-005): rótulo explícito de página física

            # Visualizador: a frase inteira é uma ocorrência, mesmo dividida em duas linhas
            expect(p.locator("#pagina-atual")).to_have_value("2")
            expect(p.get_by_text("Nesta página: 1 de 1.")).to_be_visible()
            expect(p.locator(".ocorrencia.atual").first).to_be_visible()
            expect(p.locator(".visualizador-barra")).to_contain_text("p. 10–11")
            capturas(p, "25-visualizador-frase-entre-linhas")

            # UX-011 + INT-001: destaque em página física dupla → página editorial ambígua, registro manual
            p.get_by_role("button", name="Página inteira").click()
            linha = p.locator(".textLayer span", has_text="bem-estar")
            expect(linha).to_be_visible()
            p.wait_for_timeout(300)
            caixa = linha.bounding_box()
            p.mouse.move(caixa["x"] + 2, caixa["y"] + caixa["height"] / 2)
            p.mouse.down()
            p.mouse.move(caixa["x"] + caixa["width"] - 2, caixa["y"] + caixa["height"] / 2, steps=6)
            p.mouse.up()
            p.get_by_role("button", name="Destacar em amarelo").click()
            p.get_by_role("tab", name="Destaques (1)").click()
            leitura = p.get_by_role("complementary", name="Painel de leitura")
            expect(leitura).to_contain_text("ambígua: a página física contém p. 10–11")
            leitura.get_by_role("button", name="registrar").click()
            leitura.get_by_label("Página editorial", exact=True).fill("11")
            leitura.get_by_role("button", name="Salvar", exact=True).click()
            expect(leitura).to_contain_text("p. 11 (registrada neste destaque)")
            leitura.get_by_role("button", name="Significado das cores").click()
            leitura.get_by_label("Significado da cor Amarelo").fill("Definição")
            leitura.get_by_label("Significado da cor Amarelo").press("Enter")
            expect(leitura.get_by_role("button", name="Definição (1)")).to_be_visible()
            leitura.get_by_role("button", name="Definição (1)").click()
            expect(leitura.locator(".lista-destaques > li")).to_have_count(1)
            capturas(p, "26-cores-e-pagina-editorial-do-destaque")

            ctx.close()
            nav.close()
            assert [e for e in erros_console if "401" not in e] == []
    finally:
        srv.parar()
