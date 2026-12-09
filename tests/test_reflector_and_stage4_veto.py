"""
Unit Tests for ReflectorAgent and Hardened Stage 4 VETO
"""

import unittest
import pandas as pd
import numpy as np
import tempfile
import os

from trading_agent.reflector_agent import ReflectorAgent
from trading_agent.strategy_engine import (
    InstitutionalCommitteeStrategy,
    VSASMCStrategy,
    MinerviniVCPStrategy,
    StrategyBacktester
)


class TestReflectorAndStage4Veto(unittest.TestCase):

    def setUp(self):
        self.temp_file = tempfile.NamedTemporaryFile(delete=False, suffix=".json")
        self.reflector = ReflectorAgent(memory_path=self.temp_file.name)

    def tearDown(self):
        if os.path.exists(self.temp_file.name):
            os.remove(self.temp_file.name)

    def test_reflector_capital_preserved_stage4(self):
        metrics = {
            "total_return_pct": 0.0,
            "benchmark_return_pct": -43.54,
            "alpha_pct": 43.54,
            "win_rate_pct": 0.0,
            "total_trades": 0,
            "profit_factor": 0.0,
            "avg_gain_pct": 0.0,
            "avg_loss_pct": 0.0,
            "max_drawdown_pct": 0.0
        }
        res = self.reflector.reflect_on_backtest("TCM", "Stage 4 VETO Guard", metrics, [])
        self.assertEqual(res["diagnosis_tag"], "CAPITAL_PRESERVED_STAGE4")
        self.assertIn("100% tiền mặt", res["thesis_verdict"])
        self.assertIn("MA200", res["concrete_lesson"])

    def test_reflector_asymmetric_payoff(self):
        metrics = {
            "total_return_pct": -0.11,
            "benchmark_return_pct": 5.29,
            "alpha_pct": -5.4,
            "win_rate_pct": 66.7,
            "total_trades": 3,
            "profit_factor": 1.05,
            "avg_gain_pct": 3.8,
            "avg_loss_pct": -6.5,
            "max_drawdown_pct": 6.2
        }
        res = self.reflector.reflect_on_backtest("FRT", "VSA & SMC", metrics, [{"pnl_pct": 3.8}, {"pnl_pct": 3.8}, {"pnl_pct": -6.5}])
        self.assertEqual(res["diagnosis_tag"], "ASYMMETRIC_PAYOFF_DEFICIT")
        self.assertIn("Payoff Ratio", res["thesis_verdict"])
        self.assertIn("Chandelier Exit", res["concrete_lesson"])

    def test_reflector_successful_alpha(self):
        metrics = {
            "total_return_pct": 24.5,
            "benchmark_return_pct": 8.0,
            "alpha_pct": 16.5,
            "win_rate_pct": 65.0,
            "total_trades": 4,
            "profit_factor": 2.8,
            "avg_gain_pct": 12.0,
            "avg_loss_pct": -4.0,
            "max_drawdown_pct": 5.5
        }
        res = self.reflector.reflect_on_backtest("FPT", "Minervini VCP", metrics, [{"pnl_pct": 12.0}])
        self.assertEqual(res["diagnosis_tag"], "SUCCESSFUL_INSTITUTIONAL_ALPHA")
        self.assertIn("xuất sắc", res["thesis_verdict"])

    def test_stage4_veto_execution_on_synthetic_data(self):
        # Create a synthetic downtrend dataset where price falls consistently
        n = 100
        dates = pd.date_range("2026-01-01", periods=n, freq="D")
        # Falling price from 100 down to 40
        close = np.linspace(100, 40, n)
        # Small dead-cat bounce at bar 80
        close[80:85] = close[80:85] * 1.08

        df = pd.DataFrame({
            "time": dates,
            "open": close * 0.99,
            "high": close * 1.02,
            "low": close * 0.98,
            "close": close,
            "volume": [100_000] * n
        })

        backtester = StrategyBacktester(enable_stage4_veto=True)
        res = backtester.run(df, InstitutionalCommitteeStrategy())

        # In severe downtrend with Stage 4 VETO enabled, trades should be 0 or heavily restrained
        self.assertLessEqual(res["metrics"]["total_trades"], 1)
        # Strategy return should drastically outperform benchmark buy & hold (-60%)
        self.assertGreater(res["metrics"]["alpha_pct"], 30.0)


if __name__ == "__main__":
    unittest.main()
