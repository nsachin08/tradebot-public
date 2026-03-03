import datetime
from collections import deque

from companies.final import companies
from data.datafetchers import ConfigurableStockData

from .base_strategy import BaseStrategy  # Importing the simplified base class


class GainX(BaseStrategy):
    def __init__(self, df, gainx=0, bounce=2):
        super().__init__(df)  # Initialize the base class
        self.threshold = gainx / 100
        self.signals = []
        self.bounce = 1 + (bounce / 100)

    def generate_signals(self):
        signal_queue = deque()  # Initialize the queue to store signals
        medium_signals = []  # Initialize the list to store medium-level signals

        # Step 1: Identify Three Consecutive Green Candles and Store Signals
        for i in range(len(self.df)):
            current_candle = self.df.iloc[i]
            signal_curr = None
            if i < len(self.df) - 2:
                next_candle = self.df.iloc[i + 1]
                third_candle = self.df.iloc[i + 2]

                # Check for three consecutive green candles
                if (
                    current_candle["Close"].item() > current_candle["Open"].item()
                    and next_candle["Close"].item() > next_candle["Open"].item()
                    and third_candle["Close"].item() > third_candle["Open"].item()
                ):
                    open_1 = current_candle["Open"].item()
                    close_3 = third_candle["Close"].item()
                    gain = (close_3 - open_1) / open_1

                    # Ensure the gain exceeds the threshold
                    if gain >= self.threshold:
                        trigger_date = current_candle.name[
                            1
                        ]  # Accessing the 'Date' from the multi-index
                        ticker = current_candle.name[
                            0
                        ]  # Accessing the 'Ticker' from the multi-index

                        signal_curr = {
                            "Action": "BUY",
                            "Ticker": ticker,
                            "GainMadeDate": trigger_date,
                            "Level": "Low",
                            "Price": open_1,
                            "GainBuyDate": None,
                        }

            while (
                signal_queue
                and current_candle["Low"].item()
                <= signal_queue[-1]["Price"] * self.bounce
                and current_candle.name[1] - signal_queue[-1]["GainMadeDate"]
                > datetime.timedelta(2)
            ):
                latest_medium_signal = signal_queue.pop()
                latest_medium_signal["Level"] = "Medium"
                latest_medium_signal["GainBuyDate"] = current_candle.name[1]
                latest_medium_signal["Price"] = current_candle["High"].item()
                medium_signals.append(latest_medium_signal)

            if signal_curr:
                signal_queue.append(signal_curr)

        return list(signal_queue) + medium_signals


# usage
def main():
    start_date = datetime.datetime(2024, 1, 1)
    end_date = datetime.datetime.today()

    final_Stocks = []
    # companies="PFC.NS"

    for stock in companies:
        stocks = [stock]

        # Initialize the stock df fetcher
        stock_data_bot = ConfigurableStockData(
            stocks=stocks,
            start_date=start_date,
            end_date=end_date,
            columns="All",
        )

        # Fetch the stock df
        result = stock_data_bot.fetch(file_name="UNIONBANK.NS")
        # print(result)
        # Initialize the GainX Band Strategy with custom window and std_dev
        strategy = GainX(result, gainx=15, bounce=2)

        # Generate and print the signals
        signals = strategy.generate_signals()
        print(f"Number of signals generated: {len(signals)}")
        # print(signals)
        if len(signals) > 0:
            for signal in signals:
                if signal["GainBuyDate"]:
                    final_Stocks.append([stock, signal["GainBuyDate"]])
                    print(signal)
        else:
            print("No buy signals generated.")

    # print(final_Stocks)
    sorted_data = sorted(final_Stocks, key=lambda x: x[1])
    print(sorted_data)


if __name__ == "__main__":
    main()
