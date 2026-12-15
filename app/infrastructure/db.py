"""数据库连接与建表。"""

from __future__ import annotations

import sqlite3
from pathlib import Path

from app.config import DB_PATH, SQL_DIR


class Database:
    def __init__(self, path: str | Path = DB_PATH) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    def init_schema(self, schema: Path | None = None) -> None:
        target = schema or (SQL_DIR / "schema_sqlite.sql")
        with self.connect() as conn:
            conn.executescript(target.read_text(encoding="utf-8"))