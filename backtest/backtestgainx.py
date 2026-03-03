import datetime

from data.datafetchers import ConfigurableStockData
from risk.risk_manager import RiskManager
from strategy.gainx import GainX
from utils.queueLogger import logger


class BacktestGainX:
    def __init__(
        self, strategy, data, initial_balance=100000, risk_manager=None, part=1
    ):
        """
        Initialize the backtest with strategy, data, and risk manager.

        :param strategy: The strategy object that generates signals.
        :param data: DataFrame with stock data (includes 'Date' and 'Price').
        :param initial_balance: Starting balance for the portfolio.
        :param risk_manager: RiskManager object to manage profits and losses.
        """
        self.strategy = strategy
        self.data = data
        self.balance = initial_balance
        self.portfolio_value = initial_balance
        self.position = 0
        self.cash = initial_balance
        self.risk_manager = risk_manager if risk_manager else RiskManager()
        self.history = []
        self.last_action_date = (
            None  # Track the last action date to prevent buy/sell on the same day
        )
        self.signals = (
            self.strategy.generate_signals()
        )  # Generate buy signals once at the beginning
        self.part = part  # totalprice/part

    def execute_trade(self, signal, current_date, current_price, reason):
        """
        Execute a trade (buy or sell).

        :param signal: The signal (BUY or SELL).
        :param current_date: Date of the trade.
        :param current_price: Price of the stock at the time of the trade.
        """
        if signal == "BUY" and self.cash >= current_price:
            # Prevent buying if there's already an open position on the same day
            if self.last_action_date == current_date:
                logger.info(
                    f"Cannot buy on the same day as previous action: {current_date}"
                )
                return

            # Calculate 1/part of the available cash for the purchase
            invest_amount = self.cash / self.part

            # Calculate how many shares we can buy with 1/part of the available cash
            position_size = invest_amount // current_price
            if position_size == 0:
                logger.info(
                    f"Insufficient funds to buy at {current_date}. "
                    f"Current cash: {self.cash}."
                )
                return  # Skip the trade if insufficient funds to buy at least one share

            # Execute the trade: buy the stock with the invest_amount
            self.position += position_size
            invested_amount = position_size * current_price
            self.cash -= invested_amount
            self.last_action_date = current_date  # Update the last action date
            self.history.append(
                {
                    "date": current_date,
                    "action": "BUY",
                    "price": current_price,
                    "balance": self.cash + self.position * current_price,
                    "position": self.position,
                    "statusPerStock": 0,
                    "total_StatusPerStock": 0,
                    "Reason": "Position Matched",
                }
            )

            # Print details for BUY action
            logger.info(
                f"BUY at {current_date} | Price: {current_price} | "
                f"Account Balance Left: {self.cash} | "
                f"Invested Amount: {invested_amount} | "
                f"Portfolio Value: {self.cash + self.position * current_price}"
            )

        elif signal == "SELL" and self.position > 0:
            # Prevent selling if there's no open position
            if self.last_action_date == current_date:
                logger.info(
                    f"Cannot sell on the same day as previous action: {current_date}"
                )
                return

            # Sell the stock
            invested_amount = self.position * current_price
            self.cash += invested_amount
            statusPerStock = current_price - self.history[-1]["price"]
            total_StatusStock = statusPerStock * self.position
            self.position = 0
            self.last_action_date = current_date  # Update the last action date
            self.history.append(
                {
                    "date": current_date,
                    "action": "SELL",
                    "price": current_price,
                    "balance": self.cash + self.position * current_price,
                    "position": 0,
                    "change(%)": (current_price - self.history[-1]["price"])
                    / self.history[-1]["price"]
                    * 100,
                    "statusPerStock": statusPerStock,
                    "total_StatusStock": total_StatusStock,
                    "Reason": reason,
                }
            )

            # Print details for SELL action
            logger.info(
                f"SELL [{reason}] at {current_date} | Price: {current_price} | "
                f"Portfolio Value: {self.cash + self.position * current_price}"
            )

    def run(self):
        """
        Run the backtest using the provided strategy.

        :return: Final portfolio value after the backtest.
        """
        # Track the current date and position status
        logger.info(f"Number of signals: {len(self.signals)}")
        open_position = False
        purchase_price = 0

        for (ticker, date), row in self.data.iterrows():
            current_date = date.strftime("%Y-%m-%d")
            current_price = row.Close.iloc[0]

            buy_signal = None
            for signal in self.signals:
                signal_date = signal["GainBuyDate"]
                signal_date = signal_date.strftime("%Y-%m-%d")
                if signal_date == current_date:
                    buy_signal = signal
                    break

            if buy_signal:
                # If it's a BUY signal, execute a buy
                self.execute_trade("BUY", current_date, current_price, "")
                open_position = True
                purchase_price = current_price  # Set the purchase price

            if open_position:
                signal_result, reason = self.risk_manager.check_exit_conditions(
                    purchase_price, current_price
                )
                if signal_result == "SELL":
                    # Execute SELL based on risk manager condition
                    self.execute_trade("SELL", current_date, current_price, reason)
                    open_position = False  # Reset position after selling
                    purchase_price = 0  # Reset the purchase price

        # After all trades, calculate final portfolio value
        final_value = self.cash + self.position * self.data.iloc[-1]["Close"]
        total_return = (final_value - self.balance) / self.balance * 100
        logger.info(f"Final Portfolio Value:  {final_value.values[0]}")
        logger.info(f"Total Return: {total_return.values[0]}%")
        return final_value, total_return, self.history


# Example usage
if __name__ == "__main__":
    stocks = [["RATEGAIN.NS"]]
    for stock in stocks:
        start_date = datetime.datetime(2024, 1, 1)
        end_date = datetime.datetime.today()
        stock_data_bot = ConfigurableStockData(
            stocks=stock,
            start_date=start_date,
            end_date=end_date,
            columns="All",
        )
        data = stock_data_bot.fetch(file_name="abc")
        strategy = GainX(data, gainx=15, bounce=2)
        risk_manager = RiskManager(profit_target=0.10, loss_threshold=0.04)
        backtest = BacktestGainX(
            strategy, data, initial_balance=100000, risk_manager=risk_manager
        )
        final_value, total_return, history = backtest.run()
