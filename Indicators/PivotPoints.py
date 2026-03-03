import numpy as np
import pandas as pd

from .BaseIndicator import Indicator


class PivotPoints(Indicator):
    """
    Pivot Points Indicator (Standard / Camarilla / Fibonacci).
    Calculates key support and resistance levels based on
    previous period's high, low, and close.

    Levels:
    - PP (Pivot Point)
    - R1, R2, R3 (Resistance levels)
    - S1, S2, S3 (Support levels)

    Very popular among Indian intraday traders for NIFTY, Bank Nifty,
    and individual stock trading on NSE/BSE.
    """

    def __init__(self, data: pd.DataFrame, method: str = "standard"):
        """
        :param method: 'standard', 'fibonacci', or 'camarilla'
        """
        self.method = method.lower()
        super().__init__(data, period=None)

    def calculate(self):
        high = self.data["High"]
        low = self.data["Low"]
        close = self.data["Close"]

        # Use previous day's values
        prev_high = high.shift(1)
        prev_low = low.shift(1)
        prev_close = close.shift(1)

        pp = (prev_high + prev_low + prev_close) / 3

        if self.method == "standard":
            r1 = 2 * pp - prev_low
            s1 = 2 * pp - prev_high
            r2 = pp + (prev_high - prev_low)
            s2 = pp - (prev_high - prev_low)
            r3 = prev_high + 2 * (pp - prev_low)
            s3 = prev_low - 2 * (prev_high - pp)

        elif self.method == "fibonacci":
            diff = prev_high - prev_low
            r1 = pp + 0.382 * diff
            r2 = pp + 0.618 * diff
            r3 = pp + 1.000 * diff
            s1 = pp - 0.382 * diff
            s2 = pp - 0.618 * diff
            s3 = pp - 1.000 * diff

        elif self.method == "camarilla":
            diff = prev_high - prev_low
            r1 = prev_close + diff * 1.1 / 12
            r2 = prev_close + diff * 1.1 / 6
            r3 = prev_close + diff * 1.1 / 4
            s1 = prev_close - diff * 1.1 / 12
            s2 = prev_close - diff * 1.1 / 6
            s3 = prev_close - diff * 1.1 / 4
        else:
            raise ValueError(f"Unknown method: {self.method}. Use 'standard', 'fibonacci', or 'camarilla'.")

        self.data["PP"] = pp
        self.data["R1"] = r1
        self.data["R2"] = r2
        self.data["R3"] = r3
        self.data["S1"] = s1
        self.data["S2"] = s2
        self.data["S3"] = s3

        self.pp = pp
        self.r1, self.r2, self.r3 = r1, r2, r3
        self.s1, self.s2, self.s3 = s1, s2, s3

        self.values = pp
        self._is_calculated = True

    def get_levels(self, index: int = -1) -> dict:
        """Get all pivot levels at a specific index."""
        if not self._is_calculated:
            self.calculate()
        return {
            "PP": float(self.pp.iloc[index]),
            "R1": float(self.r1.iloc[index]),
            "R2": float(self.r2.iloc[index]),
            "R3": float(self.r3.iloc[index]),
            "S1": float(self.s1.iloc[index]),
            "S2": float(self.s2.iloc[index]),
            "S3": float(self.s3.iloc[index]),
        }

    def is_bullish(self, index: int = -1) -> bool:
        """Price above pivot point."""
        if not self._is_calculated:
            self.calculate()
        return float(self.data["Close"].iloc[index]) > float(self.pp.iloc[index])

    def is_bearish(self, index: int = -1) -> bool:
        """Price below pivot point."""
        if not self._is_calculated:
            self.calculate()
        return float(self.data["Close"].iloc[index]) < float(self.pp.iloc[index])

    def nearest_support(self, index: int = -1) -> float:
        """Find nearest support level below current price."""
        if not self._is_calculated:
            self.calculate()
        price = float(self.data["Close"].iloc[index])
        supports = [
            float(self.s1.iloc[index]),
            float(self.s2.iloc[index]),
            float(self.s3.iloc[index]),
        ]
        below = [s for s in supports if s < price]
        return max(below) if below else np.nan

    def nearest_resistance(self, index: int = -1) -> float:
        """Find nearest resistance level above current price."""
        if not self._is_calculated:
            self.calculate()
        price = float(self.data["Close"].iloc[index])
        resistances = [
            float(self.r1.iloc[index]),
            float(self.r2.iloc[index]),
            float(self.r3.iloc[index]),
        ]
        above = [r for r in resistances if r > price]
        return min(above) if above else np.nan

    def __repr__(self):
        return f"<PivotPoints(method={self.method})>"
