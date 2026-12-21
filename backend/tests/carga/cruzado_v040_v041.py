"""Teste cruzado real da v0.4.1 (PROMPT 007): dados criados pelo código da v0.4.0 (commit 33b7b1d), abertos pelo código
atual (sem migração: revisão 0008) e depois reabertos pela v0.4.0 (procedimento de volta). Dados sintéticos.

Preparação: `git worktree add /tmp/wt040 33b7b1d && (cd /tmp/wt040/backend && uv sync --frozen)`.
Uso: python cruzado_v040_v041.py  (variáveis CRUZADO_V040, CRUZADO_RAIZ; reutiliza a fase1 de cruzado_v030_v040.py)."""
import json, os, subprocess, sys, zipfile, io
from pathlib import Path

AQUI = Path(__file__).resolve().parent
V040 = os.environ.get("CRUZADO_V040", "/tmp/wt040/backend")
os.environ.setdefault("CRUZADO_RAIZ", "/tmp/cr041")
os.environ["CRUZADO_V030"] = V040
# helpers do teste cruzado anterior (tudo antes do despacho por fase)
fonte = (AQUI / "cruzado_v030_v040.py").read_text(encoding="utf-8")
exec(compile(fonte.split("\nfase = sys.argv[1]")[0], "cruzado_v030_v040.py", "exec"))  # noqa: S102

r = subprocess.run([sys.executable, str(AQUI / "cruzado_v030_v040.py"), "fase1"], capture_output=True, text=True)
print("fase1 (dados criados pela v0.4.0):", r.stdout.strip().splitlines()[-1] if r.stdout.strip() else r.stderr[-800:])
assert r.returncode == 0
f1 = json.load(open(RAIZ / "fase1.json")); ids = f1["ids"]

# v0.4.0: investigação com duas execuções, como no uso real antes da atualização
p, tok = iniciar(V040, HOME)
i = req(f"/api/projetos/{ids['proj']}/investigacoes", tok, "POST", {"titulo": "Investigação da v0.4.0"})
e1 = req(f"/api/investigacoes/{i['id']}/estrategias", tok, "POST", {"nome": "Ampla", "expressao": "policiais OR police"})
e2 = req(f"/api/investigacoes/{i['id']}/estrategias", tok, "POST", {"nome": "Estreita", "expressao": "estresse"})
x1 = req(f"/api/estrategias/{e1['id']}/executar", tok, "POST"); x2 = req(f"/api/estrategias/{e2['id']}/executar", tok, "POST")
antigos = {"x1": (x1["id"], x1["total_paginas"]), "x2": (x2["id"], x2["total_paginas"])}
res_antes = req(f"/api/execucoes/{x1['id']}/resultados", tok)
parar(p, tok)

# código atual (0.4.1): abre sem migração
p, tok = iniciar(ATUAL, HOME)
est = req("/api/sistema/estado", tok)
print("0.4.1:", est["versao"], est.get("revisao_esquema"), "| IA:", est["ia"]["motivo"][:80])
depois = instantaneo(tok, ids)
dif = {k: (f1["antes"][k], depois[k]) for k in f1["antes"] if f1["antes"][k] != depois[k]}
print("diferenças nos dados da v0.4.0:", json.dumps(dif, ensure_ascii=False)[:2000] if dif else "nenhuma")
assert req(f"/api/execucoes/{x1['id']}/resultados", tok)["total"] == res_antes["total"]
cmp_ = req(f"/api/investigacoes/{i['id']}/comparar?a={x1['id']}&b={x2['id']}", tok)
print("comparador sobre execuções da v0.4.0:", cmp_["totais"], "diferenças:", [d["campo"] for d in cmp_["diferencas"]])
g = req(f"/api/investigacoes/{i['id']}/comparar/grupo?a={x1['id']}&b={x2['id']}&grupo=so_a", tok)
print("grupo só A:", g["total_paginas"], "pág. em", g["total_documentos"], "doc.")
e3 = req(f"/api/investigacoes/{i['id']}/estrategias", tok, "POST", {"nome": "Com opções", "expressao": "saude mental dos policiais",
                                                                    "parametros": {"filtros": {"ignorar_funcionais": True, "ocultar_tipos": ["referencias"]}}})
x3 = req(f"/api/estrategias/{e3['id']}/executar", tok, "POST")
x3d = req(f"/api/execucoes/{x3['id']}", tok)
print("execução nova com opções:", x3["total_paginas"], "pág.; registrado:", (x3d.get("parametros") or {}).get("filtros"),
      (x3d.get("parametros") or {}).get("palavras_funcionais", {}).get("ignoradas"))
xl = req(f"/api/matrizes/{ids['mat']}/exportar?formato=xlsx", tok, bruto=True)
nomes = zipfile.ZipFile(io.BytesIO(xl)).namelist()
print("XLSX da matriz da v0.4.0:", len(xl), "bytes,", sum(n.startswith("xl/worksheets/sheet") for n in nomes), "aba(s)")
bk = req("/api/backups", tok, "POST")["nome"]
parar(p, tok)

# volta para a v0.4.0 com os mesmos dados (inclusive a execução gravada pela 0.4.1)
p, tok = iniciar(V040, HOME)
est = req("/api/sistema/estado", tok)
volta = instantaneo(tok, ids)
dif = {k: (f1["antes"][k], volta[k]) for k in f1["antes"] if f1["antes"][k] != volta[k]}
print("volta à 0.4.0:", est["versao"], est.get("revisao_esquema"), "| diferenças:", json.dumps(dif, ensure_ascii=False)[:1500] if dif else "nenhuma")
xs = req(f"/api/investigacoes/{i['id']}/execucoes", tok)
xs = xs["execucoes"] if isinstance(xs, dict) else xs
print("execuções visíveis na 0.4.0:", len(xs))
r3 = req(f"/api/execucoes/{x3['id']}/resultados", tok)
print("execução da 0.4.1 aberta na 0.4.0:", r3["total"], "resultado(s)")
rx = req(f"/api/execucoes/{x3['id']}/reexecutar", tok, "POST")
print("reexecução na 0.4.0:", rx["total_paginas"], "pág. (a 0.4.0 ignora as opções da 0.4.1)")
req(f"/api/investigacoes/{i['id']}/comparar?a={x1['id']}&b={x2['id']}", tok)
print("backup feito pela 0.4.1 listado na 0.4.0:", bk in [b["nome"] for b in (lambda v: v["backups"] if isinstance(v, dict) else v)(req("/api/backups", tok))])
parar(p, tok)
print("cruzado 0.4.0 ↔ 0.4.1: ok")
