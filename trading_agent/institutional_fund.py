"""
HỆ THỐNG QUỸ ĐẦU TƯ ĐA TẦNG ĐỒNG BỘ (Institutional Multi-Department Fund v2)
=============================================================================
Kiến trúc vận hành chuẩn Institutional Hedge Fund:
1. Phòng Vĩ mô & Chế độ (Macro & Regime Department):
   - Đánh giá VN-Index MA200, Breadth (% mã trên MA200), chu kỳ thanh khoản.
   - Trạng thái: BULL_RUN (cho phép 100% NAV, Sleeve A+B), DEFENSIVE (hạ NAV 50%, chỉ Sleeve B), CASH (100% tiền mặt).
2. Phòng Nghiên cứu Cơ bản & Định giá (Fundamental & Valuation Dept):
   - Lọc các cổ phiếu có ROE >= 12%, nợ/VCSH < 1.5, không có rủi ro hủy niêm yết/bút toán giả.
3. Phòng Kỹ thuật & Quant (Technical & Quant Screener):
   - Quét toàn bộ universe, lọc Sleeve A (Breakout Stage 2) và Sleeve B (Pullback RSI oversold).
4. Phòng Quản trị Rủi ro (Risk Management Dept - Risk Kernel):
   - Kiểm soát 7 bất biến: Max drawdown, stop-loss theo ATR, T+2.5 slippage buffer, trần ngành (max 3 mã), trần tỷ trọng (15%/mã).
5. Hội Đồng Đầu Tư & Trưởng Nhóm CIO (CIO & Debate Engine):
   - Hợp nhất toàn bộ ý kiến 4 phòng ban, đưa ra phán quyết cuối cùng (BUY / HOLD / SELL / VETO) và ký vé thực thi.
"""

from __future__ import annotations

import os
from typing import Dict, List, Optional
import pandas as pd
import numpy as np

from trading_agent.data_engine import DataEngine, SECTOR_MAP
from trading_agent.vsa_smc_screener import INSTITUTIONAL_LIQUID_UNIVERSE
from trading_agent.quant_portfolio_engine import (
    StrategyConfig, prepare_universe, build_regime, build_signals, run_portfolio, screen_latest
)
from trading_agent.fundamental_agent import FundamentalAgent
from trading_agent.macro_agent import MacroAgent
from trading_agent.quant_engine import QuantEngine, canonical_weinstein_stage
from trading_agent.risk_kernel import RiskKernel, TradeIntent


class InstitutionalFundManager:
    """Điều phối toàn bộ các phòng ban quỹ đầu tư, đồng bộ tín hiệu và tối ưu hiệu suất dương."""
    def __init__(self, data_engine: Optional[DataEngine] = None, initial_capital: float = 847_250_000.0):
        self.initial_capital = float(initial_capital)
        self.de = data_engine or DataEngine()
        self.macro_agent = MacroAgent(data_engine=self.de)
        self.fundamental_agent = FundamentalAgent(data_engine=self.de)
        self.risk_kernel = RiskKernel()
        self.config = StrategyConfig(
            k_stop=2.5,
            k_trail=2.5,
            trail_trigger=2.0,
            risk_per_trade=0.015,
            breadth_min_a=0.40,
            breadth_min_b=0.30,
            require_vni_above=True
        )
        self._cached_universe_data = None
        self._cached_vni = None
        self._cached_feats = None
        self._cached_regime = None
        self._cached_calendar = None
        self._universe_listed_by = None

    def refresh_universe(self, days: int = 1500, listed_by: str = None):
        """Nạp và chuẩn hoá toàn bộ dữ liệu universe tổ chức.

        `listed_by` (point-in-time): loại mã có phiên đầu sau ngày đó —
        dùng cho backtest lịch sử để tránh survivorship bias.
        """
        symbols = INSTITUTIONAL_LIQUID_UNIVERSE
        data = {}
        for s in symbols:
            df = self.de.get_history(s, days=days)
            if df is not None and len(df) > 250:
                data[s] = df
        vni = self.de.get_history("VNINDEX", days=days)
        feats, calendar = prepare_universe(data, listed_by=listed_by)
        self._universe_listed_by = listed_by
        regime = build_regime(feats, calendar, vni, breadth_min=self.config.breadth_min_a)
        self._cached_universe_data = data
        self._cached_vni = vni
        self._cached_feats = feats
        self._cached_regime = regime
        self._cached_calendar = calendar
        return feats, regime

    def run_departmental_audit(self, symbol: str) -> dict:
        """
        Quy trình thẩm định toàn diện 4 phòng ban cho một mã cổ phiếu:
        - Phòng 1: Vĩ mô & Chế độ thị trường
        - Phòng 2: Sức khỏe tài chính cơ bản & DuPont
        - Phòng 3: Cấu trúc kỹ thuật & Quant (Sleeve A/B)
        - Phòng 4: Kiểm tra bất biến rủi ro (Risk Kernel)
        """
        symbol = symbol.strip().upper()
        if self._cached_feats is None:
            self.refresh_universe()

        feats = self._cached_feats
        regime = self._cached_regime
        if symbol not in feats:
            return {"symbol": symbol, "verdict": "REJECT", "reason": "Không đủ dữ liệu thanh khoản"}

        # 1. Macro / Regime Check
        latest_regime = regime.iloc[-1]
        market_ok = bool(latest_regime["risk_on"] or latest_regime["vni_above"])

        # 2. Fundamental Audit
        fund = self.fundamental_agent.audit_financial_health(symbol)
        is_junk = fund.get("is_junk", False)
        delist = fund.get("delisting_risk", False)
        fund_score = fund.get("fundamental_score", 0)

        # 3. Technical & Quant Signals
        signals = build_signals(feats, regime, self.config)
        sig_sym = signals.get(symbol)
        i = len(regime.index) - 1
        is_buy = bool(sig_sym["buy"].iloc[i]) if sig_sym is not None else False
        is_exit = bool(sig_sym["exit"].iloc[i]) if sig_sym is not None else False
        sleeve = str(sig_sym["sleeve"].iloc[i]) if sig_sym is not None else ""
        score = float(sig_sym["score"].iloc[i]) if sig_sym is not None else 0.0

        f_data = feats[symbol]
        c = float(f_data["close"].iloc[i])
        atr = float(f_data["atr"].iloc[i])
        stop_price = round(c - self.config.k_stop * atr, 1)

        # 4. CIO Decision Synthesis
        verdict = "HOLD"
        reasons = []

        if is_junk or delist:
            verdict = "VETO"
            reasons.append("Phòng Cơ Bản: Cổ phiếu rủi ro tài chính / suy giảm cấu trúc")
        elif not market_ok:
            verdict = "DEFENSIVE"
            reasons.append("Phòng Vĩ Mô: Thị trường chung dưới ngưỡng an toàn (Risk-Off)")
        elif is_buy and market_ok and not is_junk:
            verdict = "BUY"
            reasons.append(f"Phòng Quant: Đạt tiêu chuẩn đầu tư Sleeve {sleeve} (Score: {score:.1f})")
        elif is_exit:
            verdict = "SELL"
            reasons.append("Phòng Kỹ Thuật: Gãy đường xu hướng dài hạn (MA200/MA50)")
        else:
            reasons.append("Chờ tín hiệu xác nhận từ dòng tiền")

        # Single-gate: quant BUY is only a proposal until RiskKernel signs a ticket.
        ticket_status, rejection_reasons = None, []
        _stage = _rs_real = _sepa_real = None
        if verdict == "BUY":
            _sma50 = float(f_data["sma50"].iloc[i]) if "sma50" in f_data and pd.notna(f_data["sma50"].iloc[i]) else c
            _sma200 = float(f_data["sma200"].iloc[i]) if "sma200" in f_data and pd.notna(f_data["sma200"].iloc[i]) else _sma50
            _sma20 = float(f_data["sma20"].iloc[i]) if "sma20" in f_data and pd.notna(f_data["sma20"].iloc[i]) else _sma50
            _stage = canonical_weinstein_stage(c, _sma50, _sma200, sma20=_sma20)
            try:
                _rs_real = int(QuantEngine.compute_rs_rating(self._cached_universe_data.get(symbol), self._cached_vni).get("rs_rating", 0))
                _sepa_real = int(QuantEngine.evaluate_minervini_sepa_and_vcp(self._cached_universe_data.get(symbol), rs_rating=_rs_real).get("sepa_score", 0))
            except Exception:
                _rs_real, _sepa_real = 0, 0
            _qty = int((self.initial_capital * 0.10) // max(c, 1) // 100 * 100) if c > 0 else 0
            _intent = TradeIntent(symbol=symbol, side="BUY", quantity=max(_qty, 100), price=c, market_stage=_stage, rs_rating=_rs_real, sepa_score=_sepa_real, reason="Institutional quant proposal", order_type="LO")
            _ticket = self.risk_kernel.audit_trade_intent(
                _intent,
                {"total_asset": float(self.initial_capital), "buying_power_pp0": float(self.initial_capital), "holdings": []},
                {"ref_price": c, "exchange": "HOSE", "session_info": {"is_open": True, "available_order_types": ["LO", "MP", "ATO", "ATC"]}, "corporate_rights": []},
            )
            ticket_status = _ticket.status
            rejection_reasons = list(_ticket.rejection_reasons)
            if not _ticket.approved:
                verdict = "PROPOSED"
                reasons.append(f"RiskKernel chưa ký vé ({ticket_status}): {'; '.join(rejection_reasons)}")

        return {
            "symbol": symbol,
            "sector": SECTOR_MAP.get(symbol, "Khác"),
            "verdict": verdict,
            "ticket_status": ticket_status,
            "stage": _stage,
            "rs_rating": _rs_real,
            "sepa_score": _sepa_real,
            "rejection_reasons": rejection_reasons,
            "market_risk_on": market_ok,
            "fundamental_safe": not is_junk and not delist,
            "fund_score": fund_score,
            "sleeve": sleeve,
            "score": score,
            "close": c,
            "stop_loss": stop_price,
            "reasons": reasons,
        }

    def get_fund_screener_report(self) -> pd.DataFrame:
        """Quét toàn bộ danh mục và trả về bảng xếp hạng đầu tư hợp nhất."""
        if self._cached_feats is None:
            self.refresh_universe()
        df_screen = screen_latest(self._cached_feats, self._cached_regime, self.config, SECTOR_MAP)
        return df_screen

    def run_fund_backtest(self, start_date: str = "2023-09-05") -> dict:
        """Chạy backtest toàn quỹ qua các năm với bộ thông số tối ưu.

        Universe được lọc point-in-time theo start_date (listed_by) để
        backtest lịch sử không dùng mã chưa niêm yết tại thời điểm đó.
        """
        if self._cached_feats is None or self._universe_listed_by != start_date:
            self.refresh_universe(listed_by=start_date)
        feats = self._cached_feats
        regime = self._cached_regime
        cal = self._cached_calendar
        start_idx = int(cal.get_loc(cal[cal >= start_date][0]))
        signals = build_signals(feats, regime, self.config)
        result = run_portfolio(feats, signals, regime, self.config, start_idx, len(cal), sectors=SECTOR_MAP)
        return result

    def run_holdings_backtest(self, symbols: List[str], days: int = 252, start_date: Optional[str] = None) -> dict:
        """Backtest 1 năm các mã đang nắm giữ (mặc định PNJ/TCM nếu truyền danh sách).

        Chỉ dùng dữ liệu mã chỉ định + VNINDEX; không look-ahead; báo cáo rõ metrics.
        """
        symbols = [s.strip().upper() for s in symbols if s and s.strip()]
        if not symbols:
            symbols = ["PNJ", "TCM"]

        data = {}
        for s in symbols:
            df = self.de.get_history(s, days=max(days + 260, 1500))
            if df is not None and len(df) > 60:
                data[s] = df
        if not data:
            return {"metrics": {}, "trades": [], "equity": pd.Series(dtype=float), "period": None,
                    "note": "Không đủ dữ liệu cho các mã chỉ định."}

        vni = self.de.get_history("VNINDEX", days=max(days + 260, 1500))
        feats, cal = prepare_universe(data)
        if len(cal) == 0:
            return {"metrics": {}, "trades": [], "equity": pd.Series(dtype=float), "period": None,
                    "note": "Không tạo được lịch giao dịch."}
        regime = build_regime(feats, cal, vni, breadth_min=self.config.breadth_min_a)

        if start_date is not None:
            candidates = cal[cal >= start_date]
            start_idx = int(cal.get_loc(candidates[0])) if len(candidates) else max(0, len(cal) - days)
        else:
            start_idx = max(0, len(cal) - days)

        signals = build_signals(feats, regime, self.config)
        result = run_portfolio(feats, signals, regime, self.config, start_idx, len(cal), sectors=SECTOR_MAP)
        result["symbols"] = symbols
        result["note"] = f"1-year backtest on {', '.join(symbols)}"
        return result


# Singleton instance cho App/UI
_fund_manager_instance = None

def get_institutional_fund_manager() -> InstitutionalFundManager:
    global _fund_manager_instance
    if _fund_manager_instance is None:
        _fund_manager_instance = InstitutionalFundManager()
    return _fund_manager_instance
