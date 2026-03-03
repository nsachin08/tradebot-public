import pandas as pd

from .BaseIndicator import Indicator

class EMA(Indicator):
    """
    Exponential Moving Average (EMA) Indicator.
    Gives more weight to recent prices, making it more responsive
    to new information compared to SMA.
    """

    def __init__(self, data: pd.DataFrame, period: int = 20):
        super().__init__(data,period)

    def calculate(self):
        ema = self.data["Close"].ewm(span=self.period, adjust=False).mean()
        column_name = f"EMA_{self.period}"
        self.data[column_name] = ema
        self.values = ema 
        self._is_calculated = True

    def __repr__(self):
        return f"<EMA(period={self.period})>"
    

class EMACrossover(Indicator):
    """
    EMA Crossover detector.
    Detects Golden Cross (fast EMA crosses above slow EMA) and 
    Death Cross (fast EMA crosses below slow EMA).
    """

    def __init__(self, data: pd.DataFrame, fast_period: int = 9 , slow_period: int = 21):
       self.fast_period = fast_period
       self.slow_period = slow_period
       super().__init__(data,period=None)
    
    def calculate(self):
        self.fast_ema = self.data["Close"].ewm(span=self.fast_period, adjust=False).mean()
        self.slow_ema = self.data["Close"].ewm(span=self.slow_period, adjust=False).mean()

        self.data[f"EMA_{self.fast_period}"] = self.fast_ema
        self.data[f"EMA_{self.slow_period}"] = self.slow_ema

        self.golden_cross = self.crossover(self.fast_ema, self.slow_ema)
        self.death_cross = self.crossunder(self.slow_ema, self.fast_ema)

        self.values = self.fast_ema - self.slow_ema
        self._is_calculated = True
    
    def get_signals(self) -> pd.DataFrame:
        """ Returns DataFrame with golden_cross and death_cross boolean columns"""
        if not self._is_calculated: 
            self.calculate()
        return pd.DataFrame({
            "golden_cross": self.golden_cross,
            "death_cross": self.death_cross
        }, index=self.data.index)
    
    def __repr__(self):
        return f"<EMACrossover(fast={self.fast_period}, slow={self.slow_period})>"
        
       