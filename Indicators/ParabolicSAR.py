import numpy as np
import pandas as pd

from .BaseIndicator import Indicator


class ParabolicSAR(Indicator):
    """
    Parabolic SAR (Stop and Reverse) Indicator.
    Trend-following indicator that provides potential entry and exit points.
    
    - Dots below price: Uptrend
    - Dots above price: Downtrend
    
    Parameters:
    - af_start: Initial acceleration factor (default 0.02)
    - af_step: AF increment (default 0.02)
    - af_max: Maximum AF (default 0.20)
    
    Popular for trailing stop-loss in trending Indian stocks.
    """

    def __init__(
        self,
        data: pd.DataFrame,
        af_start: float = 0.02,
        af_step: float = 0.02,
        af_max: float = 0.20,
    ):
        self.af_start = af_start
        self.af_step = af_step
        self.af_max = af_max
        super().__init__(data, period=None)

    def calculate(self):
        high = self.data["High"].values
        low = self.data["Low"].values
        close = self.data["Close"].values
        n = len(close)

        # Flatten if needed (multi-level columns)
        if hasattr(high, 'flatten'):
            high = high.flatten()
            low = low.flatten()
            close = close.flatten()

        psar = np.zeros(n)
        direction = np.zeros(n)  # 1 = uptrend, -1 = downtrend
        af = np.zeros(n)
        ep = np.zeros(n)  # Extreme point

        # Initialize
        psar[0] = low[0]
        direction[0] = 1
        af[0] = self.af_start
        ep[0] = high[0]

        for i in range(1, n):
            # Previous values
            prev_psar = psar[i - 1]
            prev_af = af[i - 1]
            prev_ep = ep[i - 1]
            prev_dir = direction[i - 1]

            if prev_dir == 1:  # Uptrend
                psar[i] = prev_psar + prev_af * (prev_ep - prev_psar)
                # SAR cannot be above the prior two lows
                psar[i] = min(psar[i], low[i - 1])
                if i >= 2:
                    psar[i] = min(psar[i], low[i - 2])

                if low[i] < psar[i]:  # Reversal to downtrend
                    direction[i] = -1
                    psar[i] = prev_ep
                    ep[i] = low[i]
                    af[i] = self.af_start
                else:
                    direction[i] = 1
                    if high[i] > prev_ep:
                        ep[i] = high[i]
                        af[i] = min(prev_af + self.af_step, self.af_max)
                    else:
                        ep[i] = prev_ep
                        af[i] = prev_af

            else:  # Downtrend
                psar[i] = prev_psar + prev_af * (prev_ep - prev_psar)
                # SAR cannot be below the prior two highs
                psar[i] = max(psar[i], high[i - 1])
                if i >= 2:
                    psar[i] = max(psar[i], high[i - 2])

                if high[i] > psar[i]:  # Reversal to uptrend
                    direction[i] = 1
                    psar[i] = prev_ep
                    ep[i] = high[i]
                    af[i] = self.af_start
                else:
                    direction[i] = -1
                    if low[i] < prev_ep:
                        ep[i] = low[i]
                        af[i] = min(prev_af + self.af_step, self.af_max)
                    else:
                        ep[i] = prev_ep
                        af[i] = prev_af

        self.psar = pd.Series(psar, index=self.data.index)
        self.psar_direction = pd.Series(direction, index=self.data.index)

        self.data["PSAR"] = self.psar
        self.data["PSAR_Direction"] = self.psar_direction

        self.values = self.psar
        self._is_calculated = True

    def is_bullish(self, index: int = -1) -> bool:
        """SAR is below price (uptrend)."""
        if not self._is_calculated:
            self.calculate()
        return float(self.psar_direction.iloc[index]) == 1

    def is_bearish(self, index: int = -1) -> bool:
        """SAR is above price (downtrend)."""
        if not self._is_calculated:
            self.calculate()
        return float(self.psar_direction.iloc[index]) == -1

    def reversal_up(self) -> pd.Series:
        """Detects reversal from downtrend to uptrend."""
        if not self._is_calculated:
            self.calculate()
        return (self.psar_direction == 1) & (self.psar_direction.shift(1) == -1)

    def reversal_down(self) -> pd.Series:
        """Detects reversal from uptrend to downtrend."""
        if not self._is_calculated:
            self.calculate()
        return (self.psar_direction == -1) & (self.psar_direction.shift(1) == 1)

    def __repr__(self):
        return (
            f"<ParabolicSAR(af_start={self.af_start}, "
            f"af_step={self.af_step}, af_max={self.af_max})>"
        )
