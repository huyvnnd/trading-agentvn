"""
Autonomous 24/7 Quantitative Hedge Fund Engine (Quỹ Đầu Tư Tự Động Hóa Hoàn Toàn 24/7).

Chức năng cốt lõi:
1. Vận hành 24/7 (Background Daemon + Chạy chu kỳ tức thì):
   - Quét toàn bộ vũ trụ cổ phiếu thanh khoản (67+ mã) kết hợp CVD, Footprint (FP),
     Dynamic Volume Profile (VP), Open Interest (OI VN30F1M), SMC & Minervini SEPA/Weinstein Stage 2.
2. Tự động Đánh giá & Tái cơ cấu Danh mục (Auto-Prune & Auto-Add):
   - LOẠI BỎ (Auto-Sell) cổ phiếu vi phạm cắt lỗ (-5.5%), gãy MA50/Stage 4, hoặc Cá mập phân phối (CVD Bearish + dưới POC).
   - BỔ SUNG (Auto-Buy) cổ phiếu dẫn dắt Top Alpha (Stage 2 + CVD dương + Footprint Imbalance + trên POC) theo lô chẵn 100 CP.
   - Bảo vệ vốn theo Chế độ Thị trường (Market Regime + OI VN30F1M Cash Shield).
3. Tự học & Rút kinh nghiệm liên tục (Continuous Reflection Loop):
   - Tự động ghi nhận bài học thắng/thua vào `data/autonomous_fund_state.json` và `data/reflection_memory.json`.
4. Kiểm thử Xoay Vòng Danh Mục Đa Cổ Phiếu (Multi-Stock Rotation Backtest):
   - Chứng minh hiệu quả thực tế của mô hình Quỹ (loại mã yếu, giữ tiền khi thị trường xấu, xoay vòng vào siêu cổ phiếu dẫn dắt).
"""

from __future__ import annotations

import gc
import json
import os
import threading
import time
from datetime import datetime
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd

from trading_agent.data_engine import DataEngine, SECTOR_MAP
from trading_agent.order_flow_engine import OrderFlowEngine
from trading_agent.portfolio import PortfolioManager
from trading_agent.quant_engine import QuantEngine, canonical_weinstein_stage
from trading_agent.risk_kernel import RiskKernel, TradeIntent
from trading_agent.technical_analysis import TechnicalAnalysis
from trading_agent.vsa_smc_screener import INSTITUTIONAL_LIQUID_UNIVERSE


class AutonomousHedgeFund:
    _daemon_thread: Optional[threading.Thread] = None
    _daemon_stop_event = threading.Event()
    _daemon_running = False

    def __init__(
        self,
        data_engine: Optional[DataEngine] = None,
        portfolio: Optional[PortfolioManager] = None,
        state_file: Optional[str] = None,
        risk_kernel: Optional[RiskKernel] = None,
        auto_execute: bool = False,
        df_vnindex: Optional[pd.DataFrame] = None,
    ):
        self.de = data_engine or DataEngine()
        self.risk_kernel = risk_kernel or RiskKernel()
        # Phase 1 single-gate: propose-only by default; execution only on a signed ticket.
        self.auto_execute = bool(auto_execute)
        self._df_vnindex = df_vnindex
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        self.portfolio = portfolio or PortfolioManager(
            data_file=os.path.join(base_dir, "data", "autonomous_portfolio.json"),
            initial_cash=1_000_000_000.0,  # Quỹ tự động chuẩn 1 tỷ VNĐ
        )
        self.state_file = state_file or os.path.join(base_dir, "data", "autonomous_fund_state.json")
        self.state = self._load_state()

    def _load_state(self) -> dict:
        if os.path.exists(self.state_file):
            try:
                with open(self.state_file, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                pass
        return {
            "last_cycle_time": None,
            "cycles_completed": 0,
            "current_regime": "NEUTRAL",
            "target_equity_pct": 60,
            "oi_regime": {},
            "top_candidates": [],
            "cycle_logs": [],
            "lessons_learned": [],
            "last_rotation_backtest": None,
        }

    def _save_state(self):
        try:
            os.makedirs(os.path.dirname(self.state_file), exist_ok=True)
            with open(self.state_file, "w", encoding="utf-8") as f:
                json.dump(self.state, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    @staticmethod
    def score_stock_alpha(df: pd.DataFrame, df_vni: Optional[pd.DataFrame] = None) -> dict:
        """
        Chấm điểm Alpha Đa Yếu Tố (0-100) cho 1 cổ phiếu:
        Kết hợp Stan Weinstein Stage + Mark Minervini Trend + CVD + Footprint + Dynamic VP + SMC.
        """
        if df is None or df.empty or len(df) < 50:
            return {"eligible": False, "score": 0.0, "stage": 4, "reason": "Thiếu dữ liệu"}

        ind = TechnicalAnalysis.calculate_indicators(df)
        last = ind.iloc[-1]
        close = float(last["close"])
        sma20 = float(last.get("sma_20", close))
        sma50 = float(last.get("sma_50", close))
        sma200 = float(last.get("sma_200", sma50))
        rsi = float(last.get("rsi", 50.0))
        vol_r = float(last.get("vol_ratio", 1.0))

        # 1. Weinstein Stage (canonical, mirrors StockScreener)
        _prev_close = float(ind["close"].iloc[-2]) if len(ind) >= 2 else close
        _d_rsi = rsi - float(ind["rsi"].iloc[-2]) if len(ind) >= 2 and "rsi" in ind else 0.0
        stage = canonical_weinstein_stage(close, sma50, sma200, sma20=sma20, prev_close=_prev_close, d_rsi=_d_rsi)
        is_stage4 = stage == 4
        is_stage2 = stage == 2

        # 2. RS vs VN-Index (60 phiên)
        rs_60 = 0.0
        if len(ind) >= 60:
            ret_60 = (close / float(ind["close"].iloc[-60]) - 1.0) * 100.0
            vni_ret_60 = 0.0
            if df_vni is not None and len(df_vni) >= 60:
                vni_ret_60 = (float(df_vni["close"].iloc[-1]) / float(df_vni["close"].iloc[-60]) - 1.0) * 100.0
            rs_60 = ret_60 - vni_ret_60

        # 3. Order Flow (CVD + Footprint + Dynamic VP)
        cvd_up = bool(last.get("cvd_uptrend", False))
        cvd_div = bool(last.get("cvd_bull_div", False))
        cvd_bear = bool(last.get("cvd_bear_div", False))
        fp_delta = float(last.get("fp_delta_pct", 0.0))
        fp_buy = bool(last.get("fp_buy_imbalance", False))
        fp_abs = bool(last.get("fp_absorption_bull", False))
        vp_poc = float(last.get("vp_poc", sma20))
        vp_slope = float(last.get("vp_poc_slope", 0.0))

        # 4. SMC Signals
        smc_ok = bool(
            last.get("smc_ob_retest_buy", False)
            or last.get("smc_fvg_retest_buy", False)
            or last.get("smc_choch_bull", False)
            or last.get("smc_bos_bull", False)
        )

        score = 0.0
        reasons = []
        if is_stage2:
            score += 30.0
            reasons.append("Stage 2 Uptrend")
        elif stage == 1:
            score += 10.0

        if rs_60 > 5.0:
            score += min(20.0, rs_60 * 0.8)
            reasons.append(f"RS+{rs_60:.1f}%")

        if cvd_up or cvd_div:
            score += 15.0
            reasons.append("CVD Tích Lũy" if cvd_up else "CVD Phân Kỳ Dương")

        if fp_buy or fp_abs or fp_delta >= 20.0:
            score += 12.0
            reasons.append(f"Footprint +{fp_delta:.0f}%")

        if close >= vp_poc * 0.995 and vp_slope >= 0:
            score += 13.0
            reasons.append("Trên POC & POC Dốc Lên")

        if smc_ok:
            score += 10.0
            reasons.append("SMC Smart Money")

        if rsi > 78.0:
            score -= 10.0
        if cvd_bear:
            score -= 15.0

        # Canonical Minervini SEPA + RS (same evaluator as CIO/TechnicalStructure).
        try:
            _vni = df_vni
            _rs_info = QuantEngine.compute_rs_rating(df, _vni)
            _rs_rating = int(_rs_info.get("rs_rating", 50))
            _sepa = QuantEngine.evaluate_minervini_sepa_and_vcp(df, rs_rating=_rs_rating)
            _sepa_score = int(_sepa.get("sepa_score", 0))
        except Exception:
            _rs_rating, _sepa_score = 0, 0

        eligible = is_stage2 and _sepa_score >= 5 and _rs_rating >= 65 and (not cvd_bear) and score >= 55.0
        should_prune = is_stage4 or (close < sma50 * 0.97) or (cvd_bear and close < vp_poc)

        return {
            "eligible": eligible,
            "should_prune": should_prune,
            "score": round(float(np.clip(score, 0.0, 100.0)), 1),
            "stage": stage,
            "close": close,
            "sma50": sma50,
            "vp_poc": vp_poc,
            "fp_delta_pct": fp_delta,
            "cvd_uptrend": cvd_up,
            "rs_60": round(rs_60, 2),
            "rs_rating": _rs_rating,
            "sepa_score": _sepa_score,
            "vol_ratio": round(vol_r, 2),
            "reasons": reasons,
        }

    def _portfolio_state_for_kernel(self, eval_map: dict) -> dict:
        holdings = []
        for sym, pos in self.portfolio.holdings.items():
            px = float(eval_map.get(sym, {}).get("close", pos.get("avg_price", 0.0)) or pos.get("avg_price", 0.0))
            qty = int(pos.get("quantity", 0))
            holdings.append({
                "symbol": sym, "quantity": qty, "trade_quantity": qty,
                "total_quantity": qty, "market_value": qty * px,
            })
        nav = float(self.portfolio.cash) + sum(h["market_value"] for h in holdings)
        return {"total_asset": nav, "buying_power_pp0": float(self.portfolio.cash), "cash_balance": float(self.portfolio.cash), "holdings": holdings}

    def _audit_intent(self, intent: TradeIntent, eval_map: dict, ref_price: float):
        market_state = {
            "ref_price": float(ref_price),
            "exchange": "HOSE",
            "session_info": {"is_open": True, "available_order_types": ["LO", "MP", "ATO", "ATC"], "session": "PAPER"},
            "corporate_rights": [],
        }
        return self.risk_kernel.audit_trade_intent(intent, self._portfolio_state_for_kernel(eval_map), market_state)

    def assess_market_regime(self) -> dict:
        """Đánh giá Chế độ Thị trường (VN-Index + OI VN30F1M) để quyết định tỷ lệ Cổ phiếu / Tiền mặt."""
        df_vni = self.de.get_history("VNINDEX", days=260)
        oi_info = OrderFlowEngine.get_live_oi_regime(self.de)

        vni_above_ma20 = True
        vni_above_ma50 = True
        if df_vni is not None and len(df_vni) >= 50:
            c = df_vni["close"].astype(float)
            curr = float(c.iloc[-1])
            ma20 = float(c.tail(20).mean())
            ma50 = float(c.tail(50).mean())
            vni_above_ma20 = curr >= ma20
            vni_above_ma50 = curr >= ma50

        oi_score = int(oi_info.get("oi_score", 0))
        if vni_above_ma50 and vni_above_ma20 and oi_score >= 0:
            regime = "RISK-ON (TẤN CÔNG)"
            target_equity = 90
        elif vni_above_ma50 or (vni_above_ma20 and oi_score >= 0):
            regime = "NEUTRAL (CHỌN LỌC)"
            target_equity = 60
        else:
            regime = "RISK-OFF (PHÒNG THỦ TIỀN MẶT)"
            target_equity = 20

        return {
            "regime": regime,
            "target_equity_pct": target_equity,
            "oi_regime": oi_info,
            "vni_above_ma20": vni_above_ma20,
            "vni_above_ma50": vni_above_ma50,
        }

    def run_autonomous_cycle(self, max_positions: int = 5) -> dict:
        """
        Thực thi 1 chu kỳ vận hành Quỹ Tự Động 24/7:
        1. Đánh giá Vĩ mô & OI VN30F1M.
        2. Đánh giá các vị thế đang nắm giữ -> Tự động LOẠI (Bán) mã yếu/vi phạm & rút bài học.
        3. Quét toàn bộ vũ trụ -> Tự động THÊM (Mua) mã Top Alpha (CVD + FP + VP + Stage 2).
        4. Lưu trạng thái & giải phóng bộ nhớ (Anti-OOM).
        """
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        regime_info = self.assess_market_regime()
        target_equity_pct = regime_info["target_equity_pct"]

        df_vni = self.de.get_history("VNINDEX", days=260)
        symbols = list(dict.fromkeys(INSTITUTIONAL_LIQUID_UNIVERSE + list(self.portfolio.holdings.keys())))
        self.de.prefetch_universe_parallel(symbols, days=260)
        pb = self.de.get_batch_price_board(symbols)

        actions_taken = []
        new_lessons = []
        candidates = []

        # 1. Đánh giá toàn bộ vũ trụ + vị thế đang nắm giữ
        eval_map: Dict[str, dict] = {}
        for sym in symbols:
            df = self.de.get_history(sym, days=260)
            if df is None or df.empty or len(df) < 50:
                continue
            ev = self.score_stock_alpha(df, df_vni=df_vni)
            live_px = float(pb.get(sym, {}).get("price", 0.0))
            if live_px > 0:
                ev["close"] = live_px
            ev["symbol"] = sym
            ev["sector"] = SECTOR_MAP.get(sym, "Khác")
            eval_map[sym] = ev
            if ev["eligible"]:
                candidates.append(ev)

        candidates.sort(key=lambda x: (x["score"], x["rs_60"]), reverse=True)

        # 2. AUTO-PRUNE: Loại bỏ cổ phiếu yếu / chạm cắt lỗ / gãy cấu trúc
        for sym, pos in list(self.portfolio.holdings.items()):
            qty = int(pos.get("quantity", 0))
            avg_px = float(pos.get("avg_price", 0.0))
            if qty <= 0:
                continue
            ev = eval_map.get(sym)
            curr_px = ev["close"] if ev else avg_px
            pnl_pct = ((curr_px - avg_px) / avg_px * 100.0) if avg_px > 0 else 0.0

            prune_reason = None
            if pnl_pct <= -5.5:
                prune_reason = f"Chạm kỷ luật cắt lỗ tổ chức ({pnl_pct:+.2f}% <= -5.5%)"
            elif ev and ev["should_prune"]:
                prune_reason = f"Suy yếu cấu trúc Stage {ev['stage']} / Dưới MA50 / Cá mập phân phối"
            elif pnl_pct >= 16.0:
                prune_reason = f"Đạt mục tiêu chốt lời tổ chức ({pnl_pct:+.2f}% >= +16%)"

            if prune_reason:
                _intent = TradeIntent(symbol=sym, side="SELL", quantity=qty, price=float(curr_px), market_stage=int(ev.get("stage", 4)) if ev else 4, rs_rating=int(ev.get("rs_rating", 0)) if ev else 0, sepa_score=int(ev.get("sepa_score", 0)) if ev else 0, reason=prune_reason, order_type="LO")
                _ticket = self._audit_intent(_intent, eval_map, curr_px)
                proposed = {"side": "SELL", "symbol": sym, "quantity": qty, "price": float(curr_px), "reason": prune_reason, "ticket_status": _ticket.status, "rejection_reasons": list(_ticket.rejection_reasons)}
                self.state.setdefault("proposed_intents", []).insert(0, proposed)
                actions_taken.append(f"📩 PROPOSED-SELL {sym} ({qty:,} CP @ {curr_px:,.0f}đ | Ticket {_ticket.status}): {prune_reason}")
                sell_res = self.portfolio.sell(sym, qty, curr_px) if (self.auto_execute and _ticket.approved) else {"success": False}
                if sell_res.get("success"):
                    actions_taken.append(f"🔴 AUTO-SELL {sym} ({qty:,} CP @ {curr_px:,.0f}đ): {prune_reason}")
                    lesson = {
                        "time": now_str,
                        "symbol": sym,
                        "pnl_pct": round(pnl_pct, 2),
                        "lesson": (
                            f"[{sym}] Kết thúc lệnh ({pnl_pct:+.2f}%): {prune_reason}. "
                            + ("Ghi nhận kỷ luật giữ lãi tốt." if pnl_pct > 0 else "Tránh mua lại khi chưa có CVD tích lũy & Stage 2.")
                        ),
                    }
                    new_lessons.append(lesson)

        # 3. AUTO-ADD: Bổ sung cổ phiếu Top Alpha đạt chuẩn (tuân thủ Target Equity %)
        total_nav = self.portfolio.cash + sum(
            pos["quantity"] * eval_map.get(s, {}).get("close", pos["avg_price"])
            for s, pos in self.portfolio.holdings.items()
        )
        max_equity_vnd = total_nav * (target_equity_pct / 100.0)
        curr_equity_vnd = total_nav - self.portfolio.cash
        avail_for_stocks = min(self.portfolio.cash, max(0.0, max_equity_vnd - curr_equity_vnd))
        per_slot_budget = total_nav * min(0.25, (target_equity_pct / 100.0) / max(1, max_positions))

        open_slots = max(0, max_positions - len(self.portfolio.holdings))
        for cand in candidates:
            if open_slots <= 0 or avail_for_stocks < cand["close"] * 100:
                break
            sym = cand["symbol"]
            if sym in self.portfolio.holdings:
                continue
            px = cand["close"]
            budget = min(avail_for_stocks, per_slot_budget)
            shares = int(budget // (px * 1.0015 * 100)) * 100
            if shares >= 100:
                _intent = TradeIntent(symbol=sym, side="BUY", quantity=int(shares), price=float(px), market_stage=int(cand.get("stage", 1)), rs_rating=int(cand.get("rs_rating", 0)), sepa_score=int(cand.get("sepa_score", 0)), reason="Autonomous alpha candidate", order_type="LO")
                _ticket = self._audit_intent(_intent, eval_map, px)
                proposed = {"side": "BUY", "symbol": sym, "quantity": int(shares), "price": float(px), "reason": "Autonomous alpha candidate", "ticket_status": _ticket.status, "rejection_reasons": list(_ticket.rejection_reasons)}
                self.state.setdefault("proposed_intents", []).insert(0, proposed)
                actions_taken.append(f"📩 PROPOSED-BUY {sym} ({shares:,} CP @ {px:,.0f}đ | Ticket {_ticket.status} | Alpha {cand['score']}/100)")
                buy_res = self.portfolio.buy(sym, shares, px) if (self.auto_execute and _ticket.approved) else {"success": False}
                if buy_res.get("success"):
                    avail_for_stocks -= shares * px * 1.0015
                    open_slots -= 1
                    actions_taken.append(
                        f"🟢 AUTO-BUY {sym} ({shares:,} CP @ {px:,.0f}đ | Alpha {cand['score']}/100): {', '.join(cand['reasons'][:3])}"
                    )

        # 4. Cập nhật trạng thái & tự học
        self.state["last_cycle_time"] = now_str
        self.state["cycles_completed"] = int(self.state.get("cycles_completed", 0)) + 1
        self.state["current_regime"] = regime_info["regime"]
        self.state["target_equity_pct"] = target_equity_pct
        self.state["oi_regime"] = regime_info["oi_regime"]
        self.state["top_candidates"] = candidates[:10]
        if actions_taken:
            self.state["cycle_logs"] = (
                [{"time": now_str, "regime": regime_info["regime"], "actions": actions_taken}]
                + self.state.get("cycle_logs", [])
            )[:50]
        if new_lessons:
            self.state["lessons_learned"] = (new_lessons + self.state.get("lessons_learned", []))[:50]

        if "proposed_intents" in self.state:
            self.state["proposed_intents"] = self.state["proposed_intents"][:200]
        self._save_state()
        gc.collect()

        return {
            "time": now_str,
            "regime": regime_info,
            "auto_execute": self.auto_execute,
            "proposed_intents": self.state.get("proposed_intents", [])[:20],
            "actions_taken": actions_taken,
            "top_candidates": candidates[:10],
            "lessons_learned": new_lessons,
            "total_nav": round(total_nav, 0),
            "cash": round(self.portfolio.cash, 0),
            "holdings_count": len(self.portfolio.holdings),
        }

    def run_portfolio_rotation_backtest(
        self,
        symbols: Optional[List[str]] = None,
        days: int = 252,
        max_positions: int = 4,
        rebalance_every: int = 5,
        initial_capital: float = 1_000_000_000.0,
    ) -> dict:
        """
        Kiểm thử Backtest Mô Hình Quỹ Xoay Vòng Đa Cổ Phiếu (Multi-Stock Portfolio Rotation):
        - So sánh trực tiếp với việc All-In 1 mã cố định.
        - Định kỳ mỗi `rebalance_every` phiên: đánh giá danh mục, cắt mã yếu/chạm SL (-5.5%),
          xoay vốn sang các siêu cổ phiếu dẫn dắt Top Alpha (Stage 2 + CVD + FP + VP + RS),
          và tự động phòng thủ tiền mặt khi VN-Index dưới SMA50.
        """
        uni = symbols or [
            "FPT", "VIC", "FRT", "HPG", "TCB", "MBB", "ACB", "SSI", "VCI",
            "MWG", "DGC", "GMD", "HAH", "PVD", "BSR", "CTR", "VHM", "KBC", "STB", "VPB"
        ]
        df_vni = self.de.get_history("VNINDEX", days=days + 120)
        if df_vni is None or df_vni.empty:
            return {"status": "error", "message": "Không có dữ liệu VNINDEX"}

        # Chuẩn bị bảng chỉ báo cho toàn bộ vũ trụ
        ind_map: Dict[str, pd.DataFrame] = {}
        for sym in uni:
            df = self.de.get_history(sym, days=days + 120)
            if df is not None and len(df) >= 100:
                ind_df = TechnicalAnalysis.calculate_indicators(df)
                ind_df["time_str"] = pd.to_datetime(ind_df["time"]).dt.strftime("%Y-%m-%d")
                ind_map[sym] = ind_df.set_index("time_str")

        vni_df = df_vni.copy()
        vni_df["time_str"] = pd.to_datetime(vni_df["time"]).dt.strftime("%Y-%m-%d")
        vni_df["vni_sma20"] = vni_df["close"].rolling(20, min_periods=10).mean()
        vni_df["vni_sma50"] = vni_df["close"].rolling(50, min_periods=20).mean()
        vni_df = vni_df.tail(days).reset_index(drop=True)
        dates = vni_df["time_str"].tolist()

        cash = float(initial_capital)
        holdings: Dict[str, dict] = {}  # sym -> {qty, avg_px, peak_px, entry_idx}
        last_sold_idx: Dict[str, int] = {}
        equity_curve = []
        trades = []
        comm, tax = 0.0015, 0.0010

        for idx, dt in enumerate(dates):
            vni_close = float(vni_df["close"].iloc[idx])
            vni_ma20 = float(vni_df["vni_sma20"].iloc[idx]) if pd.notna(vni_df["vni_sma20"].iloc[idx]) else vni_close
            vni_ma50 = float(vni_df["vni_sma50"].iloc[idx]) if pd.notna(vni_df["vni_sma50"].iloc[idx]) else vni_close
            mkt_risk_on = (vni_close >= vni_ma20) and (vni_close >= vni_ma50) and (vni_ma20 >= vni_ma50 * 0.995)

            # 1. Cập nhật giá & kiểm tra cắt lỗ / trailing stop hàng ngày (tuân thủ T+2.5)
            for sym in list(holdings.keys()):
                if sym not in ind_map or dt not in ind_map[sym].index:
                    continue
                row = ind_map[sym].loc[dt]
                px = float(row["close"])
                holdings[sym]["peak_px"] = max(holdings[sym]["peak_px"], px)
                if idx - holdings[sym]["entry_idx"] < 2:
                    continue

                avg_px = holdings[sym]["avg_px"]
                peak_px = holdings[sym]["peak_px"]
                pnl_pct = (px - avg_px) / avg_px * 100.0
                draw_from_peak = (px - peak_px) / peak_px * 100.0

                sma50 = float(row.get("sma_50", px))
                reason = None
                if pnl_pct <= -6.0:
                    reason = "Stop-Loss (-6.0%)"
                elif pnl_pct >= 8.0 and draw_from_peak <= -4.5:
                    reason = "Trailing Stop Khóa Lãi"
                elif px < sma50 * 0.96:
                    reason = "Gãy MA50"

                if reason:
                    qty = holdings[sym]["qty"]
                    net = qty * px * (1 - comm - tax)
                    cash += net
                    trades.append({"date": dt, "symbol": sym, "action": "SELL", "price": px, "pnl_pct": round(pnl_pct, 2), "reason": reason})
                    del holdings[sym]
                    last_sold_idx[sym] = idx

            # 2. Định kỳ mỗi `rebalance_every` phiên: Quản trị chế độ & Xoay vòng danh mục
            if idx % rebalance_every == 0:
                if not mkt_risk_on:
                    # RISK-OFF: Tuyệt đối KHÔNG mở vị thế mua mới; cắt các vị thế đang lỗ/yếu
                    for sym in list(holdings.keys()):
                        px = float(ind_map[sym].loc[dt, "close"]) if (sym in ind_map and dt in ind_map[sym].index) else holdings[sym]["avg_px"]
                        pnl_pct = (px - holdings[sym]["avg_px"]) / holdings[sym]["avg_px"] * 100.0
                        if pnl_pct < 3.0 and (idx - holdings[sym]["entry_idx"]) >= 2:
                            cash += holdings[sym]["qty"] * px * (1 - comm - tax)
                            trades.append({"date": dt, "symbol": sym, "action": "SELL", "price": px, "pnl_pct": round(pnl_pct, 2), "reason": "Macro Risk-Off Cash Shield"})
                            del holdings[sym]
                            last_sold_idx[sym] = idx
                else:
                    # RISK-ON: Chấm điểm ứng viên Top Alpha Stage 2 + Whale Order Flow (không mua đuổi RSI > 68)
                    nav_now = cash + sum(
                        holdings[s]["qty"] * (float(ind_map[s].loc[dt, "close"]) if (s in ind_map and dt in ind_map[s].index) else holdings[s]["avg_px"])
                        for s in holdings
                    )
                    scored = []
                    for sym, sdf in ind_map.items():
                        if sym in holdings or dt not in sdf.index:
                            continue
                        if idx - last_sold_idx.get(sym, -999) < 10:
                            continue
                        row = sdf.loc[dt]
                        px = float(row["close"])
                        sma20 = float(row.get("sma_20", px))
                        sma50 = float(row.get("sma_50", px))
                        sma200 = float(row.get("sma_200", sma50))
                        rsi = float(row.get("rsi", 50.0))
                        if not (px > sma20 and sma20 > sma50 and sma50 >= sma200 * 0.99):
                            continue
                        if rsi > 68.0 or px > sma20 * 1.08:
                            continue
                        cvd_up = bool(row.get("cvd_uptrend", False)) or bool(row.get("cvd_bull_div", False))
                        fp_ok = float(row.get("fp_delta_pct", 0.0)) >= 5.0 or bool(row.get("fp_absorption_bull", False))
                        vp_ok = (px >= float(row.get("vp_poc", sma20)) * 0.995) and (float(row.get("vp_poc_slope", 0.0)) >= 0.0)
                        if not (cvd_up and fp_ok and vp_ok):
                            continue
                        loc_i = sdf.index.get_loc(dt)
                        ret_60 = (px / float(sdf["close"].iloc[max(0, loc_i - 60)]) - 1.0) * 100.0
                        alpha = ret_60 + (10.0 if fp_ok else 0.0) + (10.0 if bool(row.get("smc_ob_retest_buy", False)) else 0.0)
                        scored.append((alpha, sym, px))

                    scored.sort(reverse=True)
                    target_eq_ratio = 0.90
                    max_eq_vnd = nav_now * target_eq_ratio
                    curr_eq_vnd = nav_now - cash
                    avail_cash = min(cash, max(0.0, max_eq_vnd - curr_eq_vnd))
                    slot_budget = nav_now * (target_eq_ratio / max_positions)

                    for alpha, sym, px in scored:
                        if len(holdings) >= max_positions or avail_cash < px * 100:
                            break
                        budget = min(avail_cash, slot_budget)
                        shares = int(budget // (px * (1 + comm) * 100)) * 100
                        if shares >= 100:
                            cost = shares * px * (1 + comm)
                            cash -= cost
                            avail_cash -= cost
                            holdings[sym] = {"qty": shares, "avg_px": px, "peak_px": px, "entry_idx": idx}
                            trades.append({"date": dt, "symbol": sym, "action": "BUY", "price": px, "pnl_pct": 0.0, "reason": f"Top Alpha ({alpha:.1f})"})

            nav_eod = cash + sum(
                holdings[s]["qty"] * (float(ind_map[s].loc[dt, "close"]) if (s in ind_map and dt in ind_map[s].index) else holdings[s]["avg_px"])
                for s in holdings
            )
            equity_curve.append({"date": dt, "equity": nav_eod})

        eq_arr = np.array([e["equity"] for e in equity_curve], dtype=float)
        total_ret = (eq_arr[-1] / initial_capital - 1.0) * 100.0 if len(eq_arr) else 0.0
        peak_arr = np.maximum.accumulate(eq_arr)
        max_dd = float(np.max((peak_arr - eq_arr) / peak_arr) * 100.0) if len(eq_arr) else 0.0
        sell_trades = [t for t in trades if t["action"] == "SELL"]
        wins = [t for t in sell_trades if t["pnl_pct"] > 0]
        win_rate = (len(wins) / len(sell_trades) * 100.0) if sell_trades else 0.0

        summary = {
            "status": "success",
            "days": len(dates),
            "initial_capital": initial_capital,
            "final_equity": round(float(eq_arr[-1]), 0) if len(eq_arr) else initial_capital,
            "total_return_pct": round(total_ret, 2),
            "max_drawdown_pct": round(max_dd, 2),
            "total_trades": len(sell_trades),
            "win_rate_pct": round(win_rate, 1),
            "recent_trades": trades[-15:],
            "equity_curve": equity_curve,
        }
        self.state["last_rotation_backtest"] = {
            k: v for k, v in summary.items() if k != "equity_curve"
        }
        self._save_state()
        return summary

    @classmethod
    def start_24_7_daemon(cls, interval_seconds: int = 900) -> bool:
        """Khởi chạy vòng lặp Quỹ Tự Động Hóa 24/7 ở chế độ nền (Anti-OOM)."""
        if cls._daemon_running and cls._daemon_thread and cls._daemon_thread.is_alive():
            return True
        cls._daemon_stop_event.clear()
        cls._daemon_running = True

        def _worker():
            fund = cls(auto_execute=False)  # Phase 1: daemon only proposes intents
            while not cls._daemon_stop_event.is_set():
                try:
                    fund.run_autonomous_cycle()
                except Exception:
                    pass
                cls._daemon_stop_event.wait(timeout=max(60, interval_seconds))

        cls._daemon_thread = threading.Thread(target=_worker, daemon=True, name="AutonomousFund24x7")
        cls._daemon_thread.start()
        return True

    @classmethod
    def stop_24_7_daemon(cls):
        cls._daemon_stop_event.set()
        cls._daemon_running = False

    @classmethod
    def is_daemon_running(cls) -> bool:
        return bool(cls._daemon_running and cls._daemon_thread and cls._daemon_thread.is_alive())
