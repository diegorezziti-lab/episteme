"""Linha de comando do Episteme.

    episteme iniciar [--sem-navegador] [--porta N]
    episteme encerrar
    episteme abrir
    episteme backup
    episteme restaurar ARQUIVO.zip PASTA_DESTINO
    episteme diagnostico
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import signal
import socket
import sys
import threading
import time
import urllib.request
import webbrowser
from datetime import UTC, datetime
from logging.handlers import RotatingFileHandler
from pathlib import Path

from episteme import __version__
from episteme.config import HOST, Configuracao, carregar

log = logging.getLogger("episteme")


def _configurar_log(cfg: Configuracao) -> None:
    cfg.pasta_logs.mkdir(parents=True, exist_ok=True)
    h = RotatingFileHandler(cfg.pasta_logs / "episteme.log", maxBytes=2_000_000, backupCount=3, encoding="utf-8")
    h.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    raiz = logging.getLogger()
    raiz.setLevel(logging.INFO)
    raiz.addHandler(h)
    console = logging.StreamHandler()
    console.setFormatter(logging.Formatter("%(levelname)s: %(message)s"))
    raiz.addHandler(console)


def _arquivo_instancia(cfg: Configuracao) -> Path:
    return cfg.pasta_execucao / "instancia.json"


def _ler_instancia(cfg: Configuracao) -> dict | None:
    try:
        return json.loads(_arquivo_instancia(cfg).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def _porta_respondendo(porta: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.5)
        return s.connect_ex((HOST, porta)) == 0


def _instancia_ativa(inst: dict) -> bool:
    """Confirma que o serviço registrado em instancia.json está vivo e reconhece o token.

    Porta aberta não basta: o arquivo pode ter ficado de uma execução encerrada à força
    (no Windows, sem limpeza) enquanto outro processo ocupa a porta.
    """
    try:
        porta, token = int(inst["porta"]), str(inst["token"])
    except (KeyError, TypeError, ValueError):
        return False
    if not _porta_respondendo(porta):
        return False
    req = urllib.request.Request(
        f"http://{HOST}:{porta}/api/sistema/estado",
        headers={"Cookie": f"episteme_sessao={token}", "Host": f"{HOST}:{porta}"},
    )
    try:
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req, timeout=3) as r:
            return r.status == 200
    except OSError:
        return False


def _url_entrada(porta: int, token: str) -> str:
    return f"http://{HOST}:{porta}/entrar?t={token}"


def preparar(cfg: Configuracao) -> dict:
    """Etapas anteriores ao serviço: backup automático se houver migração, migração e limpeza.

    Devolve um resumo (usado nos testes e no log). Separado de ``iniciar`` para ser testável.
    """
    from episteme.banco import criar_engine, migrar, precisa_migrar, revisao_atual
    from episteme.servicos.armazenamento import limpar_orfaos
    from episteme.servicos.backup import criar_backup

    resumo: dict = {"backup_automatico": None, "revisao_anterior": None, "orfaos_removidos": 0}
    if cfg.banco.exists():
        engine = criar_engine(cfg.banco)
        try:
            resumo["revisao_anterior"] = revisao_atual(engine)
            pendente = precisa_migrar(engine, cfg.banco) and resumo["revisao_anterior"] is not None
        finally:
            engine.dispose()
        if pendente:
            print("Atualizando o banco de dados; criando backup de segurança antes…")
            caminho = criar_backup(cfg)
            resumo["backup_automatico"] = caminho.name
            log.info("backup automático antes de migração: %s", caminho.name)
    migrar(cfg.banco)

    engine = criar_engine(cfg.banco)
    try:
        resumo["orfaos_removidos"] = limpar_orfaos(cfg, engine)
    finally:
        engine.dispose()
    if resumo["orfaos_removidos"]:
        log.info("originais sem registro removidos na inicialização: %s", resumo["orfaos_removidos"])
    return resumo


def iniciar(cfg: Configuracao, abrir_navegador: bool = True) -> int:
    import uvicorn

    from episteme.aplicacao import criar_app
    from episteme.banco import fts5_disponivel
    from episteme.seguranca import gerar_token

    cfg.garantir_pastas()
    _configurar_log(cfg)

    inst = _ler_instancia(cfg)
    if inst and _instancia_ativa(inst):
        if abrir_navegador:
            print("O Episteme já está em execução. Abrindo o navegador…")
            webbrowser.open(_url_entrada(inst["porta"], inst["token"]))
        else:
            print("O Episteme já está em execução.")
        return 0
    if _porta_respondendo(cfg.porta):
        print(f"ERRO: a porta {cfg.porta} já está em uso por outro programa. "
              "Altere a porta em configuracao.json ou encerre o outro programa.")
        return 2

    if not fts5_disponivel():
        print("ERRO: o SQLite deste Python não oferece FTS5, necessário à busca textual. "
              "Nenhuma alteração foi feita nos dados. Reinstale o Python 3.14 indicado no README.")
        return 3

    preparar(cfg)

    token = gerar_token()
    servidor: uvicorn.Server | None = None

    def encerrar() -> None:
        log.info("encerramento solicitado pela interface")
        if servidor is not None:
            servidor.should_exit = True

    app = criar_app(cfg, token, encerrar=encerrar)
    config = uvicorn.Config(
        app, host=HOST, port=cfg.porta, log_level="warning", access_log=False, server_header=False
    )
    servidor = uvicorn.Server(config)

    _arquivo_instancia(cfg).write_text(
        json.dumps(
            {"pid": os.getpid(), "porta": cfg.porta, "token": token, "iniciado_em": datetime.now(UTC).isoformat()}
        ),
        encoding="utf-8",
    )

    def _abrir_quando_pronto() -> None:
        for _ in range(100):
            if servidor.started:
                webbrowser.open(_url_entrada(cfg.porta, token))
                return
            time.sleep(0.1)

    if abrir_navegador:
        threading.Thread(target=_abrir_quando_pronto, daemon=True).start()

    print(f"Episteme {__version__} em http://{HOST}:{cfg.porta}  (pasta de dados: {cfg.pasta_dados})")
    print("Para encerrar: botão 'Encerrar' na interface, scripts\\encerrar.ps1 ou Ctrl+C nesta janela.")
    log.info("serviço iniciado (versão %s, porta %s)", __version__, cfg.porta)
    try:
        servidor.run()
    finally:
        _arquivo_instancia(cfg).unlink(missing_ok=True)
        log.info("serviço encerrado")
    return 0


def encerrar(cfg: Configuracao) -> int:
    inst = _ler_instancia(cfg)
    if not inst:
        print("O Episteme não está em execução.")
        return 0
    porta, token = int(inst["porta"]), inst["token"]
    req = urllib.request.Request(
        f"http://{HOST}:{porta}/api/sistema/encerrar",
        method="POST",
        headers={"Cookie": f"episteme_sessao={token}", "X-Episteme": "1", "Host": f"{HOST}:{porta}"},
    )
    try:
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req, timeout=5):
            pass
    except OSError:
        pass
    for _ in range(50):
        if not _porta_respondendo(porta):
            _arquivo_instancia(cfg).unlink(missing_ok=True)
            print("Episteme encerrado.")
            return 0
        time.sleep(0.2)
    pid = int(inst.get("pid", 0))
    if pid:
        try:
            os.kill(pid, signal.SIGTERM)
        except OSError:
            pass
    _arquivo_instancia(cfg).unlink(missing_ok=True)
    print("Encerramento forçado do processo do Episteme.")
    return 0


def abrir(cfg: Configuracao) -> int:
    inst = _ler_instancia(cfg)
    if not inst or not _instancia_ativa(inst):
        print("O Episteme não está em execução. Use o atalho ou scripts\\iniciar.ps1.")
        return 1
    webbrowser.open(_url_entrada(inst["porta"], inst["token"]))
    return 0


def diagnostico(cfg: Configuracao) -> int:
    from episteme.banco import fts5_disponivel

    import sqlite3

    info = {
        "versao_episteme": __version__,
        "python": sys.version.split()[0],
        "sqlite": sqlite3.sqlite_version,
        "fts5": fts5_disponivel(),
        "plataforma": sys.platform,
        "raiz": str(cfg.raiz),
        "pasta_dados": str(cfg.pasta_dados),
        "porta": cfg.porta,
        "em_execucao": bool(_ler_instancia(cfg)),
    }
    print(json.dumps(info, ensure_ascii=False, indent=2))
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="episteme", description=f"Episteme {__version__}")
    sub = ap.add_subparsers(dest="comando", required=True)
    pi = sub.add_parser("iniciar", help="inicia o serviço local e abre o navegador")
    pi.add_argument("--sem-navegador", action="store_true")
    pi.add_argument("--porta", type=int)
    sub.add_parser("encerrar", help="encerra o serviço em execução")
    sub.add_parser("abrir", help="abre o navegador na instância em execução")
    sub.add_parser("backup", help="cria um backup na pasta de backups")
    pr = sub.add_parser("restaurar", help="restaura um backup em uma pasta nova")
    pr.add_argument("arquivo")
    pr.add_argument("destino")
    sub.add_parser("diagnostico", help="mostra versões e caminhos (sem conteúdo)")
    pa = sub.add_parser("atualizacao", help="atualização por pacote ZIP local (usada por scripts\\atualizar.ps1)")
    pa.add_argument("acao", choices=("verificar", "extrair", "conferir"))
    pa.add_argument("pacote", nargs="?")
    pa.add_argument("--destino")
    args = ap.parse_args(argv)

    cfg = carregar()
    if args.comando == "iniciar":
        if args.porta:
            cfg.porta = args.porta
        return iniciar(cfg, abrir_navegador=not args.sem_navegador)
    if args.comando == "encerrar":
        return encerrar(cfg)
    if args.comando == "abrir":
        return abrir(cfg)
    if args.comando == "diagnostico":
        return diagnostico(cfg)
    if args.comando == "backup":
        from episteme.servicos.backup import criar_backup
        from episteme.servicos.erros import ErroEpisteme

        try:
            print(f"Backup criado: {criar_backup(cfg)}")
        except ErroEpisteme as e:
            print(f"ERRO: {e.mensagem}")
            return 1
        return 0
    if args.comando == "atualizacao":
        from episteme.servicos import atualizacao
        from episteme.servicos.erros import ErroEpisteme

        try:
            if args.acao == "conferir":
                rel = atualizacao.conferir()
            elif not args.pacote:
                print("ERRO: informe o caminho do pacote ZIP.")
                return 2
            elif args.acao == "verificar":
                rel = atualizacao.verificar_pacote(Path(args.pacote))
            else:
                destino = Path(args.destino) if args.destino else cfg.raiz / "programa"
                rel = {"pasta": str(atualizacao.extrair(Path(args.pacote), destino))}
        except ErroEpisteme as e:
            print(f"ERRO: {e.mensagem}")
            return 1
        print(json.dumps(rel, ensure_ascii=False, indent=2))
        return 0
    if args.comando == "restaurar":
        from episteme.servicos.backup import restaurar_backup
        from episteme.servicos.erros import ErroEpisteme

        try:
            rel = restaurar_backup(Path(args.arquivo), Path(args.destino))
        except ErroEpisteme as e:
            print(f"ERRO: {e.mensagem}")
            return 1
        print(json.dumps(rel, ensure_ascii=False, indent=2))
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
