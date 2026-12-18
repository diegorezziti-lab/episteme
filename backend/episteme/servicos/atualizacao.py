"""Atualização por pacote ZIP local (SIS-001). Sem internet: o pacote é escolhido pelo pesquisador.

Etapas (orquestradas por ``scripts/atualizar.ps1``):

1. ``verificar``: identidade (produto "Episteme"), versão (maior que a instalada), estrutura
   (arquivos obrigatórios, caminhos seguros, sem arquivos fora do manifesto) e integridade
   (SHA-256 de cada arquivo contra ``MANIFESTO.json``). O SHA-256 do próprio ZIP é exibido para
   conferência com o valor publicado na entrega. Não há assinatura criptográfica: a autenticidade
   depende dessa conferência (ver DECISIONS E31).
2. encerrar o Episteme e criar backup (comandos já existentes);
3. ``extrair``: em pasta temporária, renomeada para ``programa/Episteme-vX.Y.Z`` só ao final;
4. dependências (``uv sync --frozen``) e ``conferir`` com a versão nova: migração controlada
   (com o backup automático de ``preparar``), início real do serviço e verificação da API;
5. atalho principal apontado para a versão nova apenas se a conferência passar; caso contrário
   o atalho continua na versão anterior e o banco é restaurado a partir do backup da etapa 2.

Nenhuma etapa apaga dados de ``dados/``.
"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import socket
import subprocess
import sys
import time
import urllib.request
import zipfile
from pathlib import Path, PurePosixPath

from episteme import __version__
from episteme.servicos.erros import ErroEpisteme

PRODUTO = "Episteme"
OBRIGATORIOS = (
    "MANIFESTO.json",
    "backend/pyproject.toml",
    "backend/uv.lock",
    "backend/episteme/__init__.py",
    "backend/episteme/static/interface/index.html",
    "scripts/instalar.ps1",
    "scripts/criar-atalho.ps1",
    "scripts/comum.ps1",
)
LIMITE_DESCOMPACTADO = 600 * 1024 * 1024
RE_VERSAO = re.compile(r"^(\d+)\.(\d+)\.(\d+)$")


def versao_tupla(v: str) -> tuple[int, int, int]:
    m = RE_VERSAO.match(v or "")
    if not m:
        raise ErroEpisteme(f"Versão inválida no pacote: {v!r}.")
    return tuple(int(x) for x in m.groups())  # type: ignore[return-value]


def sha256_arquivo(caminho: Path) -> str:
    h = hashlib.sha256()
    with open(caminho, "rb") as f:
        for bloco in iter(lambda: f.read(1 << 20), b""):
            h.update(bloco)
    return h.hexdigest()


def _caminho_seguro(nome: str) -> bool:
    if "\\" in nome or nome.startswith("/") or re.match(r"^[A-Za-z]:", nome):
        return False
    partes = PurePosixPath(nome).parts
    return bool(partes) and ".." not in partes


def verificar_pacote(zip_path: Path, versao_atual: str = __version__) -> dict:
    if not zip_path.is_file():
        raise ErroEpisteme("Pacote não encontrado.")
    if not zipfile.is_zipfile(zip_path):
        raise ErroEpisteme("O arquivo escolhido não é um pacote ZIP válido.")
    with zipfile.ZipFile(zip_path) as z:
        infos = [i for i in z.infolist() if not i.is_dir()]
        nomes = [i.filename for i in infos]
        if not nomes or not all(_caminho_seguro(n) for n in nomes):
            raise ErroEpisteme("Pacote recusado: contém caminhos inválidos.")
        raizes = {n.split("/", 1)[0] for n in nomes}
        if len(raizes) != 1:
            raise ErroEpisteme("Pacote recusado: estrutura inesperada (mais de uma pasta raiz).")
        raiz = raizes.pop()
        if not raiz.startswith(f"{PRODUTO}-v"):
            raise ErroEpisteme("Pacote recusado: não é um pacote do Episteme.")
        if sum(i.file_size for i in infos) > LIMITE_DESCOMPACTADO:
            raise ErroEpisteme("Pacote recusado: tamanho descompactado acima do limite.")
        rel = {n.split("/", 1)[1]: n for n in nomes if "/" in n}
        faltando = [o for o in OBRIGATORIOS if o not in rel]
        if faltando:
            raise ErroEpisteme("Pacote recusado: faltam arquivos obrigatórios (" + ", ".join(faltando) + ").")
        try:
            manifesto = json.loads(z.read(rel["MANIFESTO.json"]).decode("utf-8"))
        except ValueError as e:
            raise ErroEpisteme("Pacote recusado: manifesto ilegível.") from e
        if manifesto.get("produto") != PRODUTO:
            raise ErroEpisteme("Pacote recusado: o manifesto não identifica o Episteme.")
        versao = str(manifesto.get("versao", ""))
        if raiz != f"{PRODUTO}-v{versao}":
            raise ErroEpisteme("Pacote recusado: a versão do manifesto não corresponde ao nome da pasta.")
        init = z.read(rel["backend/episteme/__init__.py"]).decode("utf-8", "replace")
        if f'__version__ = "{versao}"' not in init:
            raise ErroEpisteme("Pacote recusado: a versão do programa não corresponde ao manifesto.")
        if versao_tupla(versao) <= versao_tupla(versao_atual):
            raise ErroEpisteme(f"O pacote é da versão {versao}; a versão instalada é {versao_atual}. "
                               "Só é possível atualizar para uma versão mais nova.")
        arquivos = manifesto.get("arquivos")
        if not isinstance(arquivos, dict) or not arquivos:
            raise ErroEpisteme("Pacote recusado: manifesto sem a lista de arquivos.")
        extras = sorted(set(rel) - set(arquivos) - {"MANIFESTO.json"})
        if extras:
            raise ErroEpisteme(f"Pacote recusado: {len(extras)} arquivo(s) fora do manifesto (ex.: {extras[0]}).")
        for caminho, esperado in arquivos.items():
            if caminho not in rel:
                raise ErroEpisteme(f"Pacote recusado: arquivo do manifesto ausente ({caminho}).")
            h = hashlib.sha256()
            with z.open(rel[caminho]) as f:
                for bloco in iter(lambda: f.read(1 << 20), b""):
                    h.update(bloco)
            if h.hexdigest() != esperado:
                raise ErroEpisteme(f"Pacote recusado: arquivo alterado ou corrompido ({caminho}).")
    return {
        "produto": PRODUTO,
        "versao": versao,
        "versao_instalada": versao_atual,
        "pasta": raiz,
        "arquivos": len(arquivos),
        "sha256_pacote": sha256_arquivo(zip_path),
        "revisao_esquema": manifesto.get("revisao_esquema"),
    }


def extrair(zip_path: Path, destino_base: Path, versao_atual: str = __version__) -> Path:
    info = verificar_pacote(zip_path, versao_atual)
    destino_base.mkdir(parents=True, exist_ok=True)
    final = destino_base / info["pasta"]
    if final.exists():
        raise ErroEpisteme(f"A pasta {final} já existe. Remova-a ou renomeie-a antes de atualizar.")
    temporaria = destino_base / f".extraindo-{info['pasta']}-{int(time.time())}"
    try:
        with zipfile.ZipFile(zip_path) as z:
            for i in z.infolist():
                if i.is_dir():
                    continue
                rel = i.filename.split("/", 1)[1]
                alvo = temporaria / rel
                alvo.parent.mkdir(parents=True, exist_ok=True)
                with z.open(i) as src, open(alvo, "wb") as dst:
                    shutil.copyfileobj(src, dst)
        temporaria.rename(final)
    except Exception:
        shutil.rmtree(temporaria, ignore_errors=True)
        raise
    return final


def _porta_livre() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def conferir(prazo: float = 60.0) -> dict:
    """Executada pela versão NOVA: inicia o serviço de verdade (o que aplica a migração com
    backup automático), confere a API autenticada e encerra pelo caminho normal."""
    from episteme.config import carregar  # noqa: PLC0415

    cfg = carregar()
    instancia = cfg.pasta_execucao / "instancia.json"
    porta = _porta_livre()
    proc = subprocess.Popen(
        [sys.executable, "-m", "episteme", "iniciar", "--sem-navegador", "--porta", str(porta)],
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
    )
    sem_proxy = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    limite = time.monotonic() + prazo
    estado = None
    token = None
    try:
        while time.monotonic() < limite and proc.poll() is None:
            try:
                dados = json.loads(instancia.read_text(encoding="utf-8"))
                if int(dados.get("porta", 0)) == porta:
                    token = dados["token"]
                    req = urllib.request.Request(
                        f"http://127.0.0.1:{porta}/api/sistema/estado",
                        headers={"Cookie": f"episteme_sessao={token}", "Host": f"127.0.0.1:{porta}"},
                    )
                    with sem_proxy.open(req, timeout=5) as r:
                        estado = json.loads(r.read().decode("utf-8"))
                        break
            except (OSError, ValueError, KeyError):
                pass
            time.sleep(0.3)
    finally:
        if token and proc.poll() is None:
            req = urllib.request.Request(
                f"http://127.0.0.1:{porta}/api/sistema/encerrar", method="POST",
                headers={"Cookie": f"episteme_sessao={token}", "Host": f"127.0.0.1:{porta}", "X-Episteme": "1"},
            )
            try:
                sem_proxy.open(req, timeout=5).close()
            except OSError:
                pass
        try:
            proc.wait(timeout=20)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=10)
    saida = proc.stdout.read().decode("utf-8", "replace") if proc.stdout else ""
    if not estado:
        raise ErroEpisteme("A versão nova não respondeu na conferência.\n" + saida[-2000:])
    if estado.get("versao") != __version__:
        raise ErroEpisteme(f"A conferência encontrou a versão {estado.get('versao')}, esperada {__version__}.")
    return {"versao": estado.get("versao"), "revisao_esquema": estado.get("revisao_esquema"),
            "fts5": estado.get("fts5_disponivel"), "saida": saida[-1000:]}
