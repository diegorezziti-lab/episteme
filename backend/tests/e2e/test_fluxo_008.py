"""Fluxo de ponta a ponta da v0.4.3 (PROMPT 008) com navegador real (dados sintéticos).

Cobre: campo de similaridade mínima digitável (0, 0., 0,85, colar, apagar, remover) na Busca e na
Investigação, com persistência na estratégia e no registro da execução; ordenação real na híbrida;
botão "Mostrar trecho inteiro" só quando o trecho transborda; cópia de trecho que não finge sucesso;
diagnóstico de palavras funcionais preservadas por aspas; registro da execução e comparador com
rótulos em português; texto histórico que remete a nova execução; exportação Markdown do histórico.

Com o modelo real ausente (ou sem numpy/onnxruntime), a parte semântica é pulada.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from pdf_sintetico import gerar_pdf
from servidor_teste import PORTA, Servidor
from test_fluxo_006d import _sem_rolagem_horizontal
from test_fluxo_007 import _instalar_modelo, _modelo_disponivel
from test_fluxo_navegador import _abrir_navegador, capturas  # noqa: F401  (fixture reutilizada)

pytestmark = pytest.mark.e2e
H = {"X-Episteme": "1"}
LONGO = ("Pagina com texto longo sobre estresse ocupacional de policiais militares, saude mental, afastamentos, apoio psicologico, "
         "programas institucionais, carga de trabalho, turnos noturnos, violencia, ocorrencias criticas e estrategias de enfrentamento "
         "ao longo da carreira policial, com acompanhamento por equipes de saude e avaliacao periodica dos resultados obtidos. ") * 3


def test_fluxo_008(tmp_path, capturas, monkeypatch):  # noqa: F811
    from playwright.sync_api import expect, sync_playwright

    monkeypatch.delenv("EPISTEME_MODELO_SEMANTICO", raising=False)
    com_modelo = _modelo_disponivel()
    home = tmp_path / "home com espaço e acentuação"
    if com_modelo:
        _instalar_modelo(home)
    pdf_a = gerar_pdf([["A saude mental dos policiais militares exige cuidado continuo."], [LONGO],
                       ["Bombeiros e saude mental no atendimento."], ["Policiais e bombeiros com saude mental fragil."]])
    pdf_b = gerar_pdf([["Police officers report occupational stress and mental health problems."]])
    srv = Servidor(home)
    token = srv.iniciar()
    try:
        with sync_playwright() as pw:
            nav = _abrir_navegador(pw)
            ctx = nav.new_context(viewport={"width": 1280, "height": 900}, locale="pt-BR", color_scheme="light")
            ctx.grant_permissions(["clipboard-read", "clipboard-write"], origin=f"http://127.0.0.1:{PORTA}")
            p = ctx.new_page()
            erros = []
            p.on("console", lambda m: erros.append(m.text) if m.type == "error" else None)
            base = f"http://127.0.0.1:{PORTA}"
            p.goto(f"{base}/entrar?t={token}")
            api = p.request
            pid = api.post(f"{base}/api/projetos", headers=H, data={"titulo": "Projeto 008", "tipo": "livre"}).json()["id"]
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
            p.evaluate("pid => localStorage.setItem('episteme.projetoAtivo', pid)", pid)
            if com_modelo:
                assert api.put(f"{base}/api/semantica/configuracao", headers=H, data={"ativa": True}).ok
                assert api.post(f"{base}/api/semantica/indexar", headers=H, data={"tipo": "biblioteca"}).ok
                for _ in range(600):
                    e = api.get(f"{base}/api/semantica").json()
                    ix = e.get("indice") or {}
                    if e.get("disponivel") and ix.get("fila") == 0 and (ix.get("documentos") or {}).get("concluido") == 2:
                        break
                    time.sleep(0.5)
                else:
                    raise AssertionError(f"indexação semântica não terminou: {e}")

            # 1. Busca: palavras funcionais preservadas por aspas, prévia e cópia
            p.goto(f"{base}/#/busca")
            p.reload()
            campo = p.get_by_label("Termos da busca")
            botao = p.locator(".barra-busca-consulta button[type=submit]")
            p.locator(".opcoes-recuperacao > summary").click()
            p.get_by_label("Ignorar palavras funcionais", exact=False).check()
            campo.fill('"saude mental dos policiais"')
            campo.press("Enter")
            expect(p.locator(".resumo-recuperacao")).to_contain_text("Preservadas pela sintaxe da consulta: “dos” (dentro de frase entre aspas)")
            expect(p.locator(".resumo-recuperacao")).not_to_contain_text("nenhuma palavra funcional")
            p.get_by_label("Ignorar palavras funcionais", exact=False).uncheck()
            campo.fill("policiais")
            campo.press("Enter")
            expect(p.locator(".resultados-busca > li").first).to_be_visible()
            p.wait_for_timeout(300)
            # o botão de expandir existe exatamente onde o trecho transborda
            medidas = p.evaluate("""() => [...document.querySelectorAll('.resultados-busca > li')].map(li => {
                const t = li.querySelector('.trecho-resultado');
                const b = [...li.querySelectorAll('button')].some(x => x.textContent.includes('Mostrar trecho inteiro'));
                return {transborda: t ? t.scrollHeight > t.clientHeight + 1 : false, botao: b};
            })""")
            assert medidas and all(m["transborda"] == m["botao"] for m in medidas), medidas
            copiar = p.locator(".resultados-busca > li").first.get_by_role("button", name="Copiar trecho")
            copiar.click()
            expect(p.locator(".resultados-busca > li").first.get_by_text("Copiado")).to_be_visible()
            assert "policiais" in p.evaluate("navigator.clipboard.readText()").casefold()
            p.evaluate("() => { navigator.clipboard.writeText = () => Promise.reject(new Error('negado')); }")
            p.wait_for_timeout(2700)
            copiar = p.locator(".resultados-busca > li").first.get_by_role("button", name="Copiar trecho")
            copiar.click()
            expect(p.locator(".resultados-busca > li").first.get_by_text("Não foi possível copiar", exact=False)).to_be_visible()
            expect(p.locator(".resultados-busca > li").first.get_by_text("Copiado", exact=True)).to_have_count(0)

            # 2. Campo de similaridade na Busca (híbrida): digitação parcial, vírgula, colar, apagar, remover
            p.get_by_label("Modalidade de busca").select_option("hibrido")
            if not p.locator(".opcoes-recuperacao[open]").count():
                p.locator(".opcoes-recuperacao > summary").click()
            sim = p.get_by_label("Similaridade mínima")
            situacao = p.locator("#similaridade-situacao")
            sim.click()
            sim.press_sequentially("0")
            expect(sim).to_have_value("0")
            expect(situacao).to_contain_text("Valor incompleto")
            sim.press_sequentially(".")
            expect(sim).to_have_value("0.")
            expect(situacao).to_contain_text("Nenhum limiar será aplicado")
            sim.fill("")
            sim.press_sequentially("0,85")
            expect(sim).to_have_value("0,85")
            expect(situacao).to_contain_text("Limiar aplicado: 0,85")
            capturas(p, "90-similaridade-digitada")
            sim.press("Control+a")
            sim.press("Backspace")
            expect(sim).to_have_value("")
            expect(situacao).to_contain_text("Nenhum limiar aplicado")
            p.evaluate("""() => { const i = document.querySelector('[aria-label="Similaridade mínima"]');
                const dt = new DataTransfer(); dt.setData('text/plain', '0.9'); i.focus();
                i.dispatchEvent(new ClipboardEvent('paste', {clipboardData: dt, bubbles: true})); }""")
            sim.fill("0.9")  # colar = substituir o conteúdo do campo
            expect(situacao).to_contain_text("Limiar aplicado: 0,9")
            sim.fill("1,5")
            expect(situacao).to_contain_text("maior que 0 e menor que 1")
            sim.fill("0,9")
            if com_modelo:
                corpos = []
                p.on("request", lambda r: corpos.append(r.post_data) if r.url.endswith("/api/busca") and r.method == "POST" else None)
                campo.fill("saude mental de policiais")
                botao.click()  # o valor vale sem perder o foco do campo
                expect(p.get_by_text("Composição da híbrida").first).to_be_visible()
                assert any(c and json.loads(c).get("similaridade_minima") == 0.9 for c in corpos), corpos
                p.get_by_role("button", name="Remover limiar").click()
                expect(sim).to_have_value("")
                botao.click()
                p.wait_for_timeout(400)
                assert json.loads(corpos[-1]).get("similaridade_minima") is None
                # 3. ordenação real na híbrida (sem agrupar)
                ordem = p.get_by_label("Ordenar")
                expect(ordem).to_be_enabled()
                ordem.select_option("pagina")
                p.wait_for_timeout(600)
                expect(p.locator(".resultados-busca > li").first).to_be_visible()
                capturas(p, "91-hibrida-ordenada-por-pagina")
                p.get_by_text("Agrupar por documento", exact=True).click()
                expect(p.get_by_text("páginas em ordem crescente dentro de cada documento", exact=False)).to_be_visible()

            # 4. Investigação: similaridade digitada persiste na estratégia e no registro
            iid = api.post(f"{base}/api/projetos/{pid}/investigacoes", headers=H, data={"titulo": "Investigação 008"}).json()["id"]
            ea = api.post(f"{base}/api/investigacoes/{iid}/estrategias", headers=H, data={"nome": "Lexical", "expressao": "policiais"}).json()
            xa = api.post(f"{base}/api/estrategias/{ea['id']}/executar", headers=H).json()
            eb = api.post(f"{base}/api/investigacoes/{iid}/estrategias", headers=H,
                          data={"nome": "Com opções", "expressao": "policiais", "parametros": {"filtros": {"ocultar_tipos": ["referencias"]}}}).json()
            p.goto(f"{base}/#/investigacoes/{iid}/estrategias")
            p.reload()
            cartao = p.get_by_role("region", name="Estratégia Com opções")
            if com_modelo:
                cartao.get_by_label("Mecanismo de recuperação").select_option("hibrido")
                if not cartao.locator(".opcoes-recuperacao[open]").count():
                    cartao.locator(".opcoes-recuperacao > summary").click()
                s2 = cartao.get_by_label("Similaridade mínima")
                s2.press_sequentially("0,8")
                expect(cartao.locator("#similaridade-situacao")).to_contain_text("Limiar aplicado: 0,8")
                cartao.get_by_role("button", name="Salvar").click()
                p.wait_for_timeout(500)
                est = next(x for x in api.get(f"{base}/api/investigacoes/{iid}").json()["estrategias"] if x["id"] == eb["id"])
                assert est["parametros"]["filtros"]["similaridade_minima"] == 0.8, est["parametros"]
                p.reload()
                cartao = p.get_by_role("region", name="Estratégia Com opções")
                expect(cartao.get_by_label("Similaridade mínima")).to_have_value("0,8")
            xb = api.post(f"{base}/api/estrategias/{eb['id']}/executar", headers=H).json()
            p.get_by_role("tab", name="Resultados").click()
            p.get_by_label("Execução", exact=True).select_option(xb["id"])
            resumo = p.locator(".resumo-execucao")
            if xb["parametros"]["filtragem"]["antes"] != xb["parametros"]["filtragem"]["depois"]:
                expect(resumo).to_contain_text("faça uma nova execução sem essas opções")
                expect(resumo).not_to_contain_text("Desmarque as opções")
            resumo.get_by_text("Registro técnico da execução").click()
            expect(resumo).to_contain_text("Ocultar tipos de página")
            expect(resumo).to_contain_text("prováveis listas de referências")
            if com_modelo:
                expect(resumo).to_contain_text("Similaridade mínima nas páginas só semânticas")
                expect(resumo).to_contain_text("0,800")
            capturas(p, "92-registro-da-execucao")
            p.get_by_label("Comparar com").select_option(xa["id"])
            cmp = p.get_by_role("region", name="Comparação entre execuções")
            expect(cmp).to_contain_text("Configuração da estratégia e do mecanismo")
            expect(cmp).to_contain_text("Ocultar tipos de página")
            for interno in ("ignorar_funcionais", "ocultar_tipos", "similaridade_minima"):
                expect(cmp).not_to_contain_text(interno)
            cmp.get_by_text("Configuração da estratégia e do mecanismo").first.scroll_into_view_if_needed()
            capturas(p, "93-comparador-rotulado")
            md = api.get(f"{base}/api/investigacoes/{iid}/exportar?formato=md").text()
            assert "Execução 1: Lexical" in md and "Execução 2: Com opções" in md and "não certificam relevância" in md
            for largura in (1100, 683, 480):
                p.set_viewport_size({"width": largura, "height": 800})
                p.wait_for_timeout(300)
                _sem_rolagem_horizontal(p, "main")
            assert not [x for x in erros if "favicon" not in x and "401" not in x], erros
            ctx.close()
            nav.close()
    finally:
        srv.parar()
