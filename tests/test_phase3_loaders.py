"""Phase 3: extracted UI loaders keep routing; SQLite mirror is non-blocking; PIT guard."""
import os
import sqlite3
import sys
import tempfile
import unittest

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)


class FakeScreener:
    def scan_symbols(self, criteria="all"):
        return f"scan:{criteria}"


class TestLoaders(unittest.TestCase):
    def test_screener_routing_preserved(self):
        from trading_agent.ui_loaders import load_screener_scan
        b, w, a = "BUY", "WATCH", "AVOID"
        self.assertEqual(load_screener_scan(FakeScreener(), "vsa_smc", vsa_scan=(b, w, a)), b)
        self.assertEqual(load_screener_scan(FakeScreener(), "vsa_watchlist", vsa_scan=(b, w, a)), w)
        self.assertEqual(load_screener_scan(FakeScreener(), "avoid_stage4", vsa_scan=(b, w, a)), a)
        self.assertEqual(load_screener_scan(FakeScreener(), "high_risk_bottom_fishing", high_risk_df="HR"), "HR")
        self.assertEqual(load_screener_scan(FakeScreener(), "speculative_momentum", speculative_df="SP"), "SP")
        self.assertEqual(load_screener_scan(FakeScreener(), "all"), "scan:all")

    def test_screener_routing_requires_source(self):
        from trading_agent.ui_loaders import load_screener_scan
        with self.assertRaises(ValueError):
            load_screener_scan(FakeScreener(), "vsa_smc")

    def test_simple_loaders_delegate(self):
        from trading_agent.ui_loaders import load_latest_quote, load_cio_decision

        class E:
            def get_latest_quote(self, s):
                return {"s": s}
            def evaluate_and_decide(self, s):
                return {"d": s}
        self.assertEqual(load_latest_quote(E(), "HPG"), {"s": "HPG"})
        self.assertEqual(load_cio_decision(E(), "HPG"), {"d": "HPG"})


class TestSqliteMirror(unittest.TestCase):
    def test_mirror_roundtrip_and_never_raises(self):
        from trading_agent.storage import mirror_alerts, mirror_minutes, mirror_portfolio
        tmp = tempfile.mkdtemp()
        db = os.path.join(tmp, "mirror.db")
        mirror_portfolio(db, {"cash": 100.0, "holdings": {"HPG": {"quantity": 100}}})
        mirror_alerts(db, [{"id": "ALT1", "symbol": "HPG", "condition": "below", "target_price": 1.0}],
                     [{"id": "ALT0", "symbol": "TCM"}])
        mirror_minutes(db, [{"symbol": "HPG", "minutes_hash": "abc", "allocation_pct": 0}])
        con = sqlite3.connect(db)
        self.assertEqual(con.execute("SELECT COUNT(*) FROM portfolio_snapshot").fetchone()[0], 1)
        self.assertEqual(con.execute("SELECT COUNT(*) FROM alerts").fetchone()[0], 1)
        self.assertEqual(con.execute("SELECT COUNT(*) FROM triggered_alerts").fetchone()[0], 1)
        rows = con.execute("SELECT symbol, minutes_hash FROM committee_minutes").fetchall()
        self.assertEqual(rows, [("HPG", "abc")])
        con.close()
        # Broken path must degrade silently, never raise into the trading loop.
        mirror_portfolio("/nonexistent-dir-xyz/db.sqlite", {"cash": 1.0})


class TestPointInTimeUniverse(unittest.TestCase):
    def _df(self, start, n=120, base=100.0):
        import pandas as pd
        idx = pd.bdate_range(start, periods=n)
        closes = [base + i * 0.1 for i in range(n)]
        return pd.DataFrame({"time": idx, "open": closes, "high": closes,
                             "low": closes, "close": closes, "volume": [1000] * n})

    def test_future_listed_symbol_excluded_asof(self):
        from trading_agent.quant_portfolio_engine import prepare_universe
        data = {"OLD": self._df("2024-01-01"), "NEW": self._df("2026-01-01")}
        feats, _ = prepare_universe(data, asof="2025-06-01")
        self.assertIn("OLD", feats)
        self.assertNotIn("NEW", feats)

    def test_default_keeps_all(self):
        from trading_agent.quant_portfolio_engine import prepare_universe
        data = {"OLD": self._df("2024-01-01"), "NEW": self._df("2026-01-01")}
        feats, _ = prepare_universe(data)
        self.assertEqual(set(feats), {"OLD", "NEW"})


if __name__ == "__main__":
    unittest.main()
