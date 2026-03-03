import datetime

import pandas as pd

from data.datafetchers import ConfigurableStockData

from .BaseIndicator import Indicator


class TEMA(Indicator):
    """
    Triple Exponential Moving Average (TEMA) Indicator.
    TEMA reduces the lag of traditional moving averages by
    applying multiple exponential smoothing layers.
    It is calculated using the formula:
    TEMA = (3 * EMA_1) - (3 * EMA_2) + EMA_3
    where:
    - EMA_1 is the Exponential Moving Average (EMA) of the price.
    - EMA_2 is the EMA of EMA_1.
    - EMA_3 is the EMA of EMA_2.
    """

    def __init__(self, data: pd.DataFrame, period: int = 14):
        """
        Initializes the TEMA indicator with historical price data
        and a specified period.

        :param data: A pandas DataFrame containing historical price data,
        including 'Close' prices.
        :param period: The number of periods for the TEMA calculation (default is 14).
        """
        self.period = period
        super().__init__(data, period=period)

    def calculate(self):
        """
        Calculates the Triple Exponential Moving Average (TEMA) for the given data.
        """
        ema_1 = self.data["Close"].ewm(span=self.period, adjust=False).mean()

        ema_2 = ema_1.ewm(span=self.period, adjust=False).mean()

        ema_3 = ema_2.ewm(span=self.period, adjust=False).mean()

        self.data["TEMA"] = (3 * ema_1) - (3 * ema_2) + ema_3

        self.values = self.data["TEMA"]

    def __repr__(self):
        """
        Returns a string representation of the TEMA indicator, including the period.
        """
        return f"<{self.__class__.__name__}(period={self.period})>"


if __name__ == "__main__":
    start_date = datetime.datetime(2024, 11, 22)
    end_date = datetime.datetime.today()

    stocks = ["VENUSPIPES.NS"]

    stock_data_bot = ConfigurableStockData(
        stocks=stocks,
        start_date=start_date,
        end_date=end_date,
        columns="All",
    )

    result = stock_data_bot.fetch(file_name="VENUSPIPES")

    tema_indicator = TEMA(result, period=14)

    tema_indicator.calculate()

    print(tema_indicator.get_values())
