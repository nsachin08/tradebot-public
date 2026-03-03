import numpy as np
import pandas as pd

from .BaseIndicator import Indicator


class SuperTrend(Indicator):
    """
    SuperTrend Indicator.
    Trend-following indicator based on ATR that generates clear
    buy and sell signals.
    
    - When price is above SuperTrend: Uptrend (BUY)
    - When price is below SuperTrend: Downtrend (SELL)
    
    Very popular among Indian retail traders for NIFTY, Bank Nifty,
    and individual stock trading. Works well with 10,3 or 7,3 settings.
    """

    def __init__(self, data: pd.DataFrame, period: int = 10, multiplier: float = 3.0):
        self.multiplier = multiplier
        super().__init__(data, period)

    def calculate(self):
        high = self.data["High"]
        low = self.data["Low"]
        close = self.data["Close"]

        # Calculate ATR
        prev_close = close.shift(1)
        tr1 = high - low
        tr2 = (high - prev_close).abs()
        tr3 = (low - prev_close).abs()
        true_range = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
        atr = true_range.ewm(alpha=1.0 / self.period, min_periods=self.period, adjust=False).mean()

        # Basic upper and lower bands
        hl2 = (high + low) / 2
        basic_upper = hl2 + (self.multiplier * atr)
        basic_lower = hl2 - (self.multiplier * atr)

        # Initialize SuperTrend arrays
        n = len(close)
        upper_band = np.zeros(n)
        lower_band = np.zeros(n)
        supertrend = np.zeros(n)
        direction = np.zeros(n)  # 1 = uptrend, -1 = downtrend

        upper_band[0] = basic_upper.iloc[0]
        lower_band[0] = basic_lower.iloc[0]
        supertrend[0] = basic_upper.iloc[0]
        direction[0] = 1

        close_vals = close.values.flatten() if hasattr(close.values, 'flatten') else close.values
        basic_upper_vals = basic_upper.values.flatten() if hasattr(basic_upper.values, 'flatten') else basic_upper.values
        basic_lower_vals = basic_lower.values.flatten() if hasattr(basic_lower.values, 'flatten') else basic_lower.values

        for i in range(1, n):
            # Upper band logic
            if basic_upper_vals[i] < upper_band[i - 1] or close_vals[i - 1] > upper_band[i - 1]:
                upper_band[i] = basic_upper_vals[i]
            else:
                upper_band[i] = upper_band[i - 1]

            # Lower band logic
            if basic_lower_vals[i] > lower_band[i - 1] or close_vals[i - 1] < lower_band[i - 1]:
                lower_band[i] = basic_lower_vals[i]
            else:
                lower_band[i] = lower_band[i - 1]

            # SuperTrend direction
            if supertrend[i - 1] == upper_band[i - 1]:
                if close_vals[i] <= upper_band[i]:
                    supertrend[i] = upper_band[i]
                    direction[i] = -1
                else:
                    supertrend[i] = lower_band[i]
                    direction[i] = 1
            else:
                if close_vals[i] >= lower_band[i]:
                    supertrend[i] = lower_band[i]
                    direction[i] = 1
                else:
                    supertrend[i] = upper_band[i]
                    direction[i] = -1

        self.supertrend = pd.Series(supertrend, index=self.data.index)
        self.direction = pd.Series(direction, index=self.data.index)

        self.data["SuperTrend"] = self.supertrend
        self.data["ST_Direction"] = self.direction
        self.data["ST_Upper"] = pd.Series(upper_band, index=self.data.index)
        self.data["ST_Lower"] = pd.Series(lower_band, index=self.data.index)

        self.values = self.supertrend
        self._is_calculated = True

    def is_bullish(self, index: int = -1) -> bool:
        """Price above SuperTrend (uptrend)."""
        if not self._is_calculated:
            self.calculate()
        return float(self.direction.iloc[index]) == 1

    def is_bearish(self, index: int = -1) -> bool:
        """Price below SuperTrend (downtrend)."""
        if not self._is_calculated:
            self.calculate()
        return float(self.direction.iloc[index]) == -1

    def trend_change_bullish(self) -> pd.Series:
        """SuperTrend flips from downtrend to uptrend."""
        if not self._is_calculated:
            self.calculate()
        return (self.direction == 1) & (self.direction.shift(1) == -1)

    def trend_change_bearish(self) -> pd.Series:
        """SuperTrend flips from uptrend to downtrend."""
        if not self._is_calculated:
            self.calculate()
        return (self.direction == -1) & (self.direction.shift(1) == 1)

    def __repr__(self):
        return f"<SuperTrend(period={self.period}, multiplier={self.multiplier})>"
