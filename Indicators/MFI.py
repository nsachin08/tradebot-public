import numpy as np
import pandas as pd

from .BaseIndicator import Indicator


class MFI(Indicator):
    """
    Money Flow Index (MFI) Indicator.
    Volume-weighted RSI that measures buying and selling pressure.
    
    - MFI > 80: Overbought
    - MFI < 20: Oversold
    
    Particularly useful for Indian stocks where FII/DII volume
    patterns provide important signals.
    """

    def __init__(self, data: pd.DataFrame, period: int = 14):
        super().__init__(data, period)

    def calculate(self):
        high = self.data["High"]
        low = self.data["Low"]
        close = self.data["Close"]
        volume = self.data["Volume"]

        typical_price = (high + low + close) / 3
        money_flow = typical_price * volume

        # Positive/Negative money flow
        tp_diff = typical_price.diff()
        positive_flow = money_flow.where(tp_diff > 0, 0.0)
        negative_flow = money_flow.where(tp_diff < 0, 0.0)

        positive_mf = positive_flow.rolling(window=self.period).sum()
        negative_mf = negative_flow.rolling(window=self.period).sum()

        # Money Flow Ratio and MFI
        mf_ratio = positive_mf / negative_mf
        mfi = 100 - (100 / (1 + mf_ratio))

        self.data["MFI"] = mfi
        self.values = mfi
        self._is_calculated = True

    def is_overbought(self, threshold: float = 80.0, index: int = -1) -> bool:
        vals = self.get_values()
        return float(vals.iloc[index]) > threshold

    def is_oversold(self, threshold: float = 20.0, index: int = -1) -> bool:
        vals = self.get_values()
        return float(vals.iloc[index]) < threshold

    def is_bullish(self, index: int = -1) -> bool:
        """Bullish when MFI crosses above 20."""
        vals = self.get_values()
        if abs(index) >= len(vals):
            return False
        return float(vals.iloc[index]) > 20 and float(vals.iloc[index - 1]) <= 20

    def is_bearish(self, index: int = -1) -> bool:
        """Bearish when MFI crosses below 80."""
        vals = self.get_values()
        if abs(index) >= len(vals):
            return False
        return float(vals.iloc[index]) < 80 and float(vals.iloc[index - 1]) >= 80

    def __repr__(self):
        return f"<MFI(period={self.period})>"
