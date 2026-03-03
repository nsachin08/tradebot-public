import numpy as np
import pandas as pd

from .BaseIndicator import Indicator

class FibonacciRetracement(Indicator):
    """
    Fibonnaci Rectracement Levels Indicator.
    Calculates key retracement levels between swing high and swing low. 
    Levels: 0%, 23.6%, 38.2%, 50%, 61.8%, 78.6%, and 100%.

    
    """

    LEVELS = [0.0 , 0.236, 0.382, 0.5, 0.618, 0.786, 1.0]

    def __init__(self, data:pd.DataFrame , lookback:int = 50):
        self.lookback = lookback 
        super().__init__(data,period=lookback)

    def calculate(self):
        close = self.data['Close']
        high = self.data['High']
        low = self.data['Low']

        swing_high = high.rolling(window=self.lookback).max()
        swing_low = low.rolling(window = self.lookback).min()

        diff = swing_high - swing_low

        for level in self.LEVELS:
            pct = int(level * 100)
            self.data[f'Fib_{pct}'] = swing_high - (diff * level)

        self.data["Fib_Swing_Hight"] = swing_high
        self.data["Fib_Swing_Low"] = swing_low
        self.values = self.data["Fib_50"]  # Default to 50% retracement level for values
        self._is_calculated = True
    
    def get_levels(self, index: int = -1) -> dict:
        """ Get all Fibonacci levels at a specific index."""
        if not self._is_calculated:
            self.calculate()
        levels = {}
        for level in self.LEVELS: 
            pct = int(level * 100)
            col = f"Fib_{pct}"
            levels[f"{level:.1%}"] = float(self.data[col].iloc[index])
        return levels
    
    def nearest_support(self,index: int = -1) -> float: 
        """ Find nearest Fibonacci support level below the current price."""
        if not self._is_calculated: 
            self.calculate()
        price = float(self.data["Close"].iloc[index])
        levels = self.get_levels(index)
        supports = [v for v in levels.values() if v < price]
        return max(supports) if supports else np.nan 
    
    def nearest_resistance(self,index: int = -1) -> float:
        """ Find nearest Fibonacci resistance level above the current price."""
        if not self._is_calculated: 
            self.calculate()
        price = float(self.data["Close"].iloc[index])
        levels = self.get_levels(index)
        resistances = [v for v in levels.values() if v > price]
        return min(resistances) if resistances else np.nan
    
    def __repr__(self):
        return f"<FibonacciRetracement lookback={self.lookback}>"
    
