"""
Unit Tests for Adaptive Walk-Forward Optimizer (trading_agent.adaptive_optimizer)
Enforces:
- In-sample walk-forward selection
- Per-filter signal and risk hyperparameter tuning
- Honest evaluation (kept_baseline if not beating baseline by >0.5)
- Stage 2 Trend Rider strategy functionality
"""

import unittest
import numpy as np
import pandas as pd
from datetime import datetime, timedelta

from trading_agent.adaptive_optimizer import (
    STRATEGY_SPECS, STRAT_LABELS, build_strategy,
    key_for_label, label_index, optimize_symbol,
    load_learned_config, save_learned_config, clear_learned_config
)
from trading_agent.strategy_engine import (
    StrategyBacktester, Stage2TrendRiderStrategy,
    InstitutionalCommitteeStrategy
)


class TestAdaptiveOptimizer(unittest.TestCase):

    def setUp(self):
        # Create a synthetic dataset of 600 bars with an uptrend in the middle
        np.random.seed(42)
        n = 600
        dates = pd.date_range("2024-01-01", periods=n, freq="D")
        base = 50.0
        # First 200 bars sideways, next 250 bars massive uptrend 50 -> 120, last 150 bars consolidation
        trend = np.concatenate([
            np.linspace(50, 52, 200),
            np.linspace(52, 120, 250),
            np.linspace(120, 115, 150)
        ])
        noise = np.random.normal(0, 1.0, n)
        close = np.maximum(trend + noise, 10.0)

        self.df = pd.DataFrame({
            "time": dates,
            "open": close * 0.995,
            "high": close * 1.015,
            "low": close * 0.985,
            "close": close,
            "volume": np.random.uniform(500_000, 2_000_000, n)
        })
        self.df.attrs["ticker"] = "TEST_CP"

    def test_registry_and_labels(self):
        self.assertGreaterEqual(len(STRATEGY_SPECS), 10)
        self.assertEqual(len(STRATEGY_SPECS), len(STRAT_LABELS))
        self.assertIn("committee", [s["key"] for s in STRATEGY_SPECS])
        self.assertIn("trend_rider", [s["key"] for s in STRATEGY_SPECS])
        self.assertIn("smc_ob_fvg", [s["key"] for s in STRATEGY_SPECS])
        self.assertIn("smc_liq_choch", [s["key"] for s in STRATEGY_SPECS])
        self.assertEqual(key_for_label(STRAT_LABELS[0]), STRATEGY_SPECS[0]["key"])

    def test_build_strategy_with_custom_params(self):
        strat = build_strategy("breakout", {"lookback": 15, "volume_factor": 1.8})
        self.assertEqual(strat.params.get("lookback"), 15)
        self.assertEqual(strat.params.get("volume_factor"), 1.8)

    def test_stage2_trend_rider_execution(self):
        rider = Stage2TrendRiderStrategy(discount_threshold=35.0, choch_vol=1.2, exit_buffer_pct=3.0)
        backtester = StrategyBacktester(
            initial_capital=100_000_000,
            stop_loss_pct=7.0,
            take_profit_pct=0.0,  # Uncapped trend riding
            trailing_stop_pct=10.0,
            trail_activation_pct=10.0
        )
        res = backtester.run(self.df, rider)
        self.assertIn("metrics", res)
        # Should successfully trade and capture the uptrend
        self.assertGreater(res["metrics"]["total_return_pct"], 0.0)

    def test_stock_sector_profiler_and_forensic_diagnosis(self):
        from trading_agent.adaptive_optimizer import profile_stock, diagnose_losses_detailed
        prof_vic = profile_stock(self.df, "VIC")
        self.assertEqual(prof_vic["group"], "A")
        self.assertEqual(prof_vic["sector"], "Bất động sản")
        self.assertGreater(prof_vic["rec_stop_loss_pct"], 6.0)

        prof_fpt = profile_stock(self.df, "FPT")
        self.assertIn("Công nghệ", prof_fpt["sector"])

        fake_trades = [
            {"exit_reason": "Cắt Lỗ Động", "pnl_pct": -5.2, "holding_days": 3},
            {"exit_reason": "Chốt Lời Mục Tiêu", "pnl_pct": 25.0, "holding_days": 20},
        ]
        diag = diagnose_losses_detailed(fake_trades, "VIC", prof_vic)
        self.assertIn("items", diag)
        self.assertGreater(len(diag["items"]), 0)
        self.assertTrue(any("Whipsaw" in it["error_type"] for it in diag["items"]))

    def test_walk_forward_optimizer_execution(self):
        eval_start = self.df["time"].iloc[-150]
        baseline_ctx = {
            "strategy_key": "committee",
            "signal_params": {},
            "risk_params": {"stop_loss_pct": 7.0, "take_profit_pct": 25.0, "trailing_stop_pct": 8.0}
        }
        backtester = StrategyBacktester()
        base_res = backtester.run(self.df, InstitutionalCommitteeStrategy(), eval_start=eval_start)

        out = optimize_symbol(
            symbol="TEST_CP",
            df_full=self.df,
            eval_start=eval_start,
            baseline_ctx=baseline_ctx,
            baseline_result=base_res,
            initial_capital=100_000_000,
            position_size_pct=0.5
        )
        self.assertEqual(out["status"], "success")
        self.assertIn("leaderboard", out)
        self.assertEqual(len(out["leaderboard"]), len(STRATEGY_SPECS))
        self.assertIn(out["status_kind"], ["improved_is", "kept_baseline"])
        # Invariant: if status_kind is kept_baseline, improvement should not be claimed as large positive breakthrough
        if out["status_kind"] == "kept_baseline":
            self.assertIn("giữ nguyên", out["message"])

        # Test persistence
        saved = load_learned_config("TEST_CP")
        self.assertIsNotNone(saved)
        self.assertEqual(saved["symbol"], "TEST_CP")
        clear_learned_config("TEST_CP")
        self.assertIsNone(load_learned_config("TEST_CP"))

    def test_smc_core_and_new_strategies(self):
        from trading_agent.smc_core import SmartMoneyConcepts
        from trading_agent.strategy_engine import SMCOrderBlockFVGStrategy, SMCLiquiditySweepCHoCHStrategy

        df_smc = SmartMoneyConcepts.add_all_indicators(self.df)
        self.assertIn("smc_fvg_bull", df_smc.columns)
        self.assertIn("smc_ob_retest_buy", df_smc.columns)
        self.assertIn("smc_choch_bull", df_smc.columns)

        # Test SMCOrderBlockFVGStrategy
        strat_ob = SMCOrderBlockFVGStrategy()
        df_sig1 = strat_ob.generate_signals(df_smc)
        self.assertIn("signal", df_sig1.columns)

        # Test SMCLiquiditySweepCHoCHStrategy
        strat_liq = SMCLiquiditySweepCHoCHStrategy()
        df_sig2 = strat_liq.generate_signals(df_smc)
        self.assertIn("signal", df_sig2.columns)


if __name__ == "__main__":
    unittest.main()
