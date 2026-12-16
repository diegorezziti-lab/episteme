#!/usr/bin/env bash
# Gera dist/Episteme-v<versão>.zip: arquivos versionados no Git + interface compilada.
set -euo pipefail
RAIZ="$(cd "$(dirname "$0")/.." && pwd)"
cd "$RAIZ"
VERSAO=$(grep -m1 '__version__' backend/episteme/__init__.py | cut -d'"' -f2)
(cd frontend && npm ci --no-fund --no-audit >/dev/null && npm run build >/dev/null)
mkdir -p dist
python3 - "$VERSAO" <<'PY'
import subprocess, sys, zipfile
from pathlib import Path
versao = sys.argv[1]
raiz = Path.cwd()
nome = f"Episteme-v{versao}"
destino = raiz / "dist" / f"{nome}.zip"
arquivos = subprocess.run(["git", "ls-files"], capture_output=True, text=True, check=True).stdout.split()
interface = [p.relative_to(raiz).as_posix() for p in (raiz / "backend/episteme/static/interface").rglob("*") if p.is_file()]
if not interface:
    sys.exit("interface não compilada")
with zipfile.ZipFile(destino, "w", zipfile.ZIP_DEFLATED) as z:
    for rel in sorted(set(arquivos) | set(interface)):
        z.write(raiz / rel, f"{nome}/{rel}")
print(f"{destino} ({destino.stat().st_size // 1024} KB, {len(set(arquivos) | set(interface))} arquivos)")
PY
