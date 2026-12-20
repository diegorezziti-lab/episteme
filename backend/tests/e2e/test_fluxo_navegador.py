"""Teste de ponta a ponta com navegador real (Playwright).

Executa o Episteme como processo separado (igual ao uso real), em pasta temporária,
e percorre o fluxo do Incremento A pela interface.

    uv run pytest -m e2e                     # usa Chrome/Edge instalado
    EPISTEME_CAPTURAS=../docs/capturas uv run pytest -m e2e   # também salva capturas

Navegador: variável EPISTEME_NAVEGADOR (caminho do executável) ou canal
"msedge" no Windows / "chrome" nos demais sistemas.
"""

from __future__ import annotations

import os
import socket
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from pdf_sintetico import gerar_pdf
from servidor_teste import PORTA, Servidor, aguardar_porta_fechada

pytestmark = pytest.mark.e2e


def _abrir_navegador(pw):
    exe = os.environ.get("EPISTEME_NAVEGADOR")
    if exe:
        return pw.chromium.launch(executable_path=exe)
    return pw.chromium.launch(channel="msedge" if sys.platform == "win32" else "chrome")


@pytest.fixture
def capturas():
    pasta = os.environ.get("EPISTEME_CAPTURAS")
    if not pasta:
        return lambda *_a, **_k: None
    destino = Path(pasta).resolve()
    destino.mkdir(parents=True, exist_ok=True)

    def salvar(pagina, nome: str):
        # Avisos temporários são ocultados só na captura, para não cobrir a tela.
        pagina.add_style_tag(content=".avisos-flutuantes{display:none!important}")
        pagina.wait_for_timeout(400)
        pagina.screenshot(path=str(destino / f"{nome}.png"))
        pagina.evaluate("document.querySelectorAll('style').forEach(s => s.textContent.includes('avisos-flutuantes{display:none') && s.remove())")

    return salvar


def test_fluxo_completo_incremento_a(tmp_path, capturas):
    from playwright.sync_api import expect, sync_playwright

    pdfs = tmp_path / "pdfs"
    pdfs.mkdir()
    (pdfs / "estudo-sintetico-saude-mental.pdf").write_bytes(gerar_pdf([
        ["DOCUMENTO SINTÉTICO PARA TESTES — não é uma publicação real", "",
         "Saúde mental de profissionais de segurança pública:", "um texto fictício para demonstrar o visualizador.",
         "", "Página 1 de 3"],
        ["Seção 2 — Método (fictício)", "", "Este conteúdo foi gerado automaticamente.", "Página 2 de 3"],
        ["Seção 3 — Considerações (fictício)", "", "Acentuação: avaliação, ação, psicológica, prevenção.", "Página 3 de 3"],
    ]))
    (pdfs / "norma-sintetica.pdf").write_bytes(gerar_pdf([
        ["NORMA SINTÉTICA Nº 0/2026 — documento fictício de teste", "", "Art. 1º Texto ilustrativo.", "Página 1 de 1"],
    ]))
    (pdfs / "nao-e-pdf.pdf").write_bytes(b"PK\x03\x04 isto nao e um pdf")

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

            # Sem token: API recusa e interface informa
            p.goto(base + "/")
            expect(p.get_by_text("Sessão inválida")).to_be_visible()

            p.goto(f"{base}/entrar?t={token}")
            expect(p.get_by_role("heading", name="Visão geral")).to_be_visible()
            expect(p.get_by_text("IA generativa: não incluída nesta versão")).to_be_visible()
            expect(p.get_by_text("Planejado").first).to_be_visible()
            capturas(p, "01-visao-geral-vazia")

            # Projeto A com nota
            p.get_by_role("button", name="Novo projeto").first.click()
            p.get_by_role("dialog").get_by_label("Título").fill("Dissertação PAAPM (exemplo)")
            p.get_by_label("Descrição (opcional)").fill("Projeto de demonstração com dados sintéticos.")
            p.get_by_role("dialog").get_by_role("button", name="Criar projeto").click()
            expect(p.get_by_role("heading", name="Dissertação PAAPM (exemplo)")).to_be_visible()
            p.get_by_role("button", name="Nova nota").click()
            p.get_by_label("Título da nota").fill("Decisão metodológica")
            p.get_by_label("Texto", exact=True).fill("Registro de exemplo: usar somente documentos públicos no MVP.")
            p.get_by_role("button", name="Salvar nota").click()
            expect(p.get_by_text("Registro de exemplo")).to_be_visible()

            # Projeto B com outra nota
            p.goto(f"{base}/#/projetos/novo")
            p.get_by_role("dialog").get_by_label("Título").fill("Artigo de revisão (exemplo)")
            p.get_by_label("Tipo de projeto").select_option("artigo")
            p.get_by_role("dialog").get_by_role("button", name="Criar projeto").click()
            expect(p.get_by_role("heading", name="Artigo de revisão (exemplo)")).to_be_visible()
            p.get_by_role("button", name="Nova nota").click()
            p.get_by_label("Título da nota").fill("Nota exclusiva do artigo")
            p.get_by_role("button", name="Salvar nota").click()
            expect(p.get_by_text("Nota exclusiva do artigo")).to_be_visible()
            expect(p.get_by_text("Decisão metodológica")).to_have_count(0)

            # Projeto A ativo; importar PDFs (múltiplos, inclusive um inválido)
            p.goto(f"{base}/#/projetos")
            p.get_by_role("link", name="Dissertação PAAPM (exemplo)").click()
            expect(p.get_by_text("Decisão metodológica")).to_be_visible()
            expect(p.get_by_text("Nota exclusiva do artigo")).to_have_count(0)
            p.get_by_role("button", name="Tornar ativo").click()
            capturas(p, "02-projeto-com-notas")

            p.get_by_role("link", name="Biblioteca").click()
            p.locator("#entrada-pdf").set_input_files([str(f) for f in sorted(pdfs.iterdir())])
            # v0.3.0 (BIB-012): o destino da importação é escolhido e confirmado antes de importar;
            # aqui se escolhe "central + projeto ativo", o comportamento que este fluxo usava na v0.2.x.
            p.get_by_role("dialog").get_by_label("Biblioteca central e projeto ativo").check()
            p.get_by_role("dialog").get_by_role("button", name="Importar", exact=True).click()
            expect(p.get_by_text("Resultado da importação")).to_be_visible()
            expect(p.get_by_text("nao-e-pdf.pdf: erro")).to_be_visible()
            expect(p.get_by_text("estudo-sintetico-saude-mental.pdf: importado (3 pág.)")).to_be_visible()
            # duplicata
            p.locator("#entrada-pdf").set_input_files(str(pdfs / "norma-sintetica.pdf"))
            # v0.3.0 (BIB-012): o destino da importação é escolhido e confirmado antes de importar;
            # aqui se escolhe "central + projeto ativo", o comportamento que este fluxo usava na v0.2.x.
            p.get_by_role("dialog").get_by_label("Biblioteca central e projeto ativo").check()
            p.get_by_role("dialog").get_by_role("button", name="Importar", exact=True).click()
            expect(p.get_by_text("norma-sintetica.pdf: já existia")).to_be_visible()
            expect(p.locator("table[aria-label=Documentos] tbody tr")).to_have_count(2)

            # Metadados no painel direito
            p.get_by_role("row", name="estudo-sintetico-saude-mental.pdf").click()
            expect(p.get_by_text("Ainda não preenchidos")).to_be_visible()
            p.locator("#meta-titulo").fill("Saúde mental em segurança pública: texto sintético")
            p.locator("#meta-autores").fill("EXEMPLO, Autora Fictícia\nTESTE, Autor")
            p.locator("#meta-ano").fill("2026")
            p.locator("#meta-tipo").select_option("artigo")
            p.get_by_role("button", name="Salvar metadados").click()
            expect(p.get_by_text("Metadados salvos (versão 1)")).to_be_visible()
            expect(p.get_by_role("cell", name="EXEMPLO, Autora Fictícia; TESTE, Autor")).to_be_visible()
            capturas(p, "03-biblioteca-metadados")

            # Visualizador
            p.get_by_role("row", name="Saúde mental em segurança pública").get_by_role("link", name="Abrir").click()
            expect(p.get_by_text("de 3", exact=True)).to_be_visible()
            expect(p.locator(".visualizador-area canvas")).to_be_visible()
            p.wait_for_timeout(600)
            capturas(p, "04-visualizador-pagina-1")
            p.get_by_role("button", name="Próxima página").click()
            expect(p.get_by_role("img", name="Página 2 de 3")).to_be_visible()
            p.get_by_role("button", name="Aumentar zoom").click()
            # "Abrir externamente" não é clicado aqui para não abrir janelas durante os testes;
            # a rota é coberta em test_biblioteca.py e a abertura real é conferida manualmente no Windows.
            expect(p.get_by_role("toolbar").get_by_role("button", name="Abrir externamente")).to_be_visible()

            # Tema escuro
            p.get_by_role("link", name="Configurações").click()
            p.get_by_label("Escuro").check()
            assert p.evaluate("document.documentElement.dataset.tema") == "escuro"
            p.get_by_role("link", name="Visão geral").click()
            expect(p.get_by_role("heading", name="Visão geral")).to_be_visible()
            capturas(p, "05-visao-geral-tema-escuro")
            p.goto(f"{base}/#/biblioteca")
            p.get_by_role("row", name="Saúde mental em segurança pública").click()
            capturas(p, "06-biblioteca-tema-escuro")
            p.get_by_role("row", name="Saúde mental em segurança pública").get_by_role("link", name="Abrir").click()
            expect(p.locator(".visualizador-area canvas")).to_be_visible()
            p.wait_for_timeout(600)
            capturas(p, "07-visualizador-tema-escuro")
            p.goto(f"{base}/#/configuracoes")
            p.get_by_label("Claro").check()

            # Backup e restauração em pasta nova
            p.get_by_role("button", name="Criar backup agora").click()
            expect(p.get_by_text("Backup criado")).to_be_visible()
            p.get_by_role("button", name="Restaurar em pasta nova").click()
            p.get_by_role("button", name="Restaurar em pasta nova").last.click()
            expect(p.get_by_text("Restauração verificada")).to_be_visible()
            expect(p.get_by_text("confere com o manifesto")).to_be_visible()
            capturas(p, "08-backup-restauracao")

            # Reinício: dados persistem
            ctx.close()
            srv.parar()
            token = srv.iniciar()
            ctx = nav.new_context(viewport={"width": 1600, "height": 900}, locale="pt-BR")
            p = ctx.new_page()
            p.goto(f"{base}/entrar?t={token}")
            p.get_by_role("link", name="Projetos", exact=True).click()
            expect(p.get_by_role("link", name="Dissertação PAAPM (exemplo)")).to_be_visible()
            expect(p.get_by_role("link", name="Artigo de revisão (exemplo)")).to_be_visible()
            p.get_by_role("link", name="Biblioteca").click()
            expect(p.get_by_role("cell", name="EXEMPLO, Autora Fictícia; TESTE, Autor")).to_be_visible()

            # Exclusão com confirmação
            p.get_by_role("row", name="norma-sintetica.pdf").get_by_role("button", name="Excluir").click()
            expect(p.get_by_role("alertdialog")).to_be_visible()
            p.get_by_role("button", name="Excluir documento").click()
            expect(p.locator("table[aria-label=Documentos] tbody tr")).to_have_count(1)

            # Encerrar pela interface
            p.get_by_role("button", name="Encerrar").click()
            p.get_by_role("alertdialog").get_by_role("button", name="Encerrar").click()
            expect(p.get_by_text("Episteme encerrado")).to_be_visible()
            aguardar_porta_fechada()  # falha com mensagem se o serviço continuar escutando
            ctx.close()
            nav.close()
            assert [e for e in erros_console if "401" not in e] == []
    finally:
        srv.parar()


def test_fluxo_incremento_b(tmp_path, capturas):
    """Biblioteca científica: indexação, busca, sugestões, coleções, visualizador com busca,
    destaques e anotações por projeto, estado de leitura e verificação de originais."""
    from playwright.sync_api import expect, sync_playwright

    texto = (
        "A atenção psicológica ao profissional de segurança é um tema deste texto fictício. "
        "Estudos sintéticos sobre saúde mental indicam que o estresse ocupacional pode afetar o bem-estar."
    )
    linhas = [texto[i : i + 85] for i in range(0, len(texto), 85)]
    pdfs = tmp_path / "pdfs"
    pdfs.mkdir()
    (pdfs / "estudo-sintetico.pdf").write_bytes(gerar_pdf(
        [["DOCUMENTO SINTÉTICO — não é uma publicação real", "DOI: 10.9999/episteme.teste.001", "© 2022 Editora Fictícia"]]
        + [[f"Capítulo {n} (fictício)", *linhas] for n in range(1, 8)],
        titulo_info="Estudo sintético sobre atenção psicológica",
        autor_info="EXEMPLO, Autora Fictícia",
        sumario=[("Capítulo 1", 1), ("Capítulo 5", 5)],
    ))
    (pdfs / "relatorio-com-pagina-digitalizada.pdf").write_bytes(gerar_pdf(
        [["Relatório sintético: avaliação de programa (fictício)"], [], ["Conclusão: dados inexistentes, apenas teste."]]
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

            # Projeto com nome curto no seletor
            p.goto(f"{base}/#/projetos/novo")
            p.get_by_role("dialog").get_by_label("Título").fill("Dissertação de mestrado profissional sobre atenção psicológica (exemplo)")
            p.get_by_label("Nome curto (opcional)").fill("Dissertação (ex.)")
            p.get_by_role("dialog").get_by_role("button", name="Criar projeto").click()
            expect(p.get_by_text("Projeto ativo", exact=True).last).to_be_visible()  # o primeiro projeto já fica ativo
            expect(p.locator("#seletor-projeto option:checked")).to_have_text("Dissertação (ex.)")

            # Importação e indexação em segundo plano
            p.get_by_role("link", name="Biblioteca").click()
            p.locator("#entrada-pdf").set_input_files([str(f) for f in sorted(pdfs.iterdir())])
            # v0.3.0 (BIB-012): o destino da importação é escolhido e confirmado antes de importar;
            # aqui se escolhe "central + projeto ativo", o comportamento que este fluxo usava na v0.2.x.
            p.get_by_role("dialog").get_by_label("Biblioteca central e projeto ativo").check()
            p.get_by_role("dialog").get_by_role("button", name="Importar", exact=True).click()
            expect(p.get_by_text("Resultado da importação")).to_be_visible()
            linhas_tabela = p.locator("table[aria-label=Documentos] tbody tr")
            expect(linhas_tabela.filter(has_text="Pesquisável")).to_have_count(2, timeout=20000)
            # v0.3.0 (INT-007): documento com páginas sem texto passa a ser "Parcialmente pesquisável", com a contagem
            # de páginas pesquisáveis (antes: "Pesquisável · 1 pág. sem texto"). A informação verificada é a mesma.
            expect(linhas_tabela.filter(has_text="relatorio-com-pagina-digitalizada.pdf")).to_contain_text("Parcialmente pesquisável · 2/3 pág.")
            expect(p.get_by_text("Indexação: em dia")).to_be_visible(timeout=15000)

            # Sugestões de metadados: origem visível, aceitar e rejeitar
            p.get_by_role("row", name="estudo-sintetico.pdf").click()
            painel = p.get_by_role("complementary", name="Painel de propriedades")
            sugestoes = painel.locator(".lista-sugestoes li")
            expect(sugestoes.filter(has_text="Título:")).to_contain_text("Propriedades internas do PDF")
            expect(sugestoes.filter(has_text="DOI:")).to_contain_text("página 1")
            capturas(p, "10-sugestoes-de-metadados")
            sugestoes.filter(has_text="Título:").get_by_role("button", name="Aceitar").click()
            expect(p.get_by_text("1 campo(s) aprovado(s)")).to_be_visible()
            expect(p.locator("#meta-titulo")).to_have_value("Estudo sintético sobre atenção psicológica")
            sugestoes.filter(has_text="Ano:").get_by_role("button", name="Rejeitar").click()
            expect(sugestoes.filter(has_text="Ano:")).to_have_count(0)
            expect(p.locator("#meta-ano")).to_have_value("")

            # Coleções (árvore na lateral, v0.2.1) e etiquetas (autocompletar com criação)
            lateral = p.get_by_role("navigation", name="Organização da biblioteca")
            lateral.get_by_role("button", name="Nova coleção").click()
            lateral.get_by_label("Nome da nova coleção").fill("Referencial teórico")
            lateral.get_by_label("Nome da nova coleção").press("Enter")
            expect(lateral.get_by_role("button", name="Referencial teórico")).to_be_visible()
            capturas(p, "11-colecoes-e-etiquetas")
            p.get_by_role("row", name="Estudo sintético sobre atenção psicológica").click()
            painel.get_by_role("tab", name="Organização").click()
            painel.get_by_label("Adicionar a uma coleção").select_option(label="Referencial teórico")
            painel.get_by_role("button", name="Adicionar", exact=True).click()
            expect(painel.locator(".chip.acento", has_text="Referencial teórico")).to_be_visible()
            painel.get_by_label("Adicionar etiqueta").fill("ler depois")
            painel.get_by_role("option", name="Criar etiqueta").click()
            expect(painel.get_by_label("Remover etiqueta ler depois")).to_be_visible()
            painel.get_by_role("tab", name="Metadados").click()
            lateral.get_by_role("button", name="Referencial teórico").click()
            expect(linhas_tabela).to_have_count(1)
            p.get_by_label("Metadados incompletos").check()
            expect(linhas_tabela).to_have_count(1)
            capturas(p, "12-biblioteca-filtros")
            p.get_by_role("button", name="Limpar filtros").click()
            expect(linhas_tabela).to_have_count(2)

            # Busca global sem acentos, com resultado apontando a página
            p.get_by_label("Buscar no texto dos documentos").fill("saude mental")
            p.get_by_label("Buscar no texto dos documentos").press("Enter")
            expect(p.locator(".totais-busca")).to_contain_text("7 página(s)")
            expect(p.locator(".resultados-busca mark").first).to_have_text("saúde")
            capturas(p, "13-busca-no-texto")
            p.get_by_label("Termos da busca").fill('"saúde mental" NÃO capítulo')
            p.get_by_label("Termos da busca").press("Enter")
            expect(p.get_by_text("Nenhuma página encontrada.")).to_be_visible()
            p.get_by_label("Termos da busca").fill("estresse")
            p.get_by_label("Termos da busca").press("Enter")
            p.get_by_role("link", name="Estudo sintético sobre atenção psicológica").nth(2).click()

            # Visualizador: página certa, ocorrências, sumário
            expect(p.locator("#pagina-atual")).to_have_value("4")
            expect(p.get_by_text("Nesta página: 1 de 1.")).to_be_visible()
            expect(p.locator(".ocorrencia.atual")).to_have_count(1)
            capturas(p, "14-visualizador-busca-interna")
            p.get_by_role("button", name="Próxima ocorrência (F3)").click()
            expect(p.locator("#pagina-atual")).to_have_value("5")
            p.get_by_role("tab", name="Sumário").click()
            p.get_by_role("button", name="Capítulo 5").click()
            expect(p.locator("#pagina-atual")).to_have_value("6")
            p.get_by_role("button", name="Página inteira").click()

            # Seleção de texto → destaque verde → anotação
            linha = p.locator(".textLayer span").nth(2)
            expect(linha).to_be_visible()
            p.wait_for_timeout(300)
            caixa = linha.bounding_box()
            p.mouse.move(caixa["x"] + 2, caixa["y"] + caixa["height"] / 2)
            p.mouse.down()
            p.mouse.move(caixa["x"] + caixa["width"] - 2, caixa["y"] + caixa["height"] / 2, steps=6)
            p.mouse.up()
            expect(p.get_by_role("toolbar", name="Ações para o trecho selecionado")).to_be_visible()
            capturas(p, "15-selecao-de-texto")
            p.get_by_role("button", name="Destacar em verde").click()
            expect(p.locator(".destaque.cor-verde").first).to_be_visible()
            p.get_by_label("Anotar este destaque").fill("Interpretação minha: relacionar com o método.")
            p.get_by_label("Anotar este destaque").press("Enter")
            expect(p.get_by_text("Interpretação minha: relacionar com o método.")).to_be_visible()
            p.get_by_label("Anotação na página 6").fill("Conferir esta página com o original impresso.")
            p.get_by_role("button", name="Adicionar anotação").click()
            expect(p.get_by_text("Conferir esta página com o original impresso.")).to_be_visible()
            capturas(p, "16-destaque-e-anotacao")

            # Persistência: recarregar mantém destaques e reabre na última página
            p.goto(f"{base}/#/biblioteca")
            p.get_by_role("row", name="Estudo sintético sobre atenção psicológica").get_by_role("link", name="Abrir").click()
            expect(p.locator("#pagina-atual")).to_have_value("6")
            expect(p.get_by_role("tab", name="Destaques (1)")).to_be_visible()
            expect(p.locator(".destaque.cor-verde").first).to_be_visible()

            # Isolamento: sem projeto ativo, os destaques do projeto não aparecem
            p.locator("#seletor-projeto").select_option("")
            expect(p.get_by_role("tab", name="Destaques (0)")).to_be_visible()
            expect(p.locator(".destaque")).to_have_count(0)

            # Tema escuro no visualizador com destaques
            p.locator("#seletor-projeto").select_option(label="Dissertação (ex.)")
            expect(p.get_by_role("tab", name="Destaques (1)")).to_be_visible()
            p.goto(f"{base}/#/configuracoes")
            p.get_by_label("Escuro").check()
            p.get_by_role("button", name="Verificar originais").click()
            expect(p.get_by_text("2 original(is) verificado(s): nenhum problema.")).to_be_visible()
            capturas(p, "17-manutencao-tema-escuro")
            p.goto(f"{base}/#/biblioteca")
            p.get_by_role("row", name="Estudo sintético sobre atenção psicológica").get_by_role("link", name="Abrir").click()
            expect(p.locator(".destaque.cor-verde").first).to_be_visible()
            capturas(p, "18-visualizador-tema-escuro")
            p.goto(f"{base}/#/configuracoes")
            p.get_by_label("Claro").check()

            ctx.close()
            nav.close()
            assert [e for e in erros_console if "401" not in e] == []
    finally:
        srv.parar()


def test_servico_nao_escuta_fora_do_loopback(tmp_path):
    srv = Servidor(tmp_path / "home")
    srv.iniciar()
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            try:
                s.connect(("10.254.254.254", 1))  # UDP: não envia pacotes; só descobre o IP local
                ip_local = s.getsockname()[0]
            except OSError:
                pytest.skip("sem interface de rede não-loopback")
        if ip_local.startswith("127."):
            pytest.skip("sem interface de rede não-loopback")
        with socket.socket() as c:
            c.settimeout(0.5)
            assert c.connect_ex((ip_local, PORTA)) != 0, f"porta acessível por {ip_local}"
    finally:
        srv.parar()
