import numpy as np
import pandas as pd

from .BaseIndicator import Indicator


class KeltnerChannel(Indicator):
    """
    Keltner Channel Indicator.
    Volatility-based envelope set above and below an EMA.

    Components:
    - Middle Line: EMA of close
    - Upper Channel: Middle + (multiplier * ATR)
    - Lower Channel: Middle - (multiplier * ATR)

    Used for breakout trading and identifying overbought/oversold conditions.
    Works well with NIFTY50 and Bank Nifty stocks.
    """

    def __init__(
        self,
        data: pd.DataFrame,
        ema_period: int = 20,
        atr_period: int = 10,
        multiplier: float = 2.0,
    ):
        self.ema_period = ema_period
        self.atr_period = atr_period
        self.multiplier = multiplier
        super().__init__(data, period=ema_period)

    def calculate(self):
        close = self.data["Close"]
        high = self.data["High"]
        low = self.data["Low"]

        # EMA middle line
        self.middle = close.ewm(span=self.ema_period, adjust=False).mean()

        # ATR calculation
        prev_close = close.shift(1)
        tr1 = high - low
        tr2 = (high - prev_close).abs()
        tr3 = (low - prev_close).abs()
        true_range = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
        atr = true_range.ewm(
            alpha=1.0 / self.atr_period, min_periods=self.atr_period, adjust=False
        ).mean()

        self.upper = self.middle + (self.multiplier * atr)
        self.lower = self.middle - (self.multiplier * atr)

        self.data["KC_Upper"] = self.upper
        self.data["KC_Middle"] = self.middle
        self.data["KC_Lower"] = self.lower

        self.values = self.middle
        self._is_calculated = True

    def is_bullish(self, index: int = -1) -> bool:
        """Price breaks above upper channel."""
        if not self._is_calculated:
            self.calculate()
        return float(self.data["Close"].iloc[index]) > float(self.upper.iloc[index])

    def is_bearish(self, index: int = -1) -> bool:
        """Price breaks below lower channel."""
        if not self._is_calculated:
            self.calculate()
        return float(self.data["Close"].iloc[index]) < float(self.lower.iloc[index])

    def squeeze(self) -> pd.Series:
        """
        Keltner Channel squeeze: when Bollinger Bands are inside Keltner Channels.
        Indicates low volatility followed by potential breakout.
        """
        if not self._is_calculated:
            self.calculate()
        close = self.data["Close"]
        bb_middle = close.rolling(window=20).mean()
        bb_std = close.rolling(window=20).std()
        bb_upper = bb_middle + 2 * bb_std
        bb_lower = bb_middle - 2 * bb_std
        return (bb_lower > self.lower) & (bb_upper < self.upper)

    def __repr__(self):
        return (
            f"<KeltnerChannel(ema={self.ema_period}, "
            f"atr={self.atr_period}, mult={self.multiplier})>"
        )
