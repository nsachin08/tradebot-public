import numpy as np
import pandas as pd

from .BaseIndicator import Indicator


class WilliamsR(Indicator):
    """
    Williams %R Indicator.
    Momentum oscillator measuring overbought and oversold levels.
    
    Range: -100 to 0
    - %R > -20: Overbought
    - %R < -80: Oversold
    
    Similar to Stochastic Oscillator but inverted.
    Useful for timing entries in Indian mid-cap stocks.
    """

    def __init__(self, data: pd.DataFrame, period: int = 14):
        super().__init__(data, period)

    def calculate(self):
        high = self.data["High"]
        low = self.data["Low"]
        close = self.data["Close"]

        highest_high = high.rolling(window=self.period).max()
        lowest_low = low.rolling(window=self.period).min()

        williams_r = -100 * (highest_high - close) / (highest_high - lowest_low)

        self.data["Williams_%R"] = williams_r
        self.values = williams_r
        self._is_calculated = True

    def is_overbought(self, threshold: float = -20.0, index: int = -1) -> bool:
        vals = self.get_values()
        return float(vals.iloc[index]) > threshold

    def is_oversold(self, threshold: float = -80.0, index: int = -1) -> bool:
        vals = self.get_values()
        return float(vals.iloc[index]) < threshold

    def is_bullish(self, index: int = -1) -> bool:
        """Williams %R crosses above -80 (leaving oversold)."""
        vals = self.get_values()
        if abs(index) >= len(vals):
            return False
        return float(vals.iloc[index]) > -80 and float(vals.iloc[index - 1]) <= -80

    def is_bearish(self, index: int = -1) -> bool:
        """Williams %R crosses below -20 (leaving overbought)."""
        vals = self.get_values()
        if abs(index) >= len(vals):
            return False
        return float(vals.iloc[index]) < -20 and float(vals.iloc[index - 1]) >= -20

    def __repr__(self):
        return f"<WilliamsR(period={self.period})>"
