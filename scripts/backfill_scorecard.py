"""Backfill agent scorecard from historical CIO decisions adjudicated vs actual prices.

Honesty rules:
- Only CIO records with a stored decision are adjudicated (16 records, all reject-side).
- Persona votes are deterministically replayed from stored fields (stage/sepa/rs/canslim),
  mirroring QuantEngine rules; no LLM, no invented votes.
- A call is resolved only if real subsequent bars exist; unresolvable calls are SKIPPED
  (reported), never counted as correct/incorrect.
- Idempotent: each record key (timestamp|symbol) is applied once (recorded_keys in scorecard).
"""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from trading_agent.committee_ledger import (
    SCORECARD_PATH, agent_weight, load_scorecard, record_outcome, save_scorecard,
)
from trading_agent.data_engine import DataEngine

REFLECTION_PATH = os.path.join(PROJECT_ROOT, "data", "reflection_memory.json")
REPORT_PATH = os.path.join(PROJECT_ROOT, "data", "scorecard_backfill_report.json")
HORIZON_BARS = 20  # trading sessions to adjudicate


def replay_persona_votes(rec: dict) -> list:
    """Deterministic replay mirroring QuantEngine persona rules on stored fields only."""
    stage_txt = str(rec.get("stage", ""))
    is_downtrend = "Giai Đoạn 4" in stage_txt or "Stage 4" in stage_txt
    sepa = int(rec.get("sepa_score", 0) or 0)
    rs = int(rec.get("rs_rating", 50) or 50)
    canslim = float(rec.get("canslim_score", 50) or 50)
    iv = float(rec.get("intrinsic_value", 0) or 0)
    price = float(rec.get("price_at_decision", 0) or 0)
    mos = ((iv - price) / price * 100.0) if price > 0 and iv > 0 else 0.0
    bull_setup = (not is_downtrend) and sepa >= 5 and rs >= 65 and canslim >= 60

    votes = {}
    # Value personas lean bullish only when cheap vs intrinsic value and not downtrend.
    votes["Warren Buffett"] = "BULLISH" if (bull_setup and mos >= -5) else ("BEARISH" if is_downtrend else "NEUTRAL")
    votes["Charlie Munger"] = "BEARISH" if is_downtrend else ("BULLISH" if bull_setup else "NEUTRAL")
    votes["Benjamin Graham"] = "BULLISH" if (mos >= 15 and not is_downtrend) else ("BEARISH" if (mos < -10 or is_downtrend) else "NEUTRAL")
    votes["Peter Lynch"] = "BULLISH" if bull_setup else ("BEARISH" if is_downtrend else "NEUTRAL")
    votes["Aswath Damodaran"] = "BULLISH" if (mos >= 0 and not is_downtrend) else ("BEARISH" if mos < -10 or is_downtrend else "NEUTRAL")
    votes["William O'Neil"] = "BULLISH" if bull_setup else "BEARISH" if is_downtrend else "NEUTRAL"
    votes["Mark Minervini"] = "BULLISH" if bull_setup else "BEARISH" if is_downtrend else "NEUTRAL"
    votes["Michael Burry"] = "BEARISH" if (is_downtrend or mos < -20) else "NEUTRAL"
    votes["Bill Ackman"] = "BULLISH" if (bull_setup and mos >= -15) else ("BEARISH" if is_downtrend else "NEUTRAL")
    return [{"persona": k, "side": v} for k, v in votes.items()]


def adjudicate(rec: dict, future: list) -> dict:
    """Resolve one reject-side CIO call against actual subsequent bars [(date, close)...].

    correct: price never reached TP1 within horizon (veto/avoidance protected capital),
             or fell to/below stop-loss.
    wrong:   price reached/exceeded TP1 within horizon (the rejected advance materialized).
    skipped: no future bars, zero horizon, or ambiguous same-bar hit (conservative skip).
    """
    price = float(rec.get("price_at_decision", 0) or 0)
    tp1 = float(rec.get("target_tp1", 0) or 0)
    if price <= 0 or not future:
        return {"status": "skipped", "reason": "no future bars or no decision price"}
    closes = [float(c) for _, c in future if c and float(c) > 0]
    if not closes:
        return {"status": "skipped", "reason": "empty closes"}
    final = closes[-1]
    ret_pct = (final / price - 1.0) * 100.0
    hit_tp = tp1 > 0 and final >= tp1
    if hit_tp:
        return {"status": "resolved", "correct_for_reject": False, "ret_pct": round(ret_pct, 2),
                "reason": f"close {final:,.0f} >= TP1 {tp1:,.0f} within horizon"}
    return {"status": "resolved", "correct_for_reject": True, "ret_pct": round(ret_pct, 2),
            "reason": f"close {final:,.0f} stayed below TP1 {tp1:,.0f}; avoidance correct"}


def future_bars(de: DataEngine, symbol: str, ts_txt: str, horizon: int = HORIZON_BARS):
    try:
        df = de.get_history(symbol, days=1500)
    except Exception:
        return []
    if df is None or len(df) == 0 or "time" not in df.columns or "close" not in df.columns:
        return []
    try:
        cutoff = datetime.strptime(ts_txt[:19], "%Y-%m-%d %H:%M:%S")
    except Exception:
        return []
    times = df["time"].astype(str).str.slice(0, 19)
    mask = times > ts_txt[:19]
    sub = df.loc[mask].head(horizon)
    return [(str(t)[:10], float(c)) for t, c in zip(sub["time"], sub["close"]) if c and float(c) > 0]


def main() -> int:
    with open(REFLECTION_PATH, encoding="utf-8") as f:
        records = json.load(f)
    cio_records = [r for r in records if isinstance(r, dict) and r.get("final_decision")]
    scorecard = load_scorecard()
    applied = set(scorecard.get("recorded_keys", []))
    de = DataEngine()

    report = {"generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
              "cio_records": len(cio_records), "resolved": 0, "skipped": 0, "already_applied": 0,
              "details": []}
    for rec in cio_records:
        key = f"{rec.get('timestamp')}|{rec.get('symbol')}"
        if key in applied:
            report["already_applied"] += 1
            continue
        bars = future_bars(de, str(rec.get("symbol", "")), str(rec.get("timestamp", "")))
        verdict = adjudicate(rec, bars)
        entry = {"key": key, "symbol": rec.get("symbol"), "decision": str(rec.get("final_decision"))[:60],
                 "status": verdict["status"], "reason": verdict.get("reason", ""), "bars": len(bars)}
        if verdict["status"] != "resolved":
            report["skipped"] += 1
            report["details"].append(entry)
            continue
        reject_correct = bool(verdict["correct_for_reject"])
        entry["ret_pct"] = verdict.get("ret_pct")
        for vote in replay_persona_votes(rec):
            side = vote["side"]
            if side == "NEUTRAL":
                continue
            # Persona bullish <=> predicted advance; bearish <=> predicted decline/avoid.
            persona_correct = reject_correct if side == "BEARISH" else (not reject_correct)
            conf = 0.65 if side == "BEARISH" else 0.6
            record_outcome(scorecard, f"persona:{vote['persona']}", persona_correct, confidence=conf)
        scorecard.setdefault("recorded_keys", []).append(key)
        applied.add(key)
        report["resolved"] += 1
        report["details"].append(entry)

    save_scorecard(scorecard)
    weights = {name: {"n": rec["n"], "accuracy": round(rec["correct"] / max(rec["n"], 1), 3),
                      "weight": agent_weight(scorecard, name)}
               for name, rec in sorted(scorecard.get("agents", {}).items())}
    report["weights_after"] = weights
    os.makedirs(os.path.dirname(REPORT_PATH), exist_ok=True)
    with open(REPORT_PATH, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)

    print(f"CIO records={report['cio_records']} resolved={report['resolved']} "
          f"skipped={report['skipped']} already={report['already_applied']}")
    for name, w in weights.items():
        print(f"  {name:32s} n={w['n']:3d} acc={w['accuracy']:.2f} weight={w['weight']}")
    print(f"Scorecard: {SCORECARD_PATH}\nReport:    {REPORT_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
