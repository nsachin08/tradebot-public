import numpy as np
import pandas as pd

from .BaseIndicator import Indicator


class RSI(Indicator):
    """
    Relative Strength Index (RSI) Indicator.
    Momentum oscillator measuring speed and magnitude of price changes.
    - RSI > 70: Overbought
    - RSI < 30: Oversold
    
    Extremely popular for Indian stocks, especially for intraday
    and swing trading on NIFTY50, Bank Nifty constituents.
    """

    def __init__(self, data: pd.DataFrame, period: int = 14):
        super().__init__(data, period)

    def calculate(self):
        close = self.data["Close"]
        delta = close.diff()

        gain = delta.where(delta > 0, 0.0)
        loss = (-delta).where(delta < 0, 0.0)

        # Wilder's smoothing (EWM with alpha = 1/period)
        avg_gain = gain.ewm(alpha=1.0 / self.period, min_periods=self.period, adjust=False).mean()
        avg_loss = loss.ewm(alpha=1.0 / self.period, min_periods=self.period, adjust=False).mean()

        rs = avg_gain / avg_loss
        rsi = 100 - (100 / (1 + rs))

        self.data["RSI"] = rsi
        self.values = rsi
        self._is_calculated = True

    def is_overbought(self, threshold: float = 70.0, index: int = -1) -> bool:
        vals = self.get_values()
        return float(vals.iloc[index]) > threshold

    def is_oversold(self, threshold: float = 30.0, index: int = -1) -> bool:
        vals = self.get_values()
        return float(vals.iloc[index]) < threshold

    def is_bullish(self, index: int = -1) -> bool:
        """Bullish when RSI crosses above 30 (leaving oversold)."""
        vals = self.get_values()
        if index == 0 or abs(index) >= len(vals):
            return False
        return float(vals.iloc[index]) > 30 and float(vals.iloc[index - 1]) <= 30

    def is_bearish(self, index: int = -1) -> bool:
        """Bearish when RSI crosses below 70 (leaving overbought)."""
        vals = self.get_values()
        if index == 0 or abs(index) >= len(vals):
            return False
        return float(vals.iloc[index]) < 70 and float(vals.iloc[index - 1]) >= 70

    def divergence_bullish(self, lookback: int = 14) -> pd.Series:
        """
        Detect bullish divergence: price makes lower low but RSI makes higher low.
        Useful for identifying potential reversals in Indian mid-cap stocks.
        """
        vals = self.get_values()
        close = self.data["Close"]
        result = pd.Series(False, index=self.data.index)
        for i in range(lookback, len(close)):
            price_low = close.iloc[i] < close.iloc[i - lookback:i].min()
            rsi_higher = vals.iloc[i] > vals.iloc[i - lookback:i].min()
            if price_low and rsi_higher:
                result.iloc[i] = True
        return result

    def divergence_bearish(self, lookback: int = 14) -> pd.Series:
        """
        Detect bearish divergence: price makes higher high but RSI makes lower high.
        """
        vals = self.get_values()
        close = self.data["Close"]
        result = pd.Series(False, index=self.data.index)
        for i in range(lookback, len(close)):
            price_high = close.iloc[i] > close.iloc[i - lookback:i].max()
            rsi_lower = vals.iloc[i] < vals.iloc[i - lookback:i].max()
            if price_high and rsi_lower:
                result.iloc[i] = True
        return result

    def __repr__(self):
        return f"<RSI(period={self.period})>"
