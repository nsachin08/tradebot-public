import datetime

import pandas as pd

from data.datafetchers import ConfigurableStockData

from .BaseIndicator import Indicator


class SupportBand(Indicator):
    """
    Support Band Indicator.
    It calculates a support band based on a
    moving average of the closing price,
    with a specified buffer below the moving average.
    The support level can be calculated using either
      a fixed buffer or a percentage-based buffer.
    """

    def __init__(
        self,
        data: pd.DataFrame,
        short_period: int = 50,
        long_period: int = 200,
        buffer_pct: float = 0.02,
    ):
        """
        :param data: A pandas DataFrame with
        historical price data, including 'close'
        :param short_period: The number of periods
        for the short-term moving average (e.g., 50 days)
        :param long_period: The number of periods
        for the long-term moving average (e.g., 200 days)
        :param buffer_pct: The percentage buffer
        below the moving average for support levels
        """
        self.short_period = short_period
        self.long_period = long_period
        self.buffer_pct = buffer_pct
        super().__init__(data, period=None)

    def calculate(self):
        """
        Calculate the Support Band:
        - Short-term moving average (e.g., 50-day)
        and long-term moving average (e.g., 200-day)
        - Apply buffer percentage below
        the moving average to create a support band
        """
        # Calculate short and long period moving averages of the closing price
        self.data["SMA_short"] = (
            self.data["Close"].rolling(window=self.short_period).mean()
        )
        self.data["SMA_long"] = (
            self.data["Close"].rolling(window=self.long_period).mean()
        )

        # Calculate the support band with a
        # buffer percentage below the short-term moving average
        self.data["SupportBand"] = self.data["SMA_short"] * (1 - self.buffer_pct)

        self.values = self.data["SupportBand"]

    def __repr__(self):
        return (
            f"<{self.__class__.__name__}(short_period={self.short_period}, "
            f" long_period={self.long_period}, buffer_pct={self.buffer_pct})>"
        )


if __name__ == "__main__":
    start_date = datetime.datetime(2024, 7, 1)  # For the last 6 months
    end_date = datetime.datetime.today()
    stocks = ["AAPL"]

    # Fetch stock data
    stock_data_bot = ConfigurableStockData(
        stocks=stocks,
        start_date=start_date,
        end_date=end_date,
        columns="All",
    )

    # Fetch the stock data
    result = stock_data_bot.fetch(file_name="apple")
    print(result["Close"])

    # Instantiate the SupportBand indicator
    support_band_indicator = SupportBand(
        result, short_period=50, long_period=200, buffer_pct=0.02
    )

    # Calculate the Support Band
    support_band_indicator.calculate()

    # Print the Support Band values
    print(support_band_indicator.get_values())
