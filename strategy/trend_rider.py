"""
Trend Rider Strategy.
Professional trend-following strategy combining Parabolic SAR for
trailing stops, ADX for trend strength, Keltner Channel for
volatility breakouts, and ATR for dynamic risk management.

Indicators Used: ParabolicSAR, ADX, KeltnerChannel, ATR, EMA

Buy Signal:
- Parabolic SAR flips below price (bullish reversal)
- ADX > 25 with +DI > -DI (strong uptrend confirmed)
- Price above Keltner Channel middle or breaking above upper (momentum)
- ATR used for dynamic stop-loss distance

Sell Signal:
- Parabolic SAR flips above price (bearish reversal)
- ADX > 25 with -DI > +DI (strong downtrend confirmed)
- Price below Keltner Channel middle or breaking below lower

Designed for trending markets. Excellent for large-cap Indian stocks
like Reliance, HDFC, TCS that exhibit strong trends.
"""

import datetime

import pandas as pd

from Indicators.ADX import ADX
from Indicators.ATR import ATR
from Indicators.EMA import EMA
from Indicators.KeltnerChannel import KeltnerChannel
from Indicators.ParabolicSAR import ParabolicSAR
from utils.queueLogger import logger

from .base_strategy import BaseStrategy


class TrendRiderStrategy(BaseStrategy):
    def __init__(
        self,
        df: pd.DataFrame,
        stocks: list,
        sar_af_start: float = 0.02,
        sar_af_step: float = 0.02,
        sar_af_max: float = 0.20,
        adx_period: int = 14,
        adx_threshold: float = 25.0,
        kc_ema_period: int = 20,
        kc_atr_period: int = 10,
        kc_multiplier: float = 2.0,
        atr_period: int = 14,
        ema_period: int = 50,
    ):
        super().__init__(df)
        self.stocks = stocks
        self.sar_af_start = sar_af_start
        self.sar_af_step = sar_af_step
        self.sar_af_max = sar_af_max
        self.adx_period = adx_period
        self.adx_threshold = adx_threshold
        self.kc_ema_period = kc_ema_period
        self.kc_atr_period = kc_atr_period
        self.kc_multiplier = kc_multiplier
        self.atr_period = atr_period
        self.ema_period = ema_period

    def generate_signals(self):
        """
        Generate buy/sell signals based on trend-following indicator confluence.
        Returns list of (action, index_name, price) tuples.
        """
        signals = []
        df_copy = self.df.copy()

        # Calculate all indicators
        sar = ParabolicSAR(
            df_copy,
            af_start=self.sar_af_start,
            af_step=self.sar_af_step,
            af_max=self.sar_af_max,
        )
        sar.calculate()

        adx = ADX(df_copy, period=self.adx_period)
        adx.calculate()

        kc = KeltnerChannel(
            df_copy,
            ema_period=self.kc_ema_period,
            atr_period=self.kc_atr_period,
            multiplier=self.kc_multiplier,
        )
        kc.calculate()

        atr = ATR(df_copy, period=self.atr_period)
        atr.calculate()

        ema = EMA(df_copy, period=self.ema_period)
        ema.calculate()

        start_idx = max(self.adx_period, self.kc_ema_period, self.atr_period, self.ema_period) + 5

        for i in range(start_idx, len(self.df)):
            try:
                current = self.df.iloc[i]
                prev = self.df.iloc[i - 1]
                close = float(current["Close"])

                sar_val = float(sar.values.iloc[i])
                prev_sar = float(sar.values.iloc[i - 1])
                prev_close = float(prev["Close"])

                adx_val = float(adx.values.iloc[i])
                plus_di = float(adx.plus_di.iloc[i])
                minus_di = float(adx.minus_di.iloc[i])

                kc_upper = float(kc.upper.iloc[i])
                kc_middle = float(kc.middle.iloc[i])
                kc_lower = float(kc.lower.iloc[i])

                ema_val = float(ema.values.iloc[i])

                if pd.isna(sar_val) or pd.isna(adx_val) or pd.isna(kc_upper):
                    continue

                # ---- BUY Signal ----
                # SAR flips below price (was above, now below)
                sar_bullish_flip = prev_sar > prev_close and sar_val < close
                # Strong uptrend by ADX
                adx_bullish = adx_val > self.adx_threshold and plus_di > minus_di
                # Price action relative to Keltner
                kc_bullish = close > kc_middle
                # Overall trend filter
                trend_up = close > ema_val

                buy_score = sum([sar_bullish_flip, adx_bullish, kc_bullish, trend_up])

                if sar_bullish_flip and buy_score >= 3:
                    signals.append(("BUY", current.name, current["Close"]))

                # ---- SELL Signal ----
                # SAR flips above price
                sar_bearish_flip = prev_sar < prev_close and sar_val > close
                # Strong downtrend by ADX
                adx_bearish = adx_val > self.adx_threshold and minus_di > plus_di
                # Keltner bearish
                kc_bearish = close < kc_middle
                # Overall trend filter
                trend_down = close < ema_val

                sell_score = sum([sar_bearish_flip, adx_bearish, kc_bearish, trend_down])

                if sar_bearish_flip and sell_score >= 3:
                    signals.append(("SELL", current.name, current["Close"]))

            except (IndexError, KeyError, ValueError) as e:
                logger.warning(f"Trend rider error at index {i}: {e}")
                continue

        return signals


if __name__ == "__main__":
    from data.datafetchers import ConfigurableStockData

    start_date = datetime.datetime(2024, 1, 1)
    end_date = datetime.datetime.today()
    stocks = ["RELIANCE.NS"]

    stock_data_bot = ConfigurableStockData(
        stocks=stocks, start_date=start_date, end_date=end_date, columns="All"
    )
    result = stock_data_bot.fetch(file_name="test")
    strategy = TrendRiderStrategy(result, stocks)
    signals = strategy.generate_signals()
    for s in signals:
        print(s)
