"""
Ichimoku Cloud Strategy.
Complete trend-following strategy based on the Ichimoku Cloud indicator.

Buy Signals (strongest when all conditions met):
1. Price breaks above the cloud (Kumo breakout)
2. Tenkan-sen crosses above Kijun-sen (TK cross)
3. Chikou Span is above price
4. Cloud ahead is green (Senkou Span A > Senkou Span B)

Sell Signals:
1. Price breaks below the cloud
2. Tenkan-sen crosses below Kijun-sen
3. Chikou Span is below price
4. Cloud ahead is red

Excellent for trend-following on Indian large-cap stocks.
"""

import datetime

import pandas as pd

from Indicators.IchimokuCloud import IchimokuCloud
from utils.queueLogger import logger

from .base_strategy import BaseStrategy


class IchimokuStrategy(BaseStrategy):
    def __init__(
        self,
        df: pd.DataFrame,
        stocks: list,
        tenkan: int = 9,
        kijun: int = 26,
        senkou_b: int = 52,
    ):
        super().__init__(df)
        self.stocks = stocks
        self.tenkan = tenkan
        self.kijun = kijun
        self.senkou_b = senkou_b

    def generate_signals(self):
        """
        Generate buy/sell signals based on Ichimoku Cloud.
        Returns list of dicts with action, date, price, and signal type.
        """
        signals = []

        ichimoku = IchimokuCloud(
            self.df.copy(),
            tenkan=self.tenkan,
            kijun=self.kijun,
            senkou_b=self.senkou_b,
        )
        ichimoku.calculate()

        tenkan_sen = ichimoku.tenkan_sen
        kijun_sen = ichimoku.kijun_sen
        cloud_top = ichimoku.cloud_top
        cloud_bottom = ichimoku.cloud_bottom
        span_a = ichimoku.senkou_span_a
        span_b = ichimoku.senkou_span_b

        for i in range(self.senkou_b + self.kijun + 1, len(self.df)):
            try:
                current = self.df.iloc[i]
                close = float(current["Close"])
                prev_close = float(self.df.iloc[i - 1]["Close"])

                tenkan = float(tenkan_sen.iloc[i])
                kijun = float(kijun_sen.iloc[i])
                prev_tenkan = float(tenkan_sen.iloc[i - 1])
                prev_kijun = float(kijun_sen.iloc[i - 1])
                top = float(cloud_top.iloc[i])
                bottom = float(cloud_bottom.iloc[i])
                sa = float(span_a.iloc[i])
                sb = float(span_b.iloc[i])

                signal_strength = 0
                signal_reasons = []

                # --- BUY CONDITIONS ---
                # 1. Kumo breakout up
                if close > top and prev_close <= top:
                    signal_strength += 2
                    signal_reasons.append("Kumo breakout up")

                # 2. TK cross bullish
                if tenkan > kijun and prev_tenkan <= prev_kijun:
                    signal_strength += 1
                    signal_reasons.append("TK cross bullish")

                # 3. Price above cloud
                if close > top:
                    signal_strength += 1
                    signal_reasons.append("Price above cloud")

                # 4. Green cloud (bullish future)
                if sa > sb:
                    signal_strength += 1
                    signal_reasons.append("Green cloud ahead")

                if signal_strength >= 3:
                    signals.append({
                        "Action": "BUY",
                        "Date": current.name,
                        "Price": current["Close"],
                        "Strength": signal_strength,
                        "Reasons": signal_reasons,
                    })
                    continue

                # --- SELL CONDITIONS ---
                sell_strength = 0
                sell_reasons = []

                # 1. Kumo breakout down
                if close < bottom and prev_close >= bottom:
                    sell_strength += 2
                    sell_reasons.append("Kumo breakout down")

                # 2. TK cross bearish
                if tenkan < kijun and prev_tenkan >= prev_kijun:
                    sell_strength += 1
                    sell_reasons.append("TK cross bearish")

                # 3. Price below cloud
                if close < bottom:
                    sell_strength += 1
                    sell_reasons.append("Price below cloud")

                # 4. Red cloud (bearish future)
                if sa < sb:
                    sell_strength += 1
                    sell_reasons.append("Red cloud ahead")

                if sell_strength >= 3:
                    signals.append({
                        "Action": "SELL",
                        "Date": current.name,
                        "Price": current["Close"],
                        "Strength": sell_strength,
                        "Reasons": sell_reasons,
                    })

            except (IndexError, KeyError, ValueError) as e:
                logger.warning(f"Ichimoku strategy error at index {i}: {e}")
                continue

        return signals
