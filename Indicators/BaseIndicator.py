import matplotlib.pyplot as plt
import pandas as pd


class Indicator:
    """
    Base class for all trading indicators.
    Subclasses should implement the `calculate` method to compute the indicator.
    Provides common utility methods for signal generation and validation.
    """

    def __init__(self, data: pd.DataFrame, period: int = None):
        """
        :param data: A pandas DataFrame with historical price data
        (including 'close' and possibly 'volume')
        :param period: The number of periods
        """
        self.data = data
        self.period = period
        self.values = None
        self._is_calculated = False

    def calculate(self):
        """
        This method should be implemented by subclasses
        to calculate the indicator values.
        """
        raise NotImplementedError("Subclasses should implement the `calculate` method.")

    def get_values(self) -> pd.Series:
        """
        Returns the calculated values of the indicator.
        """
        if not self._is_calculated:
            self.calculate()
            self._is_calculated = True
        return self.values
    
    def reset(self):
        """
        Resets the indicator values and calculation state.
        """
        self.values = None
        self._is_calculated = False
    
    def is_bullish(self, index: int = -1) -> bool:
        """
        Override in subclasses for bullish signal detection.
        """
        return False

    def is_bearish(self, index: int = -1) -> bool:
        """
        Override in subclasses for bearish signal detection.
        """
        return False
    
    def crossover(self, series_a: pd.Series, series_b: pd.Series) -> pd.Series:
        """Detects crossovers: series_a crosses above series_b."""
        return (series_a > series_b) & (series_a.shift(1) <= series_b.shift(1))
    
    def crossunder(self, series_a: pd.Series, series_b: pd.Series) -> pd.Series:
        """Detects crossunders: series_a crosses below series_b."""
        return (series_a < series_b) & (series_a.shift(1) >= series_b.shift(1))

    def plot(self, show=True):
        """
        Plots the indicator values along with the closing price.
        """
        plt.figure(figsize=(14, 7))
        close_col = "Close" if "Close" in self.data.columns else "close"
        if close_col in self.data.columns:
            plt.plot(self.data[close_col], label="Close Price", color="black", alpha=0.7)
        plt.plot(self.get_values(), label=self.__class__.__name__, color="blue")
        plt.title(f"{self.__class__.__name__} vs Close Price")
        plt.xlabel("Date")
        plt.ylabel("Price")
        plt.legend()
        plt.grid(True,alpha=0.3)
        plt.tight_layout()
        if show:
            plt.show()

    def __repr__(self):
        return f"<{self.__class__.__name__}(period={self.period})>"
