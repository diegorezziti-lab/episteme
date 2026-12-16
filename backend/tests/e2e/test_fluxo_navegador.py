"""Teste de ponta a ponta com navegador real (Playwright).

Executa o Episteme como processo separado (igual ao uso real), em pasta temporária,
e percorre o fluxo do Incremento A pela interface.

    uv run pytest -m e2e                     # usa Chrome/Edge instalado
    EPISTEME_CAPTURAS=../docs/capturas uv run pytest -m e2e   # também salva capturas

Navegador: variável EPISTEME_NAVEGADOR (caminho do executável) ou canal
"msedge" no Windows / "chrome" nos demais sistemas.
"""

from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from pdf_sintetico import gerar_pdf  # noqa: E402

pytestmark = pytest.mark.e2e
PORTA = 8799
RAIZ_BACKEND = Path(__file__).resolve().parents[2]


def _porta_aberta(porta: int) -> bool:
    with socket.socket() as s:
        s.settimeout(0.3)
        return s.connect_ex(("127.0.0.1", porta)) == 0


class Servidor:
    def __init__(self, home: Path):
        self.home = home
        self.proc: subprocess.Popen | None = None

    def iniciar(self) -> str:
        env = {**os.environ, "EPISTEME_HOME": str(self.home), "PYTHONIOENCODING": "utf-8"}
        self.proc = subprocess.Popen(
            [sys.executable, "-m", "episteme", "iniciar", "--sem-navegador", "--porta", str(PORTA)],
            cwd=RAIZ_BACKEND, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        )
        inst = self.home / "execucao" / "instancia.json"
        for _ in range(150):
            if inst.exists() and _porta_aberta(PORTA):
                return json.loads(inst.read_text(encoding="utf-8"))["token"]
            if self.proc.poll() is not None:
                raise RuntimeError(self.proc.stdout.read().decode("utf-8", "replace"))
            time.sleep(0.1)
        raise TimeoutError("servidor não iniciou")

    def parar(self):
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            self.proc.wait(timeout=10)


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
            expect(p.get_by_text("IA local: não incluída nesta versão")).to_be_visible()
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
            p.get_by_label("Texto").fill("Registro de exemplo: usar somente documentos públicos no MVP.")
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
            expect(p.get_by_text("Resultado da importação")).to_be_visible()
            expect(p.get_by_text("nao-e-pdf.pdf: erro")).to_be_visible()
            expect(p.get_by_text("estudo-sintetico-saude-mental.pdf: importado (3 pág.)")).to_be_visible()
            # duplicata
            p.locator("#entrada-pdf").set_input_files(str(pdfs / "norma-sintetica.pdf"))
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
            expect(p.get_by_text("de 3")).to_be_visible()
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
            for _ in range(50):
                if not _porta_aberta(PORTA):
                    break
                time.sleep(0.1)
            assert not _porta_aberta(PORTA), "o serviço deveria ter sido encerrado"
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
