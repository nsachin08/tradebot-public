import datetime

import pandas as pd

from data.datafetchers import ConfigurableStockData

from .BaseIndicator import Indicator


class SMAs(Indicator):
    """
    Simple Moving Average (SMA) Indicator.
    The SMA is a widely used technical indicator
    that calculates the average price of a security
    over a specified number of periods. It is used
    to smooth out price data and identify trends.
    """

    def __init__(self, data: pd.DataFrame, periods: list = [5, 10, 20]):
        """
        Initializes the SMA indicator with historical
        price data and a list of periods for the moving averages.

        :param data: A pandas DataFrame containing historical
        price data, including 'Close' prices.
        :param periods: A list of integers representing the periods
        for which SMAs will be calculated (default is [5, 10, 20]).
        """
        self.periods = periods
        super().__init__(data, period=None)

    def calculate(self):
        """
        Calculates the Simple Moving Average (SMA) for the given data
        for each specified period.
        The SMA is computed as the rolling mean of the 'Close' prices
        over each period.
        """
        for period in self.periods:
            column_name = f"SMA_{period}"
            self.data[column_name] = self.data["Close"].rolling(window=period).mean()

        # Store the calculated SMA values in the `values` attribute
        self.values = self.data[[f"SMA_{period}" for period in self.periods]]

    def __repr__(self):
        """
        Returns a string representation of the SMA indicator,
        including the list of periods.
        """
        return f"<{self.__class__.__name__}(periods={self.periods})>"


if __name__ == "__main__":
    start_date = datetime.datetime(2023, 11, 22)
    end_date = datetime.datetime.today()

    stocks = ["VENUSPIPES.NS"]

    stock_data_bot = ConfigurableStockData(
        stocks=stocks,
        start_date=start_date,
        end_date=end_date,
        columns="All",
    )

    result = stock_data_bot.fetch(file_name="VENUSPIPES")

    smas_indicator = SMAs(result, periods=[50, 100, 200])

    smas_indicator.calculate()

    # Print the calculated SMA values
    print(smas_indicator.get_values())
