"""Backfill the SQLite mirror (Phase 3) from the JSON operational stores.

JSON stays the source of truth; this only populates the mirror tables
(portfolio_snapshot, alerts, triggered_alerts, committee_minutes) so
they can be queried/verified. Keyed tables use INSERT OR REPLACE, so
re-running is idempotent. Default mode is plan (dry-run, writes
nothing); pass --apply to write. Target db comes from
TRADING_SQLITE_MIRROR or --db.

Usage:
    python3 scripts/backfill_sqlite_mirror.py [--apply] [--db PATH] [--data-dir PATH]
"""
from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from trading_agent.storage import mirror_alerts, mirror_minutes, mirror_portfolio

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_DATA_DIR = os.path.join(BASE_DIR, "data")


def _load_json(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def _load_minutes(path):
    records = []
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    records.append(json.loads(line))
                except Exception:
                    continue
    return records


def read_stores(data_dir: str) -> dict:
    portfolio = _load_json(os.path.join(data_dir, "portfolio.json"))
    alerts_doc = _load_json(os.path.join(data_dir, "alerts.json"))
    minutes = _load_minutes(os.path.join(data_dir, "committee_minutes.jsonl"))
    return {
        "portfolio": portfolio,
        "alerts": alerts_doc.get("alerts", []),
        "triggered": alerts_doc.get("triggered", []),
        "minutes": minutes,
    }


def plan(data_dir: str = DEFAULT_DATA_DIR) -> dict:
    """Count what would be mirrored, writing nothing."""
    stores = read_stores(data_dir)
    return {
        "portfolio_snapshot": 1 if stores["portfolio"] else 0,
        "alerts": len(stores["alerts"]),
        "triggered": len(stores["triggered"]),
        "minutes": len(stores["minutes"]),
    }


def apply(db_path: str, data_dir: str = DEFAULT_DATA_DIR) -> dict:
    """Mirror all stores into db_path. Idempotent for keyed tables."""
    stores = read_stores(data_dir)
    ok = {
        "portfolio": mirror_portfolio(db_path, stores["portfolio"]) if stores["portfolio"] else True,
        "alerts": mirror_alerts(db_path, stores["alerts"], stores["triggered"]),
        "minutes": mirror_minutes(db_path, stores["minutes"]),
    }
    return {"ok": ok, **plan(data_dir)}


def verify(db_path: str) -> dict:
    if not os.path.exists(db_path):
        return {"exists": False}
    con = sqlite3.connect(db_path, timeout=5)
    counts = {}
    for table in ("portfolio_snapshot", "alerts", "triggered_alerts", "committee_minutes"):
        try:
            counts[table] = con.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        except Exception:
            counts[table] = None
    con.close()
    return {"exists": True, "counts": counts}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--apply", action="store_true", help="write to the mirror (default: plan only)")
    ap.add_argument("--db", default=os.getenv("TRADING_SQLITE_MIRROR", ""), help="SQLite mirror path")
    ap.add_argument("--data-dir", default=DEFAULT_DATA_DIR)
    args = ap.parse_args(argv)

    print("[plan]", plan(args.data_dir))
    if args.apply:
        if not args.db:
            print("[error] --db or TRADING_SQLITE_MIRROR required with --apply")
            return 2
        print("[apply]", apply(args.db, args.data_dir))
        print("[verify]", verify(args.db))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
