import numpy as np
import pandas as pd

from .BaseIndicator import Indicator


class CMF(Indicator):
    """
    Chaikin Money Flow (CMF) Indicator.
    Measures the amount of money flow volume over a specific period.
    
    - CMF > 0: Buying pressure (bullish)
    - CMF < 0: Selling pressure (bearish)
    
    Values range from -1 to +1. Strong signals above +0.25 or below -0.25.
    Useful for confirming trends in Indian mid-cap and large-cap stocks.
    """

    def __init__(self, data: pd.DataFrame, period: int = 20):
        super().__init__(data, period)

    def calculate(self):
        high = self.data["High"]
        low = self.data["Low"]
        close = self.data["Close"]
        volume = self.data["Volume"]

        # Money Flow Multiplier: ((Close - Low) - (High - Close)) / (High - Low)
        mf_multiplier = ((close - low) - (high - close)) / (high - low)
        mf_multiplier = mf_multiplier.fillna(0)

        # Money Flow Volume
        mf_volume = mf_multiplier * volume

        # CMF = Sum(MF_Volume, period) / Sum(Volume, period)
        cmf = mf_volume.rolling(window=self.period).sum() / volume.rolling(
            window=self.period
        ).sum()

        self.data["CMF"] = cmf
        self.values = cmf
        self._is_calculated = True

    def is_bullish(self, index: int = -1) -> bool:
        """CMF is positive (buying pressure)."""
        vals = self.get_values()
        return float(vals.iloc[index]) > 0

    def is_bearish(self, index: int = -1) -> bool:
        """CMF is negative (selling pressure)."""
        vals = self.get_values()
        return float(vals.iloc[index]) < 0

    def strong_buying(self, threshold: float = 0.25, index: int = -1) -> bool:
        """Strong buying pressure."""
        vals = self.get_values()
        return float(vals.iloc[index]) > threshold

    def strong_selling(self, threshold: float = -0.25, index: int = -1) -> bool:
        """Strong selling pressure."""
        vals = self.get_values()
        return float(vals.iloc[index]) < threshold

    def __repr__(self):
        return f"<CMF(period={self.period})>"
