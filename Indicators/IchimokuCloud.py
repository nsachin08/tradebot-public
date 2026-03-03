import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from .BaseIndicator import Indicator


class IchimokuCloud(Indicator):
    """
    Ichimoku Cloud (Ichimoku Kinko Hyo) Indicator.
    Comprehensive indicator showing support/resistance, trend direction,
    and momentum all at once.

    Components:
    - Tenkan-sen (Conversion Line): (9-period high + 9-period low) / 2
    - Kijun-sen (Base Line): (26-period high + 26-period low) / 2
    - Senkou Span A (Leading Span A): (Tenkan + Kijun) / 2, plotted 26 periods ahead
    - Senkou Span B (Leading Span B): (52-period high + 52-period low) / 2, plotted 26 periods ahead
    - Chikou Span (Lagging Span): Close plotted 26 periods back

    Widely used for NIFTY50 and Bank Nifty constituents for trend-following
    and identifying key support/resistance zones.
    """

    def __init__(
        self,
        data: pd.DataFrame,
        tenkan: int = 9,
        kijun: int = 26,
        senkou_b: int = 52,
    ):
        self.tenkan_period = tenkan
        self.kijun_period = kijun
        self.senkou_b_period = senkou_b
        super().__init__(data, period=None)

    def calculate(self):
        high = self.data["High"]
        low = self.data["Low"]
        close = self.data["Close"]

        # Tenkan-sen (Conversion Line)
        self.tenkan_sen = (
            high.rolling(window=self.tenkan_period).max()
            + low.rolling(window=self.tenkan_period).min()
        ) / 2

        # Kijun-sen (Base Line)
        self.kijun_sen = (
            high.rolling(window=self.kijun_period).max()
            + low.rolling(window=self.kijun_period).min()
        ) / 2

        # Senkou Span A (Leading Span A) — shifted forward by kijun_period
        self.senkou_span_a = ((self.tenkan_sen + self.kijun_sen) / 2).shift(
            self.kijun_period
        )

        # Senkou Span B (Leading Span B) — shifted forward by kijun_period
        self.senkou_span_b = (
            (
                high.rolling(window=self.senkou_b_period).max()
                + low.rolling(window=self.senkou_b_period).min()
            )
            / 2
        ).shift(self.kijun_period)

        # Chikou Span (Lagging Span) — close shifted back by kijun_period
        self.chikou_span = close.shift(-self.kijun_period)

        # Cloud top and bottom for easy reference
        self.cloud_top = pd.concat(
            [self.senkou_span_a, self.senkou_span_b], axis=1
        ).max(axis=1)
        self.cloud_bottom = pd.concat(
            [self.senkou_span_a, self.senkou_span_b], axis=1
        ).min(axis=1)
        self.cloud_thickness = self.cloud_top - self.cloud_bottom

        # Store in DataFrame
        self.data["Tenkan_Sen"] = self.tenkan_sen
        self.data["Kijun_Sen"] = self.kijun_sen
        self.data["Senkou_Span_A"] = self.senkou_span_a
        self.data["Senkou_Span_B"] = self.senkou_span_b
        self.data["Chikou_Span"] = self.chikou_span
        self.data["Cloud_Top"] = self.cloud_top
        self.data["Cloud_Bottom"] = self.cloud_bottom
        self.data["Cloud_Thickness"] = self.cloud_thickness

        self.values = self.tenkan_sen
        self._is_calculated = True

    def is_bullish(self, index: int = -1) -> bool:
        """
        Bullish when:
        1. Price is above the cloud
        2. Tenkan-sen > Kijun-sen
        3. Senkou Span A > Senkou Span B (green cloud)
        """
        if not self._is_calculated:
            self.calculate()
        close = float(self.data["Close"].iloc[index])
        tenkan = float(self.tenkan_sen.iloc[index])
        kijun = float(self.kijun_sen.iloc[index])
        cloud_top = float(self.cloud_top.iloc[index])
        span_a = float(self.senkou_span_a.iloc[index])
        span_b = float(self.senkou_span_b.iloc[index])

        return close > cloud_top and tenkan > kijun and span_a > span_b

    def is_bearish(self, index: int = -1) -> bool:
        """
        Bearish when:
        1. Price is below the cloud
        2. Tenkan-sen < Kijun-sen
        3. Senkou Span A < Senkou Span B (red cloud)
        """
        if not self._is_calculated:
            self.calculate()
        close = float(self.data["Close"].iloc[index])
        kijun = float(self.kijun_sen.iloc[index])
        tenkan = float(self.tenkan_sen.iloc[index])
        cloud_bottom = float(self.cloud_bottom.iloc[index])
        span_a = float(self.senkou_span_a.iloc[index])
        span_b = float(self.senkou_span_b.iloc[index])

        return close < cloud_bottom and tenkan < kijun and span_a < span_b

    def is_in_cloud(self, index: int = -1) -> bool:
        """Check if price is inside the cloud (consolidation zone)."""
        if not self._is_calculated:
            self.calculate()
        close = float(self.data["Close"].iloc[index])
        top = float(self.cloud_top.iloc[index])
        bottom = float(self.cloud_bottom.iloc[index])
        return bottom <= close <= top

    def tk_cross_bullish(self) -> pd.Series:
        """Tenkan-sen crosses above Kijun-sen (bullish TK cross)."""
        if not self._is_calculated:
            self.calculate()
        return self.crossover(self.tenkan_sen, self.kijun_sen)

    def tk_cross_bearish(self) -> pd.Series:
        """Tenkan-sen crosses below Kijun-sen (bearish TK cross)."""
        if not self._is_calculated:
            self.calculate()
        return self.crossunder(self.tenkan_sen, self.kijun_sen)

    def kumo_breakout_up(self) -> pd.Series:
        """Price breaks above the cloud (Kumo breakout up)."""
        if not self._is_calculated:
            self.calculate()
        close = self.data["Close"]
        return self.crossover(close, self.cloud_top)

    def kumo_breakout_down(self) -> pd.Series:
        """Price breaks below the cloud (Kumo breakout down)."""
        if not self._is_calculated:
            self.calculate()
        close = self.data["Close"]
        return self.crossunder(close, self.cloud_bottom)

    def cloud_color(self) -> pd.Series:
        """Returns 'green' when Span A > Span B, 'red' otherwise."""
        if not self._is_calculated:
            self.calculate()
        color = pd.Series("red", index=self.data.index)
        color[self.senkou_span_a > self.senkou_span_b] = "green"
        return color

    def get_signals(self) -> pd.DataFrame:
        """Returns DataFrame with all Ichimoku signal types."""
        if not self._is_calculated:
            self.calculate()
        return pd.DataFrame(
            {
                "TK_Cross_Bullish": self.tk_cross_bullish(),
                "TK_Cross_Bearish": self.tk_cross_bearish(),
                "Kumo_Breakout_Up": self.kumo_breakout_up(),
                "Kumo_Breakout_Down": self.kumo_breakout_down(),
                "Cloud_Color": self.cloud_color(),
            },
            index=self.data.index,
        )

    def plot(self, show=True):
        """Plot Ichimoku Cloud with all components."""
        if not self._is_calculated:
            self.calculate()

        fig, ax = plt.subplots(figsize=(16, 8))
        close = self.data["Close"]
        idx = range(len(close))

        ax.plot(idx, close, label="Close", color="black", linewidth=1.2)
        ax.plot(idx, self.tenkan_sen, label="Tenkan-sen", color="blue", linewidth=0.8)
        ax.plot(idx, self.kijun_sen, label="Kijun-sen", color="red", linewidth=0.8)
        ax.plot(
            idx, self.chikou_span, label="Chikou Span",
            color="green", linewidth=0.6, alpha=0.6,
        )

        ax.fill_between(
            idx, self.senkou_span_a, self.senkou_span_b,
            where=self.senkou_span_a >= self.senkou_span_b,
            color="lightgreen", alpha=0.4, label="Bullish Cloud",
        )
        ax.fill_between(
            idx, self.senkou_span_a, self.senkou_span_b,
            where=self.senkou_span_a < self.senkou_span_b,
            color="lightcoral", alpha=0.4, label="Bearish Cloud",
        )

        ax.set_title("Ichimoku Cloud")
        ax.legend(loc="upper left")
        ax.grid(True, alpha=0.3)
        plt.tight_layout()
        if show:
            plt.show()

    def __repr__(self):
        return (
            f"<IchimokuCloud(tenkan={self.tenkan_period}, "
            f"kijun={self.kijun_period}, senkou_b={self.senkou_b_period})>"
        )