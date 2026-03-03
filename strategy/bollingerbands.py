import datetime

from data.datafetchers import ConfigurableStockData

from .base_strategy import BaseStrategy  # Importing the simplified base class


class BollingerBandStrategy(BaseStrategy):
    def __init__(self, df, window=20, std_dev=2):
        super().__init__(df)  # Initialize the base class
        self.window = window  # User-defined window size
        self.std_dev = std_dev  # User-defined standard deviation multiplier

    def generate_signals(self):
        signals = []

        # Calculate Bollinger Bands
        self.df["Middle Band"] = self.df["Close"].rolling(window=self.window).mean()
        self.df["Std Dev"] = self.df["Close"].rolling(window=self.window).std()
        self.df["Upper Band"] = self.df["Middle Band"] + (
            self.df["Std Dev"] * self.std_dev
        )
        self.df["Lower Band"] = self.df["Middle Band"] - (
            self.df["Std Dev"] * self.std_dev
        )

        # Drop rows with NaN values in Bollinger Bands
        self.df = self.df.dropna()

        for i in range(
            1, len(self.df)
        ):  # Start from index 1 as we have already dropped NaNs
            prev_candle = self.df.iloc[i - 1]
            current_candle = self.df.iloc[i]

            # Directly compare scalar values of 'Close' and 'Open' columns
            if (
                prev_candle["Close"].item() < prev_candle["Open"].item()  # Red candle
                and prev_candle["Close"].item()
                <= prev_candle["Lower Band"].item()  # Touching lower band
            ):
                if (
                    current_candle["Close"].item() > current_candle["Open"].item()
                    and (  # Green candle
                        current_candle["Close"].item() - current_candle["Open"].item()
                    )
                    > (
                        prev_candle["Open"].item()
                        - prev_candle["Close"].item()  # Bigger body than red candle
                    )
                    and (prev_candle["Open"].item() < current_candle["Close"].item())
                ):  # current candle should be closing at higher
                    signals.append(
                        ("BUY", current_candle.name, current_candle["Close"])
                    )  # `current_candle.name` is the Date (which is the index value)

        return signals


# usage
def main():
    start_date = datetime.datetime(2024, 8, 1)
    end_date = datetime.datetime.today()

    stocks = ["PFC.NS"]

    # Initialize the stock data fetcher
    stock_data_bot = ConfigurableStockData(
        stocks=stocks,
        start_date=start_date,
        end_date=end_date,
        columns="All",
    )

    # Fetch the stock data
    result = stock_data_bot.fetch(file_name="UNIONBANK.NS")

    # Initialize the Bollinger Band Strategy with custom window and std_dev
    strategy = BollingerBandStrategy(result, window=22, std_dev=2)

    # Generate and print the signals
    signals = strategy.generate_signals()
    print(f"Number of signals generated: {len(signals)}")

    if len(signals) > 0:
        for signal in signals:
            action, date, price = signal
            print(f"{action: <10} {date} {price} ")
    else:
        print("No buy signals generated.")


if __name__ == "__main__":
    main()
