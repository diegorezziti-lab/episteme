"""Codificador DETERMINÍSTICO só para testes (nunca exposto no aplicativo).

Não é um modelo de linguagem: soma vetores fixos por palavra, com alguns grupos de palavras
"equivalentes" (inclusive entre português e inglês) mapeados para o mesmo vetor. Serve para testar
a mecânica (segmentação, índice, fila, escopo, fusão, rastreabilidade), não a qualidade semântica.
"""

from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from pathlib import Path

import numpy as np

DIM = 64
GRUPOS = [
    {"estresse", "stress", "tensao", "pressao"},
    {"policial", "policiais", "police", "policia", "officer", "officers", "militar"},
    {"saude", "health", "mental", "psiquico", "sofrimento", "wellbeing"},
    {"cuidado", "care", "acolhimento", "atencao"},
    {"coping", "enfrentamento"},
]
_GRUPO = {p: i for i, g in enumerate(GRUPOS) for p in g}


def dobrar(t: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", t) if unicodedata.category(c) != "Mn")


def _vetor_palavra(p: str) -> np.ndarray:
    chave = f"g{_GRUPO[p]}" if p in _GRUPO else p
    semente = int(hashlib.md5(chave.encode()).hexdigest()[:8], 16)
    return np.random.default_rng(semente).standard_normal(DIM).astype(np.float32)


class CodificadorTeste:
    dimensao = DIM

    def __init__(self, pasta=None, threads=1):
        self.threads = threads
        self.chamadas = 0

    def codificar(self, textos, tipo):
        self.chamadas += 1
        out = np.zeros((len(textos), DIM), np.float32)
        for i, t in enumerate(textos):
            for p in re.findall(r"\w+", dobrar(t).lower()):
                out[i] += _vetor_palavra(p)
            n = np.linalg.norm(out[i])
            out[i] = out[i] / n if n else out[i]
        return out


def instalar_modelo_teste(pasta: Path) -> Path:
    pasta.mkdir(parents=True, exist_ok=True)
    (pasta / "episteme-modelo.json").write_text(json.dumps({
        "id": "teste-deterministico", "nome": "Codificador de teste", "repositorio": "teste/local", "revisao": "0" * 40,
        "dimensao": DIM, "max_tokens": 512, "licenca": "teste", "arquivos": {}}), encoding="utf-8")
    return pasta


class CodificadorQueCai(CodificadorTeste):
    """Simula um modelo que derruba o próprio processo ao codificar (instrução não suportada,
    falta de memória). Só faz sentido dentro do processo auxiliar."""

    def codificar(self, textos, tipo):
        import os

        os._exit(3)
