"""Backup e restauração.

Um backup é um único ``.zip`` contendo:
- ``banco/episteme.db``: cópia consistente feita pela API de backup do SQLite;
- ``originais/...``: todos os PDFs registrados;
- ``manifesto.json``: versão do Episteme, revisão do esquema, data, contagens e
  SHA-256 de cada arquivo.

A restauração é sempre feita para uma pasta nova (os dados atuais nunca são
sobrescritos), verifica todos os hashes, executa ``PRAGMA integrity_check`` e
aplica migrações quando o backup é de versão anterior.
"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import sqlite3
import threading
import uuid
import zipfile
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath

from episteme import __version__
from episteme.banco import integridade_ok, migrar
from episteme.config import TAMANHO_MAXIMO_BACKUP, Configuracao
from episteme.servicos.erros import ErroEpisteme

FORMATO = 1
PREFIXO = "episteme-backup-"
PADRAO_ORIGINAL = re.compile(r"originais/([0-9a-f]{2})/([0-9a-f]{64})\.pdf")

# TEC-004: um backup por vez dentro do processo; nomes temporários únicos.
_TRAVA_BACKUP = threading.Lock()


def _sha256_arquivo(caminho: Path) -> str:
    h = hashlib.sha256()
    with open(caminho, "rb") as f:
        for bloco in iter(lambda: f.read(1024 * 1024), b""):
            h.update(bloco)
    return h.hexdigest()


def _revisao(conn: sqlite3.Connection) -> str | None:
    try:
        linha = conn.execute("SELECT version_num FROM alembic_version").fetchone()
    except sqlite3.OperationalError:
        return None
    return linha[0] if linha else None


def _contagens(conn: sqlite3.Connection) -> dict[str, int]:
    tabelas = {
        "projetos": "projeto",
        "notas": "nota_projeto",
        "documentos": "documento",
        "arquivos_originais": "arquivo_original",
        "vinculos_projeto_documento": "projeto_documento",
        "versoes_de_metadados": "metadado_documento",
        # revisão 0002 (só contadas se existirem: backups da 0.1.0 não as têm)
        "paginas_indexadas": "pagina",
        "sugestoes_de_metadados": "metadado_sugerido",
        "colecoes": "colecao",
        "etiquetas": "etiqueta",
        "destaques": "destaque",
        "anotacoes": "anotacao",
        # Chaves acrescentadas pela v0.3.0 (revisão 0004). "paginacoes_editoriais" conta uma tabela
        # da 0003, mas só é registrada em bancos já na 0004: assim o backup automático feito ANTES
        # da migração (banco 0003) tem exatamente as chaves que a v0.2.1 confere ao restaurar, e a
        # volta para a v0.2.1 não acusa divergência falsa de contagens.
        "paginacoes_editoriais": "pagina_editorial",
        "paginas_ocr": "pagina_ocr",
        "fontes_documentais": "fonte_documental",
        "fichamentos": "fichamento",
        "trechos_de_fichamento": "fichamento_trecho",
        "versoes_registradas": "registro_versao",
        "matrizes": "matriz",
        "linhas_de_matriz": "matriz_linha",
        "celulas_de_matriz": "matriz_celula",
        "conceitos": "conceito",
        "definicoes": "definicao_conceito",
        "argumentos": "argumento",
        "evidencias_de_argumento": "argumento_evidencia",
    }
    existentes = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    if "fichamento" not in existentes:  # banco anterior à 0004
        tabelas.pop("paginacoes_editoriais")
    return {
        k: conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for k, t in tabelas.items() if t in existentes
    }


def _contagens_conferem(no_manifesto: dict | None, restauradas: dict) -> bool:
    if not isinstance(no_manifesto, dict) or not no_manifesto:
        return False
    return all(restauradas.get(k) == v for k, v in no_manifesto.items())


def criar_backup(cfg: Configuracao, destino_pasta: Path | None = None) -> Path:
    with _TRAVA_BACKUP:
        return _criar_backup(cfg, destino_pasta)


def _original_valido(rel: str, sha: str) -> bool:
    m = PADRAO_ORIGINAL.fullmatch(rel or "")
    return bool(m) and m.group(2) == sha and m.group(1) == sha[:2]


def _criar_backup(cfg: Configuracao, destino_pasta: Path | None) -> Path:
    if not cfg.banco.exists():
        raise ErroEpisteme("Não há banco de dados para copiar.")
    pasta = destino_pasta or cfg.pasta_backups
    pasta.mkdir(parents=True, exist_ok=True)
    carimbo = datetime.now(UTC).strftime("%Y%m%d-%H%M%S")
    final = pasta / f"{PREFIXO}{carimbo}.zip"
    n = 1
    while final.exists():
        n += 1
        final = pasta / f"{PREFIXO}{carimbo}-{n}.zip"
    final.touch(exist_ok=False)  # reserva o nome
    parcial = pasta / f"{final.name}.{uuid.uuid4().hex[:8]}.parcial"
    copia_banco = cfg.pasta_temporaria / f"backup-{uuid.uuid4().hex}.db"
    cfg.pasta_temporaria.mkdir(parents=True, exist_ok=True)

    origem = sqlite3.connect(cfg.banco)
    copia = sqlite3.connect(copia_banco)
    try:
        origem.backup(copia)
        revisao = _revisao(copia)
        contagens = _contagens(copia)
        originais = copia.execute("SELECT sha256, caminho_relativo, tamanho FROM arquivo_original").fetchall()
    finally:
        copia.close()
        origem.close()

    try:
        arquivos = []
        with zipfile.ZipFile(parcial, "w", allowZip64=True) as z:
            z.write(copia_banco, "banco/episteme.db", compress_type=zipfile.ZIP_DEFLATED)
            arquivos.append(
                {"caminho": "banco/episteme.db", "sha256": _sha256_arquivo(copia_banco), "tamanho": copia_banco.stat().st_size}
            )
            for sha, rel, tamanho in originais:
                if not _original_valido(rel, sha):
                    raise ErroEpisteme("Registro de original com caminho inválido no banco. Backup cancelado.")
                caminho = cfg.pasta_dados / rel
                if not caminho.exists():
                    raise ErroEpisteme(f"Original ausente no disco (sha256 {sha[:12]}…). Backup cancelado.")
                if _sha256_arquivo(caminho) != sha:
                    raise ErroEpisteme(f"Original alterado no disco (sha256 {sha[:12]}…). Backup cancelado.")
                z.write(caminho, rel, compress_type=zipfile.ZIP_STORED)
                arquivos.append({"caminho": rel, "sha256": sha, "tamanho": tamanho})
            manifesto = {
                "formato": FORMATO,
                "aplicativo": "Episteme",
                "versao_episteme": __version__,
                "revisao_esquema": revisao,
                "criado_em": datetime.now(UTC).isoformat(),
                "contagens": contagens,
                "arquivos": arquivos,
            }
            z.writestr("manifesto.json", json.dumps(manifesto, ensure_ascii=False, indent=2))
        with zipfile.ZipFile(parcial) as z:
            if z.testzip() is not None:
                raise ErroEpisteme("Falha na verificação do arquivo de backup.")
        parcial.replace(final)
    except BaseException:
        parcial.unlink(missing_ok=True)
        final.unlink(missing_ok=True)
        raise
    finally:
        copia_banco.unlink(missing_ok=True)
    return final


def listar_backups(cfg: Configuracao) -> list[dict]:
    if not cfg.pasta_backups.exists():
        return []
    itens = []
    for p in sorted(cfg.pasta_backups.glob(f"{PREFIXO}*.zip"), reverse=True):
        st = p.stat()
        if st.st_size == 0:  # nome reservado por um backup em andamento
            continue
        itens.append(
            {
                "nome": p.name,
                "tamanho": st.st_size,
                "modificado_em": datetime.fromtimestamp(st.st_mtime, UTC).isoformat(),
            }
        )
    return itens


def _membro_seguro(nome: str) -> bool:
    p = PurePosixPath(nome)
    if p.is_absolute() or ".." in p.parts or "\\" in nome or ":" in nome:
        return False
    return nome == "manifesto.json" or nome == "banco/episteme.db" or (
        p.parts[0] == "originais" and len(p.parts) == 3 and p.suffix == ".pdf"
    )


def ler_manifesto(caminho_zip: Path) -> dict:
    try:
        with zipfile.ZipFile(caminho_zip) as z:
            return json.loads(z.read("manifesto.json").decode("utf-8"))
    except (zipfile.BadZipFile, KeyError, json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise ErroEpisteme("Arquivo de backup inválido ou sem manifesto.") from exc


def restaurar_backup(caminho_zip: Path, destino: Path) -> dict:
    """Restaura em ``destino`` (pasta nova ou vazia). Retorna relatório de verificação."""
    caminho_zip = Path(caminho_zip)
    destino = Path(destino)
    if destino.exists() and any(destino.iterdir()):
        raise ErroEpisteme("A pasta de destino da restauração precisa estar vazia ou não existir.")
    manifesto = ler_manifesto(caminho_zip)
    if manifesto.get("formato") != FORMATO or manifesto.get("aplicativo") != "Episteme":
        raise ErroEpisteme("Formato de backup não reconhecido.")

    criada = not destino.exists()
    destino.mkdir(parents=True, exist_ok=True)
    try:
        with zipfile.ZipFile(caminho_zip) as z:
            membros = z.infolist()
            total = sum(m.file_size for m in membros)
            if total > TAMANHO_MAXIMO_BACKUP:
                raise ErroEpisteme("Backup excede o tamanho máximo suportado para restauração.")
            for m in membros:
                if m.is_dir():
                    continue
                if not _membro_seguro(m.filename):
                    raise ErroEpisteme(f"Backup contém caminho não permitido: {m.filename!r}.")
            esperados = {a["caminho"]: a for a in manifesto.get("arquivos", [])}
            # TEC-003: o manifesto só pode listar caminhos permitidos e exatamente os arquivos do ZIP.
            for rel in esperados:
                if not _membro_seguro(rel) or rel == "manifesto.json":
                    raise ErroEpisteme(f"Manifesto contém caminho não permitido: {rel!r}.")
            no_zip = {m.filename for m in membros if not m.is_dir()} - {"manifesto.json"}
            if set(esperados) != no_zip:
                raise ErroEpisteme("O manifesto não corresponde aos arquivos do backup.")
            for rel, info in esperados.items():
                if rel.startswith("originais/") and not _original_valido(rel, info.get("sha256", "")):
                    raise ErroEpisteme(f"Original com nome divergente do hash: {rel!r}.")
            for m in membros:
                if m.is_dir() or m.filename == "manifesto.json":
                    continue
                if m.filename not in esperados:
                    raise ErroEpisteme(f"Arquivo fora do manifesto: {m.filename!r}.")
                alvo = destino / m.filename
                alvo.parent.mkdir(parents=True, exist_ok=True)
                with z.open(m) as origem, open(alvo, "wb") as saida:
                    shutil.copyfileobj(origem, saida, 1024 * 1024)
            z.extract("manifesto.json", destino / "backups")  # guarda o manifesto de origem

        # Verificação dos hashes
        divergencias = []
        for rel, info in esperados.items():
            alvo = destino / rel
            if not alvo.exists():
                divergencias.append(f"ausente: {rel}")
            elif _sha256_arquivo(alvo) != info["sha256"]:
                divergencias.append(f"hash divergente: {rel}")
        if divergencias:
            raise ErroEpisteme("Verificação de integridade falhou: " + "; ".join(divergencias[:5]))

        banco_rest = destino / "episteme.db"
        (destino / "banco" / "episteme.db").replace(banco_rest)
        (destino / "banco").rmdir()
        (destino / "backups" / "manifesto.json").rename(destino / "backups" / "manifesto-da-restauracao.json")

        ok, detalhe = integridade_ok(banco_rest)
        if not ok:
            raise ErroEpisteme(f"Banco restaurado falhou na verificação de integridade: {detalhe}")

        # Todo original referenciado no banco precisa estar presente e íntegro
        conn = sqlite3.connect(banco_rest)
        try:
            refs = conn.execute("SELECT sha256, caminho_relativo FROM arquivo_original").fetchall()
        finally:
            conn.close()
        for sha, rel in refs:
            if not _original_valido(rel, sha):
                raise ErroEpisteme("O banco do backup contém caminho de original inválido.")
            alvo = destino / rel
            if not alvo.exists() or _sha256_arquivo(alvo) != sha:
                raise ErroEpisteme(f"Original referenciado ausente ou alterado: {rel}")

        migrar(banco_rest)
        conn = sqlite3.connect(banco_rest)
        try:
            contagens = _contagens(conn)
            revisao = _revisao(conn)
        finally:
            conn.close()
        for sub in ("originais", "backups", "logs", "temporario"):
            (destino / sub).mkdir(exist_ok=True)
        for rel in esperados:
            if rel.startswith("originais/"):
                (destino / rel).chmod(0o444)
        return {
            "destino": str(destino),
            "versao_episteme_do_backup": manifesto.get("versao_episteme"),
            "revisao_esquema_do_backup": manifesto.get("revisao_esquema"),
            "revisao_esquema_apos_restauracao": revisao,
            "arquivos_verificados": len(esperados),
            "contagens_no_manifesto": manifesto.get("contagens"),
            "contagens_restauradas": contagens,
            # Compara só as contagens registradas no manifesto: um backup da 0.1.0 não tem as
            # tabelas da 0.2.0, que passam a existir (vazias) após a migração da restauração.
            "contagens_conferem": _contagens_conferem(manifesto.get("contagens"), contagens),
            "integridade": "ok",
        }
    except BaseException:
        if criada:
            shutil.rmtree(destino, ignore_errors=True)
        else:
            for filho in destino.iterdir():
                if filho.is_dir():
                    shutil.rmtree(filho, ignore_errors=True)
                else:
                    filho.unlink(missing_ok=True)
        raise
