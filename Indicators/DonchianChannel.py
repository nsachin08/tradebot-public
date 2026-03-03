import numpy as np
import pandas as pd

from .BaseIndicator import Indicator


class DonchianChannel(Indicator):
    """
    Donchian Channel Indicator.
    Used for breakout trading. Shows highest high and lowest low
    over n periods. Breakout above upper = bullish, below lower = bearish.
    """

    def __init__(self, data: pd.DataFrame, period: int = 20):
        super().__init__(data, period)
    
    def calculate(self):
        self.upper = self.data["High"].rolling(window= self.period).max()
        self.lower = self.data["Low"].rolling(window= self.period).min()
        self.middle = (self.upper + self.lower) / 2

        self.data["DC_Upper"] = self.upper 
        self.data["DC_Lower"] = self.lower
        self.data["DC_Middle"] = self.middle

        self.values = self.middle 
        self._is_calculated = True

    def breakout_up(self) -> pd.Series:
        if not self._is_calculated:
            self.calculate()
        return self.data["Close"] >= self.upper 
    
    def breakout_down(self) -> pd.Series:
        if not self._is_calculated:
            self.calculate()
        return self.data["Close"] <= self.lower
    
    def is_bullish(self, index = -1) -> bool:
        return bool(self.breakout_up().iloc[index])
    
    def is_bearish(self, index = -1) -> bool:
        return bool(self.breakout_down().iloc[index])
    
    def __repr__(self):
        return f"<DonchianChannel(period={self.period})>"