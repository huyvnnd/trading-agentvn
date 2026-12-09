"""
QUANT PORTFOLIO ENGINE — Institutional Safe-Entry / Exit Core (v4)
==================================================================
Strategi đơn giản, hiệu quả, chuyên nghiệp:

1. Regime filter: VN-Index > MA200 & Breadth >= 40% → RISK-ON
   RISK-OFF → đóng toàn bộ vị thế (bảo vệ vốn tối ưu)
2. Entry: Chỉ mua khi RISK-ON, chọn top mã theo RS percentile, giá > MA200
3. Exit: Stop = entry - 2.5*ATR (dự phòng gap T+2.5), gãy MA200, regime OFF
4. Sizing: 1.5% NAV rủi ro/lệnh, trần 15%/mã, 3 mã/ngành, T+2.5 buffer
5. Không overfit: ít tham số, không hardcode giá, không R:R ảo
"""

from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

TRADING_DAYS = 252


@dataclass
class StrategyConfig:
    k_stop: float = 2.5        # ATR stop multiplier
    k_trail: float = 2.5       # Trailing stop multiplier
    trail_trigger: float = 2.0 # Activate trailing after 2 ATR profit
    max_hold: int = 90         # Time stop
    min_hold: int = 2          # T+2.5: không bán trước 2 phiên
    cooldown: int = 5          # Nghỉ sau stop-out

    max_ext_atr: float = 6.0   # Không mua nếu quá xa MA20
    allow_ceiling: float = 0.068 # Bỏ qua nếu sát trần
    rsi_pullback: float = 40.0   # RSI oversold cho Sleeve B
    rs_min_a: float = 0.85     # RS percentile tối thiểu Sleeve A
    rs_min_b: float = 0.60     # RS percentile tối thiểu Sleeve B
    vol_breakout: float = 1.3  # Volume xác nhận

    breadth_min_a: float = 0.40
    breadth_min_b: float = 0.30
    require_vni_above: bool = True

    risk_per_trade: float = 0.015
    gap_atr_buffer: float = 0.5
    max_positions: int = 5
    max_weight: float = 0.15
    max_sector_positions: int = 3
    cash_buffer: float = 0.05
    max_new_per_day: int = 3

    commission: float = 0.0015
    tax: float = 0.0010
    slippage: float = 0.0010

    def to_dict(self) -> dict:
        return asdict(self)


def _wilder_rsi(close: pd.Series, period: int = 14) -> pd.Series:
    delta = close.diff()
    up = delta.clip(lower=0.0)
    down = (-delta).clip(lower=0.0)
    roll_up = up.ewm(alpha=1.0 / period, adjust=False, min_periods=period).mean()
    roll_down = down.ewm(alpha=1.0 / period, adjust=False, min_periods=period).mean()
    rs = roll_up / roll_down.replace(0.0, np.nan)
    return (100.0 - (100.0 / (1.0 + rs))).fillna(50.0)


def _atr(df: pd.DataFrame, period: int = 14) -> pd.Series:
    h, l, c = df["high"], df["low"], df["close"]
    prev_close = c.shift(1)
    tr = pd.concat([(h - l).abs(), (h - prev_close).abs(), (l - prev_close).abs()], axis=1).max(axis=1)
    return tr.ewm(alpha=1.0 / period, adjust=False, min_periods=period).mean()


def prepare_features(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    if "time" in out.columns:
        out["time"] = pd.to_datetime(out["time"])
        out = out.set_index("time")
    out = out[~out.index.duplicated(keep="last")].sort_index()
    for col in ("open", "high", "low", "close"):
        out[col] = pd.to_numeric(out[col], errors="coerce")
    out["volume"] = pd.to_numeric(out.get("volume", 0), errors="coerce").fillna(0.0)

    c = out["close"]
    out["sma20"] = c.rolling(20).mean()
    out["sma50"] = c.rolling(50).mean()
    out["sma200"] = c.rolling(200, min_periods=120).mean()
    out["atr"] = _atr(out, 14)
    out["atr_pct"] = out["atr"] / c
    out["rsi"] = _wilder_rsi(c, 14)
    out["volma20"] = out["volume"].rolling(20).mean().shift(1)
    out["vol_ratio"] = out["volume"] / out["volma20"].replace(0.0, np.nan)
    out["ret1"] = c.pct_change()
    out["ret126"] = c.pct_change(126)
    out["ma200_rising"] = out["sma200"] > out["sma200"].shift(20)
    out["dist_ma20_atr"] = (c - out["sma20"]) / out["atr"].replace(0.0, np.nan)
    return out


def prepare_universe(data: Dict[str, pd.DataFrame], asof: str = None, listed_by: str = None) -> Tuple[Dict[str, pd.DataFrame], pd.DatetimeIndex]:
    """Build feature frames; with `asof`, only symbols already listed by then
    (point-in-time universe guard against survivorship/look-ahead bias).
    `listed_by` excludes symbols first traded after that date WITHOUT
    truncating the rest of the history."""
    feats: Dict[str, pd.DataFrame] = {}
    all_idx = []
    asof_ts = pd.Timestamp(asof) if asof else None
    listed_by_ts = pd.Timestamp(listed_by) if listed_by else None
    for sym, df in data.items():
        if df is None or len(df) < 60:
            continue
        if listed_by_ts is not None and "time" in df.columns:
            if pd.to_datetime(df["time"]).min() > listed_by_ts:
                continue
        if asof_ts is not None:
            _t = pd.to_datetime(df["time"]) if "time" in df.columns else pd.DataFrame(index=df.index)
            if len(_t) and _t.min() > asof_ts:
                continue
            df = df.loc[pd.to_datetime(df["time"]) <= asof_ts] if "time" in df.columns else df
            if len(df) < 60:
                continue
        try:
            f = prepare_features(df)
        except Exception:
            continue
        feats[sym] = f
        all_idx.append(f.index)
    if not feats:
        return {}, pd.DatetimeIndex([])
    calendar = pd.DatetimeIndex(sorted(set().union(*[set(i) for i in all_idx])))
    for sym in list(feats):
        feats[sym] = feats[sym].reindex(calendar)
    return feats, calendar


def build_regime(feats: Dict[str, pd.DataFrame], calendar: pd.DatetimeIndex,
                 vni: Optional[pd.DataFrame], breadth_min: float = 0.40) -> pd.DataFrame:
    close = pd.DataFrame({s: f["close"] for s, f in feats.items()}, index=calendar)
    sma200 = pd.DataFrame({s: f["sma200"] for s, f in feats.items()}, index=calendar)
    valid = close.notna() & sma200.notna()
    above = (close > sma200) & valid
    breadth = above.sum(axis=1) / valid.sum(axis=1).replace(0, np.nan)

    if vni is not None and len(vni):
        v = vni.copy()
        if "time" in v.columns:
            v["time"] = pd.to_datetime(v["time"])
            v = v.set_index("time")
        v = v[~v.index.duplicated(keep="last")].sort_index()
        vc = v["close"].reindex(calendar).ffill()
        vma = vc.rolling(200, min_periods=120).mean()
        vni_above = vc > vma
    else:
        vni_above = pd.Series(True, index=calendar)

    reg = pd.DataFrame({
        "vni_above": vni_above.fillna(False).astype(bool),
        "breadth": breadth.ffill(),
    }, index=calendar)
    reg["risk_on"] = (reg["vni_above"] & (reg["breadth"] >= breadth_min)) | (reg["breadth"] >= min(breadth_min + 0.25, 0.95))
    return reg


def build_signals(feats: Dict[str, pd.DataFrame], regime: pd.DataFrame,
                  cfg: StrategyConfig) -> Dict[str, pd.DataFrame]:
    cal = regime.index
    ret126 = pd.DataFrame({s: f["ret126"] for s, f in feats.items()}, index=cal)
    rs_pct = ret126.rank(axis=1, pct=True)

    breadth = regime["breadth"].to_numpy()
    risk_on = regime["risk_on"].to_numpy()
    vni_above = regime["vni_above"].to_numpy()

    out: Dict[str, pd.DataFrame] = {}
    for sym, f in feats.items():
        sig = pd.DataFrame(index=cal)
        c = f["close"].to_numpy(dtype=float)
        o = f["open"].to_numpy(dtype=float)
        prev_c = np.roll(c, 1); prev_c[0] = np.nan
        sma20 = f["sma20"].to_numpy(dtype=float)
        sma50 = f["sma50"].to_numpy(dtype=float)
        sma200 = f["sma200"].to_numpy(dtype=float)
        atr = f["atr"].to_numpy(dtype=float)
        rsi = f["rsi"].to_numpy(dtype=float)
        volr = f["vol_ratio"].to_numpy(dtype=float)
        ma200_rising = f["ma200_rising"].to_numpy(dtype=bool)
        dist_atr = f["dist_ma20_atr"].to_numpy(dtype=float)
        rsv = rs_pct[sym].to_numpy(dtype=float) if sym in rs_pct.columns else np.full(len(cal), 0.5)
        ret1 = f["ret1"].to_numpy(dtype=float)

        with np.errstate(invalid="ignore"):
            # Sleeve A: Momentum — RS cao, giá > MA200, MA50 > MA200, không quá xa MA20
            trend_ok = (c > sma200) & (sma50 > sma200)
            not_ext = dist_atr <= cfg.max_ext_atr
            not_ceiling = ret1 < cfg.allow_ceiling
            vol_ok = volr >= cfg.vol_breakout
            gate_a = (breadth >= cfg.breadth_min_a) & (vni_above if cfg.require_vni_above else True)
            sleeve_a = trend_ok & not_ext & not_ceiling & vol_ok & gate_a & (rsv >= cfg.rs_min_a)

            # Sleeve B: Pullback — giá > MA200, MA200 dốc lên, RSI oversold, nến xánh
            long_up = (c > sma200) & ma200_rising & (c > sma200 * 0.97)
            dip = rsi <= cfg.rsi_pullback
            turn_up = (c > prev_c) & (c > o)
            gate_b = (breadth >= cfg.breadth_min_b) & (vni_above if cfg.require_vni_above else risk_on)
            sleeve_b = long_up & dip & turn_up & not_ceiling & gate_b & (rsv >= cfg.rs_min_b)

            buy = sleeve_a | sleeve_b
            sleeve = np.where(sleeve_a, "A", np.where(sleeve_b, "B", ""))
            score = np.where(sleeve_a,
                             2.0 + rsv + 0.5 * np.clip(volr, 0, 5),
                             1.0 + rsv + 0.3 * (cfg.rsi_pullback - rsi) / 10.0)
            exit_sig = (c < sma200 * 0.97) | (c < sma50 * 0.92)

        reason = np.where(sleeve_a, "A: Momentum Breakout",
                          np.where(sleeve_b, "B: Pullback RSI", ""))
        sig["buy"] = np.where(np.isnan(c), False, buy)
        sig["sleeve"] = sleeve
        sig["score"] = np.where(np.isnan(c), 0.0, score)
        sig["reason"] = reason
        sig["exit"] = np.where(np.isnan(c), False, exit_sig)
        out[sym] = sig
    return out


@dataclass
class Position:
    symbol: str
    shares: float
    entry_price: float
    entry_idx: int
    entry_date: pd.Timestamp
    stop: float
    atr: float
    peak_close: float
    max_low: float
    sleeve: str
    score: float


def _trade_metrics(trades: List[dict], equity: pd.Series, start_equity: float) -> dict:
    if not trades:
        return {k: 0.0 for k in (
            "total_return_pct","cagr_pct","max_drawdown_pct","sharpe","sortino",
            "win_rate_pct","profit_factor","n_trades","avg_trade_pct","avg_win_pct",
            "avg_loss_pct","expectancy_pct","exposure_pct","best_trade_pct",
            "worst_trade_pct","avg_bars","mae_p95_pct")}
    df = pd.DataFrame(trades)
    rets = df["ret_pct"] / 100.0
    wins = rets[rets > 0]
    losses = rets[rets <= 0]
    eq = equity.dropna()
    peak = eq.cummax()
    dd = (eq / peak - 1.0)
    daily = eq.pct_change().dropna()
    n_years = max(len(eq) / TRADING_DAYS, 1e-9)
    total = eq.iloc[-1] / start_equity - 1.0 if len(eq) else 0.0
    cagr = (1.0 + total) ** (1.0 / n_years) - 1.0 if total > -1 else -1.0
    sharpe = daily.mean() / daily.std(ddof=1) * np.sqrt(TRADING_DAYS) if daily.std(ddof=1) > 0 else 0.0
    downside = daily[daily < 0]
    sortino = daily.mean() / downside.std(ddof=1) * np.sqrt(TRADING_DAYS) if len(downside) > 1 and downside.std(ddof=1) > 0 else 0.0
    gross_win = wins.sum()
    gross_loss = abs(losses.sum())
    return {
        "total_return_pct": round(total * 100.0, 2),
        "cagr_pct": round(cagr * 100.0, 2),
        "max_drawdown_pct": round(float(dd.min()) * 100.0, 2),
        "sharpe": round(float(sharpe), 2),
        "sortino": round(float(sortino), 2),
        "win_rate_pct": round(float((rets > 0).mean() * 100.0), 1),
        "profit_factor": round(float(gross_win / gross_loss), 2) if gross_loss > 0 else 99.0,
        "n_trades": int(len(df)),
        "avg_trade_pct": round(float(rets.mean() * 100.0), 2),
        "avg_win_pct": round(float(wins.mean() * 100.0), 2) if len(wins) else 0.0,
        "avg_loss_pct": round(float(losses.mean() * 100.0), 2) if len(losses) else 0.0,
        "expectancy_pct": round(float(rets.mean() * 100.0), 2),
        "exposure_pct": round(float(df["bars"].sum() / max(len(eq) * 8, 1) * 100.0), 1),
        "best_trade_pct": round(float(rets.max() * 100.0), 2),
        "worst_trade_pct": round(float(rets.min() * 100.0), 2),
        "avg_bars": round(float(df["bars"].mean()), 1),
        "mae_p95_pct": round(float(np.percentile(df["mae_pct"], 5)), 2),
    }


def run_portfolio(
    feats: Dict[str, pd.DataFrame],
    signals: Dict[str, pd.DataFrame],
    regime: pd.DataFrame,
    cfg: StrategyConfig,
    start: int = 0,
    end: Optional[int] = None,
    capital: float = 1_000_000_000.0,
    sectors: Optional[Dict[str, str]] = None,
    collect_equity: bool = True,
) -> dict:
    cal = regime.index
    n = len(cal)
    end = n if end is None else min(end, n)
    start = max(start, 0)
    sectors = sectors or {}

    O, H, L, C, ATR, SMA200, SMA50 = {}, {}, {}, {}, {}, {}, {}
    for s, f in feats.items():
        O[s] = f["open"].to_numpy(dtype=float)
        H[s] = f["high"].to_numpy(dtype=float)
        L[s] = f["low"].to_numpy(dtype=float)
        C[s] = f["close"].to_numpy(dtype=float)
        ATR[s] = f["atr"].to_numpy(dtype=float)
        SMA200[s] = f["sma200"].to_numpy(dtype=float)
        SMA50[s] = f["sma50"].to_numpy(dtype=float)
    BUY = {s: signals[s]["buy"].to_numpy(dtype=bool) for s in signals}
    EXIT = {s: signals[s]["exit"].to_numpy(dtype=bool) for s in signals}
    SCORE = {s: signals[s]["score"].to_numpy(dtype=float) for s in signals}
    SLEEVE = {s: signals[s]["sleeve"].to_numpy(dtype=object) for s in signals}

    cash = float(capital)
    positions: Dict[str, Position] = {}
    pending_buys: List[Tuple[str, float, str]] = []
    pending_sells: Dict[str, str] = {}
    cooldown_until: Dict[str, int] = {}
    trades: List[dict] = []
    equity_curve = np.full(n, np.nan)
    exposure_arr = np.zeros(n)
    last_price = {s: np.nan for s in feats}

    slip, comm, tax = cfg.slippage, cfg.commission, cfg.tax

    def equity_at(i: int) -> float:
        eq = cash
        for s, p in positions.items():
            px = last_price.get(s, np.nan)
            if np.isnan(px):
                px = p.entry_price
            eq += p.shares * px
        return eq

    def close_position(sym: str, i: int, px: float, reason: str) -> None:
        nonlocal cash
        p = positions.pop(sym)
        fill = px * (1.0 - slip)
        proceeds = p.shares * fill
        fees = proceeds * (comm + tax)
        cash += proceeds - fees
        ret_pct = (fill - p.entry_price * (1.0 + slip)) / (p.entry_price * (1.0 + slip)) * 100.0
        trades.append({
            "symbol": sym, "sleeve": p.sleeve,
            "entry_date": p.entry_date, "exit_date": cal[i],
            "entry_price": round(p.entry_price, 1), "exit_price": round(fill, 1),
            "shares": int(p.shares), "bars": i - p.entry_idx,
            "ret_pct": round(ret_pct, 2), "exit_reason": reason,
            "mae_pct": round((p.max_low / p.entry_price - 1.0) * 100.0, 2),
            "score": round(p.score, 2),
        })
        cooldown_until[sym] = i + cfg.cooldown

    for i in range(start, end):
        for s in feats:
            px = C[s][i]
            if not np.isnan(px):
                last_price[s] = px

        # Barrier: stop / trailing trong phiên (khó khớp nếu giá gap qua stop)
        for sym in list(positions):
            p = positions[sym]
            if p.entry_idx >= i:
                continue
            o_, h_, l_, c_ = O[sym][i], H[sym][i], L[sym][i], C[sym][i]
            if np.isnan(o_) or np.isnan(c_):
                continue
            p.max_low = min(p.max_low, l_)
            hit = None
            if o_ <= p.stop:
                hit, px = "STOP", o_
            elif l_ <= p.stop:
                hit, px = "STOP", p.stop
            if hit:
                close_position(sym, i, px, hit)
                continue
            # trailing theo close
            if c_ > p.peak_close:
                p.peak_close = c_
            if p.peak_close >= p.entry_price + cfg.trail_trigger * p.atr:
                trail = p.peak_close - cfg.k_trail * p.atr
                p.stop = max(p.stop, trail)
            # time stop
            if (i - p.entry_idx) >= cfg.max_hold and c_ < p.entry_price:
                close_position(sym, i, c_, "TIME_STOP")

        equity_curve[i] = equity_at(i)
        exposure_arr[i] = len(positions) / max(cfg.max_positions, 1)

        if i + 1 < end:
            risk_on_now = bool(regime["risk_on"].iloc[i])

            if not risk_on_now:
                for sym in list(positions):
                    pending_sells[sym] = "REGIME_OFF"

            if risk_on_now:
                # entries mới tại open T+1
                if pending_buys:
                    pending_buys.sort(key=lambda x: x[1], reverse=True)
                    eq_now = equity_at(i)
                    new_today = 0
                    for sym, score, sleeve in pending_buys:
                        if len(positions) >= cfg.max_positions or new_today >= cfg.max_new_per_day:
                            break
                        if sym in positions:
                            continue
                        if cooldown_until.get(sym, -1) > i:
                            continue
                        px_open = O[sym][i]
                        atr = ATR[sym][i]
                        if np.isnan(px_open) or np.isnan(atr) or atr <= 0:
                            continue
                        sec = sectors.get(sym, "Khác")
                        if sum(1 for s2 in positions if sectors.get(s2, "Khác") == sec) >= cfg.max_sector_positions:
                            continue
                        entry = px_open * (1.0 + slip)
                        stop = entry - cfg.k_stop * atr
                        risk_per_share = (cfg.k_stop + cfg.gap_atr_buffer) * atr
                        risk_budget = cfg.risk_per_trade * eq_now
                        shares = risk_budget / risk_per_share if risk_per_share > 0 else 0.0
                        shares = np.floor(shares / 100.0) * 100.0
                        max_by_weight = (cfg.max_weight * eq_now) / entry
                        shares = min(shares, np.floor(max_by_weight / 100.0) * 100.0)
                        cost = shares * entry * (1.0 + comm)
                        usable_cash = max(cash - cfg.cash_buffer * eq_now, 0.0)
                        if shares < 100 or cost > usable_cash:
                            continue
                        cash -= cost
                        positions[sym] = Position(
                            symbol=sym, shares=shares, entry_price=entry, entry_idx=i,
                            entry_date=cal[i], stop=stop, atr=atr,
                            peak_close=entry, max_low=entry, sleeve=sleeve, score=score,
                        )
                        new_today += 1
                    pending_buys = []

                # quét tín hiệu mới
                for sym in feats:
                    if BUY[sym][i] and sym not in positions and cooldown_until.get(sym, -1) <= i:
                        pending_buys.append((sym, float(SCORE[sym][i]), str(SLEEVE[sym][i])))

                # exits do gãy cấu trúc
                for sym, p in positions.items():
                    if EXIT[sym][i] and (i - p.entry_idx) >= cfg.min_hold:
                        pending_sells[sym] = "TREND_BREAK"

            # Thực thi pending sells (REGIME_OFF / TREND_BREAK) tại open T+1
            for sym, reason in list(pending_sells.items()):
                if sym in positions and i + 1 - positions[sym].entry_idx >= cfg.min_hold:
                    px = O[sym][i + 1] if i + 1 < end else last_price.get(sym, np.nan)
                    if np.isnan(px):
                        px = last_price.get(sym, np.nan)
                    if not np.isnan(px):
                        close_position(sym, i + 1 if i + 1 < end else i, px, reason)
                pending_sells.pop(sym, None)

    # đóng toàn bộ vị thế còn lại tại close cuối kỳ
    last_i = end - 1
    for sym in list(positions):
        px = last_price.get(sym, np.nan)
        if not np.isnan(px):
            close_position(sym, last_i, px, "END_OF_PERIOD")

    eq_series = pd.Series(equity_curve[start:end], index=cal[start:end]).dropna()
    metrics = _trade_metrics(trades, eq_series, capital)
    metrics["avg_exposure_pct"] = round(float(np.mean(exposure_arr[start:end]) * 100.0), 1)
    return {
        "metrics": metrics,
        "trades": trades,
        "equity": eq_series,
        "period": (str(cal[start].date()), str(cal[end - 1].date())),
        "config": cfg.to_dict(),
    }


def screen_latest(feats: Dict[str, pd.DataFrame], regime: pd.DataFrame,
                  cfg: StrategyConfig, sectors: Optional[Dict[str, str]] = None) -> pd.DataFrame:
    sectors = sectors or {}
    signals = build_signals(feats, regime, cfg)
    i = len(regime.index) - 1
    rows = []
    for sym, f in feats.items():
        c = f["close"].to_numpy(dtype=float)
        atr = f["atr"].to_numpy(dtype=float)
        if np.isnan(c[i]) or np.isnan(atr[i]):
            rows.append({"symbol": sym, "verdict": "NO_DATA", "reason": "thiếu dữ liệu",
                         "score": 0.0, "close": np.nan, "stop": np.nan, "target": np.nan})
            continue
        sg = signals[sym]
        if bool(sg["buy"].iloc[i]):
            verdict = "BUY"
            reason = sg["reason"].iloc[i]
        elif bool(sg["exit"].iloc[i]):
            verdict = "SELL" if bool(regime["risk_on"].iloc[i]) else "AVOID"
            reason = "gãy MA200/MA50"
        elif c[i] > f["sma200"].iloc[i] and f["rsi"].iloc[i] < 50:
            verdict = "WATCH"
            reason = "trên MA200, chờ xác nhận"
        else:
            verdict = "AVOID"
            reason = "dưới MA200 / xu hướng yếu"
        rows.append({
            "symbol": sym, "sector": sectors.get(sym, "Khác"), "verdict": verdict,
            "reason": reason, "score": round(float(sg["score"].iloc[i]), 2),
            "close": float(c[i]),
            "stop": round(float(c[i] - cfg.k_stop * atr[i]), 1),
            "target": round(float(c[i] + 3.0 * atr[i]), 1),
            "atr_pct": round(float(atr[i] / c[i] * 100.0), 2),
            "rsi": round(float(f["rsi"].iloc[i]), 1),
            "rs_pct": None,
        })
    df = pd.DataFrame(rows)
    if df.empty:
        return df
    df = df.sort_values(["verdict", "score"], ascending=[True, False]).reset_index(drop=True)
    return df


def select_config(feats, signals_factory, regime, grid: List[StrategyConfig],
                  train_start: int, train_end: int, sectors) -> Tuple[StrategyConfig, dict]:
    best_cfg, best_score, best_m = grid[0], -1e9, {}
    for cfg in grid:
        sig = signals_factory(cfg)
        res = run_portfolio(feats, sig, regime, cfg, train_start, train_end, sectors=sectors,
                            collect_equity=False)
        m = res["metrics"]
        score = m["total_return_pct"] / max(abs(m["max_drawdown_pct"]), 0.5) * min(1.0, m["n_trades"] / 15.0)
        if score > best_score:
            best_cfg, best_score, best_m = cfg, score, m
    return best_cfg, best_m


def walk_forward(feats, regime, grid, folds, sectors, capital=1_000_000_000.0) -> dict:
    def factory(cfg):
        return build_signals(feats, regime, cfg)

    results = []
    stitched = []
    for fold in folds:
        cfg, train_m = select_config(feats, factory, regime, grid,
                                     fold["train_start"], fold["train_end"], sectors)
        sig = factory(cfg)
        test = run_portfolio(feats, sig, regime, cfg, fold["test_start"], fold["test_end"],
                             capital=capital, sectors=sectors)
        rets = test["equity"].pct_change().fillna(0.0)
        stitched.append(rets)
        results.append({
            "fold": fold["name"],
            "train_period": (str(regime.index[fold["train_start"]].date()),
                             str(regime.index[fold["train_end"] - 1].date())),
            "test_period": test["period"],
            "chosen_config": cfg.to_dict(),
            "train_metrics": train_m,
            "test_metrics": test["metrics"],
            "trades": test["trades"],
            "equity": test["equity"],
        })
    if stitched:
        all_r = pd.concat(stitched).sort_index()
        eq = (1.0 + all_r).cumprod() * capital
        oos = _trade_metrics([t for r in results for t in r["trades"]], eq, capital)
    else:
        oos = {}
    return {"folds": results, "oos_stitched": oos}
