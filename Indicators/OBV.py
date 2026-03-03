import numpy as np
import pandas as pd

from .BaseIndicator import Indicator


class OBV(Indicator):
    """
    On-Balance Volume (OBV) Indicator.
    Cumulative volume-based indicator that relates volume to price change.
    
    - If close > previous close: OBV += volume
    - If close < previous close: OBV -= volume
    - If close == previous close: OBV unchanged
    
    Used to confirm price trends and identify divergences.
    Volume analysis is particularly important for Indian stocks
    where institutional activity can be significant.
    """

    def __init__(self, data: pd.DataFrame, period: int = None):
        super().__init__(data, period)

    def calculate(self):
        close = self.data["Close"]
        volume = self.data["Volume"]

        # Calculate OBV
        direction = np.sign(close.diff())
        obv = (direction * volume).cumsum()

        # OBV EMA for signal line
        self.obv_ema = obv.ewm(span=20, adjust=False).mean()

        self.data["OBV"] = obv
        self.data["OBV_EMA"] = self.obv_ema

        self.values = obv
        self._is_calculated = True

    def is_bullish(self, index: int = -1) -> bool:
        """OBV is above its EMA (volume confirming uptrend)."""
        if not self._is_calculated:
            self.calculate()
        return float(self.values.iloc[index]) > float(self.obv_ema.iloc[index])

    def is_bearish(self, index: int = -1) -> bool:
        """OBV is below its EMA (volume confirming downtrend)."""
        if not self._is_calculated:
            self.calculate()
        return float(self.values.iloc[index]) < float(self.obv_ema.iloc[index])

    def obv_divergence_bullish(self, lookback: int = 14) -> pd.Series:
        """Price making lower lows but OBV making higher lows."""
        if not self._is_calculated:
            self.calculate()
        close = self.data["Close"]
        obv = self.values
        result = pd.Series(False, index=self.data.index)
        for i in range(lookback, len(close)):
            price_lower = close.iloc[i] < close.iloc[i - lookback:i].min()
            obv_higher = obv.iloc[i] > obv.iloc[i - lookback:i].min()
            if price_lower and obv_higher:
                result.iloc[i] = True
        return result

    def __repr__(self):
        return "<OBV>"
