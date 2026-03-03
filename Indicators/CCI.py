import numpy as np
import pandas as pd

from .BaseIndicator import Indicator

class CCI(Indicator):
    """
    Commodity Channel Index(CCI ) Indicator.
    Measeures the current price level relative to average price 
    over a given period.
    - CCI > +100 : Overbought
    - CCI < -100 : Oversold
    """

    def __init__(self, data: pd.DataFrame, period: int = 20):
        super().__init__(data, period)
    
    def calculate(self):
        typical_price = (self.data['High'] + self.data['Low'] + self.data['Close']) / 3
        sma_tp = typical_price.rolling(window=self.period).mean()
        mean_dev = typical_price.rolling(window=self.period).apply(
            lambda x: np.mean(np.abs(x - np.mean(x))), raw=True
        ) 
        cci = (typical_price - sma_tp) / (0.015 * mean_dev)
        self.data['CCI'] = cci
        self.values = cci 
        self._is_calculated = True
    
    def is_bullish(self, index = -1) -> bool:
        vals = self.get_values()
        return float(vals.iloc[index]) < -100
    
    def is_bearish(self, index = -1) -> bool:
        vals = self.get_values()
        return float(vals.iloc[index]) > 100
    
    def __repr__(self):
        return f"<CCI(period={self.period})>"
