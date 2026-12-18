"""Construye data/hitl.sqlite desde los CSV procesados y el catálogo (se rehace entera en cada ejecución)."""
from __future__ import annotations

import csv
import sqlite3
from pathlib import Path

from . import tables
from .config import CATALOG, DB_PATH, PROCESSED, SQL

NUMERIC = {"REAL", "INTEGER"}


def _types(con: sqlite3.Connection, table: str) -> dict[str, str]:
    return {r[1]: r[2] for r in con.execute(f"PRAGMA table_info({table})")}


def _load(con: sqlite3.Connection, table: str, rows: list[dict]) -> int:
    types = _types(con, table)
    cols = [c for c in rows[0].keys() if c in types] if rows else []
    if not cols:
        return 0

    def conv(c, v):
        if v == "" or v is None:
            return None
        if types[c] == "INTEGER":
            return int(float(v))
        if types[c] == "REAL":
            return float(v)
        return v
    con.executemany(f"INSERT INTO {table} ({','.join(cols)}) VALUES ({','.join('?' * len(cols))})",
                    [[conv(c, r[c]) for c in cols] for r in rows])
    return len(rows)


def build(db_path: Path = DB_PATH, base: Path = PROCESSED) -> dict[str, int]:
    if db_path.exists():
        db_path.unlink()
    con = sqlite3.connect(db_path)
    con.executescript((SQL / "schema.sql").read_text(encoding="utf-8"))
    counts = {}
    for t in ("videos", "publications", "performance_snapshots", "account_snapshots", "production_runs",
              "quality_audits", "costs", "agent_usage"):
        counts[t] = _load(con, t, tables.read(t, base))
    with (CATALOG / "episodes.csv").open(encoding="utf-8", newline="") as f:
        cat = [{k: v for k, v in r.items() if k != "match_pattern"} for r in csv.DictReader(f)]
    counts["episode_catalog"] = _load(con, "episode_catalog", cat)
    con.commit()
    problems = con.execute("PRAGMA foreign_key_check").fetchall()
    con.close()
    if problems:
        raise RuntimeError(f"claves foráneas rotas: {problems[:5]}")
    return counts
