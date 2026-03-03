"""
Fibonacci Swing Strategy.
Identifies swing highs/lows, calculates Fibonacci retracement levels,
and enters on pullbacks to key fib levels with oscillator confirmation.

Indicators Used: FibonacciRetracement, StochasticOscillator, EMA, ATR

Buy Signal:
- Price pulls back to Fibonacci 38.2% or 61.8% retracement level
- Stochastic Oscillator %K is in oversold zone (< 30) and turning up
- Price remains above EMA (uptrend context intact)
- ATR for stop-loss placement

Sell Signal:
- Price bounces up to Fibonacci 38.2% or 61.8% retracement of downswing
- Stochastic is overbought (> 70) and turning down
- Price below EMA (downtrend context)

A proven swing trading strategy widely used by professional Indian 
traders for NIFTY50, Bank Nifty, and sector leaders.
"""

import datetime

import pandas as pd

from Indicators.ATR import ATR
from Indicators.EMA import EMA
from Indicators.FibonacciRetracement import FibonacciRetracement
from Indicators.StochasticOscillator import StochasticOscillator
from utils.queueLogger import logger

from .base_strategy import BaseStrategy


class FibonacciSwingStrategy(BaseStrategy):
    def __init__(
        self,
        df: pd.DataFrame,
        stocks: list,
        fib_lookback: int = 50,
        stoch_k: int = 14,
        stoch_d: int = 3,
        stoch_smooth: int = 3,
        ema_period: int = 50,
        atr_period: int = 14,
        fib_tolerance: float = 0.015,
    ):
        """
        :param fib_lookback: Lookback window for swing high/low detection
        :param fib_tolerance: Percentage tolerance around fib levels (1.5% default)
        """
        super().__init__(df)
        self.stocks = stocks
        self.fib_lookback = fib_lookback
        self.stoch_k = stoch_k
        self.stoch_d = stoch_d
        self.stoch_smooth = stoch_smooth
        self.ema_period = ema_period
        self.atr_period = atr_period
        self.fib_tolerance = fib_tolerance

    def generate_signals(self):
        """
        Generate buy/sell signals based on Fibonacci retracement bounce
        with Stochastic oscillator confirmation.
        Returns list of (action, index_name, price) tuples.
        """
        signals = []
        df_copy = self.df.copy()

        # Calculate indicators
        fib = FibonacciRetracement(df_copy, lookback=self.fib_lookback)
        fib.calculate()

        stoch = StochasticOscillator(
            df_copy, k_period=self.stoch_k, d_period=self.stoch_d, smooth_k=self.stoch_smooth
        )
        stoch.calculate()

        ema = EMA(df_copy, period=self.ema_period)
        ema.calculate()

        atr = ATR(df_copy, period=self.atr_period)
        atr.calculate()

        start_idx = max(self.fib_lookback, self.stoch_k, self.ema_period, self.atr_period) + 2

        # Key Fibonacci retracement levels we care about
        key_fib_columns = ["Fib_23", "Fib_38", "Fib_50", "Fib_61", "Fib_78"]

        prev_signal = None
        cooldown = 0

        for i in range(start_idx, len(self.df)):
            try:
                if cooldown > 0:
                    cooldown -= 1
                    continue

                current = self.df.iloc[i]
                close = float(current["Close"])

                stoch_k_val = float(stoch.k_values.iloc[i])
                prev_stoch_k = float(stoch.k_values.iloc[i - 1])
                stoch_d_val = float(stoch.d_values.iloc[i])

                ema_val = float(ema.values.iloc[i])

                if pd.isna(stoch_k_val) or pd.isna(ema_val):
                    continue

                # Check proximity to key Fibonacci levels
                near_fib_support = False
                near_fib_resistance = False
                fib_level_hit = ""

                for col in key_fib_columns:
                    if col in df_copy.columns:
                        fib_val = float(df_copy[col].iloc[i])
                        if pd.isna(fib_val) or fib_val == 0:
                            continue

                        distance = abs(close - fib_val) / fib_val

                        if distance < self.fib_tolerance:
                            # Price is near this fib level
                            swing_high = float(df_copy["Fib_Swing_Hight"].iloc[i])
                            swing_low = float(df_copy["Fib_Swing_Low"].iloc[i])
                            mid_point = (swing_high + swing_low) / 2

                            if close < mid_point:
                                near_fib_support = True
                                fib_level_hit = col
                            else:
                                near_fib_resistance = True
                                fib_level_hit = col

                # ---- BUY Signal: Pullback to fib support + oversold stochastic ----
                if near_fib_support and close > ema_val:
                    stoch_oversold = stoch_k_val < 30
                    stoch_turning_up = stoch_k_val > prev_stoch_k
                    stoch_cross_up = stoch_k_val > stoch_d_val and prev_stoch_k <= float(
                        stoch.d_values.iloc[i - 1]
                    )

                    if stoch_oversold and (stoch_turning_up or stoch_cross_up):
                        if prev_signal != "BUY":
                            prev_signal = "BUY"
                            cooldown = 5
                            signals.append(("BUY", current.name, current["Close"]))

                # ---- SELL Signal: Bounce to fib resistance + overbought stochastic ----
                elif near_fib_resistance and close < ema_val:
                    stoch_overbought = stoch_k_val > 70
                    stoch_turning_down = stoch_k_val < prev_stoch_k
                    stoch_cross_down = stoch_k_val < stoch_d_val and prev_stoch_k >= float(
                        stoch.d_values.iloc[i - 1]
                    )

                    if stoch_overbought and (stoch_turning_down or stoch_cross_down):
                        if prev_signal != "SELL":
                            prev_signal = "SELL"
                            cooldown = 5
                            signals.append(("SELL", current.name, current["Close"]))

                # Reset direction when stochastic returns to neutral
                if prev_signal == "BUY" and stoch_k_val > 60:
                    prev_signal = None
                elif prev_signal == "SELL" and stoch_k_val < 40:
                    prev_signal = None

            except (IndexError, KeyError, ValueError) as e:
                logger.warning(f"Fibonacci swing error at index {i}: {e}")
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
    strategy = FibonacciSwingStrategy(result, stocks)
    signals = strategy.generate_signals()
    for s in signals:
        print(s)
