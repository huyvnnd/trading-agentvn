"""Phase 2: evidence-grounded debate, weighted IC vote, immutable minutes."""
import os
import sys
import tempfile
import unittest

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from trading_agent.committee_ledger import (
    agent_weight, append_minutes, assign_evidence_ids, load_scorecard,
    record_outcome, verify_minutes_chain, weighted_persona_tally,
)


def personas(bull=3, bear=3, neu=3):
    out = []
    for i in range(bull):
        out.append({"persona": f"Bull{i}", "signal": "BULLISH", "confidence": 80})
    for i in range(bear):
        out.append({"persona": f"Bear{i}", "signal": "BEARISH", "confidence": 80})
    for i in range(neu):
        out.append({"persona": f"Neu{i}", "signal": "NEUTRAL", "confidence": 60})
    return out


class TestCommitteeLedger(unittest.TestCase):
    def test_cold_start_neutral_weight(self):
        sc = load_scorecard(path=os.path.join(tempfile.mkdtemp(), "none.json"))
        self.assertEqual(agent_weight(sc, "persona:Nobody"), 1.0)

    def test_weight_reflects_track_record(self):
        sc = {"version": 1, "agents": {}}
        for _ in range(10):
            record_outcome(sc, "persona:Good", True, confidence=0.9)
            record_outcome(sc, "persona:Bad", False, confidence=0.9)
        self.assertGreater(agent_weight(sc, "persona:Good"), 1.3)
        self.assertLess(agent_weight(sc, "persona:Bad"), 0.5)

    def test_weighted_tally_can_flip_raw_tie(self):
        sc = {"version": 1, "agents": {}}
        for _ in range(10):
            record_outcome(sc, "persona:Bear0", True, confidence=0.9)
            record_outcome(sc, "persona:Bull0", False, confidence=0.9)
        tally = weighted_persona_tally(personas(), sc)
        self.assertEqual(tally["bull_count"], tally["bear_count"])
        self.assertGreater(tally["bear_weighted"], tally["bull_weighted"])

    def test_evidence_ids_stable_and_complete(self):
        ev = assign_evidence_ids({"risk": {"risk_level": "HIGH", "risk_score": 8}, "fundamental": {"is_junk": False}})
        self.assertEqual(len(ev), 3)
        self.assertTrue(all(k.startswith("E") for k in ev))

    def test_minutes_chain_detects_tamper(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "minutes.jsonl")
            append_minutes({"symbol": "HPG", "allocation_pct": 0}, path=path)
            append_minutes({"symbol": "SSI", "allocation_pct": 10}, path=path)
            self.assertTrue(verify_minutes_chain(path)["ok"])
            with open(path, encoding="utf-8") as f:
                lines = f.read().replace("10", "99", 1)
            with open(path, "w", encoding="utf-8") as f:
                f.write(lines)
            self.assertFalse(verify_minutes_chain(path)["ok"])


class TestCrossExaminationShape(unittest.TestCase):
    def test_debate_result_contains_cross_examination(self):
        """DebateEngine must emit evidence + cross-exam with resolvable refs (mocked desks)."""
        from trading_agent.debate_engine import DebateEngine
        eng = DebateEngine.__new__(DebateEngine)

        class FakeDesk:
            def __init__(self, payload):
                self.payload = payload
            def __call__(self, *a, **k):
                return dict(self.payload)

        eng.macro_agent = type("M", (), {"analyze_market_regime": FakeDesk({
            "regime": "NEUTRAL", "macro_score": 5, "domestic_data": {},
            "recommended_allocation": {"equity_pct": 60, "cash_pct": 40}})})()
        eng.fund_agent = type("F", (), {"audit_financial_health": FakeDesk({
            "health_status": "OK", "fundamental_score": 6, "industry": "Bank",
            "intrinsic_value": 30000, "margin_of_safety_pct": 5.0, "positives": ["ROE tốt"],
            "red_flags": [], "dupont_valuation": {"dupont_summary": "", "valuation_status": ""}})})()
        eng.tech_agent = type("T", (), {"analyze_multi_timeframe_structure": FakeDesk({
            "stage_name": "Stage 2", "market_stage": 2, "sepa_vcp": {"sepa_score": 6},
            "rs_info": {"rs_rating": 75, "outperformance_pct": 3.0},
            "volume_profile": {"poc": 25000, "val": 24000, "vah": 26000},
            "trade_plan": {}, "finrl_metrics": {}, "is_downtrend": False})})()
        eng.sentiment_agent = type("S", (), {"analyze_sentiment_and_flow": FakeDesk({
            "flow_status": "OK", "sentiment_notes": [], "media_trap_warning": ""})})()
        eng.risk_agent = type("R", (), {"assess_investment_risk": FakeDesk({
            "risk_level": "MEDIUM", "max_position_size": "10%", "critical_warnings": ["test"],
            "bearish_arguments": [], "posture_debates": {}, "risk_score": 4})})()
        eng.de = type("D", (), {"get_history": staticmethod(lambda *a, **k: None)})()

        result = eng.conduct_committee_meeting("HPG")
        self.assertIn("evidence", result)
        self.assertIn("pre_read_hash", result)
        cx = result["cross_examination"]
        self.assertIn("round2_bear", cx)
        for arg in cx["round1_bull"] + cx["round2_bear"] + cx["round2_bull_rebuttal"]:
            for ref in arg["evidence_refs"]:
                self.assertIn(ref, result["evidence"])
            self.assertTrue(arg.get("falsifier"))


if __name__ == "__main__":
    unittest.main()
