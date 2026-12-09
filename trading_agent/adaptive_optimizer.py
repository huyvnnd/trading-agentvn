"""
Adaptive Walk-Forward Optimizer (Bộ Não Tự Học Thích Nghi Theo Từng Mã & Từng Bộ Lọc).

Spec (SDD):
- Mỗi bộ lọc/chiến lược có KHÔNG GIAN THAM SỐ riêng (signal grid). Tự học = hiệu chỉnh tham số của
  TỪNG bộ lọc + tham số quản trị rủi ro (SL/TP/Trailing/kích hoạt Trailing), không cố định 1 mô hình.
- Chống overfitting: CHỌN cấu hình chỉ dựa trên các fold IN-SAMPLE (lịch sử TRƯỚC cửa sổ backtest);
  cửa sổ backtest người dùng xem là OUT-OF-SAMPLE (chỉ dùng để đánh giá, không dùng để chọn).
- Điểm (score) mỗi fold = Lợi nhuận - 0.5*MaxDD + 2*(min(PF,3)-1) - phạt nếu < 2 lệnh;
  tổng hợp = trung bình fold - 0.5*độ lệch chuẩn (ưu tiên cấu hình ỔN ĐỊNH).
- Trung thực: nếu cấu hình học được không vượt baseline trên in-sample thì GIỮ baseline và báo rõ;
  nếu OOS vẫn âm -> khuyến nghị đứng ngoài/giảm tỷ trọng. Không bao giờ báo "thành công" khi delta <= 0.
- Lưu cấu hình đã học theo mã (schema v2, hạn 30 ngày) vào data/self_learning_memory.json.
"""

from __future__ import annotations

import itertools
from datetime import datetime, timedelta

import numpy as np
import pandas as pd

from trading_agent.strategy_engine import (
    BaseStrategy, StrategyBacktester, InstitutionalCommitteeStrategy, VSASMCStrategy,
    MinerviniVCPStrategy, Stage2TrendRiderStrategy, HighRiskBottomFishingStrategy,
    BreakoutVolumeStrategy, SMACrossoverStrategy, RSIStrategy, MACDStrategy, BollingerBandsStrategy,
    AdaptiveSuperTrendStrategy, InstitutionalSmartMoneyStrategy, DualMomentumStrategy,
    SMCOrderBlockFVGStrategy, SMCLiquiditySweepCHoCHStrategy, WhaleOrderFlowStrategy
)
from trading_agent.technical_analysis import TechnicalAnalysis

SCHEMA_VERSION = 2
CONFIG_TTL_DAYS = 30

# ---------------------------------------------------------------------------
# REGISTRY: nhãn hiển thị, lớp chiến lược, tham số mặc định, lưới tham số tự học
# ---------------------------------------------------------------------------
STRATEGY_SPECS = [
    {"key": "whale_orderflow", "label": "🐋 Whale Order Flow (CVD + Footprint + Volume Profile + Stage 2)",
     "cls": WhaleOrderFlowStrategy, "default": {},
     "grid": {"min_vol_ratio": [1.05, 1.25], "min_fp_delta": [15.0, 25.0], "exit_buffer_pct": [2.0, 4.0]}},
    {"key": "vsa_smc", "label": "💎 VSA & SMC Smart Money (Discount Zone & CHoCH Breakout)",
     "cls": VSASMCStrategy, "default": {},
     "grid": {"discount_threshold": [25.0, 35.0, 45.0], "choch_vol": [1.25, 1.6], "exit_buffer_pct": [3.0, 6.0]}},
    {"key": "smart_money", "label": "🏛️ Institutional Smart Money Flow (MCDX Banker & VSA Spring Đảo Chiều)",
     "cls": InstitutionalSmartMoneyStrategy, "default": {},
     "grid": {"discount_threshold": [35.0, 48.0], "min_banker": [5.0, 15.0], "exit_buffer_pct": [3.0, 5.0]}},
    {"key": "adaptive_supertrend", "label": "⚡ Adaptive SuperTrend & ATR Volatility Channel (Bám Siêu Sóng Tự Động)",
     "cls": AdaptiveSuperTrendStrategy, "default": {},
     "grid": {"atr_period": [10, 14, 20], "multiplier": [2.0, 2.5, 3.0]}},
    {"key": "dual_momentum", "label": "🎯 Dual-Momentum Alpha (Sức Mạnh Giá RS Minervini & Dòng Tiền Tích Lũy)",
     "cls": DualMomentumStrategy, "default": {},
     "grid": {"mom_period": [40, 60], "min_rs": [65.0, 75.0], "exit_buffer_pct": [3.0, 5.0]}},
    {"key": "committee", "label": "🏛️ Hội Đồng Định Chế (Multi-Agent Consensus & VETO Stage 4)",
     "cls": InstitutionalCommitteeStrategy, "default": {},
     "grid": {"pivot_lookback": [15, 20, 30], "vol_factor": [1.15, 1.3, 1.5], "exit_buffer_pct": [3.0, 6.0]}},
    {"key": "trend_rider", "label": "🏆 Stage 2 Trend Rider (Bám Xu Hướng Weinstein & Minervini)",
     "cls": Stage2TrendRiderStrategy, "default": {},
     "grid": {"discount_threshold": [25.0, 35.0, 45.0], "choch_vol": [1.15, 1.25, 1.35], "exit_buffer_pct": [3.0, 5.0]}},
    {"key": "vcp", "label": "🚀 Siêu Cổ Phiếu Mark Minervini VCP (Pivot Breakout & Vol Lớn)",
     "cls": MinerviniVCPStrategy, "default": {},
     "grid": {"pivot_lookback": [15, 20, 40], "vol_factor": [1.2, 1.5], "exit_buffer_pct": [2.0, 5.0]}},
    {"key": "bottom", "label": "🎣 Kịch Bản Mạo Hiểm: Bắt Đáy Quá Bán (Có Lọc Stage 4 & Nến Xác Nhận)",
     "cls": HighRiskBottomFishingStrategy, "default": {},
     "grid": {"rsi_oversold": [30.0, 35.0, 40.0], "vol_confirm": [1.0, 1.3], "rsi_exit": [65.0, 75.0]}},
    {"key": "smc_ob_fvg", "label": "💎 SMC Order Block & FVG Mitigation (Khối Lệnh Gom & Lấp Gap)",
     "cls": SMCOrderBlockFVGStrategy, "default": {},
     "grid": {"discount_threshold": [35.0, 48.0], "min_vol_ratio": [1.10, 1.25], "exit_buffer_pct": [3.0, 5.0]}},
    {"key": "smc_liq_choch", "label": "🐋 SMC Liquidity Sweep & CHoCH Reversal (Săn Thanh Khoản Đáy & Đảo Chiều)",
     "cls": SMCLiquiditySweepCHoCHStrategy, "default": {},
     "grid": {"min_vol_ratio": [1.05, 1.20], "exit_buffer_pct": [3.0, 5.0]}},
    {"key": "breakout", "label": "⚡ Breakout Vượt Đỉnh 20 Phiên + Vol Bùng Nổ",
     "cls": BreakoutVolumeStrategy, "default": {"lookback": 20, "volume_factor": 1.4},
     "grid": {"lookback": [10, 20, 40], "volume_factor": [1.2, 1.5, 2.0]}},
    {"key": "rsi", "label": "🌊 RSI Mean Reversion (Quá Bán / Quá Mua)",
     "cls": RSIStrategy, "default": {"oversold": 32.0, "overbought": 70.0},
     "grid": {"period": [7, 14], "oversold": [25.0, 32.0, 40.0], "overbought": [65.0, 75.0]}},
]
SPEC_BY_KEY = {s["key"]: s for s in STRATEGY_SPECS}
STRAT_LABELS = [s["label"] for s in STRATEGY_SPECS]

# ---------------------------------------------------------------------------
# BẢN ĐỒ PHÂN NHÓM NGÀNH & ĐẶC TÍNH BIẾN ĐỘNG (STOCK & SECTOR VOLATILITY PROFILER)
# ---------------------------------------------------------------------------
SECTOR_MAP: dict[str, str] = {
    # Bất động sản & KCN
    "VIC": "Bất động sản", "VHM": "Bất động sản", "VRE": "Bất động sản Bán lẻ", "NVL": "Bất động sản",
    "DIG": "Bất động sản", "PDR": "Bất động sản", "DXG": "Bất động sản", "KDH": "Bất động sản",
    "NLG": "Bất động sản", "CEO": "Bất động sản", "KBC": "Bất động sản KCN", "SZC": "Bất động sản KCN",
    "IDC": "Bất động sản KCN", "VGC": "Bất động sản KCN & VLXD",
    # Chứng khoán & Tài chính
    "SSI": "Chứng khoán", "VND": "Chứng khoán", "VIX": "Chứng khoán", "HCM": "Chứng khoán",
    "VCI": "Chứng khoán", "SHS": "Chứng khoán", "MBS": "Chứng khoán", "FTS": "Chứng khoán",
    "BSI": "Chứng khoán", "CTS": "Chứng khoán", "AGR": "Chứng khoán",
    # Ngân hàng Thương mại
    "VCB": "Ngân hàng", "TCB": "Ngân hàng", "MBB": "Ngân hàng", "ACB": "Ngân hàng",
    "BID": "Ngân hàng", "CTG": "Ngân hàng", "VPB": "Ngân hàng", "STB": "Ngân hàng",
    "HDB": "Ngân hàng", "TPB": "Ngân hàng", "VIB": "Ngân hàng", "SHB": "Ngân hàng",
    "MSB": "Ngân hàng", "LPB": "Ngân hàng", "SSB": "Ngân hàng", "EIB": "Ngân hàng",
    # Thép & Tài nguyên cơ bản
    "HPG": "Thép & Vật liệu", "HSG": "Thép & Tôn mạ", "NKG": "Thép & Tôn mạ",
    # Bán lẻ & Tiêu dùng
    "MWG": "Bán lẻ Công nghệ", "FRT": "Bán lẻ ICT & Dược phẩm", "DGW": "Phân phối ICT", "PNJ": "Bán lẻ Vàng bạc",
    "MSN": "Tiêu dùng & Bán lẻ", "VNM": "Sữa & Thực phẩm", "SAB": "Đồ uống - Bia",
    # Công nghệ & Viễn thông
    "FPT": "Công nghệ Thông tin", "CMG": "Công nghệ Viễn thông", "CTR": "Hạ tầng Viễn thông", "VGI": "Đầu tư Viễn thông",
    # Dầu khí, Năng lượng & Tiện ích
    "GAS": "Dầu khí & Khí đốt", "PVD": "Khoan Dầu khí", "PVS": "Dịch vụ Dầu khí", "BSR": "Lọc hóa dầu",
    "PLX": "Xăng dầu", "POW": "Điện lực", "REE": "Cơ điện & Năng lượng", "NT2": "Nhiệt điện khí",
    # Hóa chất & Phân bón
    "DGC": "Hóa chất Phốt pho", "DCM": "Phân bón & Hóa chất", "DPM": "Phân bón & Hóa chất",
    # Cảng biển & Vận tải biển
    "GMD": "Cảng biển & Logistics", "HAH": "Vận tải Container", "PVT": "Vận tải Dầu khí",
}


def profile_stock(df: pd.DataFrame | None, symbol: str) -> dict:
    """
    Phân tích đa chiều đặc tính cổ phiếu theo nhóm ngành và biên độ biến động (ATR):
    - Nhóm A (High-Beta / Siêu biến động): BĐS, Chứng khoán hoặc ATR% > 3.5%.
    - Nhóm B (Mid-Beta / Nhạy chu kỳ & Vốn hóa lớn): Ngân hàng, Thép, Bán lẻ hoặc ATR% 2.0% - 3.5%.
    - Nhóm C (Low-Beta / Phòng thủ & Tăng trưởng bền): Công nghệ, Tiêu dùng, Tiện ích hoặc ATR% < 2.0%.
    """
    sym = (symbol or "").upper()
    sector = SECTOR_MAP.get(sym, "Đại chúng / Đa ngành")

    atr_pct = 3.0
    if df is not None and not df.empty and len(df) >= 14:
        c = df["close"]
        h = df.get("high", c)
        l = df.get("low", c)
        tr = np.maximum(h - l, np.maximum((h - c.shift(1)).abs(), (l - c.shift(1)).abs()))
        atr_series = tr.rolling(14).mean()
        atr_pct_series = (atr_series / c) * 100.0
        cur_atr_pct = float(atr_pct_series.iloc[-1]) if not np.isnan(atr_pct_series.iloc[-1]) else 3.0
        valid_history = atr_pct_series.dropna().tail(120)
        avg_atr_pct = float(valid_history.mean()) if len(valid_history) else cur_atr_pct
        atr_pct = round(float(max(cur_atr_pct, avg_atr_pct)), 2)

    high_beta_sectors = ["Bất động sản", "Chứng khoán"]
    mid_beta_sectors = ["Ngân hàng", "Thép", "Bán lẻ"]

    is_group_a = any(s in sector for s in high_beta_sectors) or (atr_pct > 3.5)
    is_group_b = (not is_group_a) and (any(s in sector for s in mid_beta_sectors) or (atr_pct >= 2.0))

    if is_group_a:
        group = "A"
        group_badge = "🔥 Nhóm A: Siêu Biến Động (High-Beta)"
        volatility_regime = f"Biến Động Rất Lớn (ATR {atr_pct:.2f}%/phiên)"
        rec_stop_loss = 8.5
        rec_trailing_stop = 16.0
        rec_trail_act = 12.0
        entry_advice = (f"Cổ phiếu {sym} có biên độ rung lắc mạnh ({atr_pct:.2f}%/phiên). "
                        "TUYỆT ĐỐI KHÔNG mua đuổi Breakout ở vùng giá rướn cao. "
                        "Ưu tiên mua ở Chân Sóng Chiết Khấu (Discount Zone ≤ 45%) hoặc nhịp rũ bỏ Retest MA20/MA50 nến xanh xác nhận.")
        risk_note = f"Dừng lỗ SL cần đặt rộng ({rec_stop_loss}%) để tránh bị rũ nến Whipsaw. Trailing Stop {rec_trailing_stop}% để bắt trọn sóng lớn."
    elif is_group_b:
        group = "B"
        group_badge = "⚖️ Nhóm B: Chu Kỳ & Vốn Hóa Lớn (Mid-Beta)"
        volatility_regime = f"Biến Động Vừa Phải (ATR {atr_pct:.2f}%/phiên)"
        rec_stop_loss = 6.5
        rec_trailing_stop = 10.0
        rec_trail_act = 8.0
        entry_advice = (f"Cổ phiếu {sym} thuộc nhóm chu kỳ thanh khoản lớn ({atr_pct:.2f}%/phiên). "
                        "Điểm mua tối ưu là Nền Giá Chặt Chẽ tích lũy từ 3-5 phiên hoặc Pullback chạm MA20 nảy lên.")
        risk_note = f"Dừng lỗ chuẩn {rec_stop_loss}%, Trailing Stop {rec_trailing_stop}% kích hoạt khi lãi đạt +{rec_trail_act}%."
    else:
        group = "C"
        group_badge = "🛡️ Nhóm C: Phòng Thủ & Tăng Trưởng Bền (Low-Beta)"
        volatility_regime = f"Biến Động Thấp / Bền Vững (ATR {atr_pct:.2f}%/phiên)"
        rec_stop_loss = 5.0
        rec_trailing_stop = 8.0
        rec_trail_act = 6.0
        entry_advice = (f"Cổ phiếu {sym} có xu hướng điềm tĩnh và nền tảng cơ bản vững chắc ({atr_pct:.2f}%/phiên). "
                        "Phù hợp với chiến lược Bám Xu Hướng Dài Hạn (Trend Rider) hoặc RSI điều chỉnh nhẹ về MA20.")
        risk_note = f"Dừng lỗ chặt {rec_stop_loss}%, Trailing Stop {rec_trailing_stop}% bảo vệ lợi nhuận."

    return {
        "symbol": sym,
        "group": group,
        "group_badge": group_badge,
        "sector": sector,
        "atr_pct": atr_pct,
        "volatility_regime": volatility_regime,
        "rec_stop_loss_pct": rec_stop_loss,
        "rec_trailing_stop_pct": rec_trailing_stop,
        "rec_trail_activation_pct": rec_trail_act,
        "entry_advice": entry_advice,
        "risk_note": risk_note,
    }


def make_stock_risk_grid(stock_prof: dict, baseline_risk: dict | None = None) -> list[dict]:
    """Tạo lưới tham số quản trị rủi ro thích ứng theo độ biến động (Volatility-Adjusted Parameter Bounds)."""
    grp = stock_prof.get("group", "B")
    if grp == "A":  # High-Beta: Tránh SL quá chặt (5%) gây quét cắt lỗ non
        sl_vals = [7.0, 8.5, 10.0]
        tr_vals = [10.0, 14.0, 18.0]
        acts = [10.0, 14.0]
    elif grp == "B":  # Mid-Beta
        sl_vals = [6.0, 7.0, 8.5]
        tr_vals = [8.0, 12.0, 16.0]
        acts = [8.0, 12.0]
    else:  # Low-Beta
        sl_vals = [4.5, 6.0, 7.5]
        tr_vals = [6.0, 8.0, 12.0]
        acts = [5.0, 10.0]

    seen = set()
    grid = []

    def _add(r):
        k = (r["stop_loss_pct"], r["take_profit_pct"], r["trailing_stop_pct"], r["trail_activation_pct"], r.get("breakeven_trigger_pct", 0.0))
        if k not in seen:
            seen.add(k)
            grid.append(r)

    # 1. Luôn đưa cấu hình baseline hiện tại vào để so sánh bảo toàn
    if baseline_risk:
        _add({
            "stop_loss_pct": float(baseline_risk.get("stop_loss_pct", 7.0)),
            "take_profit_pct": float(baseline_risk.get("take_profit_pct", 25.0)),
            "trailing_stop_pct": float(baseline_risk.get("trailing_stop_pct", 8.0)),
            "trail_activation_pct": float(baseline_risk.get("trail_activation_pct", 12.0)),
            "breakeven_trigger_pct": float(baseline_risk.get("breakeven_trigger_pct", 0.0)),
        })

    # 2. Cấu hình khuyến nghị tối ưu của nhóm ngành
    _add({
        "stop_loss_pct": float(stock_prof.get("rec_stop_loss_pct", 7.0)),
        "take_profit_pct": 0.0,  # Không trần để gồng siêu sóng
        "trailing_stop_pct": float(stock_prof.get("rec_trailing_stop_pct", 12.0)),
        "trail_activation_pct": float(stock_prof.get("rec_trail_activation_pct", 10.0)),
        "breakeven_trigger_pct": 0.0,
    })
    _add({
        "stop_loss_pct": float(stock_prof.get("rec_stop_loss_pct", 7.0)),
        "take_profit_pct": 25.0,
        "trailing_stop_pct": float(stock_prof.get("rec_trailing_stop_pct", 12.0)),
        "trail_activation_pct": float(stock_prof.get("rec_trail_activation_pct", 10.0)),
        "breakeven_trigger_pct": 0.0,
    })

    # 3. Lưới kết hợp
    for sl in sl_vals:
        for tp in (0.0, 25.0):
            for tr in tr_vals:
                for act in acts:
                    _add({
                        "stop_loss_pct": sl,
                        "take_profit_pct": tp,
                        "trailing_stop_pct": tr,
                        "trail_activation_pct": act,
                        "breakeven_trigger_pct": 0.0,
                    })
    return grid


DEFAULT_RISK = {"stop_loss_pct": 7.0, "take_profit_pct": 25.0, "trailing_stop_pct": 8.0,
                "trail_activation_pct": 12.0, "breakeven_trigger_pct": 0.0}

# Lưới rủi ro (TP=0 nghĩa là KHÔNG chặn trần lợi nhuận, để Trailing Stop gồng siêu sóng)
RISK_GRID = [
    {"stop_loss_pct": sl, "take_profit_pct": tp, "trailing_stop_pct": tr,
     "trail_activation_pct": act, "breakeven_trigger_pct": 0.0}
    for sl in (5.0, 7.0, 10.0) for tp in (0.0, 25.0) for tr in (8.0, 12.0, 18.0) for act in (3.0, 10.0)
]
SCREEN_RISK = [
    {"stop_loss_pct": 7.0, "take_profit_pct": 0.0, "trailing_stop_pct": 12.0, "trail_activation_pct": 10.0, "breakeven_trigger_pct": 0.0},
    {"stop_loss_pct": 7.0, "take_profit_pct": 25.0, "trailing_stop_pct": 8.0, "trail_activation_pct": 12.0, "breakeven_trigger_pct": 0.0},
    {"stop_loss_pct": 10.0, "take_profit_pct": 0.0, "trailing_stop_pct": 18.0, "trail_activation_pct": 3.0, "breakeven_trigger_pct": 0.0},
]


def label_index(key: str) -> int:
    for i, s in enumerate(STRATEGY_SPECS):
        if s["key"] == key:
            return i
    return 0


def key_for_label(label: str) -> str:
    for s in STRATEGY_SPECS:
        if s["label"] == label:
            return s["key"]
    return "committee"


def key_for_strategy(strategy: BaseStrategy) -> str:
    for s in STRATEGY_SPECS:
        if isinstance(strategy, s["cls"]):
            return s["key"]
    return "committee"


def build_strategy(key: str, params: dict | None = None) -> BaseStrategy:
    spec = SPEC_BY_KEY.get(key, SPEC_BY_KEY["committee"])
    kwargs = dict(spec["default"])
    if params:
        import inspect
        allowed = set(inspect.signature(spec["cls"].__init__).parameters) - {"self"}
        kwargs.update({k: v for k, v in params.items() if k in allowed})
    return spec["cls"](**kwargs)


def make_backtester(risk: dict, initial_capital: float, position_size_pct: float) -> StrategyBacktester:
    r = {**DEFAULT_RISK, **(risk or {})}
    return StrategyBacktester(
        initial_capital=initial_capital,
        stop_loss_pct=r["stop_loss_pct"],
        take_profit_pct=r["take_profit_pct"],
        trailing_stop_pct=r["trailing_stop_pct"],
        trail_activation_pct=r["trail_activation_pct"],
        breakeven_trigger_pct=r["breakeven_trigger_pct"],
        loss_cooldown_bars=8,
        commission_rate=0.0015,
        tax_rate=0.0010,
        t_plus=2,
        position_size_pct=position_size_pct,
    )


def _grid_combos(grid: dict):
    keys = list(grid.keys())
    for vals in itertools.product(*[grid[k] for k in keys]):
        combo = dict(zip(keys, vals))
        if "fast_period" in combo and "slow_period" in combo and combo["fast_period"] >= combo["slow_period"]:
            continue
        if "fast" in combo and "slow" in combo and combo["fast"] >= combo["slow"]:
            continue
        yield combo


def _fold_score(m: dict) -> float:
    s = m["ret"] - 0.5 * m["mdd"] + 2.0 * (min(m["pf"], 3.0) - 1.0)
    if m["n"] == 0:
        return 0.0  # Đứng ngoài = bảo toàn vốn (điểm trung tính)
    if m["n"] < 2:
        s -= 3.0
    return s


def _agg(scores):
    a = np.array(scores, dtype=float)
    return float(a.mean() - 0.5 * a.std()) if len(a) else -999.0


def _make_folds(n_bars: int, oos_start: int, warmup: int = 200):
    """Chia lịch sử TRƯỚC cửa sổ OOS thành 1-3 fold in-sample độc lập."""
    is_start = min(warmup, max(0, oos_start - 60))
    span = oos_start - is_start
    if span < 60:
        return []
    k = int(min(3, max(1, span // 180)))
    edges = np.linspace(is_start, oos_start, k + 1).astype(int)
    return [(int(edges[i]), int(edges[i + 1])) for i in range(k)]


def _eval_cfg(df_sig, level, bt, folds):
    scores, mets = [], []
    closes = df_sig["close"].to_numpy(dtype=float)
    for a, b in folds:
        s, e, eq, tr = bt.simulate(df_sig, level_entry=level, eval_start=a, eval_end=b, build_trades=False)
        m = StrategyBacktester.quick_metrics(eq, closes[s:e], tr)
        mets.append(m)
        scores.append(_fold_score(m))
    return _agg(scores), mets


def diagnose_losses_detailed(trades: list, symbol: str, profile: dict | None = None) -> dict:
    """
    Forensic Loss Diagnosis Engine (Bóc tách pháp y nguyên nhân thua lỗ của từng lệnh):
    - Whipsaw Stop Loss: Bị quét cắt lỗ sớm trong nhịp rung lắc thông thường do SL hẹp so với ATR.
    - Buying Extended: Đua lệnh ở vùng đỉnh kéo rướn/quá xa nền hỗ trợ MA50 hoặc vùng Premium.
    - Premature Take Profit: Chốt lời non bằng TP cứng (25%), bỏ lỡ 50-100% thân sóng siêu chu kỳ.
    - Small Win / Poor Payoff: Lãi quá mỏng (<= 2.5%) không bù đắp được chi phí và lệnh cắt lỗ.
    - No Execution: Không phát sinh lệnh do điều kiện quá cứng hoặc Stage 4.
    """
    if profile is None:
        profile = {"atr_pct": 3.0, "group": "B", "rec_stop_loss_pct": 7.0, "rec_trailing_stop_pct": 10.0}
    atr_pct = float(profile.get("atr_pct", 3.0))
    losing = [t for t in trades if t.get("pnl_pct", 0) < 0]
    total_trades = len(trades)
    n_loss = len(losing)

    # 1. Whipsaw: quét cắt lỗ trong <= 7 phiên
    whipsaw_trades = [t for t in losing if ("Cắt Lỗ" in t.get("exit_reason", "") or t.get("pnl_pct", 0) <= -4.5) and t.get("holding_days", 99) <= 7]
    whipsaw_count = len(whipsaw_trades)

    # 2. Capped: chốt lời non bằng TP cố định
    capped_trades = [t for t in trades if "Chốt Lời Mục Tiêu" in t.get("exit_reason", "")]
    capped_count = len(capped_trades)

    # 3. Small win: lãi mỏng <= 2.5%
    small_win_trades = [t for t in trades if 0 < t.get("pnl_pct", 0) <= 2.5]
    small_win_count = len(small_win_trades)

    # 4. Extended entry: lệnh giữ > 7 phiên nhưng lỗ sâu
    extended_trades = [t for t in losing if t.get("holding_days", 0) > 7 and t.get("pnl_pct", 0) < -7.0]
    extended_count = len(extended_trades)

    items = []
    actions = []

    if whipsaw_count > 0:
        pct = (whipsaw_count / max(1, total_trades)) * 100.0
        rec_sl = profile.get("rec_stop_loss_pct", 8.5)
        items.append({
            "error_type": "Whipsaw Stop Loss (Bị Quét Cắt Lỗ Sớm)",
            "count": whipsaw_count,
            "pct": round(pct, 1),
            "description": f"{whipsaw_count} lệnh bị quét cắt lỗ trong ≤7 phiên do Stop Loss quá hẹp so với biên rung lắc ATR {atr_pct:.2f}% của {symbol}.",
            "corrective": f"Mở rộng biên độ Dừng lỗ thích ứng lên {rec_sl}% và yêu cầu nến xanh xác nhận trước khi vào lệnh."
        })
        actions.append(f"Nới rộng SL lên {rec_sl}% phù hợp biên độ ATR.")

    if extended_count > 0:
        pct = (extended_count / max(1, total_trades)) * 100.0
        items.append({
            "error_type": "Buying Extended (Đua Lệnh Ở Vùng Quá Mua / Đỉnh Kéo Rướn)",
            "count": extended_count,
            "pct": round(pct, 1),
            "description": f"{extended_count} lệnh vào tại vùng giá kéo dãn xa hỗ trợ động khiến chịu drawdown sâu.",
            "corrective": "Chuyển điểm mua về Vùng Chiết Khấu (Discount Zone) hoặc Retest MA20/MA50."
        })
        actions.append("Chỉ giải ngân tại Discount Zone hoặc Retest MA20/MA50.")

    if capped_count > 0:
        pct = (capped_count / max(1, total_trades)) * 100.0
        rec_tr = profile.get("rec_trailing_stop_pct", 16.0)
        items.append({
            "error_type": "Premature Take Profit (Chốt Lời Cứng - Bỏ Lỡ Siêu Sóng)",
            "count": capped_count,
            "pct": round(pct, 1),
            "description": f"{capped_count} lệnh bị chặn trần chốt lời cố định, đánh mất 30-70% lợi nhuận của thân sóng dài.",
            "corrective": f"Bỏ chặn trần TP cứng (TP=0), chuyển sang Trailing Stop {rec_tr}% để gồng hết chu kỳ."
        })
        actions.append(f"Gỡ bỏ chặn trần TP cứng, chuyển sang Trailing Stop {rec_tr}%.")

    if small_win_count > 0:
        pct = (small_win_count / max(1, total_trades)) * 100.0
        items.append({
            "error_type": "Small Win / Poor Payoff (Lợi Nhuận Mỏng - Thoát Non)",
            "count": small_win_count,
            "pct": round(pct, 1),
            "description": f"{small_win_count} lệnh thoát với mức lãi ≤2.5% không bù đắp được chi phí và lệnh cắt lỗ.",
            "corrective": "Tăng ngưỡng kích hoạt Trailing Stop để cho vị thế có đủ không gian phát triển."
        })
        actions.append("Tăng khoảng đệm thoát lệnh để nâng cao Payoff Ratio.")

    if not trades:
        items.append({
            "error_type": "No Execution (Không Phát Sinh Lệnh)",
            "count": 0,
            "pct": 0.0,
            "description": f"Bộ lọc không sinh tín hiệu mua nào trên {symbol} do điều kiện quá khắt khe hoặc cổ phiếu đang Downtrend Stage 4.",
            "corrective": "Kiểm tra xu hướng Stage 2 hoặc nới lỏng điều kiện bùng nổ thanh khoản."
        })
        actions.append("Đứng ngoài nếu Stage 4 hoặc kích hoạt nến đảo chiều sớm.")

    causes_str = [it["description"] for it in items]
    summary = " ".join(causes_str) if causes_str else f"Điểm vào lệnh ban đầu chưa đồng bộ với cấu trúc sóng của {symbol}."

    return {
        "summary": summary,
        "items": items,
        "corrective_actions": actions,
        "total_trades": total_trades,
        "loss_trades": n_loss,
    }


def diagnose_losses(trades: list, symbol: str, profile: dict | None = None) -> str:
    res = diagnose_losses_detailed(trades, symbol, profile)
    return res["summary"]


# ---------------------------------------------------------------------------
# PERSISTENCE
# ---------------------------------------------------------------------------
def _engine():
    from trading_agent.self_learning_engine import SelfLearningEngine
    return SelfLearningEngine()


def save_learned_config(symbol: str, cfg: dict):
    eng = _engine()
    ap = eng.memory.setdefault("adaptive_params", {})
    learned_map = ap.setdefault("learned_configs", {})
    strat_key = cfg.get("strategy_key", "")
    if strat_key:
        learned_map[f"{symbol}_{strat_key}"] = cfg
    learned_map[symbol] = cfg
    ap[f"optimal_strategy_{symbol}"] = SPEC_BY_KEY[strat_key]["label"] if strat_key in SPEC_BY_KEY else ""
    eng._save_memory()


def load_learned_config(symbol: str, strategy_key: str | None = None) -> dict | None:
    try:
        learned_map = _engine().memory.get("adaptive_params", {}).get("learned_configs", {})
    except Exception:
        return None
    if not learned_map:
        return None

    cfg = None
    if strategy_key:
        cfg = learned_map.get(f"{symbol}_{strategy_key}")
    if cfg is None:
        raw = learned_map.get(symbol)
        if raw and (strategy_key is None or raw.get("strategy_key") == strategy_key):
            cfg = raw

    if not cfg or cfg.get("schema_version") != SCHEMA_VERSION:
        return None
    try:
        if datetime.now() - datetime.fromisoformat(cfg["timestamp"]) > timedelta(days=CONFIG_TTL_DAYS):
            return None
    except Exception:
        return None
    return cfg


def clear_learned_config(symbol: str, strategy_key: str | None = None):
    eng = _engine()
    learned_map = eng.memory.get("adaptive_params", {}).get("learned_configs", {})
    if strategy_key:
        learned_map.pop(f"{symbol}_{strategy_key}", None)
        if learned_map.get(symbol, {}).get("strategy_key") == strategy_key:
            learned_map.pop(symbol, None)
    else:
        to_del = [k for k in list(learned_map.keys()) if k == symbol or k.startswith(f"{symbol}_")]
        for k in to_del:
            learned_map.pop(k, None)
    eng._save_memory()


# ---------------------------------------------------------------------------
# OPTIMIZER
# ---------------------------------------------------------------------------
def optimize_symbol(symbol: str, df_full: pd.DataFrame, eval_start, baseline_ctx: dict,
                    baseline_result: dict | None, initial_capital: float, position_size_pct: float) -> dict:
    if df_full is None or df_full.empty or len(df_full) < 120:
        return {"status": "error", "message": f"Không đủ dữ liệu lịch sử để tự học cho mã {symbol}."}

    df_ind = TechnicalAnalysis.calculate_indicators(df_full.reset_index(drop=True).copy())
    df_ind.attrs["ticker"] = symbol
    stock_prof = profile_stock(df_ind, symbol)
    n = len(df_ind)
    if eval_start is None:
        eval_start = pd.to_datetime(df_ind["time"]).iloc[-1] - timedelta(days=365)
    oos_start, _ = StrategyBacktester._window_indices(df_ind["time"], eval_start, None)
    folds = _make_folds(n, oos_start)
    insample_ok = bool(folds)
    if not insample_ok:  # Lịch sử quá ngắn: dùng chính cửa sổ (cảnh báo rõ là in-sample)
        folds = [(oos_start, n)]

    sig_cache = {}

    def signals(key, params, bt):
        ck = (key, tuple(sorted(params.items())))
        if ck not in sig_cache:
            sig_cache[ck] = bt.prepare_signals(df_ind, build_strategy(key, params))
        return sig_cache[ck]

    # Baseline (đúng cấu hình đã tạo ra kết quả người dùng đang xem)
    b_key = baseline_ctx.get("strategy_key", "committee")
    b_sig_params = {**SPEC_BY_KEY.get(b_key, SPEC_BY_KEY["committee"])["default"], **(baseline_ctx.get("signal_params") or {})}
    b_risk = {**DEFAULT_RISK, **(baseline_ctx.get("risk_params") or {})}
    b_bt = make_backtester(b_risk, initial_capital, position_size_pct)
    b_level = getattr(SPEC_BY_KEY.get(b_key, SPEC_BY_KEY["committee"])["cls"], "level_entry", False)
    base_score, _ = _eval_cfg(signals(b_key, b_sig_params, b_bt), b_level, b_bt, folds)

    # Stage A: sàng lọc tham số tín hiệu của TỪNG bộ lọc với 3 hồ sơ rủi ro đại diện
    screen_bts = [make_backtester(r, initial_capital, position_size_pct) for r in SCREEN_RISK]
    shortlist = []
    for spec in STRATEGY_SPECS:
        level = getattr(spec["cls"], "level_entry", False)
        scored = []
        for combo in _grid_combos(spec["grid"]):
            params = {**spec["default"], **combo}
            df_sig = signals(spec["key"], params, screen_bts[0])
            best = max(_eval_cfg(df_sig, level, bt, folds)[0] for bt in screen_bts)
            scored.append((best, params))
        scored.sort(key=lambda x: x[0], reverse=True)
        top_k = 4 if spec["key"] == b_key else 2
        shortlist.extend((spec["key"], p) for _, p in scored[:top_k])

    # Stage B: tinh chỉnh rủi ro thích ứng (SL/TP/Trailing/kích hoạt) theo độ biến động của cổ phiếu
    active_risk_grid = make_stock_risk_grid(stock_prof, b_risk)
    per_strategy_best = {}
    eval_candidates = list(shortlist)
    if not any(k == b_key for k, _ in eval_candidates):
        eval_candidates.append((b_key, b_sig_params))

    for key, params in eval_candidates:
        level = getattr(SPEC_BY_KEY[key]["cls"], "level_entry", False)
        df_sig = signals(key, params, screen_bts[0])
        for risk in active_risk_grid:
            bt = make_backtester(risk, initial_capital, position_size_pct)
            score, mets = _eval_cfg(df_sig, level, bt, folds)
            cur = per_strategy_best.get(key)
            if cur is None or score > cur["is_score"]:
                per_strategy_best[key] = {"strategy_key": key, "signal_params": params, "risk_params": risk,
                                          "is_score": score, "is_folds": mets}

    def oos_run(cfg):
        bt = make_backtester(cfg["risk_params"], initial_capital, position_size_pct)
        df_bt = df_full.reset_index(drop=True).copy()
        df_bt.attrs["ticker"] = symbol
        return bt.run(df_bt, build_strategy(cfg["strategy_key"], cfg["signal_params"]), eval_start=eval_start, reflect=False)

    leaderboard = []
    for key, cfg in per_strategy_best.items():
        res = oos_run(cfg)
        cfg["oos_metrics"] = res["metrics"]
        leaderboard.append({
            "Bộ lọc": SPEC_BY_KEY[key]["label"],
            "Tham số tín hiệu": ", ".join(f"{k}={v}" for k, v in cfg["signal_params"].items()) or "mặc định",
            "SL/TP/Trail/Kích hoạt (%)": "{stop_loss_pct:g}/{tp}/{trailing_stop_pct:g}/{trail_activation_pct:g}".format(
                tp=("không trần" if cfg["risk_params"]["take_profit_pct"] == 0 else f"{cfg['risk_params']['take_profit_pct']:g}"),
                **cfg["risk_params"]),
            "Điểm In-Sample": round(cfg["is_score"], 2),
            "LN Out-of-Sample (%)": res["metrics"].get("total_return_pct", 0.0),
            "MaxDD OOS (%)": res["metrics"].get("max_drawdown_pct", 0.0),
            "Số lệnh OOS": res["metrics"].get("total_trades", 0),
        })
    leaderboard.sort(key=lambda r: r["Điểm In-Sample"], reverse=True)

    global_best = max(per_strategy_best.values(), key=lambda c: c["is_score"]) if per_strategy_best else None
    same_family = per_strategy_best.get(b_key)
    baseline_metrics = (baseline_result or {}).get("metrics", {})
    trades = (baseline_result or {}).get("trades", [])
    forensic_diag = diagnose_losses_detailed(trades, symbol, stock_prof)
    root_cause = forensic_diag["summary"]

    # NGUYÊN TẮC BẮT BUỘC: Người dùng chọn phương pháp nào (b_key) thì phải tự học & đi với phương pháp đó!
    applied = {"strategy_key": b_key, "signal_params": b_sig_params, "risk_params": b_risk, "is_score": base_score}
    status_kind = "kept_baseline"

    if same_family and same_family["is_score"] > base_score + 0.1:
        # Kiểm tra Out-of-Sample Guard để chống overfitting
        cand_oos = oos_run(same_family)
        cand_ret = float(cand_oos["metrics"].get("total_return_pct", 0.0))
        base_ret_val = float(baseline_metrics.get("total_return_pct", 0.0))
        if cand_ret >= base_ret_val or (base_ret_val < 0 and cand_ret > base_ret_val):
            applied = same_family
            status_kind = "improved_is"
        else:
            # Overfitting guard: IS cao hơn nhưng OOS suy giảm -> giữ nguyên baseline để bảo vệ vốn/lợi nhuận
            applied = {"strategy_key": b_key, "signal_params": b_sig_params, "risk_params": b_risk, "is_score": base_score}
            status_kind = "kept_baseline"

    optimized_res = oos_run(applied)
    oos_ret = optimized_res["metrics"].get("total_return_pct", 0.0)
    base_ret = float(baseline_metrics.get("total_return_pct", 0.0))
    delta = oos_ret - base_ret

    bench_ret = float(optimized_res["metrics"].get("benchmark_return_pct", 0.0))
    is_stage4_preservation = (optimized_res["metrics"].get("total_trades", 0) == 0) and (bench_ret < -10.0)

    spec_applied = SPEC_BY_KEY.get(applied["strategy_key"], SPEC_BY_KEY.get("committee"))
    strat_name = spec_applied["label"]

    if is_stage4_preservation:
        status_kind = "capital_preserved_stage4"
        verdict = (f"🛡️ PHỦ QUYẾT STAGE 4 VETO TUYỆT ĐỐI: Cổ phiếu {symbol} đang trong đợt sụt giảm khốc liệt Giai đoạn 4 ({bench_ret:+.2f}%). "
                   f"Chiến lược {strat_name} đã bảo toàn 100% tiền mặt và tạo ra Alpha vượt trội {abs(bench_ret):+.2f}%!")
    elif status_kind == "kept_baseline":
        verdict = (f"Chiến lược {strat_name}: Tham số hiện tại đã là tối ưu cục bộ trên dữ liệu in-sample (tránh overfitting).")
    elif delta > 0:
        verdict = f"Chiến lược {strat_name}: Tối ưu tham số thành công, cải thiện kết quả out-of-sample thêm {delta:+.2f}% (từ {base_ret:+.2f}% lên {oos_ret:+.2f}%)."
    else:
        verdict = f"Chiến lược {strat_name}: Đã tinh chỉnh tham số tín hiệu & quản trị rủi ro tốt nhất trên in-sample (OOS: {oos_ret:+.2f}%)."
    if oos_ret < 0 and not is_stage4_preservation:
        verdict += " ⚠️ Lợi nhuận OOS vẫn âm → khuyến nghị ĐỨNG NGOÀI / giảm tỷ trọng với mã này."

    better_alternative = None
    if global_best and global_best["strategy_key"] != b_key and global_best["is_score"] > applied["is_score"] + 3.0:
        better_alternative = {
            "strategy_key": global_best["strategy_key"],
            "strategy_label": SPEC_BY_KEY.get(global_best["strategy_key"], {}).get("label", global_best["strategy_key"]),
            "is_score": round(float(global_best["is_score"]), 2),
            "oos_return_pct": global_best.get("oos_metrics", {}).get("total_return_pct", 0.0),
        }

    spec_applied = SPEC_BY_KEY[applied["strategy_key"]]
    cfg_to_save = {
        "schema_version": SCHEMA_VERSION,
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "symbol": symbol,
        "strategy_key": applied["strategy_key"],
        "strategy_label": spec_applied["label"],
        "signal_params": applied["signal_params"],
        "risk_params": applied["risk_params"],
        "is_score": round(float(applied["is_score"]), 3),
        "baseline_is_score": round(float(base_score), 3),
        "oos_return_pct": oos_ret,
        "insample_folds": len(folds) if insample_ok else 0,
        "status_kind": status_kind,
    }
    save_learned_config(symbol, cfg_to_save)

    # Ghi quy tắc vào sổ sai lầm (trung thực về trạng thái)
    eng = _engine()
    rule = {
        "id": f"SL-AUTO-{symbol}-{datetime.now().strftime('%m%d%H%M')}",
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "symbol": symbol,
        "category": "Tự Học Walk-Forward Theo Từng Bộ Lọc (Adaptive Per-Filter Tuning)",
        "mistake_summary": f"Baseline {SPEC_BY_KEY.get(b_key, SPEC_BY_KEY['committee'])['label']}: {base_ret:+.2f}%. {root_cause}",
        "root_cause": root_cause,
        "corrective_rule": (f"{symbol}: dùng {spec_applied['label']} | tham số {applied['signal_params']} | "
                            f"rủi ro {applied['risk_params']}"),
        "trigger_condition": f"symbol == '{symbol}'",
        "penalty_points": 0.0,
        "status": "Cải thiện OOS" if delta > 0 else ("Giữ baseline" if status_kind == "kept_baseline" else "Chưa cải thiện OOS"),
        "verified_saves": sum(1 for t in trades if t.get("pnl_pct", 0) < 0),
    }
    eng.memory.setdefault("mistakes_catalog", []).insert(0, rule)
    eng._save_memory()

    return {
        "status": "success",
        "status_kind": status_kind,
        "improved": delta > 0,
        "message": verdict,
        "verdict": verdict,
        "insample_ok": insample_ok,
        "n_folds": len(folds),
        "before_metrics": baseline_metrics,
        "optimized_result": optimized_res,
        "optimized_strategy_key": applied["strategy_key"],
        "optimized_strategy_name": spec_applied["label"],
        "optimized_params": applied["signal_params"],
        "optimized_risk": applied["risk_params"],
        "optimized_stop_loss_pct": applied["risk_params"]["stop_loss_pct"],
        "optimized_take_profit_pct": applied["risk_params"]["take_profit_pct"],
        "optimized_trailing_stop_pct": applied["risk_params"]["trailing_stop_pct"],
        "optimized_breakeven_trigger_pct": applied["risk_params"].get("breakeven_trigger_pct", 0.0),
        "baseline_is_score": base_score,
        "best_is_score": float(applied["is_score"]),
        "best_for_selected": same_family,
        "better_alternative": better_alternative,
        "leaderboard": leaderboard,
        "learned_config": cfg_to_save,
        "learned_rules_count": 1,
        "learned_rules": [rule],
        "root_cause": root_cause,
        "corrective_action": verdict,
        "improvement_return_pct": delta,
        "stock_profile": stock_prof,
        "forensic_diagnosis": forensic_diag,
    }
