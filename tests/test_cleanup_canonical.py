"""Cleanup: canonical Weinstein stage everywhere, no fabricated SEPA/RS, real NAV sizing."""
import os
import sys
import unittest

import numpy as np
import pandas as pd

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from trading_agent.quant_engine import QuantEngine, canonical_weinstein_stage


def mkdf(closes):
    n = len(closes)
    return pd.DataFrame({
        "time": pd.date_range("2025-01-01", periods=n, freq="D"),
        "open": closes, "high": [c * 1.01 for c in closes],
        "low": [c * 0.99 for c in closes], "close": closes,
        "volume": [200_000] * n,
    })


class TestCanonicalStage(unittest.TestCase):
    def test_deep_downtrend_is_stage4(self):
        self.assertEqual(canonical_weinstein_stage(80, 115, 120), 4)
        self.assertEqual(canonical_weinstein_stage(88, 101, 100), 4)

    def test_healthy_uptrend_is_stage2(self):
        self.assertEqual(canonical_weinstein_stage(150, 140, 120,
                                                    prev_close=149, d_rsi=0.5, d_fast=0.0), 2)

    def test_stage4_never_stage2(self):
        for c, s50, s200 in [(80, 115, 120), (88, 101, 100), (50, 90, 100)]:
            self.assertNotEqual(canonical_weinstein_stage(c, s50, s200), 2)


class TestInstitutionalNoFabricatedIntent(unittest.TestCase):
    def test_audit_uses_real_sepa_rs_not_hardcoded(self):
        src = open(os.path.join(PROJECT_ROOT, "trading_agent", "institutional_fund.py"), encoding="utf-8").read()
        self.assertNotIn("rs_rating=70", src)
        self.assertNotIn("sepa_score=6", src)
        self.assertIn("canonical_weinstein_stage", src)
        self.assertIn("compute_rs_rating", src)


class TestCioRealNav(unittest.TestCase):
    def test_cio_nav_helper_uses_portfolio(self):
        from trading_agent.cio_agent import CIOAgent
        cio = CIOAgent.__new__(CIOAgent)

        class FakePM:
            cash = 400_000_000.0
            holdings = {"HPG": {"quantity": 10000, "avg_price": 20000}}
            def get_summary(self, current_prices=None):
                return {"total_assets": 600_000_000.0}
        cio.portfolio_manager = FakePM()
        self.assertEqual(cio._nav_for_sizing({"HPG": 20000}), 600_000_000.0)

    def test_cio_nav_fallback_when_no_portfolio(self):
        from trading_agent.cio_agent import CIOAgent
        cio = CIOAgent.__new__(CIOAgent)
        cio.portfolio_manager = None
        self.assertEqual(cio._nav_for_sizing({}), 1_000_000_000.0)

    def test_source_has_no_hardcoded_nav_in_sizing(self):
        src = open(os.path.join(PROJECT_ROOT, "trading_agent", "cio_agent.py"), encoding="utf-8").read()
        self.assertNotIn("(1_000_000_000 * (allocation_pct", src)


class TestAutonomousCanonicalStage(unittest.TestCase):
    def test_downtrend_stock_not_eligible(self):
        from trading_agent.autonomous_fund import AutonomousHedgeFund
        closes = list(np.linspace(200, 90, 260))
        out = AutonomousHedgeFund.score_stock_alpha(mkdf(closes), mkdf(list(np.linspace(100, 95, 260))))
        self.assertEqual(out["stage"], 4)
        self.assertFalse(out["eligible"])


if __name__ == "__main__":
    unittest.main()
