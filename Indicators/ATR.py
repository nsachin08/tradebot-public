import numpy as np
import pandas as pd

from .BaseIndicator import Indicator

class ATR(Indicator):
    """
    Average True Range (ATR) Indicator.
    Measures market volatility by calculating the average range of price movements over a specified period.

    True Range = max(High - Low, |High -PrevClose|, |Low -PrevClose|)
    ATR = EMA/SMA of True Range over the period.

    Essential for setting stop-loss levels and identifying potential breakouts.
    """

    def __init__(self,data: pd.DataFrame ,period: int = 14, use_sma: bool = True):
        self.use_sma = use_sma
        super().__init__(data, period)
    
    def calculate(self):
        high = self.data['High']
        low = self.data['Low']
        close = self.data['Close']

        prev_close = close.shift(1)

        tr1 = high - low
        tr2 = (high - prev_close).abs()
        tr3 = (low - prev_close).abs()

        true_range = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
        self.data["True_Range"] = true_range

        if self.use_sma:
            atr = true_range.ewm(alpha=1.0 / self.period, min_periods=self.period, adjust=False).mean()
        else:
            atr = true_range.rolling(window=self.period).mean()
        
        self.data["ATR"] = atr
        self.values = atr
        self._is_calculated = True
    
    def get_volatility_level(self, index: int = -1) -> str:
        """
        Classifies volatility level based on ATR value.
        Levels: Low, Medium, High
        Thresholds can be adjusted based on the asset's historical volatility.
        """
        
        vals = self.get_values()
        current_atr = float(vals.iloc[index])
        avg_atr = float(vals.mean())

        if current_atr < avg_atr * 0.75:
            return "Low"
        elif current_atr > avg_atr * 1.25:
            return "High"
        return "Medium"

    def __repr__(self):
        return f"<ATR(period={self.period}, use_sma={self.use_sma})>"