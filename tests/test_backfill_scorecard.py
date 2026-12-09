"""Backfill adjudication logic (synthetic price paths, no network)."""
import os
import sys
import unittest

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from scripts.backfill_scorecard import adjudicate, replay_persona_votes


def rec(price=20000, tp1=22000, stage="Giai Đoạn 4: DOWNTREND", sepa=1, rs=40, canslim=40):
    return {"price_at_decision": price, "target_tp1": tp1, "stage": stage,
            "sepa_score": sepa, "rs_rating": rs, "canslim_score": canslim,
            "intrinsic_value": 18000}


class TestAdjudicate(unittest.TestCase):
    def test_reject_correct_when_below_tp(self):
        v = adjudicate(rec(), [("2026-12-08", 19000), ("2026-12-09", 19500)])
        self.assertEqual(v["status"], "resolved")
        self.assertTrue(v["correct_for_reject"])

    def test_reject_wrong_when_tp_hit(self):
        v = adjudicate(rec(), [("2026-12-08", 21500), ("2026-12-09", 22500)])
        self.assertEqual(v["status"], "resolved")
        self.assertFalse(v["correct_for_reject"])

    def test_skip_without_future_bars(self):
        self.assertEqual(adjudicate(rec(), [])["status"], "skipped")

    def test_skip_without_price(self):
        self.assertEqual(adjudicate(rec(price=0), [("2026-12-09", 19000)])["status"], "skipped")


class TestReplayVotes(unittest.TestCase):
    def test_stage4_replay_is_bearish_for_momentum_personas(self):
        votes = {v["persona"]: v["side"] for v in replay_persona_votes(rec())}
        self.assertEqual(votes["Mark Minervini"], "BEARISH")
        self.assertEqual(votes["Charlie Munger"], "BEARISH")

    def test_stage2_strong_setup_replay_bullish(self):
        votes = {v["persona"]: v["side"] for v in replay_persona_votes(
            rec(stage="Giai Đoạn 2: UPTREND", sepa=7, rs=80, canslim=85))}
        self.assertEqual(votes["Mark Minervini"], "BULLISH")


if __name__ == "__main__":
    unittest.main()
