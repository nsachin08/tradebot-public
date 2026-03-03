import datetime

import pandas as pd

from data.datafetchers import ConfigurableStockData

from .BaseIndicator import Indicator


class VolumeOscillatorEMA(Indicator):
    """
    Volume Oscillator (VO) Indicator.
    It calculates the difference between
    a short-term and a long-term Exponential moving average of volume.
    """

    def __init__(
        self, data: pd.DataFrame, short_period: int = 5, long_period: int = 10
    ):
        """
        :param data: A pandas DataFrame with historical price data, including 'volume'
        :param short_period: The number of periods for the short-term moving average
        :param long_period: The number of periods for the long-term moving average
        """
        self.short_period = short_period
        self.long_period = long_period
        super().__init__(data, period=None)

    def calculate(self):
        """
        Calculate the Volume Oscillator: (EMA_short - EMA_long) / EMA_long * 100
        """
        self.data["EMA_short"] = (
            self.data["Volume"].ewm(span=self.short_period, adjust=False).mean()
        )
        self.data["EMA_long"] = (
            self.data["Volume"].ewm(span=self.long_period, adjust=False).mean()
        )

        self.values = (
            (self.data["EMA_short"] - self.data["EMA_long"]) / self.data["EMA_long"]
        ) * 100

    def __repr__(self):
        return (
            f"<{self.__class__.__name__}(short_period={self.short_period}, "
            f" long_period={self.long_period})>"
        )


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

    # Fetch the stock data
    result = stock_data_bot.fetch(file_name="VENUSPIPES")
    print(result["Volume"])

    vo_indicator = VolumeOscillatorEMA(result, short_period=5, long_period=10)

    # vo_indicator.plot(show=True)

    print(vo_indicator.get_values())
