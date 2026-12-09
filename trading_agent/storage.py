"""SQLite mirror of the JSON operational stores (Phase 3, additive only).

JSON stays the source of truth during migration. Every mirror write is
best-effort: failures are swallowed so the trading loop never breaks.
Enable by pointing TRADING_SQLITE_MIRROR at a db path; default off.
"""
from __future__ import annotations

import json
import os
import sqlite3
from datetime import datetime

_SCHEMA = """
CREATE TABLE IF NOT EXISTS portfolio_snapshot (
    id INTEGER PRIMARY KEY AUTOINCREMENT, captured_at TEXT NOT NULL, payload TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS alerts (
    id TEXT PRIMARY KEY, symbol TEXT, condition TEXT, target_price REAL, payload TEXT);
CREATE TABLE IF NOT EXISTS triggered_alerts (
    id TEXT PRIMARY KEY, symbol TEXT, payload TEXT);
CREATE TABLE IF NOT EXISTS committee_minutes (
    minutes_hash TEXT PRIMARY KEY, symbol TEXT, meeting_time TEXT, payload TEXT);
"""


def mirror_enabled() -> str | None:
    return os.getenv("TRADING_SQLITE_MIRROR") or None


def _connect(db_path: str) -> sqlite3.Connection:
    con = sqlite3.connect(db_path, timeout=5)
    con.executescript(_SCHEMA)
    return con


def mirror_portfolio(db_path: str, payload: dict) -> bool:
    try:
        con = _connect(db_path)
        con.execute("INSERT INTO portfolio_snapshot (captured_at, payload) VALUES (?, ?)",
                    (datetime.now().isoformat(timespec="seconds"),
                     json.dumps(payload, ensure_ascii=False, default=str)))
        con.commit()
        con.close()
        return True
    except Exception:
        return False


def mirror_alerts(db_path: str, alerts: list, triggered: list) -> bool:
    try:
        con = _connect(db_path)
        for a in alerts or []:
            con.execute("INSERT OR REPLACE INTO alerts (id, symbol, condition, target_price, payload) VALUES (?,?,?,?,?)",
                        (a.get("id"), a.get("symbol"), a.get("condition"),
                         a.get("target_price"), json.dumps(a, ensure_ascii=False, default=str)))
        for a in triggered or []:
            con.execute("INSERT OR REPLACE INTO triggered_alerts (id, symbol, payload) VALUES (?,?,?)",
                        (a.get("id"), a.get("symbol"), json.dumps(a, ensure_ascii=False, default=str)))
        con.commit()
        con.close()
        return True
    except Exception:
        return False


def mirror_minutes(db_path: str, records: list) -> bool:
    try:
        con = _connect(db_path)
        for r in records or []:
            con.execute("INSERT OR REPLACE INTO committee_minutes (minutes_hash, symbol, meeting_time, payload) VALUES (?,?,?,?)",
                        (r.get("minutes_hash"), r.get("symbol"), r.get("meeting_time"),
                         json.dumps(r, ensure_ascii=False, default=str)))
        con.commit()
        con.close()
        return True
    except Exception:
        return False
