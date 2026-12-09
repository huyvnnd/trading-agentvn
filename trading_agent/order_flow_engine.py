"""
Institutional Order Flow & Whale Footprint Engine (CVD, Footprint, Dynamic Volume Profile, OI Matrix).
Thiết kế chuẩn Quỹ Định lượng: đo dấu chân dòng tiền cá mập (Whale/Smart Money) với tốc độ vector hóa < 5ms/mã.
"""

from __future__ import annotations

import numpy as np
import pandas as pd


class OrderFlowEngine:
    """Tính toán 4 trụ cột Order Flow của Cá mập: CVD, Footprint (FP), Dynamic Volume Profile (VP), và Open Interest (OI)."""

    @staticmethod
    def calculate_cvd(df: pd.DataFrame, slope_window: int = 5) -> pd.DataFrame:
        """
        Cumulative Volume Delta (CVD):
        Ước lượng áp lực mua/bán chủ động dựa trên Close Location Value (CLV) kết hợp cực tính nến,
        phát hiện phân kỳ dương (cá mập gom hàng âm thầm) và phân kỳ âm (cá mập phân phối).
        """
        out = pd.DataFrame(index=df.index)
        c = df["close"].astype(float)
        o = df["open"].astype(float) if "open" in df.columns else c
        h = df["high"].astype(float) if "high" in df.columns else c
        lo = df["low"].astype(float) if "low" in df.columns else c
        v = df["volume"].astype(float) if "volume" in df.columns else pd.Series(1.0, index=df.index)

        rng = (h - lo).replace(0.0, np.nan)
        clv = ((c - lo) - (h - c)) / rng
        clv = clv.fillna(pd.Series(np.where(c >= o, 0.5, -0.5), index=df.index))

        # Kết hợp CLV (70%) và hướng nến Close-Open (30%) để phản ánh chính xác hấp thụ râu nến
        body_dir = np.where(c > o, 1.0, np.where(c < o, -1.0, 0.0))
        polarity = np.clip(0.7 * clv + 0.3 * body_dir, -1.0, 1.0)

        bar_delta = v * polarity
        cvd = bar_delta.cumsum()
        cvd_ema20 = cvd.ewm(span=20, adjust=False).mean()

        vol_ma20 = v.rolling(20, min_periods=1).mean().replace(0.0, 1.0)
        # Chuẩn hóa độ dốc CVD theo khối lượng trung bình 20 phiên
        cvd_slope = (cvd - cvd.shift(slope_window)) / (vol_ma20 * slope_window)

        px_low_15 = lo.rolling(15, min_periods=5).min()
        px_high_15 = h.rolling(15, min_periods=5).max()

        # Phân kỳ dương CVD: Giá quanh vùng đáy 15 phiên hoặc đi ngang, nhưng CVD tăng lên rõ rệt
        cvd_bull_div = (
            (c <= px_low_15 * 1.05)
            & (cvd > cvd.shift(10))
            & (cvd_slope > 0.05)
        )
        # Phân kỳ âm CVD: Giá chạm đỉnh 15 phiên nhưng CVD suy yếu/giảm
        cvd_bear_div = (
            (c >= px_high_15 * 0.97)
            & (cvd < cvd.shift(10))
            & (cvd_slope < -0.05)
        )

        out["cvd"] = cvd
        out["cvd_bar_delta"] = bar_delta
        out["cvd_ema20"] = cvd_ema20
        out["cvd_slope"] = cvd_slope.fillna(0.0)
        out["cvd_bull_div"] = cvd_bull_div.fillna(False)
        out["cvd_bear_div"] = cvd_bear_div.fillna(False)
        out["cvd_uptrend"] = (cvd > cvd_ema20) & (out["cvd_slope"] > 0)
        return out

    @staticmethod
    def calculate_footprint(df: pd.DataFrame) -> pd.DataFrame:
        """
        Footprint (FP) Proxy trên khung Ngày/Intraday:
        - fp_delta_pct: Tỷ lệ mất cân bằng mua/bán chủ động nội nến [-100%, +100%].
        - fp_buy_imbalance: Mua chủ động áp đảo (>= +30% Delta & Vol >= 1.15x TB20).
        - fp_sell_imbalance: Bán chủ động áp đảo (<= -30% Delta & Vol >= 1.15x TB20).
        - fp_absorption_bull: Nến hấp thụ cung tại hỗ trợ (Vol >= 1.25x TB20, rút chân đóng cửa nửa trên).
        """
        out = pd.DataFrame(index=df.index)
        c = df["close"].astype(float)
        o = df["open"].astype(float) if "open" in df.columns else c
        h = df["high"].astype(float) if "high" in df.columns else c
        lo = df["low"].astype(float) if "low" in df.columns else c
        v = df["volume"].astype(float) if "volume" in df.columns else pd.Series(1.0, index=df.index)

        rng = (h - lo).replace(0.0, np.nan)
        clv = (((c - lo) - (h - c)) / rng).fillna(pd.Series(np.where(c >= o, 0.5, -0.5), index=df.index))
        delta_pct = np.clip(clv * 100.0, -100.0, 100.0)

        vol_ma20 = v.rolling(20, min_periods=1).mean().replace(0.0, 1.0)
        vol_ratio = v / vol_ma20
        low_20 = lo.rolling(20, min_periods=5).min()

        fp_buy_imbalance = (delta_pct >= 30.0) & (vol_ratio >= 1.15)
        fp_sell_imbalance = (delta_pct <= -30.0) & (vol_ratio >= 1.15)
        fp_absorption_bull = (vol_ratio >= 1.25) & (clv >= 0.15) & (lo <= low_20 * 1.04)

        out["fp_delta_pct"] = np.round(delta_pct, 2)
        out["fp_buy_imbalance"] = fp_buy_imbalance.fillna(False)
        out["fp_sell_imbalance"] = fp_sell_imbalance.fillna(False)
        out["fp_absorption_bull"] = fp_absorption_bull.fillna(False)
        return out

    @staticmethod
    def calculate_dynamic_vp(df: pd.DataFrame, window: int = 30, bins: int = 20) -> pd.DataFrame:
        """
        Dynamic Rolling Volume Profile (VP):
        Tính POC, VAH, VAL trượt theo cửa sổ `window` phiên gần nhất.
        Hỗ trợ phát hiện POC Migration (giá vốn tổ chức dịch chuyển lên) & Value Area Breakout.
        """
        n = len(df)
        poc_arr = np.full(n, np.nan)
        vah_arr = np.full(n, np.nan)
        val_arr = np.full(n, np.nan)

        closes = df["close"].to_numpy(dtype=float)
        vols = df["volume"].to_numpy(dtype=float) if "volume" in df.columns else np.ones(n, dtype=float)

        for i in range(n):
            start_idx = max(0, i - window + 1)
            sub_c = closes[start_idx:i + 1]
            sub_v = vols[start_idx:i + 1]
            if len(sub_c) < 5 or np.nanmax(sub_c) <= np.nanmin(sub_c):
                poc_arr[i] = closes[i]
                vah_arr[i] = closes[i] * 1.02
                val_arr[i] = closes[i] * 0.98
                continue

            hist, bin_edges = np.histogram(sub_c, bins=bins, weights=sub_v)
            total_vol = hist.sum()
            if total_vol <= 0:
                poc_arr[i] = closes[i]
                vah_arr[i] = closes[i] * 1.02
                val_arr[i] = closes[i] * 0.98
                continue

            poc_idx = int(np.argmax(hist))
            poc_arr[i] = (bin_edges[poc_idx] + bin_edges[poc_idx + 1]) / 2.0

            target_vol = total_vol * 0.70
            curr_vol = hist[poc_idx]
            l_idx, r_idx = poc_idx, poc_idx
            while curr_vol < target_vol and (l_idx > 0 or r_idx < bins - 1):
                left_v = hist[l_idx - 1] if l_idx > 0 else -1.0
                right_v = hist[r_idx + 1] if r_idx < bins - 1 else -1.0
                if left_v >= right_v and l_idx > 0:
                    l_idx -= 1
                    curr_vol += left_v
                elif r_idx < bins - 1:
                    r_idx += 1
                    curr_vol += right_v
                else:
                    break
            val_arr[i] = bin_edges[l_idx]
            vah_arr[i] = bin_edges[r_idx + 1]

        out = pd.DataFrame(index=df.index)
        out["vp_poc"] = poc_arr
        out["vp_vah"] = vah_arr
        out["vp_val"] = val_arr
        poc_s = pd.Series(poc_arr, index=df.index)
        out["vp_poc_slope"] = ((poc_s - poc_s.shift(5)) / poc_s.shift(5).replace(0.0, np.nan) * 100.0).fillna(0.0)
        out["vp_above_poc"] = closes >= poc_arr
        out["vp_vah_breakout"] = (closes >= vah_arr) & (pd.Series(closes, index=df.index).shift(1).fillna(0) < pd.Series(vah_arr, index=df.index).shift(1).fillna(0))
        return out

    @staticmethod
    def analyze_oi_regime(price_change: float, oi_change: float, basis: float = 0.0, foreign_net: int = 0) -> dict:
        """
        Ma trận 4 góc phần tư Open Interest (OI) cho Phái sinh VN30F1M:
        - Long Build-up (Giá tăng + OI tăng): Cá mập mở Long mới -> Risk-On.
        - Short Build-up (Giá giảm + OI tăng): Cá mập mở Short mới -> Risk-Off.
        - Short Covering (Giá tăng + OI giảm): Phe Short đóng lệnh -> Hồi phục.
        - Long Liquidation (Giá giảm + OI giảm): Phe Long cắt lỗ -> Giảm áp lực bán.
        """
        if price_change > 0 and oi_change >= 0:
            quadrant = "Long Build-up"
            bias = "BULLISH"
            score = 2
            desc = "Giá tăng + OI tăng/giữ vững: Dòng tiền lớn mở mới vị thế Long (Risk-On)."
        elif price_change < 0 and oi_change >= 0:
            quadrant = "Short Build-up"
            bias = "BEARISH"
            score = -2
            desc = "Giá giảm + OI tăng/giữ vững: Cá mập gia tăng vị thế Short phòng vệ/đè chỉ số (Risk-Off)."
        elif price_change > 0 and oi_change < 0:
            quadrant = "Short Covering"
            bias = "NEUTRAL_BULL"
            score = 1
            desc = "Giá tăng + OI giảm: Phe Short chốt lời/cắt lỗ (Hồi phục kỹ thuật)."
        elif price_change < 0 and oi_change < 0:
            quadrant = "Long Liquidation"
            bias = "NEUTRAL_BEAR"
            score = -1
            desc = "Giá giảm + OI giảm: Phe Long thoát hàng, áp lực bán có thể sớm cạn."
        else:
            quadrant = "Neutral"
            bias = "NEUTRAL"
            score = 0
            desc = "Trạng thái OI cân bằng, chờ xác nhận dòng tiền."

        if basis <= -6.0 and foreign_net < -500:
            score -= 1
            desc += f" (Basis âm sâu {basis:+.1f}đ & Khối ngoại Short ròng {foreign_net:,} HĐ)"
        elif basis >= 2.0 and foreign_net > 500:
            score += 1
            desc += f" (Basis dương {basis:+.1f}đ & Khối ngoại Long ròng +{foreign_net:,} HĐ)"

        return {
            "quadrant": quadrant,
            "bias": bias,
            "oi_score": int(np.clip(score, -3, 3)),
            "description": desc,
        }

    @staticmethod
    def get_live_oi_regime(data_engine=None) -> dict:
        """Lấy trạng thái OI Regime trực tiếp từ VN30F1M."""
        try:
            if data_engine is None:
                from trading_agent.data_engine import DataEngine
                data_engine = DataEngine()
            ov = data_engine.get_market_overview()
            f1m = ov.get("vn30f1m", {})
            vn30 = ov.get("vn30", {})
            f_price = float(f1m.get("price", 0.0))
            v_price = float(vn30.get("price", 0.0))
            f_chg = float(f1m.get("change", 0.0))
            oi = int(f1m.get("open_interest", 0))
            f_net = int(f1m.get("foreign_net_volume", 0))
            basis = round(f_price - v_price, 2) if (f_price > 0 and v_price > 0) else 0.0

            # Ước lượng OI change dựa trên trạng thái OI & volume hiện tại (khi chưa có lịch sử OI nhiều ngày)
            oi_chg_proxy = 1.0 if oi >= 35000 else (-1.0 if oi > 0 and abs(f_chg) > 10 else 0.0)
            res = OrderFlowEngine.analyze_oi_regime(f_chg, oi_chg_proxy, basis=basis, foreign_net=f_net)
            res.update({
                "vn30f1m_price": f_price,
                "open_interest": oi,
                "basis": basis,
                "foreign_net": f_net,
            })
            return res
        except Exception:
            return {
                "quadrant": "Neutral",
                "bias": "NEUTRAL",
                "oi_score": 0,
                "description": "Chưa kết nối dữ liệu OI VN30F1M, dùng chế độ trung tính.",
                "vn30f1m_price": 0.0,
                "open_interest": 0,
                "basis": 0.0,
                "foreign_net": 0,
            }

    @staticmethod
    def add_all_indicators(df: pd.DataFrame) -> pd.DataFrame:
        """Bổ sung toàn bộ cột CVD, Footprint (FP), Dynamic Volume Profile (VP) vào DataFrame."""
        if df is None or df.empty:
            return df
        res = df.copy()
        cvd_df = OrderFlowEngine.calculate_cvd(res)
        fp_df = OrderFlowEngine.calculate_footprint(res)
        vp_df = OrderFlowEngine.calculate_dynamic_vp(res)
        for part in (cvd_df, fp_df, vp_df):
            for col in part.columns:
                res[col] = part[col].values
        return res
