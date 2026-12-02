"""数据库连接与初始化：一条命令建库灌数（S3 闸门 2）。"""
from __future__ import annotations

import os
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = Path(os.environ.get("LOSTFOUND_DB", str(ROOT / "data" / "lostfound.db")))
SCHEMA_PATH = ROOT / "sql" / "schema.sql"


def connect(db_path: Path | str = DB_PATH) -> sqlite3.Connection:
    conn = sqlite3.connect(str(db_path), timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db(db_path: Path | str = DB_PATH, drop: bool = True) -> sqlite3.Connection:
    """建库或重建：执行 schema.sql（含 DROP），返回连接。"""
    path = Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if drop and path.exists():
        os.remove(path)
    conn = connect(path)
    conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
    conn.commit()
    return conn


def load_config(conn: sqlite3.Connection) -> dict:
    rows = conn.execute("SELECT key, value FROM matching_config").fetchall()
    cfg = {}
    for r in rows:
        key, value = r["key"], r["value"]
        try:
            cfg[key] = float(value) if "." in value else int(value)
        except ValueError:
            cfg[key] = value
    return cfg


def now_iso() -> str:
    from datetime import datetime

    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")
