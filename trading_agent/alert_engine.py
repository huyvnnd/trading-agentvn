"""
Gmail / Alert Engine for institutional trading notifications.

- `AlertEngine`: high-level alert manager used by `TradingAgent` and the app.
  Supports price alerts and Gmail SMTP delivery.
- `GmailAlertEngine`: thin Gmail SMTP sender retained for backwards compatibility.

Gmail configuration is read from environment variables:
  GMAIL_SENDER   : sender Gmail address
  GMAIL_PASSWORD : Google App Password (16-char app password, NOT account password)
  GMAIL_RECEIVER : destination address (defaults to GMAIL_SENDER)
No credentials are hardcoded. If credentials are missing, alerts degrade
gracefully (logged, not raised) so the trading app keeps running.
"""

from __future__ import annotations

import json
import os
import smtplib
import ssl
from datetime import datetime
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from typing import List, Optional


def _env(name: str, default: str = "") -> str:
    return os.getenv(name, default) or default


class GmailAlertEngine:
    """Send a single Gmail SMTP alert."""

    def __init__(
        self,
        sender_email: Optional[str] = None,
        app_password: Optional[str] = None,
        receiver_email: Optional[str] = None,
    ):
        self.sender_email = sender_email or _env("GMAIL_SENDER")
        self.app_password = app_password or _env("GMAIL_PASSWORD")
        self.receiver_email = receiver_email or _env("GMAIL_RECEIVER", self.sender_email)

    def send_alert(self, subject: str, body: str) -> bool:
        if "@gmail.com" not in self.sender_email or len(self.app_password) < 8:
            print("⚠️ Chưa cấu hình Gmail Alert. Vui lòng thiết lập GMAIL_SENDER / GMAIL_PASSWORD (App Password).")
            return False

        message = MIMEMultipart()
        message["From"] = self.sender_email
        message["To"] = self.receiver_email
        message["Subject"] = f"🔥 [TRADING ALERT] {subject}"
        message.attach(MIMEText(body, "plain"))

        context = ssl.create_default_context()
        try:
            with smtplib.SMTP_SSL("smtp.gmail.com", 465, context=context) as server:
                server.login(self.sender_email, self.app_password)
                server.sendmail(self.sender_email, self.receiver_email, message.as_string())
            print(f"✅ Đã gửi email cảnh báo tới {self.receiver_email}")
            return True
        except Exception as e:  # noqa: BLE001 - never break trading loop on email failure
            print(f"❌ Lỗi gửi mail: {e}")
            return False


class AlertEngine:
    """Institutional alert manager.

    Combines in-app price alerts with optional Gmail delivery. The trading
    agent only needs `add_price_alert`; notification senders use `send_alert`.
    """

    def __init__(
        self,
        data_engine=None,
        sender_email: Optional[str] = None,
        app_password: Optional[str] = None,
        receiver_email: Optional[str] = None,
        data_file: str = None,
    ):
        self.de = data_engine
        self.gmail = GmailAlertEngine(
            sender_email=sender_email,
            app_password=app_password,
            receiver_email=receiver_email,
        )
        if data_file is None:
            base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            data_file = os.path.join(base_dir, "data", "alerts.json")
        self.data_file = data_file
        self.price_alerts: List[dict] = []
        self.triggered_alerts: List[dict] = []
        self.load()

    # Back-compat aliases for the pre-Gmail persistence API.
    @property
    def alerts(self) -> List[dict]:
        return self.price_alerts

    @alerts.setter
    def alerts(self, value) -> None:
        self.price_alerts = list(value or [])

    def load(self):
        if os.path.exists(self.data_file):
            try:
                with open(self.data_file, encoding="utf-8") as f:
                    data = json.load(f)
                self.price_alerts = data.get("alerts", [])
                self.triggered_alerts = data.get("triggered", [])
            except Exception as e:
                print(f"[AlertEngine] Error loading alerts: {e}")

    def save(self):
        try:
            os.makedirs(os.path.dirname(self.data_file), exist_ok=True)
            tmp = self.data_file + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump({"alerts": self.price_alerts, "triggered": self.triggered_alerts},
                          f, ensure_ascii=False, indent=2)
            os.replace(tmp, self.data_file)
            try:
                from trading_agent.storage import mirror_alerts, mirror_enabled
                _db = mirror_enabled()
                if _db:
                    mirror_alerts(_db, self.price_alerts, self.triggered_alerts)
            except Exception:
                pass
        except Exception as e:
            print(f"[AlertEngine] Error saving alerts: {e}")

    # ---------------- price alerts ----------------
    def add_price_alert(self, symbol: str, condition: str, target_price: float, note: str = "") -> dict:
        symbol = symbol.strip().upper()
        cond = condition.strip().lower()
        # Normalize Vietnamese / English condition aliases
        if cond in ("tren", "trên", "above", ">", ">=", "up", "cao hơn", "cao hon"):
            cond = "above"
        elif cond in ("duoi", "dưới", "below", "<", "<=", "down", "thấp hơn", "thap hon"):
            cond = "below"
        else:
            return {"ok": False, "message": f"Điều kiện '{condition}' không hợp lệ. Dùng 'tren' hoặc 'duoi'."}

        try:
            target = float(target_price)
        except (TypeError, ValueError):
            return {"ok": False, "message": f"Giá mục tiêu '{target_price}' không hợp lệ."}

        alert = {
            "id": f"ALT{len(self.price_alerts) + len(self.triggered_alerts) + 1:04d}",
            "type": "price",
            "symbol": symbol,
            "condition": cond,
            "target_price": target,
            "note": note,
            "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "status": "active",
        }
        self.price_alerts.append(alert)
        self.save()
        msg = f"Đã đặt cảnh báo {symbol} {cond} {target:,.0f} VND."
        return {"ok": True, "message": msg, "alert": alert}

    def check_price_alerts(self, current_prices: dict) -> List[dict]:
        """Return triggered alerts given a {symbol: price} mapping."""
        triggered = []
        for alert in list(self.price_alerts):
            sym = alert["symbol"]
            px = current_prices.get(sym)
            if px is None:
                continue
            if (alert["condition"] == "above" and px >= alert["target_price"]) or (
                alert["condition"] == "below" and px <= alert["target_price"]
            ):
                hit = {**alert, "current_price": px, "status": "triggered"}
                triggered.append(hit)
                self.price_alerts.remove(alert)
                self.triggered_alerts.append(hit)
        if triggered:
            self.save()
        return triggered

    def check_alerts(self, current_prices: dict = None) -> list:
        """Back-compat shim for the old check_alerts() API."""
        if current_prices is None:
            self.load()
            current_prices = {}
            for alert in self.price_alerts:
                sym = alert.get("symbol")
                if self.de is not None and sym and sym not in current_prices:
                    try:
                        hist = self.de.get_history(sym, days=5)
                        if hist is not None and not hist.empty:
                            current_prices[sym] = float(hist["close"].iloc[-1])
                    except Exception:
                        pass
        return self.check_price_alerts(current_prices)

    def remove_alert(self, alert_id: str) -> bool:
        before = len(self.price_alerts)
        self.price_alerts = [a for a in self.price_alerts if a.get("id") != alert_id]
        if len(self.price_alerts) != before:
            self.save()
            return True
        return False

    # ---------------- delivery ----------------
    def send_alert(self, subject: str, body: str) -> bool:
        return self.gmail.send_alert(subject, body)

    def send_gmail(self, subject: str, body: str) -> bool:
        return self.gmail.send_alert(subject, body)

    def notify_signal(self, symbol: str, verdict: str, reason: str, extra: Optional[dict] = None) -> bool:
        body_lines = [f"Symbol: {symbol}", f"Verdict: {verdict}", f"Reason: {reason}"]
        if extra:
            for k, v in extra.items():
                body_lines.append(f"{k}: {v}")
        return self.send_alert(f"{symbol} {verdict}", "\n".join(body_lines))


if __name__ == "__main__":
    engine = AlertEngine()
    print(engine.add_price_alert("PNJ", "duoi", 12500))
    engine.send_alert("Hệ thống khởi động", "Module cảnh báo Quant v2 đã được kích hoạt thành công.")
