import os
import tempfile
import unittest
import numpy as np
import pandas as pd

from trading_agent.order_flow_engine import OrderFlowEngine
from trading_agent.strategy_engine import StrategyBacktester, WhaleOrderFlowStrategy
from trading_agent.autonomous_fund import AutonomousHedgeFund
from trading_agent.portfolio import PortfolioManager


def _make_sample_ohlcv(n: int = 120, trend: float = 0.002) -> pd.DataFrame:
    rng = np.random.default_rng(42)
    dates = pd.date_range("2025-01-01", periods=n, freq="B")
    rets = trend + rng.normal(0.0, 0.012, size=n)
    close = 20000.0 * np.cumprod(1.0 + rets)
    open_p = close * (1.0 - rng.normal(0.0, 0.004, size=n))
    high = np.maximum(open_p, close) * (1.0 + rng.uniform(0.001, 0.015, size=n))
    low = np.minimum(open_p, close) * (1.0 - rng.uniform(0.001, 0.015, size=n))
    vol = rng.integers(500_000, 2_500_000, size=n).astype(float)
    return pd.DataFrame({
        "time": dates,
        "open": open_p,
        "high": high,
        "low": low,
        "close": close,
        "volume": vol,
    })


class TestOrderFlowAndAutonomousFund(unittest.TestCase):
    def test_order_flow_indicators(self):
        df = _make_sample_ohlcv(120)
        res = OrderFlowEngine.add_all_indicators(df)
        for col in [
            "cvd", "cvd_slope", "cvd_bull_div", "cvd_bear_div", "cvd_uptrend",
            "fp_delta_pct", "fp_buy_imbalance", "fp_sell_imbalance", "fp_absorption_bull",
            "vp_poc", "vp_vah", "vp_val", "vp_poc_slope",
        ]:
            self.assertIn(col, res.columns)
        self.assertTrue((res["vp_vah"] >= res["vp_poc"]).all())
        self.assertTrue((res["vp_poc"] >= res["vp_val"]).all())

    def test_oi_regime_quadrants(self):
        self.assertEqual(OrderFlowEngine.analyze_oi_regime(5.0, 1000)["quadrant"], "Long Build-up")
        self.assertEqual(OrderFlowEngine.analyze_oi_regime(-5.0, 1000)["quadrant"], "Short Build-up")
        self.assertEqual(OrderFlowEngine.analyze_oi_regime(5.0, -1000)["quadrant"], "Short Covering")
        self.assertEqual(OrderFlowEngine.analyze_oi_regime(-5.0, -1000)["quadrant"], "Long Liquidation")

    def test_whale_orderflow_strategy_backtest(self):
        df = _make_sample_ohlcv(160, trend=0.003)
        bt = StrategyBacktester()
        res = bt.run(df, WhaleOrderFlowStrategy())
        self.assertIn("metrics", res)
        self.assertIn("total_return_pct", res["metrics"])

    def test_autonomous_fund_scoring(self):
        df_up = _make_sample_ohlcv(150, trend=0.004)
        ev = AutonomousHedgeFund.score_stock_alpha(df_up)
        self.assertIn("score", ev)
        self.assertIn("stage", ev)
        self.assertGreaterEqual(ev["score"], 0.0)
        self.assertLessEqual(ev["score"], 100.0)

    def test_autonomous_fund_state_persistence(self):
        with tempfile.TemporaryDirectory() as tmp:
            pm = PortfolioManager(data_file=os.path.join(tmp, "port.json"), initial_cash=1_000_000_000.0)
            fund = AutonomousHedgeFund(portfolio=pm, state_file=os.path.join(tmp, "state.json"))
            fund._save_state()
            self.assertTrue(os.path.exists(os.path.join(tmp, "state.json")))


if __name__ == "__main__":
    unittest.main()
