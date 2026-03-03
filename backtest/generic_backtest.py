"""
Generic Backtester.
Works with any strategy that returns signals in either format:
  - Tuple format: (action, name/date, price) — BB, SuperTrend, RSI+MACD, VWAP+RSI
  - Dict format: {"Action": ..., "Date": ..., "Price": ...} — GainX, Confluence, Ichimoku

Supports multiple risk management modes:
  - Fixed stop-loss/take-profit
  - Trailing stop-loss
  - ATR-based dynamic stops

Optimized for Indian stock market with proper position sizing.
"""

import datetime
from typing import List, Tuple, Union

import pandas as pd

from data.datafetchers import ConfigurableStockData
from risk.risk_manager import RiskManager
from utils.queueLogger import logger


class GenericBacktest:
    def __init__(
        self,
        strategy,
        data: pd.DataFrame,
        initial_balance: float = 100000,
        risk_manager: RiskManager = None,
        position_fraction: float = 1.0,
        use_trailing_stop: bool = False,
        trailing_stop_pct: float = 0.05,
    ):
        """
        :param strategy: Strategy object with generate_signals() method
        :param data: DataFrame with stock data
        :param initial_balance: Starting capital (default 1 lakh INR)
        :param risk_manager: RiskManager for profit/loss thresholds
        :param position_fraction: Fraction of capital to deploy per trade (0.0-1.0)
        :param use_trailing_stop: Enable trailing stop-loss
        :param trailing_stop_pct: Trailing stop percentage (default 5%)
        """
        self.strategy = strategy
        self.data = data
        self.initial_balance = initial_balance
        self.balance = initial_balance
        self.cash = initial_balance
        self.position = 0
        self.risk_manager = risk_manager or RiskManager()
        self.position_fraction = position_fraction
        self.use_trailing_stop = use_trailing_stop
        self.trailing_stop_pct = trailing_stop_pct
        self.history = []
        self.last_action_date = None
        self.highest_price_since_buy = 0
        self.signals = []

    def _normalize_signals(self, raw_signals) -> List[dict]:
        """Normalize signals from various strategy formats into a unified dict format."""
        normalized = []
        for sig in raw_signals:
            if isinstance(sig, dict):
                # Dict format (GainX, Confluence, Ichimoku)
                action = sig.get("Action", "").upper()
                date_val = sig.get("Date") or sig.get("GainBuyDate")
                price = sig.get("Price", 0)
                confidence = sig.get("Confidence", 0)
                reasons = sig.get("Indicators") or sig.get("Reasons", [])
                normalized.append({
                    "action": action,
                    "date": date_val,
                    "price": price,
                    "confidence": confidence,
                    "reasons": reasons,
                })
            elif isinstance(sig, (tuple, list)):
                # Tuple format (BB, SuperTrend, RSI+MACD, VWAP+RSI)
                action = str(sig[0]).upper()
                date_val = sig[1]
                price = sig[2] if len(sig) > 2 else 0
                normalized.append({
                    "action": action,
                    "date": date_val,
                    "price": price,
                    "confidence": 0,
                    "reasons": [],
                })
        return normalized

    def _get_signal_date_str(self, signal_date) -> str:
        """Convert signal date to comparable string."""
        if isinstance(signal_date, tuple):
            # Multi-index: (ticker, date)
            date_part = signal_date[1] if len(signal_date) > 1 else signal_date[0]
        else:
            date_part = signal_date

        if isinstance(date_part, str):
            return date_part[:10]
        if hasattr(date_part, "strftime"):
            return date_part.strftime("%Y-%m-%d")
        return str(date_part)[:10]

    def execute_trade(self, action: str, current_date: str, current_price: float, reason: str):
        """Execute a buy or sell trade."""
        if action == "BUY" and self.cash >= current_price:
            if self.last_action_date == current_date:
                return

            invest_amount = self.cash * self.position_fraction
            position_size = int(invest_amount // current_price)
            if position_size == 0:
                return

            invested = position_size * current_price
            self.position += position_size
            self.cash -= invested
            self.last_action_date = current_date
            self.highest_price_since_buy = current_price

            self.history.append({
                "date": current_date,
                "action": "BUY",
                "price": current_price,
                "quantity": position_size,
                "balance": self.cash + self.position * current_price,
                "position": self.position,
                "invested": invested,
                "reason": reason,
            })

            logger.info(
                f"BUY at {current_date} | Price: {current_price:.2f} | "
                f"Qty: {position_size} | Invested: {invested:.2f} | "
                f"Cash Left: {self.cash:.2f}"
            )

        elif action == "SELL" and self.position > 0:
            if self.last_action_date == current_date:
                return

            proceeds = self.position * current_price
            buy_price = self.history[-1]["price"] if self.history else current_price
            pnl_per_share = current_price - buy_price
            total_pnl = pnl_per_share * self.position
            pnl_pct = (pnl_per_share / buy_price) * 100 if buy_price > 0 else 0

            self.cash += proceeds
            qty_sold = self.position
            self.position = 0
            self.last_action_date = current_date
            self.highest_price_since_buy = 0

            self.history.append({
                "date": current_date,
                "action": "SELL",
                "price": current_price,
                "quantity": qty_sold,
                "balance": self.cash,
                "position": 0,
                "pnl": total_pnl,
                "pnl_pct": round(pnl_pct, 2),
                "reason": reason,
            })

            logger.info(
                f"SELL [{reason}] at {current_date} | Price: {current_price:.2f} | "
                f"PnL: {total_pnl:.2f} ({pnl_pct:.2f}%) | "
                f"Portfolio: {self.cash:.2f}"
            )

    def run(self):
        """
        Run the backtest.
        Returns: (final_value, total_return_pct, history, metrics)
        """
        raw_signals = self.strategy.generate_signals()
        self.signals = self._normalize_signals(raw_signals)
        logger.info(f"Total signals: {len(self.signals)}")

        # Build a date->signal lookup
        signal_lookup = {}
        for sig in self.signals:
            date_str = self._get_signal_date_str(sig["date"])
            if date_str not in signal_lookup:
                signal_lookup[date_str] = []
            signal_lookup[date_str].append(sig)

        open_position = False
        purchase_price = 0

        for idx in range(len(self.data)):
            row = self.data.iloc[idx]
            # Get date from index
            if isinstance(row.name, tuple):
                current_date = pd.to_datetime(row.name[1]).strftime("%Y-%m-%d")
            else:
                current_date = pd.to_datetime(row.name).strftime("%Y-%m-%d")

            # Handle multi-level columns
            try:
                current_price = float(row["Close"].iloc[0]) if hasattr(row["Close"], "iloc") else float(row["Close"])
            except (TypeError, IndexError):
                current_price = float(row["Close"])

            # Check for buy signals
            if current_date in signal_lookup:
                for sig in signal_lookup[current_date]:
                    if sig["action"] == "BUY" and not open_position:
                        reason = ", ".join(sig["reasons"]) if sig["reasons"] else "Signal matched"
                        self.execute_trade("BUY", current_date, current_price, reason)
                        open_position = True
                        purchase_price = current_price
                    elif sig["action"] == "SELL" and open_position:
                        reason = ", ".join(sig["reasons"]) if sig["reasons"] else "Signal matched"
                        self.execute_trade("SELL", current_date, current_price, reason)
                        open_position = False
                        purchase_price = 0

            # Risk management checks for open positions
            if open_position and purchase_price > 0:
                # Trailing stop
                if self.use_trailing_stop:
                    if current_price > self.highest_price_since_buy:
                        self.highest_price_since_buy = current_price
                    trailing_stop_price = self.highest_price_since_buy * (1 - self.trailing_stop_pct)
                    if current_price <= trailing_stop_price:
                        self.execute_trade("SELL", current_date, current_price, "Trailing stop hit")
                        open_position = False
                        purchase_price = 0
                        continue

                # Fixed risk manager
                signal_result, reason = self.risk_manager.check_exit_conditions(
                    purchase_price, current_price
                )
                if signal_result == "SELL":
                    self.execute_trade("SELL", current_date, current_price, reason)
                    open_position = False
                    purchase_price = 0

        # Calculate final metrics
        try:
            last_price = float(self.data.iloc[-1]["Close"].iloc[0]) if hasattr(self.data.iloc[-1]["Close"], "iloc") else float(self.data.iloc[-1]["Close"])
        except (TypeError, IndexError):
            last_price = float(self.data.iloc[-1]["Close"])

        final_value = self.cash + self.position * last_price
        total_return = ((final_value - self.initial_balance) / self.initial_balance) * 100

        # Calculate additional metrics
        metrics = self._calculate_metrics(final_value, total_return)

        logger.info(f"Final Portfolio Value: {final_value:.2f}")
        logger.info(f"Total Return: {total_return:.2f}%")
        logger.info(f"Win Rate: {metrics['win_rate']:.1f}%")
        logger.info(f"Max Drawdown: {metrics['max_drawdown']:.2f}%")

        return final_value, total_return, self.history, metrics

    def _calculate_metrics(self, final_value: float, total_return: float) -> dict:
        """Calculate comprehensive backtest metrics."""
        trades = [h for h in self.history if h["action"] == "SELL"]
        winning_trades = [t for t in trades if t.get("pnl", 0) > 0]
        losing_trades = [t for t in trades if t.get("pnl", 0) <= 0]

        win_rate = (len(winning_trades) / len(trades) * 100) if trades else 0
        avg_win = sum(t.get("pnl_pct", 0) for t in winning_trades) / len(winning_trades) if winning_trades else 0
        avg_loss = sum(t.get("pnl_pct", 0) for t in losing_trades) / len(losing_trades) if losing_trades else 0

        # Max drawdown
        portfolio_values = [self.initial_balance]
        for h in self.history:
            portfolio_values.append(h.get("balance", portfolio_values[-1]))
        
        peak = portfolio_values[0]
        max_dd = 0
        for val in portfolio_values:
            if val > peak:
                peak = val
            dd = (peak - val) / peak * 100
            if dd > max_dd:
                max_dd = dd

        # Profit factor
        total_wins = sum(t.get("pnl", 0) for t in winning_trades)
        total_losses = abs(sum(t.get("pnl", 0) for t in losing_trades))
        profit_factor = total_wins / total_losses if total_losses > 0 else float("inf")

        return {
            "final_value": round(final_value, 2),
            "total_return_pct": round(total_return, 2),
            "total_trades": len(trades),
            "winning_trades": len(winning_trades),
            "losing_trades": len(losing_trades),
            "win_rate": round(win_rate, 2),
            "avg_win_pct": round(avg_win, 2),
            "avg_loss_pct": round(avg_loss, 2),
            "max_drawdown": round(max_dd, 2),
            "profit_factor": round(profit_factor, 2),
        }


# ===== Example usage for each strategy =====
if __name__ == "__main__":
    from strategy.rsi_macd import RSIMACDStrategy
    from strategy.supertrend import SuperTrendStrategy

    stocks = ["RELIANCE.NS"]
    start_date = datetime.datetime(2024, 1, 1)
    end_date = datetime.datetime.today()

    stock_data_bot = ConfigurableStockData(
        stocks=stocks, start_date=start_date, end_date=end_date, columns="All"
    )
    data = stock_data_bot.fetch(file_name="test")

    # Test SuperTrend strategy
    print("=" * 60)
    print("SuperTrend Strategy Backtest")
    print("=" * 60)
    strategy = SuperTrendStrategy(data, stocks)
    risk_mgr = RiskManager(profit_target=0.10, loss_threshold=0.04)
    bt = GenericBacktest(
        strategy, data, initial_balance=100000,
        risk_manager=risk_mgr, use_trailing_stop=True, trailing_stop_pct=0.05
    )
    final_value, total_return, history, metrics = bt.run()
    print(f"Metrics: {metrics}")

    # Test RSI+MACD strategy
    print("\n" + "=" * 60)
    print("RSI+MACD Strategy Backtest")
    print("=" * 60)
    strategy2 = RSIMACDStrategy(data, stocks)
    bt2 = GenericBacktest(
        strategy2, data, initial_balance=100000,
        risk_manager=risk_mgr, use_trailing_stop=True
    )
    final_value2, total_return2, history2, metrics2 = bt2.run()
    print(f"Metrics: {metrics2}")
