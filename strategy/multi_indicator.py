"""
Multi-Indicator Confluence Strategy (Ultimate Edition).
Generates signals based on agreement from ALL available indicators.
Only triggers when a configurable minimum number of indicators agree.

Indicators used (12 total):
- RSI: Oversold/Overbought detection
- MACD: Trend momentum
- SuperTrend: Trend direction
- ADX: Trend strength + directional
- Bollinger Bands: Volatility extremes
- OBV: Volume confirmation
- Stochastic Oscillator: Momentum oscillator
- CCI: Overbought/Oversold momentum
- MFI: Volume-weighted RSI (smart money)
- ParabolicSAR: Trend direction + reversal
- KeltnerChannel: Volatility breakout / squeeze
- EMA: Trend filter

This strategy is designed for Indian stocks and aims to reduce
false signals by requiring confluence from multiple sources.
Higher min_agreement = fewer but higher quality signals.
"""

import datetime

import pandas as pd

from Indicators.ADX import ADX
from Indicators.BollingerBands import BollingerBands
from Indicators.CCI import CCI
from Indicators.EMA import EMA
from Indicators.KeltnerChannel import KeltnerChannel
from Indicators.MACD import MACD
from Indicators.MFI import MFI
from Indicators.OBV import OBV
from Indicators.ParabolicSAR import ParabolicSAR
from Indicators.RSI import RSI
from Indicators.StochasticOscillator import StochasticOscillator
from Indicators.SuperTrend import SuperTrend
from utils.queueLogger import logger

from .base_strategy import BaseStrategy

TOTAL_INDICATORS = 12


class MultiIndicatorConfluence(BaseStrategy):
    def __init__(
        self,
        df: pd.DataFrame,
        stocks: list,
        min_buy_signals: int = 5,
        min_sell_signals: int = 5,
        rsi_period: int = 14,
        macd_fast: int = 12,
        macd_slow: int = 26,
        macd_signal: int = 9,
        st_period: int = 10,
        st_multiplier: float = 3.0,
        adx_period: int = 14,
        bb_period: int = 20,
        bb_std: float = 2.0,
        stoch_k: int = 14,
        stoch_d: int = 3,
        cci_period: int = 20,
        mfi_period: int = 14,
        ema_period: int = 50,
        kc_ema_period: int = 20,
        kc_multiplier: float = 2.0,
    ):
        super().__init__(df)
        self.stocks = stocks
        self.min_buy_signals = min_buy_signals
        self.min_sell_signals = min_sell_signals
        self.rsi_period = rsi_period
        self.macd_fast = macd_fast
        self.macd_slow = macd_slow
        self.macd_signal = macd_signal
        self.st_period = st_period
        self.st_multiplier = st_multiplier
        self.adx_period = adx_period
        self.bb_period = bb_period
        self.bb_std = bb_std
        self.stoch_k = stoch_k
        self.stoch_d = stoch_d
        self.cci_period = cci_period
        self.mfi_period = mfi_period
        self.ema_period = ema_period
        self.kc_ema_period = kc_ema_period
        self.kc_multiplier = kc_multiplier

    def generate_signals(self):
        """
        Generate signals based on multi-indicator confluence.
        Returns list of dicts with action, date, price, confidence, and contributing indicators.
        """
        signals = []
        df_copy = self.df.copy()

        # ===== Calculate ALL indicators =====
        rsi = RSI(df_copy, period=self.rsi_period)
        rsi.calculate()

        macd = MACD(
            df_copy,
            fast_period=self.macd_fast,
            slow_period=self.macd_slow,
            signal_period=self.macd_signal,
        )
        macd.calculate()

        st = SuperTrend(df_copy, period=self.st_period, multiplier=self.st_multiplier)
        st.calculate()

        adx = ADX(df_copy, period=self.adx_period)
        adx.calculate()

        bb = BollingerBands(df_copy, period=self.bb_period, std_multiplier=self.bb_std)
        bb.calculate()

        obv = OBV(df_copy)
        obv.calculate()

        stoch = StochasticOscillator(df_copy, k_period=self.stoch_k, d_period=self.stoch_d)
        stoch.calculate()

        cci = CCI(df_copy, period=self.cci_period)
        cci.calculate()

        mfi = MFI(df_copy, period=self.mfi_period)
        mfi.calculate()

        sar = ParabolicSAR(df_copy)
        sar.calculate()

        kc = KeltnerChannel(df_copy, ema_period=self.kc_ema_period, multiplier=self.kc_multiplier)
        kc.calculate()

        ema = EMA(df_copy, period=self.ema_period)
        ema.calculate()

        start_idx = max(self.macd_slow, self.bb_period, self.ema_period, 52) + 2

        for i in range(start_idx, len(self.df)):
            try:
                current = self.df.iloc[i]
                close_val = float(current["Close"])
                prev = self.df.iloc[i - 1]
                prev_close = float(prev["Close"])

                buy_count = 0
                sell_count = 0
                buy_reasons = []
                sell_reasons = []

                # 1. RSI
                rsi_val = float(rsi.values.iloc[i])
                if rsi_val < 30:
                    buy_count += 1
                    buy_reasons.append(f"RSI oversold ({rsi_val:.1f})")
                elif rsi_val > 70:
                    sell_count += 1
                    sell_reasons.append(f"RSI overbought ({rsi_val:.1f})")

                # 2. MACD
                macd_val = float(macd.macd_line.iloc[i])
                signal_val = float(macd.signal_line.iloc[i])
                prev_macd = float(macd.macd_line.iloc[i - 1])
                prev_sig = float(macd.signal_line.iloc[i - 1])
                if macd_val > signal_val and prev_macd <= prev_sig:
                    buy_count += 1
                    buy_reasons.append("MACD bullish crossover")
                elif macd_val < signal_val and prev_macd >= prev_sig:
                    sell_count += 1
                    sell_reasons.append("MACD bearish crossover")

                # 3. SuperTrend direction
                st_dir = float(st.direction.iloc[i])
                if st_dir == 1:
                    buy_count += 1
                    buy_reasons.append("SuperTrend uptrend")
                elif st_dir == -1:
                    sell_count += 1
                    sell_reasons.append("SuperTrend downtrend")

                # 4. ADX + DI
                adx_val = float(adx.values.iloc[i])
                plus_di = float(adx.plus_di.iloc[i])
                minus_di = float(adx.minus_di.iloc[i])
                if adx_val > 25 and plus_di > minus_di:
                    buy_count += 1
                    buy_reasons.append(f"ADX strong uptrend ({adx_val:.1f})")
                elif adx_val > 25 and minus_di > plus_di:
                    sell_count += 1
                    sell_reasons.append(f"ADX strong downtrend ({adx_val:.1f})")

                # 5. Bollinger Bands
                lower_bb = float(bb.lower_band.iloc[i])
                upper_bb = float(bb.upper_band.iloc[i])
                if close_val <= lower_bb:
                    buy_count += 1
                    buy_reasons.append("Price at lower Bollinger Band")
                elif close_val >= upper_bb:
                    sell_count += 1
                    sell_reasons.append("Price at upper Bollinger Band")

                # 6. OBV
                obv_val = float(obv.values.iloc[i])
                obv_ema_val = float(obv.obv_ema.iloc[i])
                if obv_val > obv_ema_val:
                    buy_count += 1
                    buy_reasons.append("OBV above EMA (volume bullish)")
                else:
                    sell_count += 1
                    sell_reasons.append("OBV below EMA (volume bearish)")

                # 7. Stochastic Oscillator
                stoch_k_val = float(stoch.k_values.iloc[i])
                stoch_d_val = float(stoch.d_values.iloc[i])
                prev_stoch_k = float(stoch.k_values.iloc[i - 1])
                prev_stoch_d = float(stoch.d_values.iloc[i - 1])
                if stoch_k_val < 20:
                    buy_count += 1
                    buy_reasons.append(f"Stochastic oversold ({stoch_k_val:.1f})")
                elif stoch_k_val > 80:
                    sell_count += 1
                    sell_reasons.append(f"Stochastic overbought ({stoch_k_val:.1f})")

                # 8. CCI
                cci_val = float(cci.values.iloc[i])
                if cci_val < -100:
                    buy_count += 1
                    buy_reasons.append(f"CCI oversold ({cci_val:.1f})")
                elif cci_val > 100:
                    sell_count += 1
                    sell_reasons.append(f"CCI overbought ({cci_val:.1f})")

                # 9. MFI (smart money)
                mfi_val = float(mfi.values.iloc[i])
                if mfi_val < 20:
                    buy_count += 1
                    buy_reasons.append(f"MFI oversold ({mfi_val:.1f}) — smart money accumulating")
                elif mfi_val > 80:
                    sell_count += 1
                    sell_reasons.append(f"MFI overbought ({mfi_val:.1f}) — smart money distributing")

                # 10. Parabolic SAR
                sar_val = float(sar.values.iloc[i])
                prev_sar = float(sar.values.iloc[i - 1])
                if sar_val < close_val and prev_sar > prev_close:
                    buy_count += 1
                    buy_reasons.append("Parabolic SAR bullish flip")
                elif sar_val > close_val and prev_sar < prev_close:
                    sell_count += 1
                    sell_reasons.append("Parabolic SAR bearish flip")

                # 11. Keltner Channel
                kc_upper = float(kc.upper.iloc[i])
                kc_lower = float(kc.lower.iloc[i])
                kc_mid = float(kc.middle.iloc[i])
                if close_val <= kc_lower:
                    buy_count += 1
                    buy_reasons.append("Price at lower Keltner Channel")
                elif close_val >= kc_upper:
                    sell_count += 1
                    sell_reasons.append("Price at upper Keltner Channel")

                # 12. EMA trend filter
                ema_val = float(ema.values.iloc[i])
                if close_val > ema_val:
                    buy_count += 1
                    buy_reasons.append(f"Price above EMA{self.ema_period}")
                else:
                    sell_count += 1
                    sell_reasons.append(f"Price below EMA{self.ema_period}")

                # ===== Generate signal if enough indicators agree =====
                if buy_count >= self.min_buy_signals:
                    confidence = buy_count / TOTAL_INDICATORS
                    signals.append({
                        "Action": "BUY",
                        "Date": current.name,
                        "Price": current["Close"],
                        "Confidence": round(confidence * 100, 1),
                        "Indicators": buy_reasons,
                        "BuyCount": buy_count,
                        "SellCount": sell_count,
                    })
                elif sell_count >= self.min_sell_signals:
                    confidence = sell_count / TOTAL_INDICATORS
                    signals.append({
                        "Action": "SELL",
                        "Date": current.name,
                        "Price": current["Close"],
                        "Confidence": round(confidence * 100, 1),
                        "Indicators": sell_reasons,
                        "BuyCount": buy_count,
                        "SellCount": sell_count,
                    })

            except (IndexError, KeyError, ValueError) as e:
                logger.warning(f"Confluence error at index {i}: {e}")
                continue

        return signals
