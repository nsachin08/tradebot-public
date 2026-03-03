"""
Mean Reversion Strategy.
Uses triple oscillator confluence (CCI + Stochastic + Williams %R) to detect
extreme oversold/overbought conditions and trade the snap-back.

Indicators Used: CCI, StochasticOscillator, WilliamsR, BollingerBands

Buy Signal:
- CCI < -100 (oversold)
- Stochastic %K < 20 (oversold)
- Williams %R < -80 (oversold)
- Price near/below lower Bollinger Band (confirmation)
- At least 3 of 4 conditions met

Sell Signal:
- CCI > +100 (overbought)
- Stochastic %K > 80 (overbought)
- Williams %R > -20 (overbought)
- Price near/above upper Bollinger Band (confirmation)

Best suited for range-bound markets and Indian mid-cap stocks
that tend to revert to mean after sharp moves.
"""

import datetime

import pandas as pd

from Indicators.BollingerBands import BollingerBands
from Indicators.CCI import CCI
from Indicators.StochasticOscillator import StochasticOscillator
from Indicators.WilliamsR import WilliamsR
from utils.queueLogger import logger

from .base_strategy import BaseStrategy


class MeanReversionStrategy(BaseStrategy):
    def __init__(
        self,
        df: pd.DataFrame,
        stocks: list,
        cci_period: int = 20,
        stoch_k: int = 14,
        stoch_d: int = 3,
        stoch_smooth: int = 3,
        williams_period: int = 14,
        bb_period: int = 20,
        bb_std: float = 2.0,
        min_agreement: int = 3,
    ):
        """
        :param min_agreement: Minimum number of indicators (out of 4)
                              that must agree for a signal. Default 3.
        """
        super().__init__(df)
        self.stocks = stocks
        self.cci_period = cci_period
        self.stoch_k = stoch_k
        self.stoch_d = stoch_d
        self.stoch_smooth = stoch_smooth
        self.williams_period = williams_period
        self.bb_period = bb_period
        self.bb_std = bb_std
        self.min_agreement = min_agreement

    def generate_signals(self):
        """
        Generate buy/sell signals based on triple oscillator confluence.
        Returns list of (action, index_name, price) tuples.
        """
        signals = []
        df_copy = self.df.copy()

        # Calculate all indicators
        cci = CCI(df_copy, period=self.cci_period)
        cci.calculate()

        stoch = StochasticOscillator(
            df_copy, k_period=self.stoch_k, d_period=self.stoch_d, smooth_k=self.stoch_smooth
        )
        stoch.calculate()

        wr = WilliamsR(df_copy, period=self.williams_period)
        wr.calculate()

        bb = BollingerBands(df_copy, period=self.bb_period, std_multiplier=self.bb_std)
        bb.calculate()

        start_idx = max(self.cci_period, self.stoch_k, self.williams_period, self.bb_period) + 2

        prev_signal = None  # Prevent repeated signals in same direction

        for i in range(start_idx, len(self.df)):
            try:
                current = self.df.iloc[i]
                close = float(current["Close"])

                cci_val = float(cci.values.iloc[i])
                stoch_k_val = float(stoch.k_values.iloc[i])
                wr_val = float(wr.values.iloc[i])
                lower_bb = float(bb.lower_band.iloc[i])
                upper_bb = float(bb.upper_band.iloc[i])

                if pd.isna(cci_val) or pd.isna(stoch_k_val) or pd.isna(wr_val):
                    continue

                # ---- Oversold detection (BUY) ----
                buy_count = 0
                buy_reasons = []

                if cci_val < -100:
                    buy_count += 1
                    buy_reasons.append(f"CCI oversold ({cci_val:.1f})")
                if stoch_k_val < 20:
                    buy_count += 1
                    buy_reasons.append(f"Stochastic oversold ({stoch_k_val:.1f})")
                if wr_val < -80:
                    buy_count += 1
                    buy_reasons.append(f"WilliamsR oversold ({wr_val:.1f})")
                if close <= lower_bb:
                    buy_count += 1
                    buy_reasons.append("Price at/below lower BB")

                if buy_count >= self.min_agreement and prev_signal != "BUY":
                    prev_signal = "BUY"
                    signals.append(("BUY", current.name, current["Close"]))

                # ---- Overbought detection (SELL) ----
                sell_count = 0
                sell_reasons = []

                if cci_val > 100:
                    sell_count += 1
                    sell_reasons.append(f"CCI overbought ({cci_val:.1f})")
                if stoch_k_val > 80:
                    sell_count += 1
                    sell_reasons.append(f"Stochastic overbought ({stoch_k_val:.1f})")
                if wr_val > -20:
                    sell_count += 1
                    sell_reasons.append(f"WilliamsR overbought ({wr_val:.1f})")
                if close >= upper_bb:
                    sell_count += 1
                    sell_reasons.append("Price at/above upper BB")

                if sell_count >= self.min_agreement and prev_signal != "SELL":
                    prev_signal = "SELL"
                    signals.append(("SELL", current.name, current["Close"]))

                # Reset direction tracking when oscillators return to neutral
                if prev_signal == "BUY" and cci_val > 0 and stoch_k_val > 50:
                    prev_signal = None
                elif prev_signal == "SELL" and cci_val < 0 and stoch_k_val < 50:
                    prev_signal = None

            except (IndexError, KeyError, ValueError) as e:
                logger.warning(f"Mean reversion error at index {i}: {e}")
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
    strategy = MeanReversionStrategy(result, stocks)
    signals = strategy.generate_signals()
    for s in signals:
        print(s)
