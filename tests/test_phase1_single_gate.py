"""Phase 1 regression: single RiskKernel gate + closed SEPA/session loopholes."""
import os
import sys
import tempfile
import unittest

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from trading_agent.autonomous_fund import AutonomousHedgeFund
from trading_agent.portfolio import PortfolioManager
from trading_agent.risk_kernel import RiskKernel, TradeIntent


def funds_portfolio(**over):
    p = {"buying_power_pp0": 900_000_000.0, "total_asset": 1_000_000_000.0, "holdings": []}
    p.update(over)
    return p


def open_market(ref=25000):
    return {"ref_price": ref, "exchange": "HOSE",
            "session_info": {"is_open": True, "available_order_types": ["LO"]},
            "corporate_rights": []}


class TestPhase1SingleGate(unittest.TestCase):
    def setUp(self):
        self.kernel = RiskKernel()

    def test_stage2_claimed_but_sepa_below_5_rejected(self):
        ticket = self.kernel.audit_trade_intent(
            TradeIntent(symbol="HPG", side="BUY", quantity=1000, price=25000,
                        market_stage=2, sepa_score=3),
            funds_portfolio(), open_market())
        self.assertFalse(ticket.approved)
        self.assertTrue(any("SEPA" in r for r in ticket.rejection_reasons))

    def test_stage1_buy_rejected_at_kernel(self):
        ticket = self.kernel.audit_trade_intent(
            TradeIntent(symbol="HPG", side="BUY", quantity=1000, price=25000,
                        market_stage=1, sepa_score=7),
            funds_portfolio(), open_market())
        self.assertFalse(ticket.approved)

    def test_missing_session_fail_closed(self):
        ticket = self.kernel.audit_trade_intent(
            TradeIntent(symbol="HPG", side="BUY", quantity=1000, price=25000,
                        market_stage=2, sepa_score=7),
            funds_portfolio(), {"ref_price": 25000, "exchange": "HOSE"})
        self.assertFalse(ticket.approved)
        self.assertTrue(any("PHIÊN" in r for r in ticket.rejection_reasons))

    def test_closed_session_rejected(self):
        market = open_market()
        market["session_info"] = {"is_open": False, "available_order_types": ["LO"]}
        ticket = self.kernel.audit_trade_intent(
            TradeIntent(symbol="HPG", side="BUY", quantity=1000, price=25000,
                        market_stage=2, sepa_score=7),
            funds_portfolio(), market)
        self.assertFalse(ticket.approved)

    def test_autonomous_default_is_propose_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            pm = PortfolioManager(data_file=os.path.join(tmp, "port.json"), initial_cash=1_000_000_000.0)
            pm.buy("HPG", 1000, 20000)
            cash_before = pm.cash
            fund = AutonomousHedgeFund(portfolio=pm, state_file=os.path.join(tmp, "state.json"))
            self.assertFalse(fund.auto_execute)
            eval_map = {"HPG": {"close": 15000.0, "stage": 4, "rs_rating": 20, "sepa_score": 1}}
            intent = TradeIntent(symbol="HPG", side="SELL", quantity=1000, price=15000,
                                 market_stage=4, rs_rating=20, sepa_score=1)
            ticket = fund._audit_intent(intent, eval_map, 15000)
            # SELL of held stock may be approved, but propose-only must not auto-match.
            self.assertIn(ticket.status, {"APPROVED", "REJECTED"})
            self.assertEqual(pm.cash, cash_before)
            self.assertEqual(int(pm.holdings["HPG"]["quantity"]), 1000)


if __name__ == "__main__":
    unittest.main()
