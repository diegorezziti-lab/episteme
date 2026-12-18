#!/usr/bin/env bash
# Gera dist/Episteme-v<versão>.zip: arquivos versionados no Git + interface compilada.
set -euo pipefail
RAIZ="$(cd "$(dirname "$0")/.." && pwd)"
cd "$RAIZ"
VERSAO=$(grep -m1 '__version__' backend/episteme/__init__.py | cut -d'"' -f2)
(cd frontend && npm ci --no-fund --no-audit >/dev/null && npm run build >/dev/null)
mkdir -p dist
REVISAO=$(ls backend/episteme/migracoes/versions/ | grep -E '^[0-9]{4}_' | sort | tail -1 | cut -c1-4)
python3 - "$VERSAO" "$REVISAO" <<'PY'
import hashlib, json, subprocess, sys, zipfile
from datetime import datetime, timezone
from pathlib import Path
versao = sys.argv[1]
raiz = Path.cwd()
nome = f"Episteme-v{versao}"
destino = raiz / "dist" / f"{nome}.zip"
arquivos = subprocess.run(["git", "ls-files"], capture_output=True, text=True, check=True).stdout.split()
interface = [p.relative_to(raiz).as_posix() for p in (raiz / "backend/episteme/static/interface").rglob("*") if p.is_file()]
if not interface:
    sys.exit("interface não compilada")
todos = sorted(set(arquivos) | set(interface))
# Manifesto: identidade, versão e SHA-256 de cada arquivo (verificado por "episteme atualizacao verificar").
manifesto = {
    "produto": "Episteme",
    "versao": versao,
    "revisao_esquema": sys.argv[2],
    "gerado_em": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    "arquivos": {rel: hashlib.sha256((raiz / rel).read_bytes()).hexdigest() for rel in todos},
}
with zipfile.ZipFile(destino, "w", zipfile.ZIP_DEFLATED) as z:
    for rel in todos:
        z.write(raiz / rel, f"{nome}/{rel}")
    z.writestr(f"{nome}/MANIFESTO.json", json.dumps(manifesto, ensure_ascii=False, indent=1))
sha = hashlib.sha256(destino.read_bytes()).hexdigest()
(raiz / "dist" / f"{nome}.zip.sha256").write_text(f"{sha}  {nome}.zip\n", encoding="utf-8")
print(f"{destino} ({destino.stat().st_size // 1024} KB, {len(todos)} arquivos)")
print(f"SHA-256: {sha}")
PY
