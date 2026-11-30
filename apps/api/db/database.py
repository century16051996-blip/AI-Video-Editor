"""Kết nối SQLite. Mỗi thao tác mở connection riêng -> an toàn với worker thread."""
from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

_SCHEMA_FILE = Path(__file__).with_name("schema.sql")


def _migrate(conn: sqlite3.Connection) -> None:
    """Migration tăng dần, chỉ thêm column khi DB cũ tồn tại."""
    clip_columns = {row[1] for row in conn.execute("PRAGMA table_info(clips)")}
    if "proxy_path" not in clip_columns:
        conn.execute("ALTER TABLE clips ADD COLUMN proxy_path TEXT")
    if "favorite" not in clip_columns:
        conn.execute("ALTER TABLE clips ADD COLUMN favorite INTEGER NOT NULL DEFAULT 0")
    conn.execute("UPDATE schema_meta SET version=2 WHERE version < 2")


def init_db(db_path: Path) -> None:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(db_path, timeout=30) as conn:
        conn.executescript(_SCHEMA_FILE.read_text(encoding="utf-8"))
        _migrate(conn)


@contextmanager
def db(db_path: Path) -> Iterator[sqlite3.Connection]:
    conn = sqlite3.connect(db_path, timeout=30)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA journal_mode = WAL")
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def rows_to_dicts(rows: list[sqlite3.Row]) -> list[dict]:
    return [dict(row) for row in rows]
