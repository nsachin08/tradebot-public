import numpy as np
import pandas as pd

from .BaseIndicator import Indicator

class BollingerBands(Indicator):
    """
    Bollinger Bands Indicator.
    Three bands: Upper , Middle (SMA),Lower.
        - Upper Band = SMA + (Standard Deviation * Multiplier)
        - Middle Band = SMA
        - Lower Band = SMA - (Standard Deviation * Multiplier)
    
        Parameters:
        - period: The number of periods to calculate the SMA and Standard Deviation.
        - std_multiplier: The number of standard deviations to determine the width of the bands.
    
    """

    def __init__(self, data: pd.DataFrame, period :int = 20, std_multiplier: float = 2.0):
        self.std_multiplier = std_multiplier
        super().__init__(data, period)
    
    def calculate(self):
        close = self.data['Close']

        self.middle_band = close.rolling(window=self.period).mean()
        rolling_std = close.rolling(window=self.period).std()

        self.upper_band = self.middle_band + (rolling_std * self.std_multiplier)
        self.lower_band = self.middle_band - (rolling_std * self.std_multiplier)
        self.bandwidth = ((self.upper_band - self.lower_band) / self.middle_band) * 100
        self.percent_b = (close - self.lower_band) / (self.upper_band - self.lower_band)

        self.data["BB_Upper"] = self.upper_band
        self.data["BB_Middle"] = self.middle_band
        self.data["BB_Lower"] = self.lower_band
        self.data["BB_Bandwidth"] = self.bandwidth
        self.data["BB_%B"] = self.percent_b

        self.values = self.middle_band
        self._is_calculated = True
    
    def is_squeeze(self, threshold: float = None) -> pd.Series:
        """
        Detect Bollinger Band squeeze (low volatility)
        """
        if not self._is_calculated:
            self.calculate()
        if threshold is None:
            threshold = self.bandwidth.quantile(0.25)  # Default to the 25th percentile of bandwidth
        return self.bandwidth < threshold
    
    def price_at_lower_band(self) -> pd.Series:
        """
        Detect when price is at or below the lower Bollinger Band
        """
        if not self._is_calculated:
            self.calculate()
        return self.data['Close'] <= self.lower_band
    
    def price_at_upper_band(self) -> pd.Series:
        """
        Detect when price is at or above the upper Bollinger Band
        """
        if not self._is_calculated:
            self.calculate()
        return self.data['Close'] >= self.upper_band
    
    def is_bullish(self, index = -1) -> bool:
        return bool(self.price_at_lower_band().iloc[index])
    
    def is_bearish(self, index = -1) -> bool:
        return bool(self.price_at_upper_band().iloc[index])
    
    def __repr__(self):
        return f"<BollingerBands(period={self.period}, std_multiplier={self.std_multiplier})>"
