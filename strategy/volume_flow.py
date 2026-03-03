"""
Smart Money / Volume Flow Strategy.
Detects institutional accumulation and distribution patterns using
pure volume-based indicators.

Indicators Used: CMF, MFI, VolumeOscillator, OBV, EMA

Buy Signal (Accumulation):
- CMF > 0 (buying pressure dominant)
- MFI < 40 or MFI turning up from oversold (smart money accumulating while price dips)
- Volume Oscillator positive (short-term volume > long-term volume)
- OBV above its EMA (volume trend supports price)
- EMA trend filter (price above EMA = uptrend context)

Sell Signal (Distribution):
- CMF < 0 (selling pressure dominant)
- MFI > 60 or MFI turning down from overbought (smart money distributing)
- Volume Oscillator negative
- OBV below its EMA

Crucial for Indian markets where FII/DII activity drives
significant volume patterns in NIFTY50 and Bank Nifty stocks.
"""

import datetime

import pandas as pd

from Indicators.CMF import CMF
from Indicators.EMA import EMA
from Indicators.MFI import MFI
from Indicators.OBV import OBV
from Indicators.VolumeOscillator import VolumeOscillator
from utils.queueLogger import logger

from .base_strategy import BaseStrategy


class VolumeFlowStrategy(BaseStrategy):
    def __init__(
        self,
        df: pd.DataFrame,
        stocks: list,
        cmf_period: int = 20,
        mfi_period: int = 14,
        vol_osc_short: int = 5,
        vol_osc_long: int = 10,
        ema_period: int = 50,
        min_agreement: int = 3,
    ):
        """
        :param min_agreement: Minimum volume indicators that must agree (out of 5)
        """
        super().__init__(df)
        self.stocks = stocks
        self.cmf_period = cmf_period
        self.mfi_period = mfi_period
        self.vol_osc_short = vol_osc_short
        self.vol_osc_long = vol_osc_long
        self.ema_period = ema_period
        self.min_agreement = min_agreement

    def generate_signals(self):
        """
        Generate buy/sell signals based on volume flow analysis.
        Returns list of (action, index_name, price) tuples.
        """
        signals = []
        df_copy = self.df.copy()

        # Calculate all indicators
        cmf = CMF(df_copy, period=self.cmf_period)
        cmf.calculate()

        mfi = MFI(df_copy, period=self.mfi_period)
        mfi.calculate()

        vol_osc = VolumeOscillator(
            df_copy, short_period=self.vol_osc_short, long_period=self.vol_osc_long
        )
        vol_osc.calculate()

        obv = OBV(df_copy)
        obv.calculate()

        ema = EMA(df_copy, period=self.ema_period)
        ema.calculate()

        start_idx = max(self.cmf_period, self.mfi_period, self.vol_osc_long, self.ema_period) + 2

        prev_signal = None
        cooldown = 0  # Prevent signal clustering

        for i in range(start_idx, len(self.df)):
            try:
                if cooldown > 0:
                    cooldown -= 1
                    continue

                current = self.df.iloc[i]
                close = float(current["Close"])

                cmf_val = float(cmf.values.iloc[i])
                mfi_val = float(mfi.values.iloc[i])
                prev_mfi = float(mfi.values.iloc[i - 1])
                vol_osc_val = float(vol_osc.values.iloc[i])
                obv_val = float(obv.values.iloc[i])
                obv_ema_val = float(obv.obv_ema.iloc[i])
                ema_val = float(ema.values.iloc[i])

                if pd.isna(cmf_val) or pd.isna(mfi_val) or pd.isna(vol_osc_val):
                    continue

                # ---- Accumulation (BUY) ----
                buy_score = 0

                if cmf_val > 0.05:
                    buy_score += 1
                if mfi_val < 40 or (mfi_val > prev_mfi and mfi_val < 50):
                    buy_score += 1
                if vol_osc_val > 0:
                    buy_score += 1
                if obv_val > obv_ema_val:
                    buy_score += 1
                if close > ema_val:
                    buy_score += 1

                if buy_score >= self.min_agreement and prev_signal != "BUY":
                    prev_signal = "BUY"
                    cooldown = 3  # 3-bar cooldown
                    signals.append(("BUY", current.name, current["Close"]))

                # ---- Distribution (SELL) ----
                sell_score = 0

                if cmf_val < -0.05:
                    sell_score += 1
                if mfi_val > 60 or (mfi_val < prev_mfi and mfi_val > 50):
                    sell_score += 1
                if vol_osc_val < 0:
                    sell_score += 1
                if obv_val < obv_ema_val:
                    sell_score += 1
                if close < ema_val:
                    sell_score += 1

                if sell_score >= self.min_agreement and prev_signal != "SELL":
                    prev_signal = "SELL"
                    cooldown = 3
                    signals.append(("SELL", current.name, current["Close"]))

            except (IndexError, KeyError, ValueError) as e:
                logger.warning(f"Volume flow error at index {i}: {e}")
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
    strategy = VolumeFlowStrategy(result, stocks)
    signals = strategy.generate_signals()
    for s in signals:
        print(s)
