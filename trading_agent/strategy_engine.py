"""
Strategy Engine & Backtester for Vietnam Stock Market.
Hỗ trợ thiết lập, tùy biến các chiến lược kỹ thuật và kiểm thử lịch sử (Backtest)
tuân thủ các quy tắc thị trường chứng khoán Việt Nam (Phí thuế, T+2.5, bước giá).
"""

import pandas as pd
import numpy as np
from datetime import datetime
from trading_agent.technical_analysis import TechnicalAnalysis


_IND_REQUIRED = ("rsi", "sma_20", "sma_50", "sma_200", "vol_ratio", "smc_pos_pct", "macd", "bb_low")


def _ensure_indicators(df: pd.DataFrame) -> pd.DataFrame:
    """Tái sử dụng chỉ báo đã tính sẵn (tăng tốc vòng tối ưu hóa); nếu thiếu thì tính đầy đủ."""
    if all(c in df.columns for c in _IND_REQUIRED):
        return df.copy()
    return TechnicalAnalysis.calculate_indicators(df)


class BaseStrategy:
    def __init__(self, name: str, params: dict = None):
        self.name = name
        self.params = params or {}

    def generate_signals(self, df: pd.DataFrame) -> pd.DataFrame:
        """Sinh cột 'signal': 1 (Mua), -1 (Bán), 0 (Không hành động)."""
        raise NotImplementedError

class SMACrossoverStrategy(BaseStrategy):
    """Chiến lược giao cắt đường trung bình SMA (Golden Cross / Death Cross)."""
    def __init__(self, fast_period: int = 20, slow_period: int = 50):
        super().__init__("SMA Crossover", {"fast_period": fast_period, "slow_period": slow_period})
        self.fast_period = fast_period
        self.slow_period = slow_period

    def generate_signals(self, df: pd.DataFrame) -> pd.DataFrame:
        df = df.copy()
        fast_col = f"sma_{self.fast_period}"
        slow_col = f"sma_{self.slow_period}"

        df[fast_col] = df["close"].rolling(window=self.fast_period).mean()
        df[slow_col] = df["close"].rolling(window=self.slow_period).mean()

        df["signal"] = 0
        cond_buy = (df[fast_col] > df[slow_col]) & (df[fast_col].shift(1) <= df[slow_col].shift(1))
        cond_sell = (df[fast_col] < df[slow_col]) & (df[fast_col].shift(1) >= df[slow_col].shift(1))

        df.loc[cond_buy, "signal"] = 1
        df.loc[cond_sell, "signal"] = -1
        return df

class RSIStrategy(BaseStrategy):
    """Chiến lược giao dịch theo RSI Quá bán / Quá mua."""
    def __init__(self, period: int = 14, oversold: float = 30.0, overbought: float = 70.0):
        super().__init__("RSI Mean Reversion", {"period": period, "oversold": oversold, "overbought": overbought})
        self.period = period
        self.oversold = oversold
        self.overbought = overbought

    def generate_signals(self, df: pd.DataFrame) -> pd.DataFrame:
        df = _ensure_indicators(df)
        df["signal"] = 0
        # RSI Wilder theo chu kỳ tham số hóa (tự học có thể hiệu chỉnh period)
        delta = df["close"].diff()
        gain = delta.clip(lower=0).ewm(alpha=1.0 / self.period, adjust=False).mean()
        loss = (-delta.clip(upper=0)).ewm(alpha=1.0 / self.period, adjust=False).mean()
        rsi_p = 100 - 100 / (1 + gain / loss.replace(0, np.nan))
        rsi_p = rsi_p.fillna(50.0)

        # Mua khi RSI thoát khỏi vùng quá bán đi lên
        cond_buy = (rsi_p > self.oversold) & (rsi_p.shift(1) <= self.oversold)
        # Bán khi RSI cắt xuống từ vùng quá mua
        cond_sell = (rsi_p < self.overbought) & (rsi_p.shift(1) >= self.overbought)

        df.loc[cond_buy, "signal"] = 1
        df.loc[cond_sell, "signal"] = -1
        return df

class MACDStrategy(BaseStrategy):
    """Chiến lược MACD giao cắt đường Signal."""
    def __init__(self, fast: int = 12, slow: int = 26, signal: int = 9):
        super().__init__("MACD Crossover", {"fast": fast, "slow": slow, "signal": signal})
        self.fast, self.slow, self.sig_period = int(fast), int(slow), int(signal)

    def generate_signals(self, df: pd.DataFrame) -> pd.DataFrame:
        df = _ensure_indicators(df)
        df["signal"] = 0
        ema_f = df["close"].ewm(span=self.fast, adjust=False).mean()
        ema_s = df["close"].ewm(span=self.slow, adjust=False).mean()
        macd = ema_f - ema_s
        macd_sig = macd.ewm(span=self.sig_period, adjust=False).mean()

        cond_buy = (macd > macd_sig) & (macd.shift(1) <= macd_sig.shift(1))
        cond_sell = (macd < macd_sig) & (macd.shift(1) >= macd_sig.shift(1))

        df.loc[cond_buy, "signal"] = 1
        df.loc[cond_sell, "signal"] = -1
        return df

class BollingerBandsStrategy(BaseStrategy):
    """Chiến lược Bollinger Bands bật ngược hỗ trợ dải dưới hoặc vượt dải trên."""
    def __init__(self, period: int = 20, std_dev: float = 2.0):
        super().__init__("Bollinger Bands Reversal", {"period": period, "std_dev": std_dev})
        self.period, self.std_dev = int(period), float(std_dev)

    def generate_signals(self, df: pd.DataFrame) -> pd.DataFrame:
        df = _ensure_indicators(df)
        df["signal"] = 0
        mid = df["close"].rolling(self.period).mean()
        sd = df["close"].rolling(self.period).std(ddof=0)
        bb_low, bb_high = mid - self.std_dev * sd, mid + self.std_dev * sd

        # Mua khi nến đóng cửa vượt lên trên Lower Band
        cond_buy = (df["close"] > bb_low) & (df["close"].shift(1) <= bb_low.shift(1))
        # Bán khi nến chạm Upper Band
        cond_sell = (df["close"] >= bb_high)

        df.loc[cond_buy, "signal"] = 1
        df.loc[cond_sell, "signal"] = -1
        return df

class BreakoutVolumeStrategy(BaseStrategy):
    """Chiến lược Vượt đỉnh 20 phiên kèm Khối lượng bùng nổ."""
    def __init__(self, lookback: int = 20, volume_factor: float = 1.5):
        super().__init__("Breakout & Volume Surge", {"lookback": lookback, "volume_factor": volume_factor})
        self.lookback = lookback
        self.volume_factor = volume_factor

    def generate_signals(self, df: pd.DataFrame) -> pd.DataFrame:
        df = _ensure_indicators(df)
        df["signal"] = 0

        high_prev = df["high"].shift(1).rolling(window=self.lookback).max()
        vol_sma = df["volume"].shift(1).rolling(window=20).mean()
        sma20 = df.get("sma_20", df["close"])
        sma50 = df.get("sma_50", df["close"])
        sma200 = df.get("sma_200", sma50)
        is_stage4 = _stage4_mask(df["close"], sma50, sma200)
        not_extended = (df["close"] <= sma20 * 1.05) & (df.get("rsi", pd.Series(50.0, index=df.index)) <= 70)

        cond_buy = (df["close"] > high_prev) & (df["volume"] > vol_sma * self.volume_factor) & not_extended & (~is_stage4)
        # Bán khi gãy đường SMA20
        cond_sell = (df["close"] < df["sma_20"]) & (df["close"].shift(1) >= df["sma_20"].shift(1))

        df.loc[cond_buy, "signal"] = 1
        df.loc[cond_sell, "signal"] = -1
        return df

class CustomRuleStrategy(BaseStrategy):
    """
    Chiến lược Tùy biến theo yêu cầu người dùng:
    Cho phép kết hợp đa chỉ báo (RSI, MA, MACD, Volume, Giá).
    """
    def __init__(self, name: str = "Chiến lược Tùy Biến", config: dict = None):
        super().__init__(name, config or {})
        self.config = config or {
            "rsi_buy_max": 40.0,
            "rsi_sell_min": 70.0,
            "require_price_above_sma20": True,
            "require_volume_spike": False,
            "min_vol_ratio": 1.2
        }

    def generate_signals(self, df: pd.DataFrame) -> pd.DataFrame:
        df = _ensure_indicators(df)
        df["signal"] = 0

        rsi_max = self.config.get("rsi_buy_max", 40.0)
        rsi_min = self.config.get("rsi_sell_min", 70.0)
        above_sma = self.config.get("require_price_above_sma20", True)
        vol_spike = self.config.get("require_volume_spike", False)
        min_vol = self.config.get("min_vol_ratio", 1.2)

        # Điều kiện Mua
        buy_cond = (df["rsi"] <= rsi_max)
        if above_sma and "sma_20" in df.columns:
            buy_cond = buy_cond & (df["close"] > df["sma_20"])
        if vol_spike and "vol_ratio" in df.columns:
            buy_cond = buy_cond & (df["vol_ratio"] >= min_vol)

        # Điều kiện Bán
        sell_cond = (df["rsi"] >= rsi_min)
        if above_sma and "sma_20" in df.columns:
            sell_cond = sell_cond | (df["close"] < df["sma_20"])

        df.loc[buy_cond, "signal"] = 1
        df.loc[sell_cond, "signal"] = -1
        return df


def _stage4_mask(close, sma50, sma200):
    """
    Stan Weinstein / Mark Minervini Stage 4 Downtrend & Distribution VETO:
    Phủ quyết triệt để 100% vị thế mua khi:
    - Giá đóng cửa dưới MA200
    - MA50 cắt xuống dưới MA200 (Death Cross)
    - MA200 dốc xuống (Xu hướng dài hạn là giảm)
    - Giá dưới MA50 khi MA50 đang dốc xuống
    """
    sma200_safe = sma200.bfill().ffill().fillna(sma50)
    sma50_safe = sma50.bfill().ffill().fillna(close)

    under_ma200 = close < sma200_safe
    death_cross = sma50_safe < sma200_safe
    ma200_declining = sma200_safe < sma200_safe.shift(5) * 0.999
    under_ma50_declining = (close < sma50_safe) & (sma50_safe < sma50_safe.shift(5))

    return under_ma200 | death_cross | (ma200_declining & (close < sma50_safe)) | under_ma50_declining


class InstitutionalCommitteeStrategy(BaseStrategy):
    """
    Chiến lược Hội Đồng Đầu Tư Định Chế (Institutional Multi-Agent Committee Consensus):
    Hợp nhất 4 phòng ban thẩm định độc lập theo chuẩn Hedge Fund:
    1. Phòng Cấu Trúc Kỹ Thuật (Technical Agent): Stan Weinstein Stage 2 & Minervini Trend Template.
       - PHỦ QUYẾT TUYỆT ĐỐI (VETO 100%) cổ phiếu Downtrend Giai đoạn 4 (Giá dưới MA50 dốc xuống & MA50 < MA200).
    2. Phòng Dòng Tiền Lớn (Smart Money / VSA Agent):
       - Nhánh A (SEPA Pivot Breakout): Giá vượt đỉnh N phiên kèm Khối lượng bùng nổ (Vol >= vol_factor x TB20).
       - Nhánh B (Wyckoff Spring Bottom Reversal): RSI đảo chiều nảy từ vùng quá bán + Nến xanh xác nhận + Volume gom hàng lớn.
       - Nhánh C (Pullback MA20 in Stage 2): Test hỗ trợ động MA20 thành công với vol cạn kiệt.
    3. Phòng Quản Trị Rủi Ro (Risk Agent): Khóa hòa vốn, Trailing Stop, Cooldown sau cắt lỗ (cấu hình ở Backtester).
    Mọi ngưỡng đều là tham số để Vòng Lặp Tự Học có thể hiệu chỉnh theo từng mã.
    """
    def __init__(self, pivot_lookback: int = 20, vol_factor: float = 1.25,
                 spring_rsi: float = 38.0, spring_vol: float = 1.35, exit_buffer_pct: float = 4.0):
        super().__init__("🏛️ Hội Đồng Định Chế (Multi-Agent Consensus & VETO Stage 4)", {
            "pivot_lookback": pivot_lookback,
            "vol_factor": vol_factor,
            "spring_rsi": spring_rsi,
            "spring_vol": spring_vol,
            "exit_buffer_pct": exit_buffer_pct,
        })
        self.pivot_lookback = int(pivot_lookback)
        self.vol_factor = float(vol_factor)
        self.spring_rsi = float(spring_rsi)
        self.spring_vol = float(spring_vol)
        self.exit_buffer = float(exit_buffer_pct) / 100.0

    def generate_signals(self, df: pd.DataFrame) -> pd.DataFrame:
        df = _ensure_indicators(df)
        df["signal"] = 0

        close = df["close"]
        open_p = df.get("open", close)
        high = df.get("high", close)
        low = df.get("low", close)
        sma20 = df.get("sma_20", close)
        sma50 = df.get("sma_50", close)
        sma200 = df.get("sma_200", close)
        vol_ratio = df.get("vol_ratio", pd.Series(1.0, index=df.index))
        rsi = df.get("rsi", pd.Series(50.0, index=df.index))
        prev_rsi = rsi.shift(1).fillna(rsi)
        prev_close = close.shift(1).fillna(close)

        # 1. BỘ LỌC PHỦ QUYẾT TẬP TRUNG (STAGE 4 VETO)
        is_stage4 = _stage4_mask(close, sma50, sma200)

        # 2. CHỐNG ĐU ĐỈNH (ANTI-CHASING HIGHS)
        not_extended = (close <= sma20 * 1.045) & (close <= sma50 * 1.15) & (rsi <= 68)

        # 3. ĐIỂM MUA VSA / SMC SMART MONEY & DÒNG TIỀN TẠO LẬP (MCDX BANKER)
        buy_bottom = df.get("buy_bottom_signal", pd.Series(False, index=df.index))
        sell_top = df.get("sell_top_signal", pd.Series(False, index=df.index))
        mcdx_b = df.get("mcdx_banker", pd.Series(0.0, index=df.index))
        smc_pos = df.get("smc_pos_pct", pd.Series(50.0, index=df.index))

        # Nhánh 1: Tín hiệu gom hàng định chế tại vùng chiết khấu
        smart_discount_buy = (buy_bottom | ((smc_pos <= 48.0) & (close > open_p) & (mcdx_b >= 10.0))) & (~is_stage4)

        # Nhánh 2: Wyckoff Spring nảy từ vùng quá bán có nến xanh
        green_candle = close > open_p
        rsi_bounce = (prev_rsi <= self.spring_rsi) & (rsi > prev_rsi + 3.0)
        spring_buy = (rsi_bounce) & (green_candle) & (vol_ratio >= self.spring_vol) & (~is_stage4)

        # Nhánh 3: Pullback retest MA20 thành công trong Uptrend (không mua đu đỉnh)
        sma20_slope_up = sma20 >= sma20.shift(2)
        pullback_buy = (low <= sma20 * 1.015) & (close > sma20) & (close > open_p) & (close >= prev_close) & (close > sma50) & (sma20_slope_up) & (vol_ratio <= 1.5) & (rsi >= 45) & (rsi <= 65) & not_extended & (~is_stage4)

        buy_cond = smart_discount_buy | spring_buy | pullback_buy

        # ĐIỀU KIỆN THOÁT LỆNH: Tín hiệu phân phối đỉnh (sell_top_signal), gãy MA20 đệm hoặc RSI quá mua cực đại
        sell_cond = sell_top | (close < sma20 * (1 - self.exit_buffer)) | ((rsi >= 85.0) & (close < open_p))

        df.loc[buy_cond, "signal"] = 1
        df.loc[sell_cond & (~buy_cond), "signal"] = -1
        return df


class VSASMCStrategy(BaseStrategy):
    """
    Chiến lược Wyckoff VSA + Smart Money Concepts (SMC):
    - Mua tại Vùng Chiết Khấu (SMC Discount <= discount_threshold) hoặc Wyckoff CHoCH Breakout có Volume.
    - Thoát khi gãy MA20 (trừ đệm) hoặc RSI quá mua cực đại.
    """
    def __init__(self, discount_threshold: float = 35.0, premium_threshold: float = 75.0,
                 choch_vol: float = 1.25, exit_buffer_pct: float = 3.0):
        super().__init__("Wyckoff VSA & SMC Order Flow", {
            "discount_threshold": discount_threshold,
            "premium_threshold": premium_threshold,
            "choch_vol": choch_vol,
            "exit_buffer_pct": exit_buffer_pct,
        })
        self.discount_thresh = float(discount_threshold)
        self.premium_thresh = float(premium_threshold)
        self.choch_vol = float(choch_vol)
        self.exit_buffer = float(exit_buffer_pct) / 100.0

    def generate_signals(self, df: pd.DataFrame) -> pd.DataFrame:
        df = _ensure_indicators(df)
        df["signal"] = 0
        close = df["close"]
        open_p = df.get("open", close)
        sma20 = df.get("sma_20", close)
        sma50 = df.get("sma_50", close)
        sma200 = df.get("sma_200", close)
        is_stage4 = _stage4_mask(close, sma50, sma200)

        if "smc_pos_pct" in df.columns:
            green_candle = close >= open_p
            buy_cond = (df["smc_pos_pct"] <= self.discount_thresh) & (df["rsi"] >= 30.0) & (green_candle) & (~is_stage4)
            buy_cond = buy_cond | ((close > sma20) & (df.get("vol_ratio", 1.0) >= self.choch_vol) & (close > sma50) & (~is_stage4))
            sell_cond = (close < sma20 * (1 - self.exit_buffer)) | ((df["rsi"] >= 85.0) & (close < open_p))
            df.loc[buy_cond, "signal"] = 1
            df.loc[sell_cond & (~buy_cond), "signal"] = -1
        return df


class MinerviniVCPStrategy(BaseStrategy):
    """
    Chiến lược Minervini VCP & SEPA Stage 2 Breakout:
    - Mua khi bứt phá điểm Pivot N phiên kèm khối lượng lớn (Volume >= vol_factor x TB20).
    - Thoát khi gãy MA50 (trừ đệm) hoặc RSI quá mua cực đại kèm nến đỏ.
    """
    def __init__(self, pivot_lookback: int = 20, vol_factor: float = 1.35, exit_buffer_pct: float = 4.0):
        super().__init__("Mark Minervini SEPA & VCP Breakout", {
            "pivot_lookback": pivot_lookback,
            "vol_factor": vol_factor,
            "exit_buffer_pct": exit_buffer_pct,
        })
        self.pivot_lookback = int(pivot_lookback)
        self.vol_factor = float(vol_factor)
        self.exit_buffer = float(exit_buffer_pct) / 100.0

    def generate_signals(self, df: pd.DataFrame) -> pd.DataFrame:
        df = _ensure_indicators(df)
        df["signal"] = 0
        close = df["close"]
        open_p = df.get("open", close)
        high = df.get("high", close)
        low = df.get("low", close)
        pivot = high.rolling(self.pivot_lookback).max().shift(1)
        sma20 = df.get("sma_20", close)
        sma50 = df.get("sma_50", close)
        sma200 = df.get("sma_200", close)
        vol_ratio = df.get("vol_ratio", pd.Series(1.0, index=df.index))
        rsi = df.get("rsi", pd.Series(50.0, index=df.index))
        is_stage4 = _stage4_mask(close, sma50, sma200)

        # Chống mua đu đỉnh & kiểm tra độ chặt của nền giá VCP (10 phiên trước <= 16%)
        not_extended = (close <= sma20 * 1.045) & (close <= sma50 * 1.15) & (rsi <= 68)
        base_range = (high.shift(1).rolling(10).max() - low.shift(1).rolling(10).min()) / close
        tight_base = base_range <= 0.16

        buy_cond = (close >= pivot * 0.995) & (vol_ratio >= self.vol_factor) & (close >= sma50) & (close > sma20) & not_extended & tight_base & (~is_stage4)
        sell_cond = (close < sma50 * (1 - self.exit_buffer)) | ((rsi >= 85.0) & (close < open_p))
        df.loc[buy_cond, "signal"] = 1
        df.loc[sell_cond & (~buy_cond), "signal"] = -1
        return df


class Stage2TrendRiderStrategy(BaseStrategy):
    """
    Chiến lược Bám Xu Hướng Giai Đoạn 2 (Stan Weinstein Stage 2 Trend Rider + Minervini Trend Template):
    - Khắt khe Stage 2: Giá > MA50 > MA150 > MA200 và MA200 không dốc xuống.
    - Điểm vào lệnh chuẩn theo nguyên lý Bất đối xứng Lợi nhuận/Rủi ro:
      1. Mua tại chân sóng điều chỉnh (Vùng Chiết Khấu smc_pos_pct <= discount_threshold) trong Stage 2.
      2. Mua khi giá nảy lại từ hỗ trợ động MA20/MA50 kèm nến xanh xác nhận (Low Risk Retest Entry).
      3. Bứt phá CHoCH/Pivot có khối lượng dòng tiền lớn xác nhận.
    - Điểm thoát lệnh: Gãy MA20 trừ đệm, hoặc kích hoạt Trailing Stop để gồng trọn siêu sóng.
    """
    def __init__(self, discount_threshold: float = 35.0, choch_vol: float = 1.2, exit_buffer_pct: float = 3.0):
        super().__init__("🏆 Stage 2 Trend Rider (Bám Xu Hướng Weinstein & Minervini)", {
            "discount_threshold": float(discount_threshold),
            "choch_vol": float(choch_vol),
            "exit_buffer_pct": float(exit_buffer_pct),
        })
        self.discount_thresh = float(discount_threshold)
        self.choch_vol = float(choch_vol)
        self.exit_buffer = float(exit_buffer_pct) / 100.0

    def generate_signals(self, df: pd.DataFrame) -> pd.DataFrame:
        df = _ensure_indicators(df)
        df["signal"] = 0
        close = df["close"]
        open_p = df.get("open", close)
        sma20 = df.get("sma_20", close)
        sma50 = df.get("sma_50", close)
        sma200 = df.get("sma_200", close)
        vol_r = df.get("vol_ratio", pd.Series(1.0, index=df.index))
        rsi = df.get("rsi", pd.Series(50.0, index=df.index))
        smc_pos = df.get("smc_pos_pct", pd.Series(50.0, index=df.index))
        is_stage4 = _stage4_mask(close, sma50, sma200)

        # Stage 2 Uptrend: Giá trên MA50 và không thuộc Downtrend Stage 4
        stage2_uptrend = (close > sma50) & (sma50 >= sma50.shift(10) * 0.99) & (~is_stage4)
        green_candle = close >= open_p

        # Điểm mua 1: Mua tại chân sóng chiết khấu trong Uptrend (R:R cực cao)
        buy_discount = (smc_pos <= self.discount_thresh) & (rsi >= 30.0) & green_candle & stage2_uptrend
        # Điểm mua 2: CHoCH breakout vượt MA20 có dòng tiền bùng nổ
        buy_choch = (close > sma20) & (vol_r >= self.choch_vol) & stage2_uptrend & green_candle

        buy_cond = buy_discount | buy_choch
        sell_cond = (close < sma20 * (1 - self.exit_buffer)) | ((rsi >= 85.0) & (close < open_p))

        df.loc[buy_cond, "signal"] = 1
        df.loc[sell_cond & (~buy_cond), "signal"] = -1
        return df


class HighRiskBottomFishingStrategy(BaseStrategy):
    """
    Chiến lược Mạo Hiểm: Bắt Đáy Chiết Khấu Sâu & Wyckoff Spring (High Risk - High Return):
    - VETO Phủ quyết tuyệt đối nếu cổ phiếu đang Downtrend Stage 4.
    - Bắt buộc có nến xanh đảo chiều (Close > Open).
    - RSI nảy lên từ vùng quá bán (RSI > prev_RSI + 2.5).
    - Volume bùng nổ xác nhận lực cầu bắt đáy (Vol >= vol_confirm x TB20).
    """
    def __init__(self, rsi_oversold: float = 35.0, take_profit_target: float = 15.0,
                 vol_confirm: float = 1.25, rsi_exit: float = 68.0):
        super().__init__("Mạo Hiểm Bắt Đáy (High Risk - High Return)", {
            "rsi_oversold": rsi_oversold,
            "take_profit_target": take_profit_target,
            "vol_confirm": vol_confirm,
            "rsi_exit": rsi_exit,
        })
        self.rsi_oversold = float(rsi_oversold)
        self.vol_confirm = float(vol_confirm)
        self.rsi_exit = float(rsi_exit)

    def generate_signals(self, df: pd.DataFrame) -> pd.DataFrame:
        df = _ensure_indicators(df)
        df["signal"] = 0
        close = df["close"]
        open_p = df.get("open", close)
        sma50 = df.get("sma_50", close)
        sma200 = df.get("sma_200", close)
        vol_ratio = df.get("vol_ratio", pd.Series(1.0, index=df.index))
        rsi = df.get("rsi", pd.Series(50.0, index=df.index))
        prev_rsi = rsi.shift(1).fillna(rsi)
        is_stage4 = _stage4_mask(close, sma50, sma200)

        green_candle = close > open_p
        rsi_bounce = (prev_rsi <= self.rsi_oversold) & (rsi > prev_rsi + 2.5)
        buy_cond = rsi_bounce & green_candle & (vol_ratio >= self.vol_confirm) & (~is_stage4)
        sell_cond = (rsi >= self.rsi_exit)
        if "sma_20" in df.columns:
            sell_cond = sell_cond | (close >= df["sma_20"] * 1.05)

        df.loc[buy_cond, "signal"] = 1
        df.loc[sell_cond, "signal"] = -1
        return df


class AdaptiveSuperTrendStrategy(BaseStrategy):
    """
    Chiến lược Adaptive SuperTrend & ATR Volatility Channel Breakout:
    - Thích ứng động theo biên độ biến động ATR thực tế của từng mã.
    - Giữ vị thế xuyên suốt sóng lớn (SuperTrend xanh), không bị rũ bỏ trong nhịp chỉnh 8-12%.
    - Phủ quyết tuyệt đối nếu cổ phiếu đang trong Downtrend Stage 4.
    """
    def __init__(self, atr_period: int = 14, multiplier: float = 2.5):
        super().__init__("Adaptive SuperTrend & ATR Volatility Channel", {
            "atr_period": int(atr_period),
            "multiplier": float(multiplier)
        })
        self.atr_period = int(atr_period)
        self.multiplier = float(multiplier)

    def generate_signals(self, df: pd.DataFrame) -> pd.DataFrame:
        df = _ensure_indicators(df)
        df["signal"] = 0
        close = df["close"]
        high = df.get("high", close)
        low = df.get("low", close)
        open_p = df.get("open", close)
        sma50 = df.get("sma_50", close)
        sma200 = df.get("sma_200", close)
        is_stage4 = _stage4_mask(close, sma50, sma200)

        tr1 = high - low
        tr2 = (high - close.shift(1)).abs()
        tr3 = (low - close.shift(1)).abs()
        tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
        atr = tr.rolling(self.atr_period, min_periods=5).mean().bfill()
        hl2 = (high + low) / 2.0

        upper_band = hl2 + self.multiplier * atr
        lower_band = hl2 - self.multiplier * atr

        n = len(df)
        st_lower = lower_band.copy()
        st_upper = upper_band.copy()
        trend = np.ones(n, dtype=int)

        for i in range(1, n):
            if close.iloc[i-1] > st_lower.iloc[i-1]:
                st_lower.iloc[i] = max(st_lower.iloc[i], st_lower.iloc[i-1])
            if close.iloc[i-1] < st_upper.iloc[i-1]:
                st_upper.iloc[i] = min(st_upper.iloc[i], st_upper.iloc[i-1])

            if trend[i-1] == 1:
                if close.iloc[i] < st_lower.iloc[i]:
                    trend[i] = -1
                else:
                    trend[i] = 1
            else:
                if close.iloc[i] > st_upper.iloc[i]:
                    trend[i] = 1
                else:
                    trend[i] = -1

        df["st_trend"] = trend
        df["st_lower"] = st_lower

        buy_cond = ((trend == 1) & (pd.Series(trend, index=df.index).shift(1) == -1) & (~is_stage4))
        bounce_cond = (trend == 1) & (low <= st_lower * 1.02) & (close > open_p) & (close > close.shift(1)) & (~is_stage4)
        buy_cond = buy_cond | bounce_cond
        sell_cond = (trend == -1) & (pd.Series(trend, index=df.index).shift(1) == 1)

        df.loc[buy_cond, "signal"] = 1
        df.loc[sell_cond & (~buy_cond), "signal"] = -1
        return df


class InstitutionalSmartMoneyStrategy(BaseStrategy):
    """
    Chiến lược Dòng Tiền Lớn Định Chế (Institutional Smart Money & Order Flow):
    - Khảo sát dòng tiền tạo lập (MCDX Banker) + Vùng chiết khấu sâu (SMC Discount Zone).
    - Mua tại điểm hấp thụ gom hàng của dòng tiền lớn (Stopping Volume / VSA Spring).
    - Thoát lệnh khi dòng tiền lớn phân phối (MCDX Banker rút mạnh hoặc vùng Premium cực đại).
    - Phủ quyết tuyệt đối Downtrend Stage 4 để bảo toàn 100% vốn (như FPT, SSI, MWG).
    """
    def __init__(self, discount_threshold: float = 48.0, min_banker: float = 10.0, exit_buffer_pct: float = 3.0):
        super().__init__("🏛️ Institutional Smart Money & Order Flow", {
            "discount_threshold": float(discount_threshold),
            "min_banker": float(min_banker),
            "exit_buffer_pct": float(exit_buffer_pct),
        })
        self.discount_thresh = float(discount_threshold)
        self.min_banker = float(min_banker)
        self.exit_buffer = float(exit_buffer_pct) / 100.0

    def generate_signals(self, df: pd.DataFrame) -> pd.DataFrame:
        df = _ensure_indicators(df)
        df["signal"] = 0
        close = df["close"]
        open_p = df.get("open", close)
        sma20 = df.get("sma_20", close)
        sma50 = df.get("sma_50", close)
        sma200 = df.get("sma_200", close)
        is_stage4 = _stage4_mask(close, sma50, sma200)

        buy_sig = df.get("buy_bottom_signal", pd.Series(False, index=df.index))
        sell_sig = df.get("sell_top_signal", pd.Series(False, index=df.index))
        mcdx_b = df.get("mcdx_banker", pd.Series(0.0, index=df.index))
        smc_pos = df.get("smc_pos_pct", pd.Series(50.0, index=df.index))

        smart_buy = (buy_sig | ((smc_pos <= self.discount_thresh) & (close > open_p) & (mcdx_b >= self.min_banker))) & (~is_stage4)
        smart_sell = sell_sig | ((close < sma20 * (1 - self.exit_buffer)) & (close < sma50))

        df.loc[smart_buy, "signal"] = 1
        df.loc[smart_sell & (~smart_buy), "signal"] = -1
        return df


class DualMomentumStrategy(BaseStrategy):
    """
    Chiến lược Dual-Momentum Alpha (Sức Mạnh Giá RS Minervini & Dòng Tiền Tích Lũy):
    - Minervini RS (Relative Strength momentum): Đo lường đà bứt phá 60 phiên.
    - Bộ lọc: Chỉ mua khi giá nằm trên MA50, MA50 > MA200 và tuyệt đối không thuộc Stage 4.
    - Thoát lệnh khi gãy MA50 trừ đệm hoặc RS suy yếu dưới ngưỡng an toàn.
    """
    def __init__(self, mom_period: int = 60, min_rs: float = 70.0, exit_buffer_pct: float = 3.0):
        super().__init__("🎯 Dual-Momentum Alpha (RS & Volume Flow)", {
            "mom_period": int(mom_period),
            "min_rs": float(min_rs),
            "exit_buffer_pct": float(exit_buffer_pct),
        })
        self.mom_period = int(mom_period)
        self.min_rs = float(min_rs)
        self.exit_buffer = float(exit_buffer_pct) / 100.0

    def generate_signals(self, df: pd.DataFrame) -> pd.DataFrame:
        df = _ensure_indicators(df)
        df["signal"] = 0
        close = df["close"]
        open_p = df.get("open", close)
        sma20 = df.get("sma_20", close)
        sma50 = df.get("sma_50", close)
        sma200 = df.get("sma_200", close)
        is_stage4 = _stage4_mask(close, sma50, sma200)

        roc = (close / close.shift(self.mom_period) - 1.0) * 100.0
        rs_score = roc.rolling(120, min_periods=20).rank(pct=True) * 100.0

        vol_r = df.get("vol_ratio", pd.Series(1.0, index=df.index))
        uptrend = (close > sma50) & (sma50 > sma200)

        buy_cond = (rs_score >= self.min_rs) & (close > sma20) & (vol_r >= 1.15) & (close > open_p) & uptrend & (~is_stage4)
        sell_cond = (close < sma50 * (1 - self.exit_buffer)) | (rs_score <= 35.0)

        df.loc[buy_cond, "signal"] = 1
        df.loc[sell_cond & (~buy_cond), "signal"] = -1
        return df


class SMCOrderBlockFVGStrategy(BaseStrategy):
    """
    Chiến lược Định Chế SMC: Khối Lệnh Order Block & Lấp Khoảng Trống FVG (Josh Attridge ICT Enhancements):
    - Khối lệnh Gom hàng của Big Boy (Bullish Order Block) & Vùng mất cân bằng cung cầu (Fair Value Gap).
    - Điểm vào lệnh chuẩn Sniper: Khi giá quay lại kiểm định (Mitigation Retest) vùng Order Block hoặc FVG.
    - Điều kiện lọc: Stage 2 Uptrend (hoặc MA50 dốc lên), nến xanh nảy lên (Close >= Open).
    - VETO Phủ quyết tuyệt đối nếu cổ phiếu đang trong Downtrend Stage 4.
    - Thoát lệnh: Gãy MA20 trừ biên đệm hoặc Trailing Stop bảo toàn lợi nhuận.
    """
    def __init__(self, discount_threshold: float = 48.0, min_vol_ratio: float = 1.15, exit_buffer_pct: float = 3.0):
        super().__init__("💎 SMC Order Block & FVG Mitigation", {
            "discount_threshold": float(discount_threshold),
            "min_vol_ratio": float(min_vol_ratio),
            "exit_buffer_pct": float(exit_buffer_pct),
        })
        self.discount_thresh = float(discount_threshold)
        self.min_vol = float(min_vol_ratio)
        self.exit_buffer = float(exit_buffer_pct) / 100.0

    def generate_signals(self, df: pd.DataFrame) -> pd.DataFrame:
        df = _ensure_indicators(df)
        df["signal"] = 0
        close = df["close"]
        open_p = df.get("open", close)
        sma20 = df.get("sma_20", close)
        sma50 = df.get("sma_50", close)
        sma200 = df.get("sma_200", close)
        vol_r = df.get("vol_ratio", pd.Series(1.0, index=df.index))
        smc_pos = df.get("smc_pos_pct", pd.Series(50.0, index=df.index))
        is_stage4 = _stage4_mask(close, sma50, sma200)

        ob_retest = df.get("smc_ob_retest_buy", pd.Series(False, index=df.index))
        fvg_retest = df.get("smc_fvg_retest_buy", pd.Series(False, index=df.index))
        choch = df.get("smc_choch_bull", pd.Series(False, index=df.index))

        uptrend = (close > sma50) | (smc_pos <= self.discount_thresh)
        green_rebound = (close >= open_p) & (vol_r >= self.min_vol)

        smc_entry = (ob_retest | fvg_retest | (choch & (close > sma20))) & uptrend & green_rebound & (~is_stage4)
        smc_exit = (close < sma20 * (1 - self.exit_buffer)) | (df.get("rsi", pd.Series(50, index=df.index)) >= 85.0)

        df.loc[smc_entry, "signal"] = 1
        df.loc[smc_exit & (~smc_entry), "signal"] = -1
        return df


class SMCLiquiditySweepCHoCHStrategy(BaseStrategy):
    """
    Chiến lược Định Chế SMC: Săn Thanh Khoản Đáy & Bứt Phá Đảo Chiều (Liquidity Sweep & CHoCH Reversal):
    - Nhận diện cú bẫy săn thanh khoản (Liquidity Hunt / Wyckoff Spring): Giá quét thủng đáy Swing Low
      khiến retail cắt lỗ hàng loạt, rồi dòng tiền lớn hấp thụ rút chân đảo chiều.
    - Xác nhận bứt phá cấu trúc thay đổi tính chất (Change of Character - CHoCH).
    - Bộ lọc rủi ro: Không bị VETO Stage 4, nến xanh tăng giá nảy từ vùng hỗ trợ.
    """
    def __init__(self, min_vol_ratio: float = 1.10, exit_buffer_pct: float = 3.0):
        super().__init__("🐋 SMC Liquidity Sweep & CHoCH Reversal", {
            "min_vol_ratio": float(min_vol_ratio),
            "exit_buffer_pct": float(exit_buffer_pct),
        })
        self.min_vol = float(min_vol_ratio)
        self.exit_buffer = float(exit_buffer_pct) / 100.0

    def generate_signals(self, df: pd.DataFrame) -> pd.DataFrame:
        df = _ensure_indicators(df)
        df["signal"] = 0
        close = df["close"]
        open_p = df.get("open", close)
        sma20 = df.get("sma_20", close)
        sma50 = df.get("sma_50", close)
        sma200 = df.get("sma_200", close)
        vol_r = df.get("vol_ratio", pd.Series(1.0, index=df.index))
        is_stage4 = _stage4_mask(close, sma50, sma200)

        liq_sweep = df.get("smc_liq_sweep_bull", pd.Series(False, index=df.index))
        choch = df.get("smc_choch_bull", pd.Series(False, index=df.index))
        bos = df.get("smc_bos_bull", pd.Series(False, index=df.index))

        entry_cond = (liq_sweep | choch | (bos & (close > sma20))) & (close >= open_p) & (vol_r >= self.min_vol) & (~is_stage4)
        exit_cond = (close < sma20 * (1 - self.exit_buffer)) | (df.get("rsi", pd.Series(50, index=df.index)) >= 85.0)

        df.loc[entry_cond, "signal"] = 1
        df.loc[exit_cond & (~entry_cond), "signal"] = -1
        return df


class WhaleOrderFlowStrategy(BaseStrategy):
    """
    Chiến lược Dòng Tiền Cá Mập Đa Tầng (CVD + Footprint + Dynamic Volume Profile + Stage 2):
    - Chỉ mua khi dòng tiền chủ động tích lũy (CVD Uptrend hoặc Phân kỳ dương CVD),
      kết hợp Mất cân bằng mua nội nến (Footprint Buy Imbalance / Absorption)
      và Giá nằm trên vùng giá vốn tổ chức POC (Volume Profile) với POC Slope >= 0.
    - Thoát lệnh nhanh khi xuất hiện Phân kỳ âm CVD hoặc Bán chủ động dưới POC/MA50.
    """
    def __init__(self, min_vol_ratio: float = 1.10, min_fp_delta: float = 20.0, exit_buffer_pct: float = 2.5):
        super().__init__("🐋 Whale Order Flow (CVD + Footprint + Volume Profile)", {
            "min_vol_ratio": float(min_vol_ratio),
            "min_fp_delta": float(min_fp_delta),
            "exit_buffer_pct": float(exit_buffer_pct),
        })
        self.min_vol = float(min_vol_ratio)
        self.min_fp_delta = float(min_fp_delta)
        self.exit_buffer = float(exit_buffer_pct) / 100.0

    def generate_signals(self, df: pd.DataFrame) -> pd.DataFrame:
        df = _ensure_indicators(df)
        df["signal"] = 0
        close = df["close"]
        sma20 = df.get("sma_20", close)
        sma50 = df.get("sma_50", close)
        sma200 = df.get("sma_200", close)
        vol_r = df.get("vol_ratio", pd.Series(1.0, index=df.index))
        is_stage4 = _stage4_mask(close, sma50, sma200)

        cvd_up = df.get("cvd_uptrend", pd.Series(False, index=df.index))
        cvd_div = df.get("cvd_bull_div", pd.Series(False, index=df.index))
        cvd_bear = df.get("cvd_bear_div", pd.Series(False, index=df.index))
        fp_delta = df.get("fp_delta_pct", pd.Series(0.0, index=df.index))
        fp_abs = df.get("fp_absorption_bull", pd.Series(False, index=df.index))
        fp_sell = df.get("fp_sell_imbalance", pd.Series(False, index=df.index))
        vp_poc = df.get("vp_poc", sma20)
        vp_slope = df.get("vp_poc_slope", pd.Series(0.0, index=df.index))
        vp_vah_bo = df.get("vp_vah_breakout", pd.Series(False, index=df.index))

        trend_ok = (close > sma20) & (sma20 >= sma50 * 0.995) & (sma50 >= sma200 * 0.98) & (~is_stage4)
        orderflow_buy = (cvd_up | cvd_div) & ((fp_delta >= self.min_fp_delta) | fp_abs | vp_vah_bo)
        vp_support = (close >= vp_poc * 0.995) & (vp_slope >= 0.0)

        entry_cond = trend_ok & orderflow_buy & vp_support & (vol_r >= self.min_vol)
        exit_cond = (
            (cvd_bear & fp_sell & (close < vp_poc))
            | (close < sma50 * (1 - self.exit_buffer))
        )

        df.loc[entry_cond, "signal"] = 1
        df.loc[exit_cond & (~entry_cond), "signal"] = -1
        return df


class StrategyBacktester:
    """
    Bộ máy mô phỏng kiểm thử giao dịch (Backtester) cho thị trường chứng khoán Việt Nam:
    - Phí giao dịch (0.15%) & Thuế bán cổ phiếu (0.10%), trượt giá (slippage)
    - Chu kỳ T+2.5 (chỉ cho phép bán sau tối thiểu t_plus phiên)
    - Khớp lệnh thực tế: tín hiệu tại giá đóng cửa phiên T -> khớp giá MỞ CỬA phiên T+1 (fill_mode="next_open")
      để loại bỏ look-ahead bias; gap qua điểm dừng lỗ được khớp ở giá mở cửa (bảo thủ).
    - Dừng lỗ / Chốt lời / Khóa hòa vốn / Trailing Stop (ngưỡng kích hoạt cấu hình được)
    - Warm-up chỉ báo: có thể truyền lịch sử dài và chỉ giao dịch trong cửa sổ [eval_start, eval_end].
    """
    def __init__(
        self,
        initial_capital: float = 100_000_000.0,
        stop_loss_pct: float = 5.5,
        take_profit_pct: float = 16.0,
        trailing_stop_pct: float = 3.5,
        breakeven_trigger_pct: float = 4.5,
        loss_cooldown_bars: int = 8,
        commission_rate: float = 0.0015,
        tax_rate: float = 0.0010,
        t_plus: int = 2,
        position_size_pct: float = 1.0,  # 1.0 = All in, 0.33 = 33% vốn cho mỗi lệnh
        enable_stage4_veto: bool = True,
        trail_activation_pct: float = 7.5,
        fill_mode: str = "next_open",
        slippage_pct: float = 0.10,
    ):
        self.initial_capital = initial_capital
        self.stop_loss_pct = stop_loss_pct / 100.0 if stop_loss_pct > 1.0 else stop_loss_pct
        self.take_profit_pct = take_profit_pct / 100.0 if take_profit_pct > 1.0 else take_profit_pct
        self.trailing_stop_pct = trailing_stop_pct / 100.0 if trailing_stop_pct > 1.0 else trailing_stop_pct
        self.breakeven_trigger_pct = breakeven_trigger_pct
        self.trail_activation_pct = float(trail_activation_pct)
        self.loss_cooldown_bars = loss_cooldown_bars
        self.commission_rate = commission_rate
        self.tax_rate = tax_rate
        self.t_plus = t_plus
        self.position_size_pct = position_size_pct
        self.enable_stage4_veto = enable_stage4_veto
        self.fill_mode = fill_mode
        self.slippage = float(slippage_pct) / 100.0

    # ------------------------------------------------------------------
    def prepare_signals(self, df: pd.DataFrame, strategy: BaseStrategy) -> pd.DataFrame:
        """Sinh tín hiệu + áp bộ lọc VETO Stage 4 cấp bộ máy (dùng lại được cho tối ưu hóa)."""
        df_sig = strategy.generate_signals(df)
        if self.enable_stage4_veto:
            close_col = df_sig["close"]
            sma50_col = df_sig.get("sma_50", close_col)
            sma200_col = df_sig.get("sma_200", sma50_col).fillna(sma50_col)
            stage4_veto = _stage4_mask(close_col, sma50_col, sma200_col)
            df_sig.loc[stage4_veto & (df_sig["signal"] == 1), "signal"] = 0
        return df_sig

    @staticmethod
    def _window_indices(times: pd.Series, eval_start=None, eval_end=None):
        n = len(times)
        start, end = 0, n
        if eval_start is not None:
            if isinstance(eval_start, (int, np.integer)):
                start = int(eval_start)
            else:
                ts = pd.to_datetime(times)
                start = int(np.searchsorted(ts.values, np.datetime64(pd.Timestamp(eval_start))))
        if eval_end is not None:
            if isinstance(eval_end, (int, np.integer)):
                end = int(eval_end)
            else:
                ts = pd.to_datetime(times)
                end = int(np.searchsorted(ts.values, np.datetime64(pd.Timestamp(eval_end)), side="right"))
        start = max(0, min(start, n))
        end = max(start, min(end, n))
        return start, end

    def simulate(self, df_sig: pd.DataFrame, level_entry: bool = False, eval_start=None, eval_end=None,
                 build_trades: bool = True):
        """Lõi mô phỏng numpy dùng chung cho backtest và tối ưu hóa (kết quả đồng nhất)."""
        times = df_sig["time"] if "time" in df_sig.columns else pd.Series(range(len(df_sig)))
        start, end = self._window_indices(times, eval_start, eval_end)
        c = df_sig["close"].to_numpy(dtype=float)
        o = df_sig["open"].to_numpy(dtype=float) if "open" in df_sig.columns else c
        h = df_sig["high"].to_numpy(dtype=float) if "high" in df_sig.columns else c
        lo = df_sig["low"].to_numpy(dtype=float) if "low" in df_sig.columns else c
        sig = df_sig["signal"].fillna(0).to_numpy(dtype=int)
        tvals = times.to_numpy()

        sl, tp, ts = self.stop_loss_pct, self.take_profit_pct, self.trailing_stop_pct
        be = self.breakeven_trigger_pct / 100.0 if self.breakeven_trigger_pct > 0 else 0.0
        act = self.trail_activation_pct / 100.0
        comm, tax, slip = self.commission_rate, self.tax_rate, self.slippage
        next_open = self.fill_mode == "next_open"

        cash = float(self.initial_capital)
        pos = 0
        entry_px = 0.0
        entry_idx = 0
        peak = 0.0
        last_exit_idx = -10_000
        last_was_loss = False
        pending_buy = False
        pending_sell = None
        trades = []
        equity = np.empty(end - start, dtype=float)

        def _close_pos(i, px, reason):
            nonlocal cash, pos, entry_px, peak, last_exit_idx, last_was_loss
            gross = pos * px
            net = gross * (1 - comm - tax)
            cost = pos * entry_px * (1 + comm)
            pnl = net - cost
            cash += net
            if build_trades:
                trades.append({
                    "entry_date": _fmt_time(tvals[entry_idx]),
                    "exit_date": _fmt_time(tvals[i]),
                    "entry_price": entry_px,
                    "exit_price": px,
                    "shares": pos,
                    "pnl_vnd": pnl,
                    "pnl_pct": (px - entry_px) / entry_px * 100.0,
                    "holding_days": i - entry_idx,
                    "exit_reason": reason,
                })
            else:
                trades.append({"pnl_vnd": pnl, "pnl_pct": (px - entry_px) / entry_px * 100.0})
            last_exit_idx = i
            last_was_loss = pnl < 0
            pos = 0
            entry_px = 0.0
            peak = 0.0

        def _open_pos(i, px):
            nonlocal cash, pos, entry_px, entry_idx, peak
            if px <= 0 or cash <= px * 100:
                return
            shares = int((cash * self.position_size_pct) // (px * (1 + comm) * 100)) * 100
            if shares >= 100:
                cash -= shares * px * (1 + comm)
                pos = shares
                entry_px = px
                entry_idx = i
                peak = px

        for k, i in enumerate(range(start, end)):
            # 0. Khớp lệnh chờ tại giá mở cửa phiên hiện tại
            if next_open:
                if pending_sell is not None and pos > 0:
                    _close_pos(i, o[i] * (1 - slip), pending_sell)
                pending_sell = None
                if pending_buy and pos == 0:
                    _open_pos(i, o[i] * (1 + slip))
                pending_buy = False

            # 1. Quản trị vị thế trong phiên (chỉ khi đủ T+)
            if pos > 0 and (i - entry_idx) >= self.t_plus:
                reason, px = None, c[i]
                stop_px = entry_px * (1 - sl) if sl > 0 else -1.0
                if sl > 0 and lo[i] <= stop_px:
                    px = min(o[i], stop_px)
                    reason = f"Cắt Lỗ Quản Trị Rủi Ro (-{sl*100:.1f}%)"
                elif tp > 0 and h[i] >= entry_px * (1 + tp):
                    px = max(o[i], entry_px * (1 + tp))
                    reason = f"Chốt Lời Mục Tiêu (+{tp*100:.1f}%)"
                elif be > 0 and peak >= entry_px * (1 + be) and lo[i] <= entry_px * 1.015:
                    px = min(o[i], entry_px * 1.015)
                    reason = "Khóa Hòa Vốn / Bảo Toàn Lãi (+1.5%)"
                elif ts > 0 and peak >= entry_px * (1 + act) and lo[i] <= peak * (1 - ts):
                    px = min(o[i], peak * (1 - ts))
                    reason = f"Trailing Stop Khóa Lãi ({(px-entry_px)/entry_px*100:+.1f}%)"
                elif sig[i] == -1:
                    if next_open:
                        pending_sell = "Tín hiệu Bán (Strategy Exit)"
                    else:
                        px = c[i]
                        reason = "Tín hiệu Bán (Strategy Exit)"
                if reason is not None:
                    _close_pos(i, px, reason)
            if pos > 0:
                peak = max(peak, h[i])

            # 2. Tín hiệu mua mới (edge hoặc level) + cooldown sau cắt lỗ
            if pos == 0 and pending_sell is None:
                prev = sig[i - 1] if i > 0 else 0
                is_entry = sig[i] == 1 and (level_entry or prev != 1)
                cooldown_ok = not (last_was_loss and (i - last_exit_idx) < self.loss_cooldown_bars)
                if is_entry and cooldown_ok and i > last_exit_idx:
                    if next_open:
                        pending_buy = i + 1 < end
                    else:
                        _open_pos(i, c[i])

            equity[k] = cash + pos * c[i]

        return start, end, equity, trades

    def run(self, df: pd.DataFrame, strategy: BaseStrategy, eval_start=None, eval_end=None,
            reflect: bool = True) -> dict:
        """Chạy backtest trên dữ liệu giá OHLCV với chiến lược chỉ định."""
        if df.empty or len(df) < 5:
            return {"error": "Không đủ dữ liệu lịch sử để backtest"}

        df_sig = self.prepare_signals(df, strategy)
        start, end, equity, trades = self.simulate(
            df_sig, level_entry=getattr(strategy, "level_entry", False),
            eval_start=eval_start, eval_end=eval_end, build_trades=True
        )
        win = df_sig.iloc[start:end]
        df_equity = pd.DataFrame({
            "time": win["time"].values if "time" in win.columns else np.arange(start, end),
            "portfolio_value": equity,
            "close_price": win["close"].values,
        })
        metrics = self._calculate_metrics(df_equity, trades)

        reflection = {}
        if reflect:
            try:
                from .reflector_agent import ReflectorAgent
                ticker = df.attrs.get("ticker", "TICKER") if hasattr(df, "attrs") else "TICKER"
                reflection = ReflectorAgent().reflect_on_backtest(ticker, strategy.name, metrics, trades)
            except Exception:
                reflection = {}

        return {
            "strategy_name": strategy.name,
            "params": strategy.params,
            "initial_capital": self.initial_capital,
            "final_value": float(equity[-1]) if len(equity) else self.initial_capital,
            "equity_curve": df_equity,
            "trades": trades,
            "metrics": metrics,
            "reflection": reflection,
            "risk_params": self.risk_params(),
        }

    def risk_params(self) -> dict:
        return {
            "stop_loss_pct": round(self.stop_loss_pct * 100, 2),
            "take_profit_pct": round(self.take_profit_pct * 100, 2),
            "trailing_stop_pct": round(self.trailing_stop_pct * 100, 2),
            "trail_activation_pct": self.trail_activation_pct,
            "breakeven_trigger_pct": self.breakeven_trigger_pct,
        }

    @staticmethod
    def quick_metrics(equity: np.ndarray, closes: np.ndarray, trades: list) -> dict:
        """Chỉ số rút gọn (nhanh) cho vòng tối ưu hóa."""
        if len(equity) == 0:
            return {"ret": 0.0, "mdd": 0.0, "n": 0, "pf": 1.0, "bh": 0.0}
        ret = (equity[-1] / equity[0] - 1) * 100.0 if equity[0] > 0 else 0.0
        cm = np.maximum.accumulate(equity)
        mdd = float(np.max((cm - equity) / cm)) * 100.0
        gains = sum(t["pnl_vnd"] for t in trades if t["pnl_vnd"] > 0)
        losses = -sum(t["pnl_vnd"] for t in trades if t["pnl_vnd"] <= 0)
        pf = gains / losses if losses > 0 else (5.0 if gains > 0 else 1.0)
        bh = (closes[-1] / closes[0] - 1) * 100.0 if closes[0] > 0 else 0.0
        return {"ret": ret, "mdd": mdd, "n": len(trades), "pf": min(pf, 5.0), "bh": bh}

    def _calculate_metrics(self, df_equity: pd.DataFrame, trades: list) -> dict:
        """Tính toán các chỉ số đánh giá hiệu năng chiến lược."""
        if df_equity.empty:
            return {}

        init_val = self.initial_capital
        final_val = df_equity.iloc[-1]["portfolio_value"]
        total_return_pct = ((final_val - init_val) / init_val) * 100.0

        first_close = df_equity.iloc[0]["close_price"]
        last_close = df_equity.iloc[-1]["close_price"]
        benchmark_return_pct = ((last_close - first_close) / first_close) * 100.0 if first_close > 0 else 0.0

        values = df_equity["portfolio_value"].values
        cummax = np.maximum.accumulate(values)
        drawdowns = (values - cummax) / cummax
        max_drawdown_pct = abs(float(np.min(drawdowns))) * 100.0 if len(drawdowns) > 0 else 0.0

        total_trades = len(trades)
        winning_trades = [t for t in trades if t["pnl_vnd"] > 0]
        losing_trades = [t for t in trades if t["pnl_vnd"] <= 0]
        win_rate = (len(winning_trades) / total_trades * 100.0) if total_trades > 0 else 0.0
        total_gain = sum(t["pnl_vnd"] for t in winning_trades)
        total_loss = abs(sum(t["pnl_vnd"] for t in losing_trades))
        profit_factor = (total_gain / total_loss) if total_loss > 0 else (99.0 if total_gain > 0 else 1.0)
        avg_gain_pct = (sum(t["pnl_pct"] for t in winning_trades) / len(winning_trades)) if winning_trades else 0.0
        avg_loss_pct = (sum(t["pnl_pct"] for t in losing_trades) / len(losing_trades)) if losing_trades else 0.0

        df_equity["daily_return"] = df_equity["portfolio_value"].pct_change().fillna(0)
        mean_ret = df_equity["daily_return"].mean()
        std_ret = df_equity["daily_return"].std()
        sharpe_ratio = (mean_ret / std_ret * np.sqrt(252)) if std_ret > 0 else 0.0

        return {
            "total_return_pct": round(total_return_pct, 2),
            "benchmark_return_pct": round(benchmark_return_pct, 2),
            "alpha_pct": round(total_return_pct - benchmark_return_pct, 2),
            "max_drawdown_pct": round(max_drawdown_pct, 2),
            "win_rate_pct": round(win_rate, 1),
            "profit_factor": round(profit_factor, 2),
            "sharpe_ratio": round(sharpe_ratio, 2),
            "total_trades": total_trades,
            "win_count": len(winning_trades),
            "loss_count": len(losing_trades),
            "avg_gain_pct": round(avg_gain_pct, 2),
            "avg_loss_pct": round(avg_loss_pct, 2)
        }

    def analyze_mistakes_and_self_learn(
        self,
        backtest_result: dict,
        symbol: str = "TCM",
        df_history: pd.DataFrame = None,
        current_strategy: BaseStrategy = None,
        baseline_ctx: dict = None,
        eval_start=None,
    ) -> dict:
        """
        VÒNG LẶP PHẢN TƯ & TỰ HỌC THÍCH NGHI (Walk-Forward Adaptive Optimizer):
        Ủy quyền cho `adaptive_optimizer.optimize_symbol` — tối ưu tham số TỪNG bộ lọc trên các fold
        in-sample, đánh giá out-of-sample trên cửa sổ backtest, lưu cấu hình đã học theo mã.
        """
        from trading_agent.adaptive_optimizer import optimize_symbol, key_for_strategy
        if df_history is None or df_history.empty:
            from trading_agent.data_engine import DataEngine
            df_history = DataEngine().get_history(symbol, days=1500)
        if baseline_ctx is None:
            baseline_ctx = {
                "strategy_key": key_for_strategy(current_strategy) if current_strategy else "committee",
                "signal_params": dict(current_strategy.params) if current_strategy else {},
                "risk_params": self.risk_params(),
            }
        return optimize_symbol(
            symbol=symbol,
            df_full=df_history,
            eval_start=eval_start,
            baseline_ctx=baseline_ctx,
            baseline_result=backtest_result,
            initial_capital=self.initial_capital,
            position_size_pct=self.position_size_pct,
        )


def _fmt_time(t) -> str:
    try:
        return pd.Timestamp(t).strftime("%Y-%m-%d")
    except Exception:
        return str(t)
