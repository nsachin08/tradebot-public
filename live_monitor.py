"""
Live Market Monitor for TradeBot.
Runs during Indian market hours (9:15 AM - 3:30 PM IST),
continuously scans stocks for signals, sends Telegram notifications,
and manages a mock portfolio with risk management.

Designed to run on Oracle Free Tier VM (always-on).

Usage:
    python live_monitor.py

Environment Variables:
    TELEGRAM_BOT_TOKEN  - Telegram bot token from @BotFather
    TELEGRAM_CHAT_ID    - Your Telegram chat ID
    SCAN_INTERVAL       - Minutes between scans (default: 5)
    MONITOR_STOCKS      - Comma-separated stock list override (optional)
"""

import asyncio
import datetime
import gc
import os
import signal
import sys
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from threading import Lock
from typing import Dict, List, Optional, Set

import pandas as pd
import pytz
from dotenv import load_dotenv

load_dotenv()  # Load .env file

from companies.final import companies
from constants.constants import STRATEGY_DISPLAY_NAMES
from data.datafetchers import StockDataFetcher, clear_cache
from mock_portfolio import MockPortfolio
from api.helper.holidays import holidays
from risk.risk_manager import RiskManager
from telegram_bot import TelegramBot
from utils.queueLogger import logger

# Strategy imports
from strategy.bbwithvolosc import BollingerBandsWithVolOsc
from strategy.donchian_breakout import DonchianBreakoutStrategy
from strategy.fibonacci_swing import FibonacciSwingStrategy
from strategy.gainx import GainX
from strategy.ichimoku import IchimokuStrategy
from strategy.mean_reversion import MeanReversionStrategy
from strategy.multi_indicator import MultiIndicatorConfluence
from strategy.pivot_intraday import PivotIntradayStrategy
from strategy.rsi_macd import RSIMACDStrategy
from strategy.supertrend import SuperTrendStrategy
from strategy.trend_rider import TrendRiderStrategy
from strategy.volume_flow import VolumeFlowStrategy
from strategy.vwap_rsi import VWAPRSIStrategy

# ===== Configuration =====
IST = pytz.timezone("Asia/Kolkata")

SCAN_INTERVAL_MINUTES = int(os.getenv("SCAN_INTERVAL", "5"))
MAX_WORKERS = min(2, max(1, os.cpu_count() or 1))  # Low memory for free tier
BATCH_SIZE = int(os.getenv("BATCH_SIZE", "25"))  # Process stocks in batches to limit memory
HISTORY_DAYS = int(os.getenv("HISTORY_DAYS", "60"))  # Days of history for indicators

# Strategy parameters (same as email_notify.py)
VOLM_THRESHOLDS = [2, 5, 9]
GAINX_GAIN = 15
GAINX_BOUNCE = 2

# All strategy keys
STRATEGY_KEYS = [
    "bbwithvolosc", "gainx", "rsi_macd", "supertrend",
    "ichimoku", "vwap_rsi", "multi_indicator",
    "donchian_breakout", "mean_reversion", "volume_flow",
    "trend_rider", "fibonacci_swing", "pivot_intraday",
]

STRATEGY_NAMES = {
    "bbwithvolosc": "BB + Volume Osc",
    "gainx": "GainX Momentum",
    "rsi_macd": "RSI + MACD",
    "supertrend": "SuperTrend",
    "ichimoku": "Ichimoku Cloud",
    "vwap_rsi": "VWAP + RSI",
    "multi_indicator": "Multi-Indicator (12)",
    "donchian_breakout": "Donchian Breakout",
    "mean_reversion": "Mean Reversion",
    "volume_flow": "Volume Flow",
    "trend_rider": "Trend Rider",
    "fibonacci_swing": "Fibonacci Swing",
    "pivot_intraday": "Pivot Intraday",
}


class LiveMonitor:
    """
    Main live market monitoring engine.
    Scans stocks periodically during market hours and sends Telegram alerts.
    """

    def __init__(self):
        self.telegram = TelegramBot()
        self.portfolio = MockPortfolio()
        self.scan_cycle = 0
        self._running = False
        self._signals_lock = Lock()

        # Track already-notified signals to avoid duplicates within same day
        self._notified_today: Set[str] = set()  # "stock:strategy:action"
        self._last_scan_date: Optional[datetime.date] = None

        # Parse optional stock list override
        custom_stocks = os.getenv("MONITOR_STOCKS", "")
        if custom_stocks.strip():
            self.stocks = [s.strip() for s in custom_stocks.split(",") if s.strip()]
            logger.info(f"Using custom stock list: {len(self.stocks)} stocks")
        else:
            self.stocks = companies
            logger.info(f"Using default stock list: {len(self.stocks)} stocks")

    # === Market Hours ===

    @staticmethod
    def is_market_hours() -> bool:
        """Check if current time is within Indian market hours (9:15 - 15:30 IST)."""
        now = datetime.datetime.now(IST)

        # Skip weekends
        if now.weekday() >= 5:
            return False

        # Skip NSE holidays
        if now.strftime("%Y-%m-%d") in holidays:
            return False

        market_open = now.replace(hour=9, minute=15, second=0, microsecond=0)
        market_close = now.replace(hour=15, minute=30, second=0, microsecond=0)

        return market_open <= now <= market_close

    @staticmethod
    def time_until_market_open() -> float:
        """Returns seconds until next market open."""
        now = datetime.datetime.now(IST)
        today_open = now.replace(hour=9, minute=15, second=0, microsecond=0)

        # Check if today is a valid trading day (not weekend, not holiday)
        today_str = now.strftime("%Y-%m-%d")
        if now < today_open and now.weekday() < 5 and today_str not in holidays:
            return (today_open - now).total_seconds()

        # Find next trading day (skip weekends and holidays)
        next_day = now + datetime.timedelta(days=1)
        while next_day.weekday() >= 5 or next_day.strftime("%Y-%m-%d") in holidays:
            next_day += datetime.timedelta(days=1)

        next_open = next_day.replace(
            hour=9, minute=15, second=0, microsecond=0
        )
        return (next_open - now).total_seconds()

    @staticmethod
    def now_ist() -> datetime.datetime:
        return datetime.datetime.now(IST)

    # === Stock Data Fetching ===

    def _fetch_stock_data(self) -> Dict[str, pd.DataFrame]:
        """Fetch latest stock data for all monitored stocks."""
        end_date = datetime.datetime.today()
        # Fetch enough history for indicators
        start_date = end_date - datetime.timedelta(days=HISTORY_DAYS)
        fetcher = StockDataFetcher(start_date, end_date + datetime.timedelta(days=1))

        logger.info(f"Fetching data for {len(self.stocks)} stocks...")
        stock_data_map = fetcher.fetch_batch(self.stocks, columns="All")
        logger.info(f"Fetched data for {len(stock_data_map)}/{len(self.stocks)} stocks")
        return stock_data_map

    def _get_current_prices(self, stock_data_map: Dict[str, pd.DataFrame]) -> Dict[str, float]:
        """Extract the latest closing price for each stock."""
        prices = {}
        for stock, df in stock_data_map.items():
            if df is not None and not df.empty:
                try:
                    if "Close" in df.columns:
                        prices[stock] = float(df["Close"].iloc[-1])
                    elif "Adj Close" in df.columns:
                        prices[stock] = float(df["Adj Close"].iloc[-1])
                except (IndexError, ValueError):
                    pass
        return prices

    # === Signal Scanning ===

    def _scan_stock(self, stock: str, stock_df: pd.DataFrame, today: datetime.date) -> List[dict]:
        """Run all strategies on a single stock and return today's signals."""
        signals = []

        if stock_df is None or stock_df.empty:
            return signals

        stocks = [stock]

        # Build per-stock multi-index DF
        if not isinstance(stock_df.index, pd.MultiIndex):
            stock_df = pd.concat([stock_df], keys=[stock], names=["Ticker", "Date"])

        def _extract_date(name):
            sig_date = name[1] if isinstance(name, tuple) else name
            if hasattr(sig_date, "date"):
                sig_date = sig_date.date()
            return sig_date

        # --- BB + Vol Osc ---
        try:
            strat = BollingerBandsWithVolOsc(
                stock_df.copy(), stocks,
                window=22, std_dev=2, short_period=5, long_period=10,
                volm_thresholds=VOLM_THRESHOLDS,
            )
            for sig in strat.generate_signals():
                action, date, price = sig
                sig_date = date[1].date() if hasattr(date[1], "date") else date[1]
                if sig_date == today:
                    p = price.get(stock, None) if isinstance(price, dict) else price
                    signals.append({"stock": stock, "strategy": "bbwithvolosc", "action": action, "price": p})
        except Exception as e:
            logger.debug(f"BB+VolOsc error for {stock}: {e}")

        # --- GainX ---
        try:
            strat = GainX(stock_df.copy(), GAINX_GAIN, GAINX_BOUNCE)
            for sig in strat.generate_signals():
                sig_date = sig.get("GainBuyDate")
                if sig_date:
                    if hasattr(sig_date, "date"):
                        sig_date = sig_date.date()
                    elif isinstance(sig_date, str):
                        sig_date = datetime.datetime.strptime(sig_date, "%Y-%m-%d").date()
                    if sig_date == today:
                        signals.append({"stock": stock, "strategy": "gainx", "action": "BUY", "price": sig.get("Price")})
        except Exception as e:
            logger.debug(f"GainX error for {stock}: {e}")

        # --- Tuple-signal strategies ---
        def _run_tuple(cls, key, **kwargs):
            try:
                strat = cls(stock_df.copy(), stocks, **kwargs)
                for sig in strat.generate_signals():
                    action, name, price = sig
                    sd = _extract_date(name)
                    if sd == today:
                        signals.append({"stock": stock, "strategy": key, "action": action, "price": price})
            except Exception as e:
                logger.debug(f"{key} error for {stock}: {e}")

        _run_tuple(RSIMACDStrategy, "rsi_macd")
        _run_tuple(SuperTrendStrategy, "supertrend")
        _run_tuple(VWAPRSIStrategy, "vwap_rsi")
        _run_tuple(DonchianBreakoutStrategy, "donchian_breakout")
        _run_tuple(MeanReversionStrategy, "mean_reversion")
        _run_tuple(VolumeFlowStrategy, "volume_flow")
        _run_tuple(TrendRiderStrategy, "trend_rider")
        _run_tuple(FibonacciSwingStrategy, "fibonacci_swing")
        _run_tuple(PivotIntradayStrategy, "pivot_intraday")

        # --- Dict-signal strategies ---
        def _run_dict(cls, key, **kwargs):
            try:
                strat = cls(stock_df.copy(), stocks, **kwargs)
                for sig in strat.generate_signals():
                    action = sig.get("Action")
                    sd = sig.get("Date")
                    price = sig.get("Price")
                    if isinstance(sd, tuple):
                        sd = sd[1]
                    if hasattr(sd, "date"):
                        sd = sd.date()
                    if sd == today:
                        signals.append({"stock": stock, "strategy": key, "action": action, "price": price})
            except Exception as e:
                logger.debug(f"{key} error for {stock}: {e}")

        _run_dict(IchimokuStrategy, "ichimoku")
        _run_dict(MultiIndicatorConfluence, "multi_indicator")

        return signals

    async def _run_scan_cycle(self):
        """Run one complete scan cycle across all stocks."""
        self.scan_cycle += 1
        today = datetime.date.today()

        # Reset notified set on new day
        if self._last_scan_date != today:
            self._notified_today.clear()
            self._last_scan_date = today

        logger.info(f"=== Scan Cycle #{self.scan_cycle} starting ===")
        scan_start = time.time()

        # Phase 1: Fetch data
        try:
            # Clear cache to get fresh data each cycle
            clear_cache()
            stock_data_map = self._fetch_stock_data()
        except Exception as e:
            logger.error(f"Data fetch failed: {e}")
            return

        current_prices = self._get_current_prices(stock_data_map)

        # Phase 2: Scan stocks in batches to limit memory
        all_signals = []
        stock_list = [s for s in self.stocks if stock_data_map.get(s) is not None and not stock_data_map[s].empty]

        for i in range(0, len(stock_list), BATCH_SIZE):
            batch = stock_list[i:i + BATCH_SIZE]
            with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
                futures = {}
                for stock in batch:
                    df = stock_data_map[stock]
                    futures[executor.submit(self._scan_stock, stock, df, today)] = stock

                for future in futures:
                    try:
                        signals = future.result(timeout=60)
                        all_signals.extend(signals)
                    except Exception as e:
                        logger.error(f"Scan error for {futures[future]}: {e}")

            # Free memory for processed batch
            for stock in batch:
                stock_data_map.pop(stock, None)

            gc.collect()

        scan_time = time.time() - scan_start
        logger.info(f"Scan cycle #{self.scan_cycle} complete: {len(all_signals)} signals in {scan_time:.1f}s")

        # Phase 3: Process signals
        buy_count = 0
        sell_count = 0

        # Group signals by stock for confluence detection
        signals_by_stock = defaultdict(list)
        for sig in all_signals:
            signals_by_stock[sig["stock"]].append(sig)

        for stock, stock_signals in signals_by_stock.items():
            # Count strategies that agree
            buy_strategies = [s for s in stock_signals if s["action"] == "BUY"]
            sell_strategies = [s for s in stock_signals if s["action"] == "SELL"]

            for sig in stock_signals:
                sig_key = f"{sig['stock']}:{sig['strategy']}:{sig['action']}"

                # Skip already-notified signals today
                if sig_key in self._notified_today:
                    continue

                self._notified_today.add(sig_key)
                price = sig.get("price", 0) or 0

                confluence = len(buy_strategies) if sig["action"] == "BUY" else len(sell_strategies)
                strat_name = STRATEGY_NAMES.get(sig["strategy"], sig["strategy"])

                if sig["action"] == "BUY":
                    buy_count += 1
                else:
                    sell_count += 1

                # Send Telegram notification
                await self.telegram.send_signal_notification(
                    action=sig["action"],
                    stock=stock,
                    price=float(price) if price else 0.0,
                    strategy=strat_name,
                    confluence_count=confluence,
                )

        # Phase 4: Check held positions for exit signals (risk management)
        open_positions = self.portfolio.get_open_positions()
        if open_positions and current_prices:
            exits = self.portfolio.check_exit_signals(current_prices)
            for stock, signal, reason in exits:
                pos = open_positions.get(stock)
                if pos:
                    cp = current_prices.get(stock, pos.buy_price)
                    await self.telegram.send_exit_alert(
                        stock=stock,
                        current_price=cp,
                        buy_price=pos.buy_price,
                        reason=reason,
                    )

            # Also check if any strategy says SELL for held stocks
            for stock in open_positions:
                for sig in all_signals:
                    if sig["stock"] == stock and sig["action"] == "SELL":
                        sig_key = f"exit:{stock}:{sig['strategy']}"
                        if sig_key not in self._notified_today:
                            self._notified_today.add(sig_key)
                            pos = open_positions[stock]
                            cp = current_prices.get(stock, pos.buy_price)
                            strat_name = STRATEGY_NAMES.get(sig["strategy"], sig["strategy"])
                            await self.telegram.send_exit_alert(
                                stock=stock,
                                current_price=cp,
                                buy_price=pos.buy_price,
                                reason=f"Strategy SELL ({strat_name})",
                            )

        # Phase 5: Send scan summary (only when signals found)
        await self.telegram.send_scan_summary(
            total_stocks=len(stock_data_map),
            buy_signals=buy_count,
            sell_signals=sell_count,
            scan_time=scan_time,
            cycle=self.scan_cycle,
        )

    # === Telegram Command Handlers ===

    async def _cmd_help(self, args: str, chat_id: str):
        """Handle /help command."""
        msg = (
            "🤖 <b>TradeBot Live Monitor</b>\n"
            "━━━━━━━━━━━━━━━━━━━\n"
            "<b>Commands:</b>\n"
            "/start - Start message & status\n"
            "/status - Market & monitor status\n"
            "/portfolio - View mock portfolio\n"
            "/history - Trade history\n"
            "/mockbuy STOCK.NS [price] [qty] - Mock buy a stock\n"
            "/mocksell STOCK.NS [price] - Mock sell a stock\n"
            "/positions - List open positions\n"
            "/watchlist - View monitored stocks count\n"
            "/scan - Force an immediate scan\n"
            "/reset - Reset mock portfolio\n"
            "/help - Show this help"
        )
        await self.telegram.send_message(msg, chat_id=chat_id)

    async def _cmd_start(self, args: str, chat_id: str):
        """Handle /start command."""
        market = "🟢 OPEN" if self.is_market_hours() else "🔴 CLOSED"
        msg = (
            "🤖 <b>TradeBot Live Monitor</b>\n"
            "━━━━━━━━━━━━━━━━━━━\n"
            f"Market: {market}\n"
            f"Monitoring: {len(self.stocks)} stocks\n"
            f"Scan Interval: {SCAN_INTERVAL_MINUTES} min\n"
            f"Strategies: {len(STRATEGY_KEYS)}\n"
            f"Scan Cycles: {self.scan_cycle}\n"
            "\nUse /help for all commands"
        )
        await self.telegram.send_message(msg, chat_id=chat_id)

    async def _cmd_status(self, args: str, chat_id: str):
        """Handle /status command."""
        now = self.now_ist()
        market = "🟢 OPEN" if self.is_market_hours() else "🔴 CLOSED"
        next_open_sec = self.time_until_market_open() if not self.is_market_hours() else 0

        msg = (
            f"📡 <b>Monitor Status</b>\n"
            f"━━━━━━━━━━━━━━━━━━━\n"
            f"Time (IST): {now.strftime('%H:%M:%S')}\n"
            f"Market: {market}\n"
            f"Scan Cycles: {self.scan_cycle}\n"
            f"Stocks: {len(self.stocks)}\n"
            f"Open Positions: {len(self.portfolio.get_open_positions())}\n"
        )
        if next_open_sec > 0:
            hours = int(next_open_sec // 3600)
            mins = int((next_open_sec % 3600) // 60)
            msg += f"Next Market Open: {hours}h {mins}m\n"

        await self.telegram.send_message(msg, chat_id=chat_id)

    async def _cmd_portfolio(self, args: str, chat_id: str):
        """Handle /portfolio command."""
        # Get current prices for open positions
        positions = self.portfolio.get_open_positions()
        current_prices = {}
        if positions:
            try:
                end_date = datetime.datetime.today()
                start_date = end_date - datetime.timedelta(days=5)
                fetcher = StockDataFetcher(start_date, end_date + datetime.timedelta(days=1))
                dmap = fetcher.fetch_batch(list(positions.keys()), columns="Close")
                for stock, df in dmap.items():
                    if df is not None and not df.empty:
                        current_prices[stock] = float(df["Close"].iloc[-1])
            except Exception:
                pass

        summary = self.portfolio.get_portfolio_summary(current_prices)
        await self.telegram.send_portfolio_update(summary)

    async def _cmd_history(self, args: str, chat_id: str):
        """Handle /history command."""
        count = 10
        if args.strip().isdigit():
            count = min(int(args.strip()), 50)
        summary = self.portfolio.get_trade_history_summary(last_n=count)
        await self.telegram.send_portfolio_update(summary)

    async def _cmd_mockbuy(self, args: str, chat_id: str):
        """Handle /mockbuy STOCK [price] [qty] command."""
        parts = args.strip().split()
        if not parts:
            await self.telegram.send_message(
                "Usage: /mockbuy STOCK.NS [price] [qty]\n"
                "Example: /mockbuy RELIANCE.NS 2500 10\n"
                "If price omitted, uses latest close price.",
                chat_id=chat_id, parse_mode=""
            )
            return

        stock = parts[0].upper()
        if not stock.endswith(".NS") and not stock.endswith(".BO"):
            stock += ".NS"

        # Get price
        price = None
        if len(parts) >= 2:
            try:
                price = float(parts[1])
            except ValueError:
                await self.telegram.send_message(f"Invalid price: {parts[1]}", chat_id=chat_id, parse_mode="")
                return

        # Get quantity
        quantity = None
        if len(parts) >= 3:
            try:
                quantity = int(parts[2])
            except ValueError:
                await self.telegram.send_message(f"Invalid quantity: {parts[2]}", chat_id=chat_id, parse_mode="")
                return

        # Fetch latest price if not provided
        if price is None:
            try:
                end_date = datetime.datetime.today()
                start_date = end_date - datetime.timedelta(days=5)
                fetcher = StockDataFetcher(start_date, end_date + datetime.timedelta(days=1))
                dmap = fetcher.fetch_batch([stock], columns="Close")
                df = dmap.get(stock)
                if df is not None and not df.empty:
                    price = float(df["Close"].iloc[-1])
                else:
                    await self.telegram.send_message(
                        f"Could not fetch price for {stock}. Please provide price manually.",
                        chat_id=chat_id, parse_mode=""
                    )
                    return
            except Exception as e:
                await self.telegram.send_message(f"Error fetching price: {e}", chat_id=chat_id, parse_mode="")
                return

        success, msg = self.portfolio.buy(stock, price, strategy="manual_telegram", quantity=quantity)
        await self.telegram.send_message(msg, chat_id=chat_id, parse_mode="")

    async def _cmd_mocksell(self, args: str, chat_id: str):
        """Handle /mocksell STOCK [price] command."""
        parts = args.strip().split()
        if not parts:
            await self.telegram.send_message(
                "Usage: /mocksell STOCK.NS [price]\n"
                "Example: /mocksell RELIANCE.NS 2600\n"
                "If price omitted, uses latest close price.",
                chat_id=chat_id, parse_mode=""
            )
            return

        stock = parts[0].upper()
        if not stock.endswith(".NS") and not stock.endswith(".BO"):
            stock += ".NS"

        price = None
        if len(parts) >= 2:
            try:
                price = float(parts[1])
            except ValueError:
                await self.telegram.send_message(f"Invalid price: {parts[1]}", chat_id=chat_id, parse_mode="")
                return

        # Fetch latest price if not provided
        if price is None:
            try:
                end_date = datetime.datetime.today()
                start_date = end_date - datetime.timedelta(days=5)
                fetcher = StockDataFetcher(start_date, end_date + datetime.timedelta(days=1))
                dmap = fetcher.fetch_batch([stock], columns="Close")
                df = dmap.get(stock)
                if df is not None and not df.empty:
                    price = float(df["Close"].iloc[-1])
                else:
                    await self.telegram.send_message(
                        f"Could not fetch price for {stock}. Please provide price.",
                        chat_id=chat_id, parse_mode=""
                    )
                    return
            except Exception as e:
                await self.telegram.send_message(f"Error fetching price: {e}", chat_id=chat_id, parse_mode="")
                return

        success, msg = self.portfolio.sell(stock, price, reason="manual_telegram")
        await self.telegram.send_message(msg, chat_id=chat_id, parse_mode="")

    async def _cmd_positions(self, args: str, chat_id: str):
        """Handle /positions command."""
        positions = self.portfolio.get_open_positions()
        if not positions:
            await self.telegram.send_message("No open positions.", chat_id=chat_id, parse_mode="")
            return

        msg = "📋 <b>Open Positions</b>\n━━━━━━━━━━━━━━━━━━━\n"
        for stock, pos in positions.items():
            msg += (
                f"\n<b>{stock}</b>\n"
                f"  Buy: ₹{pos.buy_price:.2f} | Qty: {pos.quantity}\n"
                f"  SL: ₹{pos.stop_loss:.2f} | TP: ₹{pos.take_profit:.2f}\n"
                f"  Strategy: {pos.strategy} | Since: {pos.buy_date}\n"
            )
        await self.telegram.send_message(msg, chat_id=chat_id)

    async def _cmd_watchlist(self, args: str, chat_id: str):
        """Handle /watchlist command."""
        msg = f"👁 Monitoring <b>{len(self.stocks)}</b> stocks\n\n"
        # Show first 30 stocks
        display = self.stocks[:30]
        msg += ", ".join(s.replace(".NS", "") for s in display)
        if len(self.stocks) > 30:
            msg += f"\n... and {len(self.stocks) - 30} more"
        await self.telegram.send_message(msg, chat_id=chat_id)

    async def _cmd_scan(self, args: str, chat_id: str):
        """Handle /scan command - force immediate scan."""
        await self.telegram.send_message("🔄 Starting manual scan...", chat_id=chat_id, parse_mode="")
        await self._run_scan_cycle()
        await self.telegram.send_message("✅ Manual scan complete.", chat_id=chat_id, parse_mode="")

    async def _cmd_reset(self, args: str, chat_id: str):
        """Handle /reset command."""
        result = self.portfolio.reset()
        await self.telegram.send_message(f"🔄 {result}", chat_id=chat_id, parse_mode="")

    def _register_commands(self):
        """Register all Telegram command handlers."""
        self.telegram.register_command("help", self._cmd_help)
        self.telegram.register_command("start", self._cmd_start)
        self.telegram.register_command("status", self._cmd_status)
        self.telegram.register_command("portfolio", self._cmd_portfolio)
        self.telegram.register_command("history", self._cmd_history)
        self.telegram.register_command("mockbuy", self._cmd_mockbuy)
        self.telegram.register_command("mocksell", self._cmd_mocksell)
        self.telegram.register_command("positions", self._cmd_positions)
        self.telegram.register_command("watchlist", self._cmd_watchlist)
        self.telegram.register_command("scan", self._cmd_scan)
        self.telegram.register_command("reset", self._cmd_reset)

    # === Main Loop ===

    async def run(self):
        """Main entry point — runs the live monitor loop."""
        logger.info("=" * 60)
        logger.info("TradeBot Live Monitor Starting...")
        logger.info(f"Stocks: {len(self.stocks)} | Interval: {SCAN_INTERVAL_MINUTES}m")
        logger.info(f"Strategies: {len(STRATEGY_KEYS)}")
        logger.info("=" * 60)

        # Verify Telegram connection
        if await self.telegram.verify_connection():
            logger.info("Telegram bot connected successfully")
        else:
            logger.error("Telegram bot connection failed! Check TELEGRAM_BOT_TOKEN")
            logger.error("Continuing anyway — signals will be logged but not sent")

        # Register command handlers
        self._register_commands()

        # Send startup message
        await self.telegram.send_message(
            "🚀 <b>TradeBot Live Monitor Started</b>\n"
            f"Monitoring {len(self.stocks)} stocks with {len(STRATEGY_KEYS)} strategies\n"
            f"Scan interval: {SCAN_INTERVAL_MINUTES} minutes\n"
            "Use /help for commands"
        )

        self._running = True

        # Run polling and scanning concurrently
        await asyncio.gather(
            self._scan_loop(),
            self._polling_loop(),
        )

    async def _scan_loop(self):
        """Main scanning loop — runs during market hours."""
        while self._running:
            try:
                if self.is_market_hours():
                    await self._run_scan_cycle()
                    await asyncio.sleep(SCAN_INTERVAL_MINUTES * 60)
                else:
                    # Outside market hours — check less frequently
                    wait_time = min(self.time_until_market_open(), 300)  # Max 5 min
                    if wait_time > 300:
                        now = self.now_ist()
                        logger.info(
                            f"Market closed. IST: {now.strftime('%H:%M')}. "
                            f"Next open in {wait_time / 3600:.1f}h"
                        )
                    await asyncio.sleep(wait_time)
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Scan loop error: {e}")
                await asyncio.sleep(60)

    async def _polling_loop(self):
        """Telegram command polling loop — runs always."""
        while self._running:
            try:
                updates = await self.telegram.poll_updates()
                if updates:
                    await self.telegram.process_updates(updates)
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Polling error: {e}")
                await asyncio.sleep(5)

    async def stop(self):
        """Graceful shutdown."""
        self._running = False
        await self.telegram.send_message("🛑 TradeBot Live Monitor stopping...")
        await self.telegram.close()
        logger.info("Live monitor stopped")


# === Entry Point ===

def main():
    monitor = LiveMonitor()

    # Handle graceful shutdown
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)

    def _shutdown(sig, frame):
        logger.info(f"Received signal {sig}, shutting down...")
        loop.create_task(monitor.stop())

    signal.signal(signal.SIGINT, _shutdown)
    signal.signal(signal.SIGTERM, _shutdown)

    try:
        loop.run_until_complete(monitor.run())
    except KeyboardInterrupt:
        logger.info("Interrupted by user")
        loop.run_until_complete(monitor.stop())
    finally:
        loop.close()


if __name__ == "__main__":
    main()
