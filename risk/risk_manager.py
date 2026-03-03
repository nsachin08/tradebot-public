# risk_manager.py
import pandas as pd


class RiskManager:
    def __init__(
        self,
        profit_target: float = 0.10,
        loss_threshold: float = 0.04,
        trailing_stop_pct: float = None,
        max_position_pct: float = 0.25,
    ):
        """
        Initialize the risk manager with comprehensive risk controls.

        :param profit_target: Target profit as decimal (e.g., 0.10 for 10%).
        :param loss_threshold: Max loss as decimal (e.g., 0.04 for 4%).
        :param trailing_stop_pct: Trailing stop-loss pct (None to disable).
        :param max_position_pct: Max % of portfolio per single position.
        """
        self.profit_target = profit_target
        self.loss_threshold = loss_threshold
        self.trailing_stop_pct = trailing_stop_pct
        self.max_position_pct = max_position_pct
        self._highest_price = 0.0

    def check_exit_conditions(self, purchase_price, current_price):
        """
        Check whether the position should be sold.

        :param purchase_price: The price at which the stock was bought.
        :param current_price: The current market price.
        :return: Tuple (signal, exit_reason)
        """
        price_change = (current_price - purchase_price) / purchase_price

        if price_change >= self.profit_target:
            return "SELL", "Profit target reached"
        elif price_change <= -self.loss_threshold:
            return "SELL", "Loss threshold hit"

        # Trailing stop-loss
        if self.trailing_stop_pct is not None:
            if current_price > self._highest_price:
                self._highest_price = current_price
            trailing_stop = self._highest_price * (1 - self.trailing_stop_pct)
            if current_price <= trailing_stop and self._highest_price > purchase_price:
                return "SELL", "Trailing stop hit"

        return "HOLD", "No action"

    def reset_trailing(self):
        """Reset trailing stop tracking for a new position."""
        self._highest_price = 0.0

    def calculate_position_size(
        self, portfolio_value: float, current_price: float, atr: float = None
    ) -> int:
        """
        Calculate optimal position size based on risk management.

        :param portfolio_value: Total portfolio value.
        :param current_price: Current stock price.
        :param atr: Average True Range (optional, for ATR-based sizing).
        :return: Number of shares to buy.
        """
        max_investment = portfolio_value * self.max_position_pct

        if atr is not None and atr > 0:
            # ATR-based position sizing (risk 2% of portfolio per trade)
            risk_per_share = atr * 2  # 2x ATR as stop distance
            risk_amount = portfolio_value * 0.02  # Risk 2% of portfolio
            position_size = int(risk_amount / risk_per_share)
            # Cap by max_position_pct
            max_shares = int(max_investment / current_price)
            return min(position_size, max_shares)
        else:
            return int(max_investment / current_price)

    def calculate_stop_loss(
        self, purchase_price: float, atr: float = None
    ) -> float:
        """
        Calculate stop-loss price.

        :param purchase_price: Price at which stock was bought.
        :param atr: ATR value (optional, for dynamic stops).
        :return: Stop-loss price.
        """
        if atr is not None and atr > 0:
            return purchase_price - (2 * atr)
        return purchase_price * (1 - self.loss_threshold)

    def calculate_take_profit(
        self, purchase_price: float, atr: float = None
    ) -> float:
        """
        Calculate take-profit price.

        :param purchase_price: Price at which stock was bought.
        :param atr: ATR value (optional, for dynamic targets).
        :return: Take-profit price.
        """
        if atr is not None and atr > 0:
            return purchase_price + (3 * atr)  # 3:1 reward-to-risk
        return purchase_price * (1 + self.profit_target)
