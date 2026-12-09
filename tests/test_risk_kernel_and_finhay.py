"""
Automated Unit & Invariant Verification Suite for FinhayBridge and RiskKernel.
Kiểm thử 7 Bất Biến Rủi Ro Bắt Buộc (7 Mandatory Invariants) & Kết Nối Finhay OpenAPI.
"""

import os
import sys
import unittest

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from trading_agent.finhay_bridge import FinhayBridge
from trading_agent.risk_kernel import RiskKernel, TradeIntent


class TestFinhayBridgeAndRiskKernel(unittest.TestCase):
    def setUp(self):
        self.bridge = FinhayBridge()
        self.kernel = RiskKernel()

    def test_finhay_bridge_market_data(self):
        gold = self.bridge.get_gold_prices()
        self.assertIn("sjc", gold)
        self.assertGreater(gold["sjc"]["buy_price"], 50_000_000)

        rates = self.bridge.get_bank_interest_rates()
        self.assertIn("interbank_overnight", rates)
        self.assertGreater(rates["interbank_overnight"], 0.0)

        chart = self.bridge.get_gold_chart(days=10)
        self.assertIsInstance(chart, list)
        self.assertGreater(len(chart), 0)

    def test_finhay_bridge_portfolio_and_trade(self):
        summary = self.bridge.get_portfolio_summary()
        self.assertIn("buying_power_pp0", summary)
        self.assertGreater(summary["buying_power_pp0"], 0)

        holdings = self.bridge.get_stock_holdings()
        self.assertIsInstance(holdings, list)

        session = self.bridge.check_market_session("HOSE")
        self.assertIn("available_order_types", session)

        avail = self.bridge.check_available_trade("HPG", "BUY", 25500)
        self.assertTrue(avail.get("is_valid"))

    def test_risk_kernel_invariant_1_capital_preservation(self):
        portfolio = self.bridge.get_portfolio_summary()
        portfolio["holdings"] = self.bridge.get_stock_holdings()
        market_state = {"ref_price": 26000, "exchange": "HOSE", "session_info": {"available_order_types": ["LO"]}}

        # Intent: Buy Stage 4 Downtrend stock -> MUST BE REJECTED
        intent_stage4 = TradeIntent(
            symbol="TCM",
            side="BUY",
            quantity=1000,
            price=26000,
            market_stage=4,
            sepa_score=2
        )
        ticket = self.kernel.audit_trade_intent(intent_stage4, portfolio, market_state)
        self.assertFalse(ticket.approved)
        self.assertEqual(ticket.status, "REJECTED")
        self.assertTrue(any("VI PHẠM BẤT BIẾN VỐN" in r for r in ticket.rejection_reasons))

    def test_risk_kernel_invariant_2_settlement_t25(self):
        portfolio = self.bridge.get_portfolio_summary()
        portfolio["holdings"] = [
            {"symbol": "HPG", "trade_quantity": 500, "total_quantity": 2000}
        ]
        market_state = {"ref_price": 26000, "exchange": "HOSE", "session_info": {"available_order_types": ["LO"]}}

        # Intent: Sell 1000 shares when only 500 are settled (T+2.5) -> MUST BE REJECTED
        intent_phantom_sell = TradeIntent(
            symbol="HPG",
            side="SELL",
            quantity=1000,
            price=26000
        )
        ticket = self.kernel.audit_trade_intent(intent_phantom_sell, portfolio, market_state)
        self.assertFalse(ticket.approved)
        self.assertTrue(any("VI PHẠM BẤT BIẾN T+2.5" in r for r in ticket.rejection_reasons))

    def test_risk_kernel_invariant_3_price_collar_and_lot(self):
        portfolio = self.bridge.get_portfolio_summary()
        market_state = {"ref_price": 25000, "exchange": "HOSE", "session_info": {"available_order_types": ["LO"]}}

        # 1. Invalid lot size (not multiple of 100) -> MUST BE REJECTED
        intent_odd_lot = TradeIntent(symbol="HPG", side="BUY", quantity=150, price=25000, market_stage=2, sepa_score=6)
        ticket_lot = self.kernel.audit_trade_intent(intent_odd_lot, portfolio, market_state)
        self.assertFalse(ticket_lot.approved)
        self.assertTrue(any("VI PHẠM QUY CHUẨN LÔ" in r for r in ticket_lot.rejection_reasons))

        # 2. Price beyond 7% HOSE ceiling (> 26,750) -> MUST BE REJECTED
        intent_over_ceiling = TradeIntent(symbol="HPG", side="BUY", quantity=500, price=30000, market_stage=2, sepa_score=6)
        ticket_ceil = self.kernel.audit_trade_intent(intent_over_ceiling, portfolio, market_state)
        self.assertFalse(ticket_ceil.approved)
        self.assertTrue(any("VI PHẠM BIÊN ĐỘ GIÁ" in r for r in ticket_ceil.rejection_reasons))

    def test_risk_kernel_invariant_4_buying_power(self):
        portfolio = {"buying_power_pp0": 10_000_000.0, "total_asset": 100_000_000.0, "holdings": []}
        market_state = {"ref_price": 26000, "exchange": "HOSE", "session_info": {"available_order_types": ["LO"]}}

        # Intent: Buy 1000 shares @ 26,000 = 26M + fee > 10M pp0 -> MUST BE REJECTED
        intent_over_pp0 = TradeIntent(symbol="HPG", side="BUY", quantity=1000, price=26000, market_stage=2, sepa_score=6)
        ticket = self.kernel.audit_trade_intent(intent_over_pp0, portfolio, market_state)
        self.assertFalse(ticket.approved)
        self.assertTrue(any("VI PHẠM SỨC MUA PP0" in r for r in ticket.rejection_reasons))

    def test_risk_kernel_invariant_5_duplicate_guard(self):
        portfolio = {"buying_power_pp0": 500_000_000.0, "total_asset": 1_000_000_000.0, "holdings": []}
        market_state = {"ref_price": 26000, "exchange": "HOSE", "session_info": {"available_order_types": ["LO"]}}

        intent = TradeIntent(symbol="HPG", side="BUY", quantity=1000, price=26000, market_stage=2, sepa_score=6)
        # First order -> PASS & APPROVED
        t1 = self.kernel.audit_trade_intent(intent, portfolio, market_state)
        self.assertTrue(t1.approved)
        self.assertGreater(len(t1.signature), 10)

        # Immediate second identical order -> MUST BE REJECTED by Duplicate Guard
        t2 = self.kernel.audit_trade_intent(intent, portfolio, market_state)
        self.assertFalse(t2.approved)
        self.assertTrue(any("CẢNH BÁO TRÙNG LỆNH" in r for r in t2.rejection_reasons))

    def test_risk_kernel_all_pass_issues_signed_ticket(self):
        portfolio = {"buying_power_pp0": 200_000_000.0, "total_asset": 1_000_000_000.0, "holdings": []}
        market_state = {"ref_price": 26000, "exchange": "HOSE", "session_info": {"available_order_types": ["LO"]}}

        intent = TradeIntent(symbol="SSI", side="BUY", quantity=2000, price=26000, market_stage=2, sepa_score=7)
        ticket = self.kernel.audit_trade_intent(intent, portfolio, market_state)

        self.assertTrue(ticket.approved)
        self.assertEqual(ticket.status, "APPROVED")
        self.assertEqual(len(ticket.rejection_reasons), 0)
        self.assertEqual(ticket.approved_quantity, 2000)
        self.assertGreater(len(ticket.signature), 30)
        self.assertGreater(len(ticket.audit_hash), 5)
        self.assertGreater(len(ticket.expires_at), 5)


if __name__ == "__main__":
    unittest.main()
