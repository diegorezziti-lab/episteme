"""Localização das pastas e configuração persistente do Episteme.

Estrutura padrão (Windows):

    %LOCALAPPDATA%\\Episteme\\
        configuracao.json   preferências e pasta de dados ativa
        execucao\\          PID e token da instância em execução
        dados\\             pasta de dados padrão (alterável)

A variável de ambiente ``EPISTEME_HOME`` substitui a raiz (usada nos testes).
"""

from __future__ import annotations

import json
import os
import sys
from dataclasses import dataclass, field
from pathlib import Path

PORTA_PADRAO = 8765
HOST = "127.0.0.1"
TAMANHO_MAXIMO_PDF = 200 * 1024 * 1024  # 200 MB por arquivo
TAMANHO_MAXIMO_BACKUP = 4 * 1024 * 1024 * 1024  # 4 GB para restauração


def raiz_padrao() -> Path:
    env = os.environ.get("EPISTEME_HOME")
    if env:
        return Path(env).expanduser().resolve()
    if sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        return Path(base) / "Episteme"
    base = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    return Path(base) / "episteme"


@dataclass
class Configuracao:
    raiz: Path
    pasta_dados: Path
    porta: int = PORTA_PADRAO
    tema: str = "automatico"  # claro | escuro | automatico
    extras: dict = field(default_factory=dict)

    @property
    def arquivo(self) -> Path:
        return self.raiz / "configuracao.json"

    @property
    def pasta_execucao(self) -> Path:
        return self.raiz / "execucao"

    # Pastas dentro da pasta de dados
    @property
    def banco(self) -> Path:
        return self.pasta_dados / "episteme.db"

    @property
    def pasta_originais(self) -> Path:
        return self.pasta_dados / "originais"

    @property
    def pasta_backups(self) -> Path:
        return self.pasta_dados / "backups"

    @property
    def pasta_logs(self) -> Path:
        return self.pasta_dados / "logs"

    @property
    def pasta_temporaria(self) -> Path:
        return self.pasta_dados / "temporario"

    def garantir_pastas(self) -> None:
        for p in (
            self.raiz,
            self.pasta_execucao,
            self.pasta_dados,
            self.pasta_originais,
            self.pasta_backups,
            self.pasta_logs,
            self.pasta_temporaria,
        ):
            p.mkdir(parents=True, exist_ok=True)

    def salvar(self) -> None:
        self.raiz.mkdir(parents=True, exist_ok=True)
        conteudo = {
            "pasta_dados": str(self.pasta_dados),
            "porta": self.porta,
            "tema": self.tema,
            **self.extras,
        }
        tmp = self.arquivo.with_suffix(".tmp")
        tmp.write_text(json.dumps(conteudo, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp, self.arquivo)


def carregar(raiz: Path | None = None) -> Configuracao:
    raiz = raiz or raiz_padrao()
    arquivo = raiz / "configuracao.json"
    dados: dict = {}
    if arquivo.exists():
        try:
            dados = json.loads(arquivo.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            dados = {}
    pasta = Path(dados.pop("pasta_dados", raiz / "dados"))
    porta = int(dados.pop("porta", PORTA_PADRAO))
    tema = dados.pop("tema", "automatico")
    if tema not in ("claro", "escuro", "automatico"):
        tema = "automatico"
    cfg = Configuracao(raiz=raiz, pasta_dados=pasta, porta=porta, tema=tema, extras=dados)
    return cfg


def parece_pasta_sincronizada(caminho: Path) -> bool:
    """Heurística: avisa se a pasta parece estar dentro do OneDrive/Dropbox/Google Drive."""
    partes = {p.lower() for p in Path(caminho).parts}
    return any(p.startswith("onedrive") or p in ("dropbox", "google drive", "meu drive") for p in partes)
