import numpy as np
import pandas as pd

from .BaseIndicator import Indicator


class VWAP(Indicator):
    """
    Volume Weighted Average Price (VWAP) Indicator.
    Calculates the average price weighted by volume, resetting daily.
    
    Signals:
    - Price above VWAP: Bullish bias
    - Price below VWAP: Bearish bias
    
    Widely used by institutional traders in Indian markets (NSE/BSE)
    for intraday and positional trading decisions.
    VWAP is especially critical for large-cap NIFTY50 stocks.
    """

    def __init__(self, data: pd.DataFrame, period: int = None):
        super().__init__(data, period)

    def calculate(self):
        high = self.data["High"]
        low = self.data["Low"]
        close = self.data["Close"]
        volume = self.data["Volume"]

        typical_price = (high + low + close) / 3
        tp_volume = typical_price * volume

        # Cumulative VWAP (for the entire dataset)
        cum_tp_volume = tp_volume.cumsum()
        cum_volume = volume.cumsum()

        vwap = cum_tp_volume / cum_volume

        # Standard deviation bands (1 and 2 std dev)
        vwap_diff_sq = ((typical_price - vwap) ** 2 * volume).cumsum()
        vwap_std = np.sqrt(vwap_diff_sq / cum_volume)

        self.data["VWAP"] = vwap
        self.data["VWAP_Upper_1"] = vwap + vwap_std
        self.data["VWAP_Lower_1"] = vwap - vwap_std
        self.data["VWAP_Upper_2"] = vwap + 2 * vwap_std
        self.data["VWAP_Lower_2"] = vwap - 2 * vwap_std

        self.vwap = vwap
        self.upper_band_1 = vwap + vwap_std
        self.lower_band_1 = vwap - vwap_std

        self.values = vwap
        self._is_calculated = True

    def is_bullish(self, index: int = -1) -> bool:
        """Price is above VWAP."""
        if not self._is_calculated:
            self.calculate()
        return float(self.data["Close"].iloc[index]) > float(self.vwap.iloc[index])

    def is_bearish(self, index: int = -1) -> bool:
        """Price is below VWAP."""
        if not self._is_calculated:
            self.calculate()
        return float(self.data["Close"].iloc[index]) < float(self.vwap.iloc[index])

    def price_distance_from_vwap(self, index: int = -1) -> float:
        """Returns percentage distance of close from VWAP."""
        if not self._is_calculated:
            self.calculate()
        close = float(self.data["Close"].iloc[index])
        vwap_val = float(self.vwap.iloc[index])
        return ((close - vwap_val) / vwap_val) * 100

    def __repr__(self):
        return "<VWAP>"
