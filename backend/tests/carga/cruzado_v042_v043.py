"""Teste cruzado real da v0.4.3 (PROMPT 008): dados criados pelo código da v0.4.2 (commit a8c19a6) numa pasta
com espaços e acentos, abertos pelo código atual (sem migração: revisão 0008), exportados pela 0.4.3 (o
histórico mostra "não registrado nesta execução" onde a 0.4.2 não gravava), backup e restauração isolada, e
volta à 0.4.2 com os mesmos dados (inclusive execuções gravadas pela 0.4.3). Dados sintéticos.

Preparação: `git worktree add /tmp/wt042 a8c19a6 && (cd /tmp/wt042/backend && uv sync --frozen)`.
Uso: python cruzado_v042_v043.py  (variáveis CRUZADO_V042, CRUZADO_RAIZ; reutiliza a fase1 de cruzado_v030_v040.py)."""
import io, json, os, subprocess, sys, zipfile  # noqa: E401
from pathlib import Path

AQUI = Path(__file__).resolve().parent
V042 = os.environ.get("CRUZADO_V042", "/tmp/wt042/backend")
os.environ.setdefault("CRUZADO_RAIZ", "/tmp/cruzado 043 ação")
os.environ["CRUZADO_V030"] = V042
fonte = (AQUI / "cruzado_v030_v040.py").read_text(encoding="utf-8")
exec(compile(fonte.split("\nfase = sys.argv[1]")[0], "cruzado_v030_v040.py", "exec"))  # noqa: S102

r = subprocess.run([sys.executable, str(AQUI / "cruzado_v030_v040.py"), "fase1"], capture_output=True, text=True)
print("fase1 (dados criados pela v0.4.2, pasta com espaços e acentos):", r.stdout.strip().splitlines()[-1] if r.stdout.strip() else r.stderr[-800:])
assert r.returncode == 0
f1 = json.load(open(RAIZ / "fase1.json")); ids = f1["ids"]
saida: dict = {"raiz": str(RAIZ)}

# v0.4.2: investigação com execuções (uma com opções), como no uso real antes da atualização
p, tok = iniciar(V042, HOME)
assert req("/api/sistema/estado", tok)["versao"] == "0.4.2"
i = req(f"/api/projetos/{ids['proj']}/investigacoes", tok, "POST", {"titulo": "Investigação da v0.4.2"})
e1 = req(f"/api/investigacoes/{i['id']}/estrategias", tok, "POST", {"nome": "Ampla", "expressao": "policiais OR police"})
e2 = req(f"/api/investigacoes/{i['id']}/estrategias", tok, "POST", {"nome": "Com opções", "expressao": "saude mental dos policiais",
                                                                    "parametros": {"filtros": {"ignorar_funcionais": True, "ocultar_tipos": ["referencias"]}}})
x1 = req(f"/api/estrategias/{e1['id']}/executar", tok, "POST"); x2 = req(f"/api/estrategias/{e2['id']}/executar", tok, "POST")
res1 = req(f"/api/execucoes/{x1['id']}/resultados", tok)["total"]
res2 = req(f"/api/execucoes/{x2['id']}/resultados", tok)["total"]
parar(p, tok)

# código atual (0.4.3): abre sem migração
p, tok = iniciar(ATUAL, HOME)
est = req("/api/sistema/estado", tok)
saida["0.4.3"] = {"versao": est["versao"], "revisao": est.get("revisao_esquema")}
print("0.4.3:", est["versao"], est.get("revisao_esquema"))
assert est["versao"] == "0.4.3" and est.get("revisao_esquema") == f1["antes"].get("revisao", est.get("revisao_esquema"))
depois = instantaneo(tok, ids)
dif = {k: (f1["antes"][k], depois[k]) for k in f1["antes"] if f1["antes"][k] != depois[k]}
saida["diferencas_dados_042"] = dif
print("diferenças nos dados da v0.4.2:", json.dumps(dif, ensure_ascii=False)[:2000] if dif else "nenhuma")
assert req(f"/api/execucoes/{x1['id']}/resultados", tok)["total"] == res1
assert req(f"/api/execucoes/{x2['id']}/resultados", tok)["total"] == res2
r1 = req(f"/api/execucoes/{x1['id']}", tok)
sec = {s["titulo"]: {c["rotulo"]: c["valor"] for c in s["campos"]} for s in r1["registro"]}
print("registro da execução da 0.4.2 lido pela 0.4.3:", sec["Opções de recuperação"])
assert "só gravava opções ativas" in sec["Opções de recuperação"]["Origem desta informação"]
cmp_ = req(f"/api/investigacoes/{i['id']}/comparar?a={x1['id']}&b={x2['id']}&listas=false", tok)
print("comparador (rótulos):", [d["campo"] for d in cmp_["diferencas"]])
md = req(f"/api/investigacoes/{i['id']}/exportar?formato=md", tok, bruto=True).decode()
assert "Execução 1: Ampla" in md and "Execução 2: Com opções" in md
docx = req(f"/api/investigacoes/{i['id']}/exportar?formato=docx", tok, bruto=True)
assert "<w:tbl>" in zipfile.ZipFile(io.BytesIO(docx)).read("word/document.xml").decode()
(RAIZ / "historico-exportado.md").write_text(md, encoding="utf-8")
e3 = req(f"/api/investigacoes/{i['id']}/estrategias", tok, "POST", {"nome": "Nova na 0.4.3", "expressao": "estresse"})
x3 = req(f"/api/estrategias/{e3['id']}/executar", tok, "POST")
xl = req(f"/api/matrizes/{ids['mat']}/exportar?formato=xlsx", tok, bruto=True)
print("XLSX da matriz da v0.4.2 exportado pela 0.4.3:", len(xl), "bytes")
bk = req("/api/backups", tok, "POST")["nome"]
parar(p, tok)

# restauração isolada do backup da 0.4.3 (outra pasta, também com espaços e acentos)
destino = RAIZ / "restauração isolada"
r = cli(ATUAL, HOME, "restaurar", str(HOME / "dados" / "backups" / bk), str(destino / "dados"))
saida["restauracao"] = {"codigo": r.returncode, "saida": (r.stdout + r.stderr)[-400:]}
print("restauração isolada:", r.returncode, (r.stdout + r.stderr).strip()[-200:])

# volta à 0.4.2 com os mesmos dados (inclusive a execução gravada pela 0.4.3)
p, tok = iniciar(V042, HOME)
est = req("/api/sistema/estado", tok)
volta = instantaneo(tok, ids)
dif = {k: (f1["antes"][k], volta[k]) for k in f1["antes"] if f1["antes"][k] != volta[k]}
saida["volta_042"] = {"versao": est["versao"], "diferencas": dif}
print("volta à 0.4.2:", est["versao"], "| diferenças:", json.dumps(dif, ensure_ascii=False)[:1500] if dif else "nenhuma")
r3 = req(f"/api/execucoes/{x3['id']}/resultados", tok)
print("execução da 0.4.3 aberta na 0.4.2:", r3["total"], "resultado(s)")
req(f"/api/investigacoes/{i['id']}/comparar?a={x1['id']}&b={x3['id']}", tok)
parar(p, tok)
(RAIZ / "cruzado.json").write_text(json.dumps(saida, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
print("cruzado 0.4.2 ↔ 0.4.3: ok")
