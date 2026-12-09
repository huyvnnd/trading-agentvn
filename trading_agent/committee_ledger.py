"""
Committee Ledger: agent track-record weights, evidence IDs, immutable minutes.
Phase 2 governance core (pure deterministic, no LLM):
- Scorecard: per-persona/per-desk outcomes -> Brier-based weights (floor/cap).
- Evidence: every material figure in a meeting gets a stable ID (E001...).
- Minutes: append-only JSONL hash chain; dissent entries are mandatory.
"""
from __future__ import annotations

import hashlib
import json
import os
from typing import Any, Dict, List, Optional

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCORECARD_PATH = os.path.join(BASE_DIR, "data", "agent_scorecard.json")
MINUTES_PATH = os.path.join(BASE_DIR, "data", "committee_minutes.jsonl")

WEIGHT_FLOOR = 0.25
WEIGHT_CAP = 2.0
COLD_START_N = 5  # fewer than this many resolved calls -> neutral weight


def default_scorecard() -> Dict[str, Any]:
    return {"version": 1, "agents": {}}


def load_scorecard(path: str = SCORECARD_PATH) -> Dict[str, Any]:
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict) and "agents" in data:
            return data
    except Exception:
        pass
    return default_scorecard()


def save_scorecard(scorecard: Dict[str, Any], path: str = SCORECARD_PATH) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(scorecard, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)


def record_outcome(scorecard: Dict[str, Any], agent: str, correct: bool, confidence: float = 0.5) -> Dict[str, Any]:
    """Record one resolved directional call. Confidence in [0,1] (Brier scoring)."""
    p = min(0.99, max(0.01, float(confidence)))
    brier = (p - (1.0 if correct else 0.0)) ** 2
    rec = scorecard["agents"].setdefault(agent, {"n": 0, "correct": 0, "brier_sum": 0.0})
    rec["n"] += 1
    rec["correct"] += 1 if correct else 0
    rec["brier_sum"] += brier
    return rec


def agent_weight(scorecard: Dict[str, Any], agent: str) -> float:
    rec = scorecard.get("agents", {}).get(agent)
    if not rec or rec.get("n", 0) < COLD_START_N:
        return 1.0
    mean_brier = rec["brier_sum"] / max(rec["n"], 1)
    # Perfect (brier 0) -> cap; coin-flip (0.25) -> ~1.0; worse than coin-flip -> below 1.
    w = 1.0 + (0.25 - mean_brier) * 2.0
    return round(min(WEIGHT_CAP, max(WEIGHT_FLOOR, w)), 4)


def weighted_persona_tally(personas: List[dict], scorecard: Dict[str, Any]) -> Dict[str, Any]:
    bull_w = bear_w = neu_w = 0.0
    bull_n = bear_n = 0
    votes = []
    for p in personas or []:
        name = p.get("persona", "UNKNOWN")
        signal = str(p.get("signal", ""))
        conf = float(p.get("confidence", 65) or 65) / 100.0
        w = agent_weight(scorecard, f"persona:{name}")
        side = "BULLISH" if "BULLISH" in signal else ("BEARISH" if "BEARISH" in signal else "NEUTRAL")
        if side == "BULLISH":
            bull_w += w * conf; bull_n += 1
        elif side == "BEARISH":
            bear_w += w * conf; bear_n += 1
        else:
            neu_w += w * conf
        votes.append({"persona": name, "side": side, "weight": w, "effective": round(w * conf, 4), "confidence": conf})
    total = bull_w + bear_w + neu_w
    return {
        "bull_weighted": round(bull_w, 4), "bear_weighted": round(bear_w, 4), "neutral_weighted": round(neu_w, 4),
        "bull_count": bull_n, "bear_count": bear_n,
        "bull_share": round(bull_w / total, 4) if total > 0 else 0.0,
        "bear_share": round(bear_w / total, 4) if total > 0 else 0.0,
        "votes": votes,
    }


def assign_evidence_ids(payloads: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    """Flatten named report sections into stable Evidence IDs for cross-examination."""
    evidence: Dict[str, Dict[str, Any]] = {}
    idx = 0
    for desk, payload in (payloads or {}).items():
        if not isinstance(payload, dict):
            continue
        for key, value in payload.items():
            if isinstance(value, (dict, list)):
                text = json.dumps(value, ensure_ascii=False, default=str)[:300]
            else:
                text = str(value)
            idx += 1
            evidence[f"E{idx:03d}"] = {"desk": desk, "field": key, "value": text}
    return evidence


def canonical_hash(obj: Any) -> str:
    raw = json.dumps(obj, sort_keys=True, ensure_ascii=False, default=str).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def append_minutes(minutes: dict, path: str = MINUTES_PATH) -> str:
    """Append one minutes record chained to the previous hash. Returns its hash."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    prev_hash = "GENESIS"
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            lines = [ln for ln in f.read().splitlines() if ln.strip()]
        if lines:
            try:
                prev_hash = json.loads(lines[-1]).get("minutes_hash", "GENESIS")
            except Exception:
                prev_hash = "GENESIS"
    record = {"prev_hash": prev_hash, **minutes}
    record["minutes_hash"] = canonical_hash(record)
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False, default=str) + "\n")
    try:
        from trading_agent.storage import mirror_enabled, mirror_minutes
        _db = mirror_enabled()
        if _db:
            mirror_minutes(_db, [record])
    except Exception:
        pass
    return record["minutes_hash"]


def verify_minutes_chain(path: str = MINUTES_PATH) -> Dict[str, Any]:
    if not os.path.exists(path):
        return {"ok": True, "count": 0, "broken_at": None}
    prev_hash = "GENESIS"
    count = 0
    with open(path, encoding="utf-8") as f:
        for ln in f:
            if not ln.strip():
                continue
            count += 1
            rec = json.loads(ln)
            stored = rec.pop("minutes_hash", "")
            if rec.get("prev_hash") != prev_hash or canonical_hash(rec) != stored:
                return {"ok": False, "count": count, "broken_at": count}
            prev_hash = stored
    return {"ok": True, "count": count, "broken_at": None}
