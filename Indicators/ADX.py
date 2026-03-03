import numpy as np
import pandas as pd

from .BaseIndicator import Indicator

class ADX(Indicator):
    """
    Average Directional Index(ADX) Indicator.
    Measures the strength of a trend regardless of direction.
    - ADX > 25 indicates a strong trend, while ADX < 20 indicates a weak trend.
    - +DI > -DI indicates an uptrend, while +DI < -DI indicates a downtrend.

    especially for NIFTY50 constituents, the ADX indicator can be used to identify strong trends in the stock prices.
    """

    def __init__(self,data: pd.DataFrame, period: int = 14):
        super().__init__(data, period)
    
    def calculate(self):
        high = self.data['High']
        low = self.data['Low']
        close = self.data['Close']

        #Caculate +DM and -DM
        plus_dm = high.diff()
        minus_dm = -low.diff()

        plus_dm = plus_dm.where((plus_dm > minus_dm) & (plus_dm > 0), 0.0)
        minus_dm = minus_dm.where((minus_dm > plus_dm) & (minus_dm > 0), 0.0)

        # Calculate True Range (TR)
        tr1 = high - low
        tr2 = abs(high - close.shift(1)).abs()
        tr3 = abs(low - close.shift(1)).abs()
        tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)

        # Smooth with Wilder's Method 
        atr = tr.ewm(alpha=1.0 / self.period, min_periods=self.period, adjust=False).mean()
        plus_di = 100 * (plus_dm.ewm(alpha=1.0 / self.period, min_periods=self.period, adjust=False).mean() / atr)
        minus_di = 100 * (minus_dm.ewm(alpha=1.0 / self.period, min_periods=self.period, adjust=False).mean() / atr)

        # DX and ADX
        dx = 100 * ((plus_di - minus_di).abs() / (plus_di + minus_di))
        adx = dx.ewm(alpha=1.0 / self.period, min_periods=self.period, adjust=False).mean()

        self.data["+DI"] = plus_di
        self.data["-DI"] = minus_di
        self.data["ADX"] = adx

        self.plus_di = plus_di
        self.minus_di = minus_di
        self.values = adx
        self._is_calculated = True
    
    def is_terminating(self, threshold: float = 25.0) -> pd.Series: 
        """ Returns True where the market is in a strong trend."""
        return self.values > threshold
    
    def trend_direction(self) -> pd.Series:
        """ Returns 1 for uptrend, -1 for downtrend, and 0 for no clear trend."""
        if not self._is_calculated:
            self.calculate()
        direction = pd.Series(0, index=self.data.index)
        direction[self.plus_di > self.minus_di] = 1
        direction[self.plus_di < self.minus_di] = -1
        return direction

    def is_bullish(self, index: int = -1) -> bool:
        """ Returns True if the current trend is bullish."""
        if not self._is_calculated:
            self.calculate()
        return bool(self.plus_di.iloc[index] > self.minus_di.iloc[index] and self.values.iloc[index] > 25)
    
    def is_bearish(self, index: int = -1) -> bool:
        """ Returns True if the current trend is bearish."""
        if not self._is_calculated:
            self.calculate()
        return bool(self.plus_di.iloc[index] < self.minus_di.iloc[index] and self.values.iloc[index] > 25)
    
    def __repr__(self):
        return f"<ADX(period={self.period})>"