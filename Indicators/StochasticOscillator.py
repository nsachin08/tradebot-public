import numpy as np
import pandas as pd

from .BaseIndicator import Indicator


class StochasticOscillator(Indicator):
    """
    Stochastic Oscillator Indicator.
    Momentum indicator comparing closing price to its price range
    over a given period.

    Components:
    - %K: Fast stochastic (raw value)
    - %D: Slow stochastic (SMA of %K)

    Signals:
    - %K > 80: Overbought
    - %K < 20: Oversold
    - %K crosses above %D: Buy signal
    - %K crosses below %D: Sell signal

    Excellent for identifying overbought/oversold conditions
    in Indian mid-cap and small-cap stocks.
    """

    def __init__(
        self,
        data: pd.DataFrame,
        k_period: int = 14,
        d_period: int = 3,
        smooth_k: int = 3,
    ):
        self.k_period = k_period
        self.d_period = d_period
        self.smooth_k = smooth_k
        super().__init__(data, period=k_period)

    def calculate(self):
        high = self.data["High"]
        low = self.data["Low"]
        close = self.data["Close"]

        # Highest high and lowest low over k_period
        lowest_low = low.rolling(window=self.k_period).min()
        highest_high = high.rolling(window=self.k_period).max()

        # Fast %K
        fast_k = 100 * (close - lowest_low) / (highest_high - lowest_low)

        # Slow %K (smoothed)
        self.percent_k = fast_k.rolling(window=self.smooth_k).mean()
        self.k_values = self.percent_k  # alias used by some strategies

        # %D (signal line)
        self.percent_d = self.percent_k.rolling(window=self.d_period).mean()
        self.d_values = self.percent_d  # alias used by some strategies

        self.data["Stoch_%K"] = self.percent_k
        self.data["Stoch_%D"] = self.percent_d

        self.values = self.percent_k
        self._is_calculated = True

    def is_overbought(self, threshold: float = 80.0, index: int = -1) -> bool:
        vals = self.get_values()
        return float(vals.iloc[index]) > threshold

    def is_oversold(self, threshold: float = 20.0, index: int = -1) -> bool:
        vals = self.get_values()
        return float(vals.iloc[index]) < threshold

    def is_bullish(self, index: int = -1) -> bool:
        """Bullish: %K crosses above %D in oversold zone."""
        if not self._is_calculated:
            self.calculate()
        cross = self.crossover(self.percent_k, self.percent_d)
        return bool(cross.iloc[index]) and float(self.percent_k.iloc[index]) < 50

    def is_bearish(self, index: int = -1) -> bool:
        """Bearish: %K crosses below %D in overbought zone."""
        if not self._is_calculated:
            self.calculate()
        cross = self.crossunder(self.percent_k, self.percent_d)
        return bool(cross.iloc[index]) and float(self.percent_k.iloc[index]) > 50

    def __repr__(self):
        return (
            f"<StochasticOscillator(k={self.k_period}, "
            f"d={self.d_period}, smooth={self.smooth_k})>"
        )
