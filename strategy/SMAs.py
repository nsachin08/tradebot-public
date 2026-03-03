import datetime

import pandas as pd

from data.datafetchers import ConfigurableStockData
from Indicators.SMAs import SMAs
from utils.queueLogger import logger

from .base_strategy import BaseStrategy  # Importing the simplified base class


class SMAsStrategy(BaseStrategy):
    def __init__(
        self,
        df,
        date=datetime.datetime.today(),
        periods=[50, 100, 200],
        smas_line_diff_threshold=5,
    ):
        super().__init__(df)  # Initialize the base class
        self.date = date.date() if isinstance(date, datetime.datetime) else date
        self.periods = periods
        self.signals = None
        self.smas_line_diff_threshold = smas_line_diff_threshold / 100

    def generate_signals(self):
        try:
            smas_indicator = SMAs(self.df, periods=self.periods)
            smas_indicator.calculate()
            smas_values = smas_indicator.get_values()
            target_date = pd.Timestamp(self.date)
            if target_date in smas_values.index.get_level_values("Date"):
                smas_values_periods = smas_values.loc[(slice(None), target_date), :]

                sma0 = smas_values_periods.iloc[0][f"SMA_{self.periods[0]}"].item()
                sma1 = smas_values_periods.iloc[0][f"SMA_{self.periods[1]}"].item()
                sma2 = smas_values_periods.iloc[0][f"SMA_{self.periods[2]}"].item()

                if sma0 < sma1 < sma2:
                    diff1 = (sma1 - sma0) / sma0
                    diff2 = (sma2 - sma1) / sma1

                    if (
                        diff1 > self.smas_line_diff_threshold
                        and diff2 > self.smas_line_diff_threshold
                    ):
                        return True

            logger.info(f"Date {target_date} not in SMAs data.")
            return False

        except Exception as e:
            logger.info(f"Error generating signals: {e}")
            return None


# usage
def main():
    start_date = datetime.datetime(2024, 1, 1)
    end_date = datetime.datetime.today()
    date = datetime.datetime(2025, 2, 20)

    stocks = ["CGCL.NS"]

    # Initialize the stock df fetcher
    stock_data_bot = ConfigurableStockData(
        stocks=stocks,
        start_date=start_date,
        end_date=end_date,
        columns="All",
    )

    # Fetch the stock df
    result = stock_data_bot.fetch(file_name="UNIONBANK.NS")

    # Initialize the SMAsStrategy Band Strategy with custom date, period and threshold
    strategy = SMAsStrategy(
        result, date=date, periods=[50, 100, 200], smas_line_diff_threshold=2
    )

    # Generate and print the signals
    signals = strategy.generate_signals()
    # print(signals)
    if signals:
        print(signals)
    else:
        print("No buy signals generated.")


if __name__ == "__main__":
    main()
