"""
Pivot Point Intraday / Positional Strategy.
Uses Pivot Points for key support/resistance levels, combined with
VWAP for intraday fair value, RSI for momentum confirmation, and
EMA + SMA for multi-timeframe trend context.

Indicators Used: PivotPoints, VWAP, RSI, EMA, SimpleMovingAverage, SupportBand, ResistantBand, TripleExponentialMovingAverage

Buy Signal:
- Price bounces off pivot support (S1/S2) or breaks above pivot resistance (R1)
- VWAP confirms (price above VWAP = bullish)
- RSI between 30-50 (not overbought, room to run)
- EMA confirms trend direction
- SMA crossover alignment
- TripleEMA momentum alignment

Sell Signal:
- Price rejects at pivot resistance (R1/R2) or breaks below support (S1)
- Price below VWAP
- RSI > 60 (losing momentum)
- EMA/SMA trend filter bearish

Combines intraday levels with positional trend analysis.
Essential for Indian market day traders and swing traders.
"""

import datetime

import pandas as pd

from Indicators.EMA import EMA
from Indicators.PivotPoints import PivotPoints
from Indicators.RSI import RSI
from Indicators.SimpleMovingAverage import SMA
from Indicators.TripleExponentialMovingAverage import TEMA
from Indicators.VWAP import VWAP
from utils.queueLogger import logger

from .base_strategy import BaseStrategy


class PivotIntradayStrategy(BaseStrategy):
    def __init__(
        self,
        df: pd.DataFrame,
        stocks: list,
        pivot_method: str = "standard",
        rsi_period: int = 14,
        ema_period: int = 21,
        sma_period: int = 50,
        tema_period: int = 14,
        pivot_proximity_pct: float = 0.005,
    ):
        """
        :param pivot_method: 'standard', 'fibonacci', or 'camarilla'
        :param pivot_proximity_pct: How close price must be to pivot level (0.5% default)
        """
        super().__init__(df)
        self.stocks = stocks
        self.pivot_method = pivot_method
        self.rsi_period = rsi_period
        self.ema_period = ema_period
        self.sma_period = sma_period
        self.tema_period = tema_period
        self.pivot_proximity_pct = pivot_proximity_pct

    def generate_signals(self):
        """
        Generate buy/sell signals at key pivot levels with multi-indicator confirmation.
        Returns list of (action, index_name, price) tuples.
        """
        signals = []
        df_copy = self.df.copy()

        # Calculate all indicators
        pivot = PivotPoints(df_copy, method=self.pivot_method)
        pivot.calculate()

        rsi = RSI(df_copy, period=self.rsi_period)
        rsi.calculate()

        ema = EMA(df_copy, period=self.ema_period)
        ema.calculate()

        sma = SMA(df_copy, period=self.sma_period)
        sma.calculate()

        tema = TEMA(df_copy, period=self.tema_period)
        tema.calculate()

        # VWAP needs volume data
        try:
            vwap = VWAP(df_copy)
            vwap.calculate()
            has_vwap = True
        except Exception:
            has_vwap = False

        start_idx = max(self.rsi_period, self.ema_period, self.sma_period, self.tema_period) + 2

        support_cols = ["Pivot_S1", "Pivot_S2", "Pivot_S3"]
        resistance_cols = ["Pivot_R1", "Pivot_R2", "Pivot_R3"]

        prev_signal = None
        cooldown = 0

        for i in range(start_idx, len(self.df)):
            try:
                if cooldown > 0:
                    cooldown -= 1
                    continue

                current = self.df.iloc[i]
                close = float(current["Close"])
                prev_close = float(self.df.iloc[i - 1]["Close"])

                rsi_val = float(rsi.values.iloc[i])
                ema_val = float(ema.values.iloc[i])
                sma_val = float(sma.values.iloc[i])
                tema_val = float(tema.values.iloc[i])

                if pd.isna(rsi_val) or pd.isna(ema_val) or pd.isna(sma_val):
                    continue

                # Get pivot levels
                pp = float(df_copy["Pivot_PP"].iloc[i]) if "Pivot_PP" in df_copy.columns else None
                if pp is None or pd.isna(pp):
                    continue

                # Check proximity to support levels
                near_support = False
                support_level = ""
                for col in support_cols:
                    if col in df_copy.columns:
                        val = float(df_copy[col].iloc[i])
                        if not pd.isna(val) and val > 0:
                            distance = abs(close - val) / val
                            if distance < self.pivot_proximity_pct:
                                near_support = True
                                support_level = col
                                break

                # Check proximity to resistance levels
                near_resistance = False
                resistance_level = ""
                for col in resistance_cols:
                    if col in df_copy.columns:
                        val = float(df_copy[col].iloc[i])
                        if not pd.isna(val) and val > 0:
                            distance = abs(close - val) / val
                            if distance < self.pivot_proximity_pct:
                                near_resistance = True
                                resistance_level = col
                                break

                # Breakout above resistance
                breaking_above_r1 = False
                if "Pivot_R1" in df_copy.columns:
                    r1 = float(df_copy["Pivot_R1"].iloc[i])
                    if not pd.isna(r1) and close > r1 and prev_close <= r1:
                        breaking_above_r1 = True

                # Breakdown below support
                breaking_below_s1 = False
                if "Pivot_S1" in df_copy.columns:
                    s1 = float(df_copy["Pivot_S1"].iloc[i])
                    if not pd.isna(s1) and close < s1 and prev_close >= s1:
                        breaking_below_s1 = True

                # VWAP context
                vwap_bullish = True
                vwap_bearish = True
                if has_vwap and "VWAP" in df_copy.columns:
                    vwap_val = float(df_copy["VWAP"].iloc[i])
                    if not pd.isna(vwap_val):
                        vwap_bullish = close > vwap_val
                        vwap_bearish = close < vwap_val

                # Moving average trend
                ma_bullish = close > ema_val and close > sma_val and tema_val > ema_val
                ma_bearish = close < ema_val and close < sma_val and tema_val < ema_val

                # ---- BUY Signals ----
                buy_score = 0

                if near_support or breaking_above_r1:
                    buy_score += 1
                if vwap_bullish:
                    buy_score += 1
                if 25 < rsi_val < 55:
                    buy_score += 1
                if ma_bullish:
                    buy_score += 1
                if close > pp:
                    buy_score += 1

                if buy_score >= 4 and (near_support or breaking_above_r1) and prev_signal != "BUY":
                    prev_signal = "BUY"
                    cooldown = 3
                    signals.append(("BUY", current.name, current["Close"]))

                # ---- SELL Signals ----
                sell_score = 0

                if near_resistance or breaking_below_s1:
                    sell_score += 1
                if vwap_bearish:
                    sell_score += 1
                if rsi_val > 55:
                    sell_score += 1
                if ma_bearish:
                    sell_score += 1
                if close < pp:
                    sell_score += 1

                if sell_score >= 4 and (near_resistance or breaking_below_s1) and prev_signal != "SELL":
                    prev_signal = "SELL"
                    cooldown = 3
                    signals.append(("SELL", current.name, current["Close"]))

                # Reset on momentum shift
                if prev_signal == "BUY" and rsi_val > 65:
                    prev_signal = None
                elif prev_signal == "SELL" and rsi_val < 35:
                    prev_signal = None

            except (IndexError, KeyError, ValueError) as e:
                logger.warning(f"Pivot intraday error at index {i}: {e}")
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
    strategy = PivotIntradayStrategy(result, stocks)
    signals = strategy.generate_signals()
    for s in signals:
        print(s)
