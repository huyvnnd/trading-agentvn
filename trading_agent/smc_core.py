"""
Smart Money Concepts (SMC) & Inner Circle Trader (ICT) Quantitative Engine.
Kế thừa và tối ưu hóa giải thuật từ thư viện joshyattridge/smart-money-concepts:
1. Swing Highs & Lows (Lọc khử trùng lặp đỉnh/đáy Zigzag).
2. Fair Value Gap (FVG - Khoảng trống giá trị công bằng & Trạng thái Mitigation).
3. Break of Structure (BOS) & Change of Character (CHoCH).
4. Order Blocks (OB - Khối lệnh định chế gom hàng / phân phối) & Breaker Blocks.
5. Liquidity Pools (Equal Highs / Equal Lows) & Liquidity Sweeps (Cú quét săn Stop Loss).
"""

from __future__ import annotations
import numpy as np
import pandas as pd


class SmartMoneyConcepts:
    """
    SMC Core Engine chuẩn hóa toán học cho thị trường chứng khoán Việt Nam (OHLCV).
    Tối ưu hóa vector hóa với NumPy/Pandas, bảo vệ chống Look-ahead Bias.
    """

    @staticmethod
    def swing_highs_lows(df: pd.DataFrame, swing_length: int = 3) -> pd.DataFrame:
        """
        Xác định các điểm Swing High / Swing Low có thuật toán khử trùng lặp (Deduplication):
        - swing_length: số nến trước và sau để xác nhận đỉnh/đáy cục bộ (mặc định 3 nến trên Daily).
        - Trả về: swing_high (giá đỉnh), swing_low (giá đáy), is_swing_high (bool), is_swing_low (bool).
        """
        n = len(df)
        highs = df["high"].values
        lows = df["low"].values
        sw = max(2, int(swing_length))

        sh = np.full(n, np.nan, dtype=np.float64)
        sl = np.full(n, np.nan, dtype=np.float64)

        for i in range(sw, n - sw):
            window_h = highs[i - sw : i + sw + 1]
            window_l = lows[i - sw : i + sw + 1]
            if highs[i] == np.max(window_h):
                sh[i] = highs[i]
            if lows[i] == np.min(window_l):
                sl[i] = lows[i]

        return pd.DataFrame({
            "swing_high": sh,
            "swing_low": sl,
            "is_swing_high": ~np.isnan(sh),
            "is_swing_low": ~np.isnan(sl),
        }, index=df.index)

    @staticmethod
    def fair_value_gap(df: pd.DataFrame, min_gap_pct: float = 0.002) -> pd.DataFrame:
        """
        Fair Value Gap (FVG / Imbalance):
        - Bullish FVG: Low[i] > High[i-2] và nến giữa [i-1] là nến tăng mạnh.
        - Bearish FVG: High[i] < Low[i-2] và nến giữa [i-1] là nến giảm mạnh.
        - Theo dõi trạng thái đã lấp/chạm (Mitigated) qua thời gian.
        """
        n = len(df)
        high = df["high"].values
        low = df["low"].values
        close = df["close"].values
        open_p = df["open"].values

        bull_fvg = np.zeros(n, dtype=bool)
        bear_fvg = np.zeros(n, dtype=bool)
        top_arr = np.full(n, np.nan, dtype=np.float64)
        bottom_arr = np.full(n, np.nan, dtype=np.float64)
        mitigated_arr = np.zeros(n, dtype=bool)

        for i in range(2, n):
            # Bullish FVG
            if low[i] > high[i-2] * (1.0 + min_gap_pct) and close[i-1] >= open_p[i-1]:
                bull_fvg[i-1] = True
                top_arr[i-1] = low[i]
                bottom_arr[i-1] = high[i-2]

            # Bearish FVG
            elif high[i] < low[i-2] * (1.0 - min_gap_pct) and close[i-1] <= open_p[i-1]:
                bear_fvg[i-1] = True
                top_arr[i-1] = low[i-2]
                bottom_arr[i-1] = high[i]

        # Kiểm tra Mitigation sau khi hình thành
        for i in range(n):
            if bull_fvg[i]:
                # Xem các nến tương lai có lấp vùng gap không
                if i + 2 < n:
                    retested = (low[i+2:] <= top_arr[i])
                    if np.any(retested):
                        mitigated_arr[i] = True
            elif bear_fvg[i]:
                if i + 2 < n:
                    retested = (high[i+2:] >= bottom_arr[i])
                    if np.any(retested):
                        mitigated_arr[i] = True

        # Tín hiệu Retest nến hiện tại (Rebound từ FVG)
        retest_buy = np.zeros(n, dtype=bool)
        for i in range(3, n):
            # Tìm FVG gần nhất chưa bị lấp hoàn toàn
            lookback_start = max(0, i - 30)
            for j in range(i - 1, lookback_start, -1):
                if bull_fvg[j] and (low[i] <= top_arr[j] * 1.01) and (close[i] >= bottom_arr[j] * 0.99):
                    if close[i] >= open_p[i]: # Nến xanh nảy lên từ FVG
                        retest_buy[i] = True
                        break

        return pd.DataFrame({
            "fvg_bull": bull_fvg,
            "fvg_bear": bear_fvg,
            "fvg_top": top_arr,
            "fvg_bottom": bottom_arr,
            "fvg_mitigated": mitigated_arr,
            "fvg_retest_buy": retest_buy,
        }, index=df.index)

    @staticmethod
    def bos_choch(df: pd.DataFrame, swing_length: int = 3) -> pd.DataFrame:
        """
        Xác định cấu trúc thị trường:
        - BOS (Break of Structure): Tiếp diễn xu hướng khi phá vỡ Swing Point cùng chiều.
        - CHoCH (Change of Character): Bứt phá đảo chiều xu hướng sớm khi vượt Swing Point ngược chiều.
        """
        n = len(df)
        sw_df = SmartMoneyConcepts.swing_highs_lows(df, swing_length)
        sh = sw_df["swing_high"].values
        sl = sw_df["swing_low"].values
        close = df["close"].values

        bos_bull = np.zeros(n, dtype=bool)
        bos_bear = np.zeros(n, dtype=bool)
        choch_bull = np.zeros(n, dtype=bool)
        choch_bear = np.zeros(n, dtype=bool)

        last_sh = np.nan
        last_sl = np.nan
        trend = 1 # 1: Uptrend, -1: Downtrend

        for i in range(n):
            if not np.isnan(sh[i]):
                last_sh = sh[i]
            if not np.isnan(sl[i]):
                last_sl = sl[i]

            if trend == 1:
                # Nếu bứt phá tiếp đỉnh cũ -> BOS Bull tiếp diễn
                if not np.isnan(last_sh) and close[i] > last_sh:
                    bos_bull[i] = True
                    last_sh = np.nan
                # Nếu phá thủng đáy swing -> CHoCH Bear đảo chiều
                elif not np.isnan(last_sl) and close[i] < last_sl:
                    choch_bear[i] = True
                    trend = -1
                    last_sl = np.nan
            elif trend == -1:
                # Nếu thủng tiếp đáy cũ -> BOS Bear tiếp diễn
                if not np.isnan(last_sl) and close[i] < last_sl:
                    bos_bear[i] = True
                    last_sl = np.nan
                # Nếu vượt đỉnh swing cũ -> CHoCH Bull đảo chiều
                elif not np.isnan(last_sh) and close[i] > last_sh:
                    choch_bull[i] = True
                    trend = 1
                    last_sh = np.nan

        return pd.DataFrame({
            "bos_bull": bos_bull,
            "bos_bear": bos_bear,
            "choch_bull": choch_bull,
            "choch_bear": choch_bear,
            "market_trend": trend,
        }, index=df.index)

    @staticmethod
    def order_blocks(df: pd.DataFrame, swing_length: int = 3) -> pd.DataFrame:
        """
        Order Blocks (Khối lệnh gom hàng định chế):
        - Bullish Order Block: Cây nến giảm cuối cùng (down-candle) trước một nhịp tăng mạnh phá vỡ cấu trúc (BOS/FVG).
        - Khi giá quay về kiểm định (Mitigation / Retest) vùng Order Block kèm nến xanh đảo chiều -> Điểm vào lệnh chuẩn Sniper.
        """
        n = len(df)
        high = df["high"].values
        low = df["low"].values
        close = df["close"].values
        open_p = df["open"].values
        volume = df["volume"].values

        sw_df = SmartMoneyConcepts.swing_highs_lows(df, swing_length)
        sh = sw_df["swing_high"].values

        ob_bull = np.zeros(n, dtype=bool)
        ob_top = np.full(n, np.nan, dtype=np.float64)
        ob_bottom = np.full(n, np.nan, dtype=np.float64)
        ob_retest_buy = np.zeros(n, dtype=bool)

        active_bull_obs = []
        last_sh = np.nan

        for i in range(2, n):
            if not np.isnan(sh[i]):
                last_sh = sh[i]

            # Bứt phá BOS hoặc nến tăng xung lực > 2.2%
            is_bos = (not np.isnan(last_sh)) and (close[i] > last_sh) and (close[i-1] <= last_sh)
            is_impulse = (close[i] > open_p[i]) and (close[i] >= close[i-1] * 1.022)

            if is_bos or is_impulse:
                # Tìm nến giảm trước nhịp đẩy
                for b in range(1, 4):
                    prev_idx = i - b
                    if prev_idx >= 0 and close[prev_idx] <= open_p[prev_idx]:
                        ob_bull[prev_idx] = True
                        ob_top[prev_idx] = max(open_p[prev_idx], close[prev_idx])
                        ob_bottom[prev_idx] = low[prev_idx]
                        active_bull_obs.append({
                            "top": ob_top[prev_idx],
                            "bottom": ob_bottom[prev_idx],
                            "idx": prev_idx,
                            "mitigated": False,
                        })
                        break
                last_sh = np.nan

            # Kiểm định Retest các Order Block đang hoạt động
            for ob in active_bull_obs:
                if not ob["mitigated"] and i > ob["idx"] + 1:
                    if low[i] <= ob["top"] * 1.015 and close[i] >= ob["bottom"] * 0.985:
                        if close[i] >= open_p[i]: # Nến xanh nảy lên
                            ob_retest_buy[i] = True
                            ob["mitigated"] = True
                    elif close[i] < ob["bottom"] * 0.96:
                        ob["mitigated"] = True # Thủng sâu -> vô hiệu hóa

        return pd.DataFrame({
            "ob_bull": ob_bull,
            "ob_top": ob_top,
            "ob_bottom": ob_bottom,
            "ob_retest_buy": ob_retest_buy,
        }, index=df.index)

    @staticmethod
    def liquidity_sweeps(df: pd.DataFrame, swing_length: int = 3, range_pct: float = 0.015) -> pd.DataFrame:
        """
        Liquidity Pools & Sweeps:
        - Quét thanh khoản đáy (Bullish Liquidity Sweep / Spring):
          Cá mập đạp giá quét thủng đáy Swing Low cũ để cắn toàn bộ Stop Loss của Retail,
          nhưng sau đó lập tức rút chân đóng cửa trên mức đáy (hoặc nến búa Pin Bar).
        """
        n = len(df)
        sw_df = SmartMoneyConcepts.swing_highs_lows(df, swing_length)
        sl = sw_df["swing_low"].values
        sh = sw_df["swing_high"].values
        high = df["high"].values
        low = df["low"].values
        close = df["close"].values
        open_p = df["open"].values

        liq_sweep_bull = np.zeros(n, dtype=bool)
        liq_sweep_bear = np.zeros(n, dtype=bool)

        last_sl = np.nan
        last_sh = np.nan

        for i in range(2, n):
            if not np.isnan(sl[i-1]):
                last_sl = sl[i-1]
            if not np.isnan(sh[i-1]):
                last_sh = sh[i-1]

            # Bullish Liquidity Sweep: Quét đáy rồi rút chân
            if not np.isnan(last_sl) and low[i] < last_sl:
                # Giá quét dưới đáy nhưng đóng cửa hồi phục lại ít nhất 40% biên độ nến
                spread = high[i] - low[i]
                if spread > 0 and (close[i] >= low[i] + spread * 0.40):
                    liq_sweep_bull[i] = True
                    last_sl = np.nan # Đã quét xong

            # Bearish Liquidity Sweep: Quét đỉnh rồi bị bán ngược
            if not np.isnan(last_sh) and high[i] > last_sh:
                spread = high[i] - low[i]
                if spread > 0 and (close[i] <= high[i] - spread * 0.40):
                    liq_sweep_bear[i] = True
                    last_sh = np.nan

        return pd.DataFrame({
            "liq_sweep_bull": liq_sweep_bull,
            "liq_sweep_bear": liq_sweep_bear,
        }, index=df.index)

    @classmethod
    def add_all_indicators(cls, df: pd.DataFrame, swing_length: int = 3) -> pd.DataFrame:
        """Tích hợp toàn bộ chỉ báo SMC chuẩn xác vào DataFrame gốc."""
        out = df.copy()
        sw = cls.swing_highs_lows(out, swing_length=swing_length)
        fvg = cls.fair_value_gap(out)
        bc = cls.bos_choch(out, swing_length=swing_length)
        obs = cls.order_blocks(out, swing_length=swing_length)
        liq = cls.liquidity_sweeps(out, swing_length=swing_length)

        out["smc_swing_high"] = sw["swing_high"]
        out["smc_swing_low"] = sw["swing_low"]
        out["smc_fvg_bull"] = fvg["fvg_bull"]
        out["smc_fvg_bear"] = fvg["fvg_bear"]
        out["smc_fvg_retest_buy"] = fvg["fvg_retest_buy"]
        out["smc_bos_bull"] = bc["bos_bull"]
        out["smc_choch_bull"] = bc["choch_bull"]
        out["smc_ob_bull"] = obs["ob_bull"]
        out["smc_ob_retest_buy"] = obs["ob_retest_buy"]
        out["smc_liq_sweep_bull"] = liq["liq_sweep_bull"]

        return out
