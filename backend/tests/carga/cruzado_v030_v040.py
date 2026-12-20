"""Teste cruzado real da 006-D: dados criados pelo código da v0.3.0 (commit 6d71098), atualizados pelo código atual
(0.4.0, revisões 0005→0008) e restaurados num ambiente isolado. Dados sintéticos.

Preparação: `git worktree add /tmp/v030src 6d71098 && (cd /tmp/v030src/backend && uv sync --frozen)`.
Uso (com o Python do backend atual): python cruzado_v030_v040.py fase1|fase2|fase3
  fase1: a v0.3.0 cria os dados e um backup; fase2: backup pela v0.3.0 e abertura pelo código atual (migração);
  fase3: restauração do backup da v0.3.0 numa pasta isolada, sem índice semântico.
Variáveis: CRUZADO_RAIZ (padrão /tmp/cr04), CRUZADO_V030 (backend da v0.3.0), CRUZADO_ATUAL (backend atual)."""
import urllib.error, hashlib, json, os, shutil, sqlite3, subprocess, sys, time, urllib.request, uuid
from pathlib import Path

RAIZ = Path(os.environ.get("CRUZADO_RAIZ", "/tmp/cr04")); HOME = RAIZ / "home"; PORTA = 8812; H = "127.0.0.1"
V030 = os.environ.get("CRUZADO_V030", "/tmp/v030src/backend")
ATUAL = os.environ.get("CRUZADO_ATUAL", str(Path(__file__).resolve().parents[2]))
OP = urllib.request.build_opener(urllib.request.ProxyHandler({}))
sys.path.insert(0, f"{ATUAL}/tests")
from pdf_sintetico import gerar_pdf

def req(caminho, token, metodo="GET", corpo=None, multipart=None, bruto=False):
    cab = {"Host": f"{H}:{PORTA}", "Cookie": f"episteme_sessao={token}"}
    dados = None
    if metodo != "GET": cab["X-Episteme"] = "1"
    if corpo is not None:
        dados = json.dumps(corpo).encode(); cab["Content-Type"] = "application/json"
    if multipart:
        b = uuid.uuid4().hex; nome, conteudo = multipart
        dados = (f"--{b}\r\nContent-Disposition: form-data; name=\"arquivos\"; filename=\"{nome}\"\r\nContent-Type: application/pdf\r\n\r\n").encode() + conteudo + f"\r\n--{b}--\r\n".encode()
        cab["Content-Type"] = f"multipart/form-data; boundary={b}"
    try:
        r = OP.open(urllib.request.Request(f"http://{H}:{PORTA}{caminho}", data=dados, method=metodo, headers=cab), timeout=60)
    except urllib.error.HTTPError as exc:
        raise SystemExit(f"{metodo} {caminho} -> {exc.code} {exc.read()[:300]!r}")
    c = r.read()
    return c if bruto else json.loads(c or b"null")

def iniciar(backend, home):
    env = {k: v for k, v in os.environ.items() if k != "EPISTEME_MODELO_SEMANTICO"}
    env["EPISTEME_HOME"] = str(home)
    inst = home / "execucao" / "instancia.json"
    anterior = inst.read_text() if inst.exists() else None
    log = open(RAIZ / "servidor.log", "ab")
    p = subprocess.Popen([f"{backend}/.venv/bin/python", "-m", "episteme", "iniciar", "--sem-navegador", "--porta", str(PORTA)],
                         cwd=backend, env=env, stdout=log, stderr=subprocess.STDOUT)
    for _ in range(600):
        time.sleep(0.2)
        if inst.exists() and inst.read_text() != anterior:
            tok = json.loads(inst.read_text())["token"]
            try:
                req("/api/sistema/estado", tok); return p, tok
            except Exception: pass
    raise SystemExit("não iniciou")

def parar(p, tok):
    try: req("/api/sistema/encerrar", tok, "POST")
    except Exception: pass
    p.wait(60)

def esperar_indexacao(tok):
    for _ in range(300):
        r = req("/api/indexacao", tok)
        if not r["pendentes"] and not r["processando"]: return r
        time.sleep(0.3)
    raise SystemExit("indexação não terminou")

def cli(backend, home, *args):
    env = {**os.environ, "EPISTEME_HOME": str(home)}
    return subprocess.run([f"{backend}/.venv/bin/python", "-m", "episteme", *args], cwd=backend, env=env, capture_output=True, text=True, timeout=600)

def instantaneo(tok, ids):
    """Tudo o que deve sobreviver à atualização, lido pela API (comparável entre versões)."""
    d = {}
    docs = req("/api/documentos", tok)
    docs = docs["itens"] if isinstance(docs, dict) else docs
    d["documentos"] = sorted((x["id"], x["sha256"], (x.get("metadados") or {}).get("titulo"), tuple(sorted(x.get("projetos") or [])),
                              tuple(sorted(x.get("colecoes") or [])), tuple(sorted(x.get("etiquetas") or []))) for x in docs)
    d["projetos"] = sorted((p["id"], p["titulo"]) for p in req("/api/projetos", tok))
    d["colecoes"] = sorted((c["id"], c["nome"], c.get("pai_id")) for c in req("/api/colecoes", tok))
    d["etiquetas"] = sorted((e["id"], e["nome"]) for e in req("/api/etiquetas", tok))
    d["destaques"] = sorted((h["id"], h["trecho"], h["cor"]) for h in req(f"/api/documentos/{ids['did']}/destaques", tok))
    d["anotacoes"] = sorted((a["id"], a["texto"]) for a in req(f"/api/documentos/{ids['did']}/anotacoes", tok))
    f = req(f"/api/fichamentos/{ids['fich']}", tok)
    d["fichamento"] = (f["titulo"], [(t["id"], t["tipo"], (t.get("fonte") or {}).get("trecho"), (t.get("fonte") or {}).get("pagina"),
                                      bool((t.get("fonte") or {}).get("conferido_em"))) for t in f["trechos"]])
    m = req(f"/api/matrizes/{ids['mat']}", tok)
    d["matriz"] = (m["titulo"], [c["id"] for c in m["colunas"]],
                   [(ln["documento_id"], sorted((k, json.dumps(v.get("valor")), v.get("natureza"), len(v.get("fontes") or [])) for k, v in ln["celulas"].items()))
                    for ln in m["linhas"]])
    c = req(f"/api/conceitos/{ids['conc']}", tok)
    d["conceito"] = (c["nome"], sorted((x["id"], x["natureza"], x["texto"]) for x in c["definicoes"]))
    a = req(f"/api/argumentos/{ids['arg']}", tok)
    d["argumento"] = (a["enunciado"], sorted((k, len(v)) for k, v in a["evidencias"].items() if v))
    try:  # rota criada na 006-A: não existe na v0.3.0
        d["versoes_fonte"] = req(f"/api/fontes/{ids['fonte']}/versoes", tok)["versao_atual"]
    except SystemExit:
        d["versoes_fonte"] = None
    d["versoes_celula"] = req(f"/api/matrizes/celulas/{ids['cel']}/versoes", tok)["versao_atual"]
    d["busca"] = req("/api/busca", tok, "POST", {"consulta": "policiais"})["total"]
    return json.loads(json.dumps(d))

fase = sys.argv[1]
if fase == "fase1":
    RAIZ.mkdir(parents=True, exist_ok=True)
    shutil.rmtree(HOME, ignore_errors=True)
    p, tok = iniciar(V030, HOME)
    est = req("/api/sistema/estado", tok); print("v0.3.0 estado:", est["versao"], est.get("revisao_esquema"))
    pdf = gerar_pdf([["Saude mental de policiais militares e acompanhamento psicologico continuo."],
                     ["O estresse ocupacional de policiais exige prevencao e cuidado institucional."]])
    pdf2 = gerar_pdf([["Police officers report stress and mental health problems after critical incidents."]])
    did = req("/api/documentos/importar", tok, "POST", multipart=("cruzado.pdf", pdf))["resultados"][0]["documento_id"]
    did2 = req("/api/documentos/importar", tok, "POST", multipart=("ingles.pdf", pdf2))["resultados"][0]["documento_id"]
    esperar_indexacao(tok)
    req(f"/api/documentos/{did}/metadados", tok, "PUT", {"titulo": "Saude mental policial", "autores": ["Souza, Ana"], "ano": "2020",
                                                          "tipo_documento": "artigo", "periodico": "Revista Sintetica"})
    proj = req("/api/projetos", tok, "POST", {"titulo": "Projeto cruzado", "tipo": "mestrado_profissional"})
    for d_ in (did, did2):
        req(f"/api/projetos/{proj['id']}/documentos/{d_}", tok, "PUT")
    col = req("/api/colecoes", tok, "POST", {"nome": "Saúde mental"}); sub = req("/api/colecoes", tok, "POST", {"nome": "Estresse", "pai_id": col["id"]})
    req(f"/api/colecoes/{sub['id']}/documentos/{did}", tok, "PUT")
    et = req("/api/etiquetas", tok, "POST", {"nome": "estresse", "cor": "azul"})
    req(f"/api/etiquetas/{et['id']}/documentos/{did}", tok, "PUT")
    h = req(f"/api/documentos/{did}/destaques", tok, "POST", {"pagina": 1, "trecho": "acompanhamento psicologico", "cor": "azul", "retangulos": [[0.1, 0.1, 0.3, 0.02]]})
    req(f"/api/documentos/{did}/anotacoes", tok, "POST", {"destaque_id": h["id"], "pagina": 1, "texto": "Nota do pesquisador"})
    f = req("/api/fichamentos", tok, "POST", {"projeto_id": proj["id"], "modalidade": "conteudo", "documento_id": did, "trechos": [
        {"tipo": "citacao_direta", "fonte": {"documento_id": did, "pagina": 1, "trecho": "Saude mental de policiais militares"}},
        {"tipo": "citacao_direta", "fonte": {"documento_id": did, "pagina": 2, "trecho": "estresse ocupacional de policiais exige cuidado"}},
        {"tipo": "interpretacao", "texto": "Interpretação minha."}]})
    fonte = f["trechos"][0]["fonte"]["id"]
    req(f"/api/fontes/{fonte}/conferencia", tok, "PUT", {"conferida": True, "nota": "conferido no PDF"})
    m = req(f"/api/projetos/{proj['id']}/matrizes", tok, "POST", {"titulo": "Estudos", "modelo": "caracterizacao_estudos"})
    m = req(f"/api/matrizes/{m['id']}/de-fichamento", tok, "POST", {"fichamento_id": f["id"]})
    lid = m["linhas"][0]["id"]
    req(f"/api/matrizes/linhas/{lid}/celulas/participantes", tok, "PUT", {"valor": "120 policiais"})
    m = req(f"/api/matrizes/linhas/{lid}/celulas/participantes", tok, "PUT", {"valor": "128 policiais", "natureza": "documental"})
    cel = m["linhas"][0]["celulas"]["participantes"]["id"]
    c = req(f"/api/projetos/{proj['id']}/conceitos", tok, "POST", {"nome": "Estresse ocupacional"})
    req(f"/api/conceitos/{c['id']}/definicoes", tok, "POST", {"natureza": "citacao_direta", "texto": "estresse ocupacional de policiais",
                                                             "fonte": {"documento_id": did, "pagina": 2, "trecho": "estresse ocupacional de policiais"}})
    req(f"/api/conceitos/{c['id']}/definicoes", tok, "POST", {"natureza": "autoral", "texto": "Síntese minha."})
    a = req(f"/api/projetos/{proj['id']}/argumentos", tok, "POST", {"enunciado": "O estresse é frequente."})
    req(f"/api/argumentos/{a['id']}/evidencias", tok, "POST", {"relacao": "favoravel", "fonte": {"documento_id": did, "pagina": 2, "trecho": "estresse ocupacional"}})
    ids = {"did": did, "did2": did2, "proj": proj["id"], "fich": f["id"], "mat": m["id"], "conc": c["id"], "arg": a["id"], "fonte": fonte, "cel": cel}
    bk = req("/api/backups", tok, "POST")["nome"]
    ids["backup_v030"] = bk
    snap = instantaneo(tok, ids)
    parar(p, tok)
    sha_pdfs = {str(x.relative_to(HOME)): hashlib.sha256(x.read_bytes()).hexdigest() for x in HOME.rglob("*.pdf") if "backups" not in x.parts}
    json.dump({"ids": ids, "antes": snap, "pdfs": sha_pdfs}, open(RAIZ / "fase1.json", "w"), ensure_ascii=False, indent=1)
    print("fase1 ok; backup", bk, "revisão", est.get("revisao_esquema"))

elif fase == "fase2":
    f1 = json.load(open(RAIZ / "fase1.json")); ids = f1["ids"]
    # passo 3 do atualizar.ps1: backup com o executável ANTIGO antes de extrair a versão nova
    r = cli(V030, HOME, "backup"); print("backup pelo código antigo:", r.returncode, r.stdout.strip()[-120:])
    assert r.returncode == 0
    p, tok = iniciar(ATUAL, HOME)  # migração com backup automático
    est = req("/api/sistema/estado", tok)
    print("atual estado:", est["versao"], est.get("revisao_esquema"), est.get("inicializacao") or "")
    depois = instantaneo(tok, ids)
    dif = {k: (f1["antes"][k], depois[k]) for k in f1["antes"] if k not in ("versoes_fonte",) and f1["antes"][k] != depois[k]}
    print("diferenças:", json.dumps(dif, ensure_ascii=False)[:3000] if dif else "nenhuma")
    print("versões da fonte (antes/depois):", f1["antes"]["versoes_fonte"], depois["versoes_fonte"])
    bks = req("/api/backups", tok)
    nomes = [b["nome"] for b in (bks["backups"] if isinstance(bks, dict) else bks)]
    print("backups:", len(nomes), "backup da v0.3.0 preservado:", ids["backup_v030"] in nomes)
    sem = req("/api/semantica", tok)
    print("semântica:", sem["disponivel"], sem["motivo"])
    # funcionalidades novas sobre dados antigos
    fo = req(f"/api/fontes/{ids['fonte']}", tok)
    print("fonte antiga: formato", fo.get("formato"), "conferida", bool(fo.get("conferido_em")))
    i = req(f"/api/projetos/{ids['proj']}/investigacoes", tok, "POST", {"titulo": "Pós-atualização"})
    e = req(f"/api/investigacoes/{i['id']}/estrategias", tok, "POST", {"nome": "E", "expressao": "policiais AND estresse"})
    x = req(f"/api/estrategias/{e['id']}/executar", tok, "POST")
    print("investigação lexical pós-atualização:", x["total_paginas"], "página(s)")
    parar(p, tok)
    sha_pdfs = {str(x.relative_to(HOME)): hashlib.sha256(x.read_bytes()).hexdigest() for x in HOME.rglob("*.pdf") if "backups" not in x.parts}
    print("PDFs originais idênticos:", sha_pdfs == f1["pdfs"], len(sha_pdfs))
    con = sqlite3.connect(next(HOME.rglob("episteme.db")))
    print("revisão alembic:", con.execute("SELECT version_num FROM alembic_version").fetchone())
    print("páginas com impressão:", con.execute("SELECT COUNT(*), SUM(impressao IS NOT NULL) FROM pagina").fetchone())
    json.dump({"depois": depois, "dif": dif}, open(RAIZ / "fase2.json", "w"), ensure_ascii=False, indent=1)

elif fase == "fase3":
    # restauração em ambiente isolado (pasta nova), sem índice semântico, a partir do backup feito pela v0.3.0
    f1 = json.load(open(RAIZ / "fase1.json")); ids = f1["ids"]
    destino = RAIZ / "restaurado"; shutil.rmtree(destino, ignore_errors=True)
    arq = next((HOME / "backups").glob(ids["backup_v030"] + "*")) if (HOME / "backups").exists() else next(HOME.rglob(ids["backup_v030"]))
    r = cli(ATUAL, destino, "restaurar", str(arq), str(destino / "dados"))  # destino = pasta de dados, como no atualizar.ps1; print("restaurar:", r.returncode, r.stdout.strip()[-300:], r.stderr.strip()[-300:])
    assert r.returncode == 0
    print("índice semântico na pasta restaurada:", [str(x.relative_to(destino)) for x in destino.rglob("*") if "semant" in str(x).lower()])
    p, tok = iniciar(ATUAL, destino)
    est = req("/api/sistema/estado", tok); print("restaurado:", est["versao"], est.get("revisao_esquema"))
    depois = instantaneo(tok, ids)
    dif = {k: (f1["antes"][k], depois[k]) for k in f1["antes"] if k not in ("versoes_fonte",) and f1["antes"][k] != depois[k]}
    print("diferenças na restauração:", json.dumps(dif, ensure_ascii=False)[:2000] if dif else "nenhuma")
    sem = req("/api/semantica", tok); print("semântica:", sem["disponivel"], sem["motivo"])
    print("busca lexical:", req("/api/busca", tok, "POST", {"consulta": "estresse AND policiais"})["total"])
    parar(p, tok)
