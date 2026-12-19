"""Instalação EXPLÍCITA de um modelo local de embeddings (PROMPT 006-C, §§7 e 14).

Uso (na pasta ``backend``):

    uv run python -m episteme.instalar_modelo --listar
    uv run python -m episteme.instalar_modelo multilingual-e5-small
    uv run python -m episteme.instalar_modelo multilingual-e5-small --de-pasta D:\\modelos\\e5

- Baixa só os arquivos listados no catálogo, da revisão FIXA do repositório oficial no Hugging Face,
  e confere tamanho e SHA-256 de cada um antes de instalar. Arquivo diferente é recusado.
- ``--de-pasta`` instala sem internet, a partir de arquivos obtidos antes (mesma conferência).
- Pede confirmação mostrando procedência, licença, revisão e tamanho (``--sim`` dispensa).
- Nada roda automaticamente: o aplicativo nunca chama este programa.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sys
import urllib.request
from pathlib import Path

from episteme.config import carregar
from episteme.servicos.semantica import ARQUIVO_MANIFESTO, CATALOGO, pasta_modelos

BASE_URL = "https://huggingface.co/{repo}/resolve/{rev}/{caminho}"


def _sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for bloco in iter(lambda: f.read(1 << 20), b""):
            h.update(bloco)
    return h.hexdigest()


def _baixar(url: str, destino: Path, esperado: int) -> None:
    req = urllib.request.Request(url, headers={"User-Agent": "episteme-instalador"})
    with urllib.request.urlopen(req, timeout=60) as r, open(destino, "wb") as f:
        lidos = 0
        while True:
            bloco = r.read(1 << 20)
            if not bloco:
                break
            f.write(bloco)
            lidos += len(bloco)
            print(f"\r  {destino.name}: {lidos / 1e6:6.1f} de {esperado / 1e6:.1f} MB", end="", flush=True)
    print()


def instalar(modelo: str, de_pasta: Path | None = None, confirmar: bool = True, raiz: Path | None = None) -> Path:
    if modelo not in CATALOGO:
        raise SystemExit(f"Modelo desconhecido: {modelo}. Use --listar.")
    c = CATALOGO[modelo]
    total = sum(a["bytes"] for a in c["arquivos"].values())
    print(f"Modelo: {c['nome']}\n  Procedência: https://huggingface.co/{c['repositorio']} (revisão {c['revisao']})\n"
          f"  Licença: {c['licenca']}\n  Tamanho: {total / 1e6:.0f} MB\n  Destino: {pasta_modelos(carregar(raiz)) / modelo}")
    if confirmar and input("Instalar? Digite SIM para continuar: ").strip().upper() != "SIM":
        raise SystemExit("Instalação cancelada.")
    cfg = carregar(raiz)
    final = pasta_modelos(cfg) / modelo
    tmp = pasta_modelos(cfg) / f".instalando-{modelo}"
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir(parents=True)
    try:
        for destino, a in c["arquivos"].items():
            alvo = tmp / destino
            if de_pasta:
                origem = de_pasta / a["origem"] if (de_pasta / a["origem"]).exists() else de_pasta / Path(a["origem"]).name
                if not origem.exists():
                    raise SystemExit(f"Arquivo não encontrado na pasta: {a['origem']}")
                shutil.copyfile(origem, alvo)
            else:
                _baixar(BASE_URL.format(repo=c["repositorio"], rev=c["revisao"], caminho=a["origem"]), alvo, a["bytes"])
            tam, sha = alvo.stat().st_size, _sha256(alvo)
            if tam != a["bytes"] or sha != a["sha256"]:
                raise SystemExit(f"{destino}: tamanho/SHA-256 diferente do catálogo (obtido {tam} bytes, {sha}). Nada foi instalado.")
            print(f"  conferido: {destino} ({sha[:16]}…)")
        manifesto = {k: v for k, v in c.items() if k != "arquivos"}
        manifesto["id"] = modelo
        manifesto["arquivos"] = {k: {**v, "destino": k} for k, v in c["arquivos"].items()}
        (tmp / ARQUIVO_MANIFESTO).write_text(json.dumps(manifesto, ensure_ascii=False, indent=2), encoding="utf-8")
        shutil.rmtree(final, ignore_errors=True)
        os.replace(tmp, final)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print(f"Instalado em {final}. Ative em Configurações → Desempenho e busca semântica.")
    return final


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description="Instala um modelo local de embeddings para a busca semântica do Episteme.")
    ap.add_argument("modelo", nargs="?")
    ap.add_argument("--listar", action="store_true")
    ap.add_argument("--de-pasta", type=Path)
    ap.add_argument("--sim", action="store_true", help="não pedir confirmação")
    a = ap.parse_args(argv)
    if a.listar or not a.modelo:
        for k, c in CATALOGO.items():
            total = sum(x["bytes"] for x in c["arquivos"].values())
            print(f"{k}: {c['nome']} — {c['licenca']} — {total / 1e6:.0f} MB — {c['repositorio']}@{c['revisao'][:12]}"
                  + ("  (recomendado)" if c.get("recomendado") else ""))
        return
    instalar(a.modelo, a.de_pasta, confirmar=not a.sim)


if __name__ == "__main__":
    main(sys.argv[1:])
