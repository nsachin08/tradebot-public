import datetime

import pandas as pd

from api.helper.holidays import holidays
from companies.final import companies
from data.datafetchers import ConfigurableStockData
from Indicators.VolumeOscillatorEMA import VolumeOscillatorEMA
from utils.queueLogger import logger

from .base_strategy import BaseStrategy
from .bollingerbands import BollingerBandStrategy


class BollingerBandsWithVolOsc(BaseStrategy):
    def __init__(
        self,
        df,
        stocks,
        window=20,
        std_dev=2,
        short_period=5,
        long_period=10,
        volm_thresholds=[2, 5, 9],
    ):
        """
        :param df: DataFrame with historical price data including 'Volume'
        :param window: Period for Bollinger Bands
        :param std_dev: Standard deviation for Bollinger Bands
        :param short_period: Short period for the Volume Oscillator
        :param long_period: Long period for the Volume Oscillator
        :param volm_thresholds: List of thresholds for
        Volume Oscillator on day -2, -1, and 0
        """
        super().__init__(df)
        self.bbStrategy = BollingerBandStrategy(df, window, std_dev)
        self.volmOsc = VolumeOscillatorEMA(df, short_period, long_period)
        self.volm_thresholds = volm_thresholds  # [2%, 5%, 9%]
        self.stocks = stocks

    def adjust_to_next_trading_day(self, date):
        """
        Adjust the signal date to the next trading day
        if it falls on a weekend (Saturday/Sunday).
        If the date is Friday, adjust it to Monday.
        """
        if date.weekday() == 4:  # If it's a Friday (weekday() returns 4 for Friday)
            # Move to the following Monday
            date = date + datetime.timedelta(days=3)
        elif (
            date.weekday() == 5
        ):  # If it's a Saturday (weekday() returns 5 for Saturday)
            # Move to the following Monday
            date = date + datetime.timedelta(days=2)
        elif date.weekday() == 6:  # If it's a Sunday (weekday() returns 6 for Sunday)
            # Move to the following Monday
            date = date + datetime.timedelta(days=1)
        else:
            date = date + datetime.timedelta(days=1)
        while True:
            if str(date) in holidays:
                date += datetime.timedelta(days=1)
            else:
                break
        return date

    def generate_signals(self):
        """
        Generate buy signals based on Bollinger Bands and Volume Oscillator.
        Only signals that meet the volume threshold criteria are kept.
        """
        bb_signals = self.bbStrategy.generate_signals()
        self.volmOsc.calculate()  # Calculate the Volume Oscillator values

        # List to store the final signals after applying the volume filter
        filtered_signals = []
        # print(self.df)
        # Iterate over the Bollinger Band buy signals
        for stock in self.stocks:
            for signal in bb_signals:
                signal_date = pd.to_datetime(
                    signal[1][1]
                ).date()  # Date of the buy signal (assuming it's in signal[1])
                # print(f'Older Date {signal_date}')
                signal_date = self.adjust_to_next_trading_day(signal_date)
                # print(f'Update Date {signal_date}')
                if signal_date > datetime.datetime.today().date():
                    filtered_signals.append(signal)
                    continue
                signal_date = signal_date.strftime("%Y-%m-%d")
                signal_date_idx = self.df.index.get_loc((stock, signal_date))
                # Check if the index is valid and if there are at
                # least 3 days of data before the signal
                if signal_date_idx >= 2:
                    # Access Volume Oscillator values for the previous three days
                    vo_day_2 = self.volmOsc.values.iloc[signal_date_idx - 2]
                    vo_day_1 = self.volmOsc.values.iloc[signal_date_idx - 1]
                    vo_day_0 = self.volmOsc.values.iloc[signal_date_idx]

                    # Check if the VO values are above the thresholds
                    # for each day (-2, -1, 0)
                    if (  # condition 1
                        vo_day_2 > self.volm_thresholds[0]
                        and vo_day_1 > self.volm_thresholds[1]  # Day -2
                        and vo_day_0  # Day -1
                        > self.volm_thresholds[2]  # Day 0 (Signal day)
                    ):
                        filtered_signals.append(
                            signal
                        )  # Add the signal if it meets the conditions
                    if (  # condition 2
                        vo_day_0 > vo_day_1
                        and vo_day_1 > vo_day_2  # Day -2
                        and vo_day_2 > 0 > 0  # Day -1  # Day 0 (Signal day)
                    ):
                        filtered_signals.append(
                            signal
                        )  # Add the signal if it meets the conditions
                    if vo_day_0 > 0 and vo_day_1 > 0:  # condition 3
                        filtered_signals.append(signal)  # Add th
        return filtered_signals


# Example usage
def main():
    start_date = datetime.datetime(2024, 1, 1)
    end_date = datetime.datetime.today()

    final_Stocks = []

    for stock in companies:
        stocks = [stock]

        # Initialize the stock data fetcher
        stock_data_bot = ConfigurableStockData(
            stocks=stocks,
            start_date=start_date,
            end_date=end_date,
            columns="All",  # Ensure 'Volume' is one of the columns in the data
        )

        # Fetch the stock data
        result = stock_data_bot.fetch(file_name="UNIONBANK.NS")
        # print(result.index.get_loc(('PFC.NS','2024-01-04')))

        # Initialize the Bollinger Bands strategy with custom window,
        # std_dev, and volume oscillator settings
        volm_thresholds = [
            2,
            5,
            9,
        ]  # Custom thresholds for Volume Oscillator (Day-2, Day-1, Day-0)
        strategy = BollingerBandsWithVolOsc(
            result,
            stocks,
            window=22,
            std_dev=2,
            short_period=5,
            long_period=10,
            volm_thresholds=volm_thresholds,
        )

        # Generate and print the signals
        signals = strategy.generate_signals()
        logger.info(f"Number of filtered buy signals generated: {len(signals)}")

        if len(signals) > 0:
            for signal in signals:
                action, date, price = signal
                final_Stocks.append([stock, date])
                logger.info(f"{action: <10} {date} {price} ")

        else:
            logger.info("No buy signals generated.")

    sorted_data = sorted(final_Stocks, key=lambda x: x[1][1])
    logger.info(sorted_data)


#     stocks = ["BAJFINANCE.NS"]

# # Initialize the stock data fetcher
#     stock_data_bot = ConfigurableStockData(
#         stocks=stocks,
#         start_date=start_date,
#         end_date=end_date,
#         columns="All",  # Ensure 'Volume' is one of the columns in the data
#     )

#     # Fetch the stock data
#     result = stock_data_bot.fetch(file_name="UNIONBANK.NS")
#     # print(result.index.get_loc(('PFC.NS','2024-01-04')))

#     # Initialize the Bollinger Bands strategy with custom window,
#     # std_dev, and volume oscillator settings
#     volm_thresholds = [
#         2,
#         5,
#         9,
#     ]  # Custom thresholds for Volume Oscillator (Day-2, Day-1, Day-0)
#     strategy = BollingerBandsWithVolOsc(
#         result,
#         stocks,
#         window=22,
#         std_dev=2,
#         short_period=5,
#         long_period=10,
#         volm_thresholds=volm_thresholds,
#     )

#     # Generate and print the signals
#     signals = strategy.generate_signals()
#     print(f"Number of filtered buy signals generated: {len(signals)}")

#     if len(signals) > 0:
#         for signal in signals:
#             action, date, price = signal
#             print(f"{action: <10} {date} {price} ")
#     else:
#         print("No buy signals generated.")


if __name__ == "__main__":
    main()
