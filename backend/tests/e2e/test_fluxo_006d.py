"""Fluxo de ponta a ponta da etapa 006-D com navegador real (dados sintéticos).

Cobre: tela Busca com modalidade lexical por padrão e, quando há um modelo local configurado em
EPISTEME_MODELO_SEMANTICO (ou instalado em /tmp/mhome/modelos), semântica e híbrida com aviso de
que similaridade não é confiabilidade; sem modelo, a modalidade aparece como indisponível e a lexical
funciona. Histórico de versões da estratégia com restauração como nova versão; histórico detalhado da
célula; posição da grade da matriz preservada entre navegações; formato da citação na faixa limítrofe
com decisão do pesquisador; e ausência de rolagem horizontal nas telas novas em janela estreita.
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
from test_fluxo_navegador import _abrir_navegador, capturas  # noqa: F401  (fixture reutilizada)

pytestmark = pytest.mark.e2e
H = {"X-Episteme": "1"}
MODELO_PADRAO = Path("/tmp/mhome/modelos/multilingual-e5-small-qint8")
FRASE = ("Os policiais militares relatam estresse ocupacional persistente, associado a jornadas longas, a eventos criticos "
         "frequentes e a escassez de apoio institucional, o que compromete a saude mental das equipes ao longo da carreira toda.")


def _sem_rolagem_horizontal(p, seletor: str) -> None:
    larguras = p.eval_on_selector(seletor, "el => [el.scrollWidth, el.clientWidth]")
    if larguras[0] > larguras[1] + 1:  # aponta os elementos que ultrapassam a largura, para o diagnóstico
        largos = p.eval_on_selector(seletor, """el => { const lim = el.getBoundingClientRect().right + 1;
            return [...el.querySelectorAll('*')].filter(x => x.getBoundingClientRect().right > lim)
              .slice(0, 8).map(x => x.tagName + '.' + x.className + ' ' + Math.round(x.getBoundingClientRect().width)); }""")
        raise AssertionError(f"{p.url} {seletor}: rolagem horizontal ({larguras}) {largos}")


def _modelo() -> Path | None:
    if os.environ.get("EPISTEME_E2E_SEM_MODELO") == "1":
        return None
    v = os.environ.get("EPISTEME_MODELO_SEMANTICO")
    if v and Path(v).is_dir():
        return Path(v)
    if MODELO_PADRAO.is_dir():
        try:
            import numpy  # noqa: F401
            import onnxruntime  # noqa: F401
        except ImportError:
            return None
        return MODELO_PADRAO
    return None


def test_fluxo_006d(tmp_path, capturas, monkeypatch):  # noqa: F811
    from playwright.sync_api import expect, sync_playwright

    modelo = _modelo()
    if modelo:
        monkeypatch.setenv("EPISTEME_MODELO_SEMANTICO", str(modelo))
    else:
        monkeypatch.delenv("EPISTEME_MODELO_SEMANTICO", raising=False)
    pdf_a = gerar_pdf([[f"Pagina {i}: estresse de policiais militares e saude mental no trabalho de patrulha numero {i}."]
                       for i in range(1, 9)] + [[FRASE]])
    pdf_b = gerar_pdf([["Police officers report stress and mental health problems after critical incidents."],
                       ["Care practices and coping among police officers in institutional programs."]])
    srv = Servidor(tmp_path / "home")
    token = srv.iniciar()
    try:
        with sync_playwright() as pw:
            nav = _abrir_navegador(pw)
            ctx = nav.new_context(viewport={"width": 1100, "height": 800}, locale="pt-BR", color_scheme="light")
            p = ctx.new_page()
            erros = []
            p.on("console", lambda m: erros.append(m.text) if m.type == "error" else None)
            base = f"http://127.0.0.1:{PORTA}"
            p.goto(f"{base}/entrar?t={token}")
            api = p.request
            pid = api.post(f"{base}/api/projetos", headers=H, data={"titulo": "Projeto 006-D", "tipo": "livre"}).json()["id"]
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
            p.evaluate("pid => localStorage.setItem('episteme.projetoAtivo', pid)", pid)

            # 1. Busca: lexical é o padrão
            p.goto(f"{base}/#/busca?q=policiais")
            p.reload()
            mec = p.get_by_label("Modalidade de busca")
            expect(mec).to_have_value("lexical")
            expect(p.locator(".resultados-busca > li").first).to_be_visible()

            if modelo is None:
                expect(mec.locator("option", has_text="(indisponível)")).to_have_count(2)
                mec.select_option("semantico")
                expect(p.get_by_role("note").filter(has_text="Busca semântica indisponível")).to_be_visible()
                mec.select_option("lexical")
            else:
                # 2. ativação explícita e indexação de poucos documentos com o modelo real (processo auxiliar)
                assert api.put(f"{base}/api/semantica/configuracao", headers=H, data={"ativa": True}).ok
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
                assert e["autoverificacao"]["executada"] and e["autoverificacao"]["aprovada"], e["autoverificacao"]
                assert e["processo_modelo"], "o modelo deveria rodar em processo auxiliar"
                p.reload()
                mec = p.get_by_label("Modalidade de busca")
                mec.select_option("semantico")
                p.get_by_label("Trechos semânticos recuperados").fill("5")
                p.get_by_label("Termos da busca").fill("police officers mental health")
                p.get_by_label("Termos da busca").press("Enter")
                expect(p.get_by_text("não representa confiabilidade científica").first).to_be_visible()
                expect(p.locator(".resultados-busca").get_by_text("similaridade").first).to_be_visible()
                assert p.locator(".resultados-busca li").count() >= 1
                capturas(p, "70-busca-semantica-tela-busca")
                mec.select_option("hibrido")
                p.get_by_label("Termos da busca").press("Enter")
                expect(p.locator(".resultados-busca").get_by_text("encontrada por").first).to_be_visible()
                capturas(p, "71-busca-hibrida-tela-busca")
                mec.select_option("lexical")
                p.get_by_label("Termos da busca").fill("policiais")
                p.get_by_label("Termos da busca").press("Enter")
                expect(p.locator(".resultados-busca > li").first).to_be_visible()

            # 3. Estratégia: histórico de versões e restauração como nova versão
            iid = api.post(f"{base}/api/projetos/{pid}/investigacoes", headers=H, data={"titulo": "Histórico"}).json()["id"]
            e = api.post(f"{base}/api/investigacoes/{iid}/estrategias", headers=H, data={"nome": "Original", "expressao": "officers"}).json()
            api.put(f"{base}/api/estrategias/{e['id']}", headers=H, data={"nome": "Revista", "expressao": "policiais AND estresse"})
            p.goto(f"{base}/#/investigacoes/{iid}")
            p.reload()
            p.get_by_role("tab", name="Estratégias de busca").click()
            p.get_by_text("Histórico de versões (atual: 2)").click()
            p.get_by_role("button", name="Restaurar como nova versão").first.click()
            dlg = p.get_by_role("alertdialog")
            expect(dlg).to_contain_text("passa a ser a versão 3")
            dlg.get_by_role("button", name="Restaurar como nova versão").click()
            expect(p.get_by_text("Histórico de versões (atual: 3)")).to_be_visible()
            assert api.get(f"{base}/api/estrategias/{e['id']}/versoes").json()["versao_atual"] == 3
            capturas(p, "72-historico-da-estrategia")

            # 4. Matriz: histórico da célula e posição da grade preservada
            m = api.post(f"{base}/api/projetos/{pid}/matrizes", headers=H, data={"titulo": "Estudos", "modelo": "caracterizacao_estudos"}).json()
            m = api.post(f"{base}/api/matrizes/{m['id']}/linhas", headers=H, data={"documento_id": b}).json()
            lid = m["linhas"][0]["id"]
            col = next(c["id"] for c in m["colunas"] if c["id"] == "participantes")
            for valor in ("primeiro valor", "segundo valor"):
                assert api.put(f"{base}/api/matrizes/linhas/{lid}/celulas/{col}", headers=H, data={"valor": valor}).ok
            p.set_viewport_size({"width": 900, "height": 700})
            p.goto(f"{base}/#/evidencias/matrizes/{m['id']}")
            p.reload()
            grade = p.locator(".grade-matriz-rolagem")
            expect(grade).to_be_visible()
            largura = grade.evaluate("el => el.scrollWidth - el.clientWidth")
            assert largura > 200, "a grade deveria rolar horizontalmente nesta largura"
            grade.evaluate("el => { el.scrollLeft = 260; el.dispatchEvent(new Event('scroll')); }")
            p.locator(".grade-matriz tbody td.celula", has_text="segundo valor").click()
            editor = p.get_by_role("complementary", name="Célula", exact=False)
            expect(editor).to_be_visible()
            p.get_by_role("button", name="Versões da célula").click()
            hist = p.get_by_role("region", name="Histórico de versões da célula")
            expect(hist).to_contain_text("primeiro valor")
            capturas(p, "73-historico-da-celula")
            p.get_by_role("link", name="Biblioteca").first.click()
            p.go_back()
            expect(p.locator(".grade-matriz-rolagem")).to_be_visible()
            p.wait_for_function("() => document.querySelector('.grade-matriz-rolagem').scrollLeft > 200")
            expect(p.get_by_role("complementary", name="Célula", exact=False)).to_be_visible()

            # 5. Citação na faixa limítrofe: decisão do pesquisador
            fich = api.post(f"{base}/api/fichamentos", headers=H, data={"projeto_id": pid, "modalidade": "conteudo", "documento_id": a,
                            "trechos": [{"tipo": "citacao_direta", "fonte": {"documento_id": a, "pagina": 9, "trecho": FRASE}}]}).json()
            p.set_viewport_size({"width": 1100, "height": 800})
            p.goto(f"{base}/#/fichamentos/{fich['id']}")
            p.reload()
            expect(p.get_by_text("(a confirmar)").first).to_be_visible()
            grupo = p.get_by_role("group", name="Formato da citação direta")
            grupo.get_by_role("button", name="Longa", exact=True).click()
            expect(p.get_by_text("citação longa (sua decisão)").first).to_be_visible()
            capturas(p, "74-formato-citacao-limitrofe")

            # 6. Responsividade das telas novas em janela estreita
            p.set_viewport_size({"width": 400, "height": 760})
            for rota in ("#/busca?q=policiais", f"#/investigacoes/{iid}", f"#/fichamentos/{fich['id']}"):
                p.goto(f"{base}/{rota}")
                p.wait_for_timeout(400)
                _sem_rolagem_horizontal(p, "main")
            p.goto(f"{base}/#/busca?q=policiais")
            expect(p.get_by_label("Modalidade de busca")).to_be_visible()
            capturas(p, "75-busca-janela-estreita")
            assert not [x for x in erros if "favicon" not in x and "401" not in x], erros
            ctx.close()
            nav.close()
    finally:
        srv.parar()
