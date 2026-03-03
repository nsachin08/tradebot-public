"""
Mock Portfolio Manager for TradeBot.
Tracks virtual buy/sell positions with persistence to JSON file.
No real money involved — purely for monitoring and paper trading.
"""

import datetime
import json
import os
import threading
from typing import Dict, List, Optional, Tuple

from risk.risk_manager import RiskManager
from utils.google_drive_storage import download_json, upload_json
from utils.queueLogger import logger

PORTFOLIO_DRIVE_FILE = "mock_portfolio.json"
TRADE_HISTORY_DRIVE_FILE = "trade_history.json"

PORTFOLIO_FILE = os.path.join(os.path.dirname(__file__), "data", "mock_portfolio.json")
TRADE_HISTORY_FILE = os.path.join(os.path.dirname(__file__), "data", "trade_history.json")
INITIAL_CAPITAL = 100_000  # 1 Lakh INR virtual capital


class Position:
    """Represents a single mock stock position."""

    def __init__(
        self,
        stock: str,
        buy_price: float,
        quantity: int,
        strategy: str,
        buy_date: str,
        stop_loss: float = 0.0,
        take_profit: float = 0.0,
    ):
        self.stock = stock
        self.buy_price = buy_price
        self.quantity = quantity
        self.strategy = strategy
        self.buy_date = buy_date
        self.stop_loss = stop_loss
        self.take_profit = take_profit
        self.highest_price = buy_price  # For trailing stop

    def to_dict(self) -> dict:
        return {
            "stock": self.stock,
            "buy_price": self.buy_price,
            "quantity": self.quantity,
            "strategy": self.strategy,
            "buy_date": self.buy_date,
            "stop_loss": self.stop_loss,
            "take_profit": self.take_profit,
            "highest_price": self.highest_price,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "Position":
        pos = cls(
            stock=d["stock"],
            buy_price=d["buy_price"],
            quantity=d["quantity"],
            strategy=d.get("strategy", "unknown"),
            buy_date=d.get("buy_date", "unknown"),
            stop_loss=d.get("stop_loss", 0.0),
            take_profit=d.get("take_profit", 0.0),
        )
        pos.highest_price = d.get("highest_price", pos.buy_price)
        return pos

    def unrealized_pnl(self, current_price: float) -> float:
        return (current_price - self.buy_price) * self.quantity

    def unrealized_pnl_pct(self, current_price: float) -> float:
        if self.buy_price == 0:
            return 0.0
        return ((current_price - self.buy_price) / self.buy_price) * 100

    def invested_value(self) -> float:
        return self.buy_price * self.quantity

    def current_value(self, current_price: float) -> float:
        return current_price * self.quantity


class MockPortfolio:
    """Thread-safe mock portfolio manager with JSON persistence."""

    def __init__(self, initial_capital: float = INITIAL_CAPITAL):
        self._lock = threading.Lock()
        self.initial_capital = initial_capital
        self.cash = initial_capital
        self.positions: Dict[str, Position] = {}  # stock -> Position
        self.trade_history: List[dict] = []
        self.risk_manager = RiskManager(
            profit_target=0.10,
            loss_threshold=0.04,
            trailing_stop_pct=0.05,
        )
        self._ensure_data_dir()
        self._load()

    def _ensure_data_dir(self):
        """Create data directory if it doesn't exist."""
        data_dir = os.path.dirname(PORTFOLIO_FILE)
        if not os.path.exists(data_dir):
            os.makedirs(data_dir, exist_ok=True)

    def _load(self):
        """Load portfolio from JSON file (Google Drive first, then local fallback)."""
        # Try Google Drive first
        data = download_json(PORTFOLIO_DRIVE_FILE)
        if data is None and os.path.exists(PORTFOLIO_FILE):
            try:
                with open(PORTFOLIO_FILE, "r") as f:
                    data = json.load(f)
                logger.info("Portfolio loaded from local file.")
            except Exception as e:
                logger.error(f"Error loading local portfolio: {e}")

        if data:
            self.cash = data.get("cash", self.initial_capital)
            self.initial_capital = data.get("initial_capital", INITIAL_CAPITAL)
            self.positions = {
                k: Position.from_dict(v)
                for k, v in data.get("positions", {}).items()
            }
            logger.info(
                f"Portfolio loaded: {len(self.positions)} positions, "
                f"cash={self.cash:.2f}"
            )

        # Trade history
        history = download_json(TRADE_HISTORY_DRIVE_FILE)
        if history is None and os.path.exists(TRADE_HISTORY_FILE):
            try:
                with open(TRADE_HISTORY_FILE, "r") as f:
                    history = json.load(f)
                logger.info("Trade history loaded from local file.")
            except Exception as e:
                logger.error(f"Error loading local trade history: {e}")

        if history:
            self.trade_history = history

    def _save(self):
        """Persist portfolio to local JSON file and Google Drive."""
        try:
            data = {
                "cash": self.cash,
                "initial_capital": self.initial_capital,
                "positions": {k: v.to_dict() for k, v in self.positions.items()},
                "last_updated": datetime.datetime.now().isoformat(),
            }
            # Save locally
            with open(PORTFOLIO_FILE, "w") as f:
                json.dump(data, f, indent=2)
            with open(TRADE_HISTORY_FILE, "w") as f:
                json.dump(self.trade_history, f, indent=2)

            # Sync to Google Drive
            upload_json(PORTFOLIO_DRIVE_FILE, data)
            upload_json(TRADE_HISTORY_DRIVE_FILE, self.trade_history)
        except Exception as e:
            logger.error(f"Error saving portfolio: {e}")

    def buy(
        self,
        stock: str,
        price: float,
        strategy: str = "manual",
        quantity: Optional[int] = None,
    ) -> Tuple[bool, str]:
        """
        Mock buy a stock.
        If quantity is None, auto-calculate based on risk manager.
        Returns (success, message).
        """
        with self._lock:
            if stock in self.positions:
                return False, f"Already holding {stock}. Sell first or use a different ticker."

            # Auto-calculate quantity if not specified
            if quantity is None:
                quantity = self.risk_manager.calculate_position_size(
                    self.cash, price
                )
                if quantity <= 0:
                    quantity = max(1, int(self.cash * 0.10 / price))

            cost = price * quantity
            if cost > self.cash:
                # Reduce quantity to fit cash
                quantity = int(self.cash / price)
                if quantity <= 0:
                    return False, f"Insufficient cash (₹{self.cash:.2f}) to buy {stock} at ₹{price:.2f}"
                cost = price * quantity

            stop_loss = self.risk_manager.calculate_stop_loss(price)
            take_profit = self.risk_manager.calculate_take_profit(price)

            position = Position(
                stock=stock,
                buy_price=price,
                quantity=quantity,
                strategy=strategy,
                buy_date=datetime.datetime.now().strftime("%Y-%m-%d %H:%M"),
                stop_loss=stop_loss,
                take_profit=take_profit,
            )

            self.positions[stock] = position
            self.cash -= cost

            trade_record = {
                "action": "BUY",
                "stock": stock,
                "price": price,
                "quantity": quantity,
                "cost": cost,
                "strategy": strategy,
                "timestamp": datetime.datetime.now().isoformat(),
                "stop_loss": stop_loss,
                "take_profit": take_profit,
            }
            self.trade_history.append(trade_record)
            self._save()

            msg = (
                f"✅ MOCK BUY: {stock}\n"
                f"  Price: ₹{price:.2f}\n"
                f"  Qty: {quantity}\n"
                f"  Cost: ₹{cost:.2f}\n"
                f"  SL: ₹{stop_loss:.2f} | TP: ₹{take_profit:.2f}\n"
                f"  Strategy: {strategy}\n"
                f"  Cash left: ₹{self.cash:.2f}"
            )
            logger.info(msg)
            return True, msg

    def sell(
        self, stock: str, price: float, reason: str = "manual"
    ) -> Tuple[bool, str]:
        """
        Mock sell a stock.
        Returns (success, message).
        """
        with self._lock:
            if stock not in self.positions:
                return False, f"No position found for {stock}"

            position = self.positions[stock]
            proceeds = price * position.quantity
            pnl = position.unrealized_pnl(price)
            pnl_pct = position.unrealized_pnl_pct(price)

            self.cash += proceeds
            del self.positions[stock]

            trade_record = {
                "action": "SELL",
                "stock": stock,
                "buy_price": position.buy_price,
                "sell_price": price,
                "quantity": position.quantity,
                "proceeds": proceeds,
                "pnl": pnl,
                "pnl_pct": pnl_pct,
                "reason": reason,
                "strategy": position.strategy,
                "held_from": position.buy_date,
                "timestamp": datetime.datetime.now().isoformat(),
            }
            self.trade_history.append(trade_record)
            self._save()

            emoji = "📈" if pnl >= 0 else "📉"
            msg = (
                f"{emoji} MOCK SELL: {stock}\n"
                f"  Buy: ₹{position.buy_price:.2f} → Sell: ₹{price:.2f}\n"
                f"  Qty: {position.quantity}\n"
                f"  P&L: ₹{pnl:.2f} ({pnl_pct:+.2f}%)\n"
                f"  Reason: {reason}\n"
                f"  Cash now: ₹{self.cash:.2f}"
            )
            logger.info(msg)
            return True, msg

    def check_exit_signals(
        self, current_prices: Dict[str, float]
    ) -> List[Tuple[str, str, str]]:
        """
        Check all positions against risk manager exit conditions.
        Returns list of (stock, signal, reason) tuples for positions that should exit.
        """
        exits = []
        with self._lock:
            for stock, position in self.positions.items():
                if stock not in current_prices:
                    continue
                current_price = current_prices[stock]

                # Update trailing stop tracking
                if current_price > position.highest_price:
                    position.highest_price = current_price

                self.risk_manager._highest_price = position.highest_price
                signal, reason = self.risk_manager.check_exit_conditions(
                    position.buy_price, current_price
                )

                if signal == "SELL":
                    exits.append((stock, signal, reason))

            if exits:
                self._save()  # Persist updated highest_price

        return exits

    def get_portfolio_summary(
        self, current_prices: Optional[Dict[str, float]] = None
    ) -> str:
        """Generate a formatted portfolio summary."""
        with self._lock:
            if not self.positions:
                return (
                    f"📊 Mock Portfolio Summary\n"
                    f"━━━━━━━━━━━━━━━━━━━\n"
                    f"No open positions\n"
                    f"Cash: ₹{self.cash:,.2f}\n"
                    f"Capital: ₹{self.initial_capital:,.2f}"
                )

            lines = [
                "📊 Mock Portfolio Summary",
                "━━━━━━━━━━━━━━━━━━━",
            ]

            total_invested = 0
            total_current = 0

            for stock, pos in self.positions.items():
                cp = current_prices.get(stock, pos.buy_price) if current_prices else pos.buy_price
                pnl = pos.unrealized_pnl(cp)
                pnl_pct = pos.unrealized_pnl_pct(cp)
                emoji = "🟢" if pnl >= 0 else "🔴"
                invested = pos.invested_value()
                current = pos.current_value(cp)
                total_invested += invested
                total_current += current

                lines.append(
                    f"\n{emoji} {stock}\n"
                    f"  Buy: ₹{pos.buy_price:.2f} | Now: ₹{cp:.2f}\n"
                    f"  Qty: {pos.quantity} | Invested: ₹{invested:,.2f}\n"
                    f"  P&L: ₹{pnl:,.2f} ({pnl_pct:+.2f}%)\n"
                    f"  SL: ₹{pos.stop_loss:.2f} | TP: ₹{pos.take_profit:.2f}\n"
                    f"  Strategy: {pos.strategy} | Since: {pos.buy_date}"
                )

            total_pnl = total_current - total_invested
            total_value = self.cash + total_current
            total_return = ((total_value - self.initial_capital) / self.initial_capital) * 100

            lines.append(f"\n━━━━━━━━━━━━━━━━━━━")
            lines.append(f"Cash: ₹{self.cash:,.2f}")
            lines.append(f"Invested: ₹{total_invested:,.2f}")
            lines.append(f"Current Value: ₹{total_current:,.2f}")
            lines.append(f"Unrealized P&L: ₹{total_pnl:,.2f}")
            lines.append(f"Total Portfolio: ₹{total_value:,.2f} ({total_return:+.2f}%)")
            lines.append(f"Positions: {len(self.positions)}")

            return "\n".join(lines)

    def get_trade_history_summary(self, last_n: int = 10) -> str:
        """Get formatted trade history."""
        with self._lock:
            if not self.trade_history:
                return "No trades yet."

            recent = self.trade_history[-last_n:]
            lines = [f"📜 Last {min(last_n, len(self.trade_history))} Trades", "━━━━━━━━━━━━━━━━━━━"]

            for trade in reversed(recent):
                action = trade["action"]
                stock = trade["stock"]
                ts = trade["timestamp"][:16]
                if action == "BUY":
                    lines.append(
                        f"🟢 BUY {stock} @ ₹{trade['price']:.2f} x{trade['quantity']} "
                        f"({trade.get('strategy', 'N/A')}) [{ts}]"
                    )
                else:
                    pnl = trade.get("pnl", 0)
                    pnl_pct = trade.get("pnl_pct", 0)
                    emoji = "📈" if pnl >= 0 else "📉"
                    lines.append(
                        f"{emoji} SELL {stock} @ ₹{trade.get('sell_price', 0):.2f} "
                        f"P&L: ₹{pnl:.2f} ({pnl_pct:+.2f}%) "
                        f"({trade.get('reason', 'N/A')}) [{ts}]"
                    )

            # Summary stats
            sells = [t for t in self.trade_history if t["action"] == "SELL"]
            if sells:
                total_pnl = sum(t.get("pnl", 0) for t in sells)
                winners = sum(1 for t in sells if t.get("pnl", 0) > 0)
                losers = sum(1 for t in sells if t.get("pnl", 0) < 0)
                win_rate = (winners / len(sells) * 100) if sells else 0
                lines.append(f"\n📊 Stats: {len(sells)} closed | Win: {winners} | Loss: {losers}")
                lines.append(f"Win Rate: {win_rate:.1f}% | Total P&L: ₹{total_pnl:,.2f}")

            return "\n".join(lines)

    def get_open_positions(self) -> Dict[str, Position]:
        """Get all open positions (thread-safe copy)."""
        with self._lock:
            return dict(self.positions)

    def has_position(self, stock: str) -> bool:
        """Check if we hold a position in a stock."""
        with self._lock:
            return stock in self.positions

    def reset(self) -> str:
        """Reset portfolio to initial state."""
        with self._lock:
            self.cash = self.initial_capital
            self.positions.clear()
            self.trade_history.clear()
            self._save()
            return "Portfolio reset to initial state. All positions cleared."
