"""AlertEngine: Gmail delivery + restart-safe persistence + old API shims."""
import os
import sys
import tempfile
import unittest

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from trading_agent.alert_engine import AlertEngine


class TestAlertPersistence(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.path = os.path.join(self.tmp, "alerts.json")
        self.eng = AlertEngine(data_file=self.path)

    def test_alert_survives_restart(self):
        r = self.eng.add_price_alert("PNJ", "duoi", 12500, note="test")
        self.assertTrue(r["ok"])
        self.assertTrue(os.path.exists(self.path))
        eng2 = AlertEngine(data_file=self.path)
        self.assertEqual(len(eng2.price_alerts), 1)
        self.assertEqual(eng2.price_alerts[0]["note"], "test")
        self.assertEqual(len(eng2.alerts), 1)

    def test_trigger_moves_to_triggered_and_persists(self):
        self.eng.add_price_alert("PNJ", "duoi", 12500)
        hit = self.eng.check_price_alerts({"PNJ": 12000})
        self.assertEqual(len(hit), 1)
        eng2 = AlertEngine(data_file=self.path)
        self.assertEqual(len(eng2.price_alerts), 0)
        self.assertEqual(len(eng2.triggered_alerts), 1)

    def test_remove_alert_shim(self):
        r = self.eng.add_price_alert("TCM", "tren", 20000)
        self.assertTrue(self.eng.remove_alert(r["alert"]["id"]))
        self.assertFalse(self.eng.remove_alert("ALT9999"))

    def test_gmail_unconfigured_degrades(self):
        self.assertFalse(self.eng.send_alert("x", "y"))


if __name__ == "__main__":
    unittest.main()
