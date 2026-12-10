"""Gerenciamento de conexão SQLite e inicialização do schema."""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from ...core.config import settings

SCHEMA_PATH = Path(__file__).resolve().parent / "schema.sql"


def get_connection(db_path: Path | None = None) -> sqlite3.Connection:
    """Abre uma conexão SQLite configurada com foreign keys e Row factory."""
    target = db_path or settings.db_path
    target.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(target), check_same_thread=False, timeout=15.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA journal_mode = WAL;")
    return conn


@contextmanager
def db_session(db_path: Path | None = None) -> Iterator[sqlite3.Connection]:
    """Context manager que fecha a conexão ao final do uso."""
    conn = get_connection(db_path)
    try:
        yield conn
    finally:
        conn.close()


def apply_schema(conn: sqlite3.Connection) -> None:
    """Executa o schema SQL completo (tabelas, índices e triggers de imutabilidade)."""
    sql = SCHEMA_PATH.read_text(encoding="utf-8")
    conn.executescript(sql)
    conn.commit()


def reset_schema_clean(db_path: Path | None = None) -> None:
    """Recria o banco do zero em modo administrativo (para reset de Live Demo)."""
    target = db_path or settings.db_path
    with db_session(target) as conn:
        conn.executescript(
            """
            PRAGMA foreign_keys = OFF;
            DROP TRIGGER IF EXISTS trg_lancamentos_no_update;
            DROP TRIGGER IF EXISTS trg_lancamentos_no_delete;
            DROP TRIGGER IF EXISTS trg_partidas_no_update;
            DROP TRIGGER IF EXISTS trg_partidas_no_delete;
            DROP TABLE IF EXISTS simulacoes_tributarias;
            DROP TABLE IF EXISTS partidas;
            DROP TABLE IF EXISTS lancamentos;
            DROP TABLE IF EXISTS produtos;
            DROP TABLE IF EXISTS contas;
            DROP TABLE IF EXISTS empresas;
            DROP TABLE IF EXISTS usuarios;
            DROP TABLE IF EXISTS cache_api;
            DROP TABLE IF EXISTS configuracoes;
            PRAGMA foreign_keys = ON;
            """
        )
        apply_schema(conn)
