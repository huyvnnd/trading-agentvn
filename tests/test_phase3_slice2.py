"""Phase 3 slice 2: tab extraction, PIT listing guard wiring, mirror backfill."""
import importlib.util
import json
import os
import sqlite3
import tempfile
import unittest
from types import SimpleNamespace
from unittest import mock

import numpy as np
import pandas as pd

from trading_agent.quant_portfolio_engine import prepare_universe

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _df(start, end, base=10000.0, seed=1):
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range(start, end)
    close = base + np.cumsum(rng.normal(0, 30, len(idx)))
    return pd.DataFrame({
        "time": idx.strftime("%Y-%m-%d"),
        "open": close, "high": close * 1.005, "low": close * 0.995,
        "close": close, "volume": rng.integers(1000, 9000, len(idx)),
    })


def _pit_data():
    return {
        "OLD": _df("2024-01-01", "2025-12-31", seed=1),
        "NEW": _df("2026-01-01", "2026-06-30", seed=2),
    }


class TestListedByGuard(unittest.TestCase):
    def test_default_keeps_both_symbols(self):
        feats, _cal = prepare_universe(_pit_data())
        self.assertEqual(set(feats), {"OLD", "NEW"})

    def test_listed_by_excludes_late_listing_keeps_full_history(self):
        feats, cal = prepare_universe(_pit_data(), listed_by="2025-06-01")
        self.assertEqual(set(feats), {"OLD"})
        # No truncation: OLD keeps bars after listed_by (unlike asof).
        self.assertEqual(str(cal.max().date()), "2025-12-31")

    def test_asof_and_listed_by_combine(self):
        feats, cal = prepare_universe(_pit_data(), asof="2025-03-03", listed_by="2025-06-01")
        self.assertEqual(set(feats), {"OLD"})
        self.assertEqual(str(cal.max().date()), "2025-03-03")


class _FakeDE:
    def __init__(self, dfs):
        self._dfs = dfs

    def get_history(self, sym, days=1500):
        return self._dfs.get(sym)


class TestFundManagerPITWiring(unittest.TestCase):
    def _manager(self):
        import trading_agent.institutional_fund as IF
        from trading_agent.quant_portfolio_engine import StrategyConfig
        # NEW needs >250 bars to pass refresh_universe's liquidity gate;
        # first bar 2025-06-02 > listed_by 2025-06-01, so it is PIT-excluded.
        dfs = _pit_data()
        dfs["NEW"] = _df("2025-06-02", "2026-06-30", seed=2)
        dfs["VNINDEX"] = _df("2024-01-01", "2026-06-30", base=1200.0, seed=3)
        mgr = IF.InstitutionalFundManager.__new__(IF.InstitutionalFundManager)
        mgr.de = _FakeDE(dfs)
        mgr.config = StrategyConfig(breadth_min_a=0.40)
        mgr._universe_listed_by = None
        mgr._cached_feats = None
        mgr._cached_regime = None
        mgr._cached_calendar = None
        mgr._cached_universe_data = None
        mgr._cached_vni = None
        return mgr

    def test_refresh_universe_listed_by_filters_and_remembers(self):
        import trading_agent.institutional_fund as IF
        mgr = self._manager()
        with mock.patch.object(IF, "INSTITUTIONAL_LIQUID_UNIVERSE", ["OLD", "NEW"]):
            feats, _regime = mgr.refresh_universe(listed_by="2025-06-01")
            self.assertEqual(set(feats), {"OLD"})
            self.assertEqual(mgr._universe_listed_by, "2025-06-01")
            feats_d, _r = mgr.refresh_universe()
            self.assertEqual(set(feats_d), {"OLD", "NEW"})
            self.assertIsNone(mgr._universe_listed_by)

    def test_run_fund_backtest_refreshes_with_listed_by_from_start_date(self):
        import trading_agent.institutional_fund as IF
        mgr = self._manager()
        with mock.patch.object(IF, "INSTITUTIONAL_LIQUID_UNIVERSE", ["OLD", "NEW"]):
            mgr.refresh_universe()
            res = mgr.run_fund_backtest("2025-01-01")
            self.assertEqual(mgr._universe_listed_by, "2025-01-01")
            self.assertEqual(set(mgr._cached_feats), {"OLD"})
            self.assertIn("metrics", res)


class TestBackfillScript(unittest.TestCase):
    def _load_module(self):
        path = os.path.join(ROOT, "scripts", "backfill_sqlite_mirror.py")
        spec = importlib.util.spec_from_file_location("backfill_sqlite_mirror", path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod

    def _seed_dir(self, d):
        with open(os.path.join(d, "portfolio.json"), "w") as f:
            json.dump({"cash": 123.0, "holdings": {}, "transactions": []}, f)
        with open(os.path.join(d, "alerts.json"), "w") as f:
            json.dump({"alerts": [{"id": "ALT0001", "symbol": "HPG", "condition": "above",
                                    "target_price": 30000.0}],
                       "triggered": [{"id": "ALT0002", "symbol": "VNM", "condition": "below",
                                       "target_price": 60000.0}]}, f)
        with open(os.path.join(d, "committee_minutes.jsonl"), "w") as f:
            f.write(json.dumps({"minutes_hash": "h1", "symbol": "HPG",
                                "meeting_time": "2026-01-01 09:00:00"}) + "\n")

    def test_plan_and_apply_idempotent(self):
        mod = self._load_module()
        with tempfile.TemporaryDirectory() as d:
            self._seed_dir(d)
            db = os.path.join(d, "mirror.db")
            plan = mod.plan(d)
            self.assertEqual(plan["alerts"], 1)
            self.assertEqual(plan["triggered"], 1)
            self.assertEqual(plan["minutes"], 1)
            self.assertFalse(os.path.exists(db))  # plan writes nothing
            mod.apply(db, d)
            mod.apply(db, d)  # idempotent on keyed tables
            con = sqlite3.connect(db)
            counts = {t: con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
                      for t in ("alerts", "triggered_alerts", "committee_minutes")}
            con.close()
            self.assertEqual(counts, {"alerts": 1, "triggered_alerts": 1, "committee_minutes": 1})


class TestTabExtraction(unittest.TestCase):
    def _read(self, rel):
        with open(os.path.join(ROOT, rel), encoding="utf-8") as f:
            return f.read()

    def test_render_bodies_moved_out_of_app(self):
        app_src = self._read("trading_agent/app.py")
        for name in ("def render_chat_orchestrator_fragment",
                     "def render_autonomous_fund_fragment",
                     "def render_institutional_fund_dashboard"):
            self.assertNotIn(name, app_src)
        self.assertIn("from trading_agent.ui_tabs import", app_src)

    def test_ui_tabs_hold_widget_keys_and_explicit_deps(self):
        tabs_src = self._read("trading_agent/ui_tabs.py")
        self.assertIn('key="q_btn_vsa"', tabs_src)
        self.assertIn('key="af_run_once"', tabs_src)
        self.assertIn("def render_chat_orchestrator_fragment(agent, set_selected_symbol,",
                      tabs_src)
        self.assertIn("def render_autonomous_fund_fragment(data_engine)", tabs_src)
        self.assertIn("def render_institutional_fund_dashboard(manager=None, portfolio_manager=None)",
                      tabs_src)


if __name__ == "__main__":
    unittest.main()
