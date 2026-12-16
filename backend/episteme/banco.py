"""Conexão com o SQLite, migrações (Alembic) e verificação de recursos."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from alembic import command
from alembic.config import Config as AlembicConfig
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

PASTA_MIGRACOES = Path(__file__).parent / "migracoes"


def criar_engine(caminho_banco: Path) -> Engine:
    engine = create_engine(
        f"sqlite:///{caminho_banco.as_posix()}",
        connect_args={"check_same_thread": False, "timeout": 30},
    )

    @event.listens_for(engine, "connect")
    def _pragmas(dbapi_conn, _record):  # pragma: no cover - simples
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.execute("PRAGMA journal_mode=WAL")
        cur.execute("PRAGMA synchronous=NORMAL")
        cur.close()

    return engine


def fabrica_sessoes(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(bind=engine, expire_on_commit=False)


def _alembic_cfg(caminho_banco: Path) -> AlembicConfig:
    cfg = AlembicConfig()
    cfg.set_main_option("script_location", str(PASTA_MIGRACOES))
    cfg.set_main_option("sqlalchemy.url", f"sqlite:///{caminho_banco.as_posix()}")
    return cfg


def revisao_atual(engine: Engine) -> str | None:
    with engine.connect() as conn:
        return MigrationContext.configure(conn).get_current_revision()


def revisao_mais_recente(caminho_banco: Path) -> str | None:
    return ScriptDirectory.from_config(_alembic_cfg(caminho_banco)).get_current_head()


def precisa_migrar(engine: Engine, caminho_banco: Path) -> bool:
    return revisao_atual(engine) != revisao_mais_recente(caminho_banco)


def migrar(caminho_banco: Path, revisao: str = "head") -> None:
    command.upgrade(_alembic_cfg(caminho_banco), revisao)


def fts5_disponivel() -> bool:
    """O Incremento B usará FTS5; verificamos desde já que o SQLite do Python o oferece."""
    try:
        conn = sqlite3.connect(":memory:")
        conn.execute("CREATE VIRTUAL TABLE t USING fts5(x)")
        conn.close()
        return True
    except sqlite3.OperationalError:
        return False


def integridade_ok(caminho_banco: Path) -> tuple[bool, str]:
    conn = sqlite3.connect(caminho_banco)
    try:
        resultado = conn.execute("PRAGMA integrity_check").fetchone()[0]
        fk = conn.execute("PRAGMA foreign_key_check").fetchall()
    finally:
        conn.close()
    if resultado != "ok":
        return False, resultado
    if fk:
        return False, f"{len(fk)} violações de chave estrangeira"
    return True, "ok"
