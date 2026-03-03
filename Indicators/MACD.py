import numpy as np
import pandas as pd

from .BaseIndicator import Indicator


class MACD(Indicator):
    """
    Moving Average Convergence Divergence (MACD) Indicator.
    Trend-following momentum indicator showing relationship between
    two EMAs of price.

    Components:
    - MACD Line: EMA(fast) - EMA(slow)
    - Signal Line: EMA of MACD Line
    - Histogram: MACD Line - Signal Line

    Standard parameters: 12, 26, 9
    Very effective for Indian large-cap and mid-cap stocks.
    """

    def __init__(
        self,
        data: pd.DataFrame,
        fast_period: int = 12,
        slow_period: int = 26,
        signal_period: int = 9,
    ):
        self.fast_period = fast_period
        self.slow_period = slow_period
        self.signal_period = signal_period
        super().__init__(data, period=None)

    def calculate(self):
        close = self.data["Close"]

        fast_ema = close.ewm(span=self.fast_period, adjust=False).mean()
        slow_ema = close.ewm(span=self.slow_period, adjust=False).mean()

        self.macd_line = fast_ema - slow_ema
        self.signal_line = self.macd_line.ewm(
            span=self.signal_period, adjust=False
        ).mean()
        self.histogram = self.macd_line - self.signal_line

        self.data["MACD"] = self.macd_line
        self.data["MACD_Signal"] = self.signal_line
        self.data["MACD_Histogram"] = self.histogram

        self.values = self.macd_line
        self._is_calculated = True

    def is_bullish(self, index: int = -1) -> bool:
        """MACD line crosses above signal line."""
        if not self._is_calculated:
            self.calculate()
        cross = self.crossover(self.macd_line, self.signal_line)
        return bool(cross.iloc[index])

    def is_bearish(self, index: int = -1) -> bool:
        """MACD line crosses below signal line."""
        if not self._is_calculated:
            self.calculate()
        cross = self.crossunder(self.macd_line, self.signal_line)
        return bool(cross.iloc[index])

    def histogram_increasing(self) -> pd.Series:
        """Returns True where histogram is increasing (momentum building)."""
        if not self._is_calculated:
            self.calculate()
        return self.histogram > self.histogram.shift(1)

    def centerline_crossover(self) -> pd.Series:
        """MACD crosses above zero — bullish confirmation."""
        if not self._is_calculated:
            self.calculate()
        zero = pd.Series(0, index=self.data.index, dtype=float)
        return self.crossover(self.macd_line, zero)

    def centerline_crossunder(self) -> pd.Series:
        """MACD crosses below zero — bearish confirmation."""
        if not self._is_calculated:
            self.calculate()
        zero = pd.Series(0, index=self.data.index, dtype=float)
        return self.crossunder(self.macd_line, zero)

    def get_signals(self) -> pd.DataFrame:
        """Returns DataFrame with all MACD signal types."""
        if not self._is_calculated:
            self.calculate()
        return pd.DataFrame(
            {
                "MACD_Bullish_Cross": self.crossover(self.macd_line, self.signal_line),
                "MACD_Bearish_Cross": self.crossunder(self.macd_line, self.signal_line),
                "Centerline_Cross_Up": self.centerline_crossover(),
                "Centerline_Cross_Down": self.centerline_crossunder(),
                "Histogram_Increasing": self.histogram_increasing(),
            },
            index=self.data.index,
        )

    def __repr__(self):
        return (
            f"<MACD(fast={self.fast_period}, slow={self.slow_period}, "
            f"signal={self.signal_period})>"
        )
