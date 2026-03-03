"""
Enhanced Email Notification System for TradeBot.
Scans all companies using ALL available strategies (13 total),
generates consolidated signal report with recommendations,
and sends a well-formatted HTML email.

Performance: Uses batch yfinance download + ThreadPoolExecutor
for parallel strategy scanning across all stocks.
"""

import datetime
import os
import smtplib
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from threading import Lock

from companies.final import companies
from constants.constants import STRATEGY_DISPLAY_NAMES
from data.datafetchers import StockDataFetcher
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
from utils.queueLogger import logger

# ===== Configuration =====
start_date = datetime.datetime(2024, 1, 1)
end_date = datetime.datetime.today()
today = end_date.date()

# Strategy parameters
VOLM_THRESHOLDS = [2, 5, 9]
GAINX_GAIN = 15
GAINX_BOUNCE = 2

# Parallelism — adjust based on system capacity
MAX_WORKERS = min(8, max(2, os.cpu_count() or 4))

# All strategy keys
STRATEGY_KEYS = [
    "bbwithvolosc", "gainx", "rsi_macd", "supertrend",
    "ichimoku", "vwap_rsi", "multi_indicator",
    "donchian_breakout", "mean_reversion", "volume_flow",
    "trend_rider", "fibonacci_swing", "pivot_intraday",
]

# Result containers (thread-safe append via lock)
all_signals = {k: [] for k in STRATEGY_KEYS}
_signals_lock = Lock()


def generate_recommendation(strategy_name: str, action: str, stock: str, price=None) -> str:
    """Generate a human-readable recommendation message based on signal type."""
    price_str = f" at ~INR {float(price):.2f}" if price is not None else ""

    if action == "BUY":
        recommendations = {
            "bbwithvolosc": (
                f"BUY {stock}{price_str} — Bollinger Band bounce with strong volume. "
                f"Set stop-loss 4% below entry. Target 8-10% upside."
            ),
            "gainx": (
                f"BUY {stock}{price_str} — GainX momentum signal detected. "
                f"Three consecutive green candles with {GAINX_GAIN}%+ gain. "
                f"Consider partial booking at 10% profit."
            ),
            "rsi_macd": (
                f"BUY {stock}{price_str} — RSI+MACD confluence bullish signal. "
                f"RSI recovering from oversold + MACD crossover. "
                f"Strong entry point with 5% trailing stop."
            ),
            "supertrend": (
                f"BUY {stock}{price_str} — SuperTrend turned bullish (green). "
                f"Trend reversal confirmed. Ride the trend with SuperTrend as stop-loss."
            ),
            "donchian_breakout": (
                f"BUY {stock}{price_str} — Donchian Channel breakout (Turtle style). "
                f"New 20-day high + EMA uptrend. Use ATR-based trailing stop."
            ),
            "mean_reversion": (
                f"BUY {stock}{price_str} — Mean reversion signal. "
                f"CCI, Stochastic & WilliamsR all oversold. Snap-back expected. "
                f"Set tight stop-loss 3% below entry."
            ),
            "volume_flow": (
                f"BUY {stock}{price_str} — Smart money accumulation detected. "
                f"CMF positive, MFI low, OBV rising. Institutional buying confirmed. "
                f"Target 10-15% upside with 5% stop."
            ),
            "trend_rider": (
                f"BUY {stock}{price_str} — Parabolic SAR bullish flip + ADX strong trend. "
                f"Keltner Channel breakout. Use SAR as dynamic trailing stop."
            ),
            "fibonacci_swing": (
                f"BUY {stock}{price_str} — Price bouncing off Fibonacci support. "
                f"Stochastic oversold turning up. Classic swing entry. Target next fib level."
            ),
            "pivot_intraday": (
                f"BUY {stock}{price_str} — Pivot support bounce / R1 breakout. "
                f"VWAP + EMA + TEMA all bullish. Strong intraday/positional entry."
            ),
            "ichimoku": (
                f"BUY {stock}{price_str} — Ichimoku Cloud bullish breakout. "
                f"TK cross + price above cloud + green Kumo ahead. "
                f"Classic trend-following entry. Ride with Kijun-sen as support."
            ),
            "vwap_rsi": (
                f"BUY {stock}{price_str} — VWAP crossover with RSI confirmation. "
                f"Price reclaiming VWAP while RSI is not overbought. "
                f"Great intraday entry. Target next resistance, SL below VWAP."
            ),
            "multi_indicator": (
                f"BUY {stock}{price_str} — Multi-indicator confluence (12 indicators). "
                f"Majority agree on bullish direction. High-confidence signal. "
                f"Use trailing stop-loss 5% for maximum protection."
            ),
        }
        return recommendations.get(strategy_name, f"BUY {stock}{price_str}")
    elif action == "SELL":
        recommendations = {
            "supertrend": (
                f"SELL {stock}{price_str} — SuperTrend turned bearish (red). "
                f"Exit position to protect capital."
            ),
            "rsi_macd": (
                f"SELL {stock}{price_str} — RSI+MACD bearish crossover. "
                f"Momentum weakening. Consider booking profits."
            ),
            "donchian_breakout": (
                f"SELL {stock}{price_str} — Donchian Channel breakdown. "
                f"Price below exit channel. Close position."
            ),
            "mean_reversion": (
                f"SELL {stock}{price_str} — Mean reversion sell. "
                f"CCI, Stochastic & WilliamsR all overbought. Correction likely."
            ),
            "volume_flow": (
                f"SELL {stock}{price_str} — Smart money distribution detected. "
                f"CMF negative, MFI high, OBV falling. Institutional selling."
            ),
            "trend_rider": (
                f"SELL {stock}{price_str} — Parabolic SAR bearish flip + ADX downtrend. "
                f"Trend weakening. Book profits."
            ),
            "fibonacci_swing": (
                f"SELL {stock}{price_str} — Price rejected at Fibonacci resistance. "
                f"Stochastic overbought turning down. Exit swing trade."
            ),
            "pivot_intraday": (
                f"SELL {stock}{price_str} — Pivot resistance rejection / S1 breakdown. "
                f"VWAP + EMA bearish. Exit intraday position."
            ),
            "ichimoku": (
                f"SELL {stock}{price_str} — Ichimoku Cloud bearish breakdown. "
                f"TK cross bearish + price below cloud + red Kumo. "
                f"Exit position. Trend has turned negative."
            ),
            "vwap_rsi": (
                f"SELL {stock}{price_str} — Price slipped below VWAP with RSI confirmation. "
                f"Bearish intraday momentum. Close position to protect capital."
            ),
            "multi_indicator": (
                f"SELL {stock}{price_str} — Multi-indicator confluence bearish (12 indicators). "
                f"Majority agree on downside. High-conviction sell. Book profits."
            ),
        }
        return recommendations.get(strategy_name, f"SELL {stock}{price_str}")
    return f"{action} {stock}{price_str}"


# ===== Helpers =====

def _extract_tuple_signal_date(name):
    """Extract date from a tuple-format signal name (Ticker, Date) or plain date."""
    sig_date = name[1] if isinstance(name, tuple) else name
    if hasattr(sig_date, "date"):
        sig_date = sig_date.date()
    return sig_date


def _append_signal(strat_key, stock, sig_date, action, price):
    """Thread-safe append to the global all_signals dict."""
    rec = generate_recommendation(strat_key, action, stock, price)
    entry = {
        "stock": stock,
        "date": str(sig_date),
        "action": action,
        "recommendation": rec,
    }
    with _signals_lock:
        all_signals[strat_key].append(entry)


def _scan_stock(stock: str, stock_df):
    """
    Run ALL 13 strategies on a single stock's DataFrame.
    Called in parallel by ThreadPoolExecutor.
    """
    import pandas as pd

    if stock_df is None or stock_df.empty:
        return

    stocks = [stock]

    # Build a per-stock multi-index DF the same shape strategies expect
    if not isinstance(stock_df.index, pd.MultiIndex):
        stock_df = pd.concat([stock_df], keys=[stock], names=["Ticker", "Date"])

    # --- Strategy 1: Bollinger Bands + Volume Oscillator ---
    try:
        strategy_bb = BollingerBandsWithVolOsc(
            stock_df.copy(), stocks,
            window=22, std_dev=2, short_period=5, long_period=10,
            volm_thresholds=VOLM_THRESHOLDS,
        )
        for signal in strategy_bb.generate_signals():
            action, date, price = signal
            signal_date = date[1].date() if hasattr(date[1], "date") else date[1]
            if signal_date == today:
                p = price.get(stock, None) if isinstance(price, dict) else price
                _append_signal("bbwithvolosc", stock, signal_date, action, p)
    except Exception as e:
        logger.warning(f"BB+VolOsc error for {stock}: {e}")

    # --- Strategy 2: GainX ---
    try:
        strategy_gx = GainX(stock_df.copy(), GAINX_GAIN, GAINX_BOUNCE)
        for signal in strategy_gx.generate_signals():
            signal_date = signal.get("GainBuyDate")
            if signal_date:
                if hasattr(signal_date, "date"):
                    signal_date = signal_date.date()
                elif isinstance(signal_date, str):
                    signal_date = datetime.datetime.strptime(signal_date, "%Y-%m-%d").date()
                if signal_date == today:
                    _append_signal("gainx", stock, signal_date, "BUY", signal.get("Price"))
    except Exception as e:
        logger.warning(f"GainX error for {stock}: {e}")

    # --- Tuple-signal strategies (shared handler) ---
    def _run_tuple_strategy(cls, strat_key, label, **kwargs):
        try:
            strat = cls(stock_df.copy(), stocks, **kwargs)
            for sig in strat.generate_signals():
                action, name, price = sig
                sig_date = _extract_tuple_signal_date(name)
                if sig_date == today:
                    _append_signal(strat_key, stock, sig_date, action, price)
        except Exception as e:
            logger.warning(f"{label} error for {stock}: {e}")

    _run_tuple_strategy(RSIMACDStrategy, "rsi_macd", "RSI+MACD")
    _run_tuple_strategy(SuperTrendStrategy, "supertrend", "SuperTrend")
    _run_tuple_strategy(VWAPRSIStrategy, "vwap_rsi", "VWAP+RSI")
    _run_tuple_strategy(DonchianBreakoutStrategy, "donchian_breakout", "Donchian")
    _run_tuple_strategy(MeanReversionStrategy, "mean_reversion", "MeanRev")
    _run_tuple_strategy(VolumeFlowStrategy, "volume_flow", "VolFlow")
    _run_tuple_strategy(TrendRiderStrategy, "trend_rider", "TrendRider")
    _run_tuple_strategy(FibonacciSwingStrategy, "fibonacci_swing", "FibSwing")
    _run_tuple_strategy(PivotIntradayStrategy, "pivot_intraday", "PivotIntra")

    # --- Dict-signal strategies (Ichimoku, MultiIndicator) ---
    def _run_dict_strategy(cls, strat_key, label, **kwargs):
        try:
            strat = cls(stock_df.copy(), stocks, **kwargs)
            for sig in strat.generate_signals():
                action = sig.get("Action")
                sig_date = sig.get("Date")
                price = sig.get("Price")
                if isinstance(sig_date, tuple):
                    sig_date = sig_date[1]
                if hasattr(sig_date, "date"):
                    sig_date = sig_date.date()
                if sig_date == today:
                    _append_signal(strat_key, stock, sig_date, action, price)
        except Exception as e:
            logger.warning(f"{label} error for {stock}: {e}")

    _run_dict_strategy(IchimokuStrategy, "ichimoku", "Ichimoku")
    _run_dict_strategy(MultiIndicatorConfluence, "multi_indicator", "MultiIndicator")


# ===== Phase 1: Batch Data Fetch (single yfinance call) =====
logger.info(f"Starting signal scan for {len(companies)} stocks (parallel mode, {MAX_WORKERS} workers)...")
scan_start = time.time()

fetcher = StockDataFetcher(start_date, end_date + datetime.timedelta(days=1))
logger.info("Batch downloading stock data...")
stock_data_map = fetcher.fetch_batch(companies, columns="All")
logger.info(f"Downloaded data for {len(stock_data_map)} / {len(companies)} stocks")

# ===== Phase 2: Parallel Strategy Scanning =====
with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
    futures = {}
    for stock in companies:
        df = stock_data_map.get(stock)
        if df is not None and not df.empty:
            futures[executor.submit(_scan_stock, stock, df)] = stock

    completed = 0
    for future in as_completed(futures):
        completed += 1
        stock = futures[future]
        try:
            future.result()
        except Exception as e:
            logger.error(f"Unhandled error scanning {stock}: {e}")
        if completed % 20 == 0:
            logger.info(f"Progress: {completed}/{len(futures)} stocks scanned")

scan_elapsed = time.time() - scan_start
total_found = sum(len(v) for v in all_signals.values())
logger.info(f"Scan complete in {scan_elapsed:.1f}s — {total_found} signals from {len(companies)} stocks")

# ===== Build Email Content =====
today_date = datetime.datetime.today().strftime("%Y-%m-%d")
subject = f"TradeBot Daily Signal Report — {today_date}"

total_signals = sum(len(v) for v in all_signals.values())
buy_signals = sum(
    len([s for s in v if s["action"] == "BUY"]) for v in all_signals.values()
)
sell_signals = sum(
    len([s for s in v if s["action"] == "SELL"]) for v in all_signals.values()
)

# Build HTML body
html_body = f"""
<html>
<head>
<style>
    body {{ font-family: 'Segoe UI', Arial, sans-serif; color: #333; margin: 0; padding: 20px; }}
    .header {{ background: linear-gradient(135deg, #1a237e, #0d47a1); color: white; padding: 20px; border-radius: 8px; margin-bottom: 20px; }}
    .header h1 {{ margin: 0; font-size: 24px; }}
    .header p {{ margin: 5px 0 0 0; opacity: 0.9; }}
    .summary {{ display: flex; gap: 15px; margin-bottom: 20px; }}
    .summary-card {{ background: #f5f5f5; padding: 15px; border-radius: 8px; flex: 1; text-align: center; }}
    .summary-card .number {{ font-size: 28px; font-weight: bold; }}
    .buy-color {{ color: #2e7d32; }}
    .sell-color {{ color: #c62828; }}
    .strategy-section {{ margin-bottom: 20px; border: 1px solid #e0e0e0; border-radius: 8px; overflow: hidden; }}
    .strategy-header {{ background: #f5f5f5; padding: 12px 16px; font-weight: bold; font-size: 16px; border-bottom: 1px solid #e0e0e0; }}
    .signal-item {{ padding: 12px 16px; border-bottom: 1px solid #f0f0f0; }}
    .signal-item:last-child {{ border-bottom: none; }}
    .signal-buy {{ border-left: 4px solid #2e7d32; }}
    .signal-sell {{ border-left: 4px solid #c62828; }}
    .recommendation {{ color: #555; font-size: 14px; margin-top: 6px; line-height: 1.4; }}
    .stock-name {{ font-weight: bold; font-size: 15px; }}
    .badge {{ display: inline-block; padding: 2px 8px; border-radius: 4px; font-size: 12px; font-weight: bold; color: white; }}
    .badge-buy {{ background: #2e7d32; }}
    .badge-sell {{ background: #c62828; }}
    .no-signals {{ padding: 16px; color: #888; font-style: italic; }}
    .footer {{ margin-top: 20px; padding: 15px; background: #f5f5f5; border-radius: 8px; font-size: 13px; color: #777; }}
    .disclaimer {{ font-size: 11px; color: #999; margin-top: 15px; }}
</style>
</head>
<body>

<div class="header">
    <h1>TradeBot Daily Signal Report</h1>
    <p>Date: {today_date} | Stocks Scanned: {len(companies)} | Strategies: {len(all_signals)}</p>
</div>

<div class="summary">
    <div class="summary-card">
        <div class="number">{total_signals}</div>
        <div>Total Signals</div>
    </div>
    <div class="summary-card">
        <div class="number buy-color">{buy_signals}</div>
        <div>Buy Signals</div>
    </div>
    <div class="summary-card">
        <div class="number sell-color">{sell_signals}</div>
        <div>Sell Signals</div>
    </div>
</div>
"""

strategy_names = {
    "bbwithvolosc": "Bollinger Bands + Volume Oscillator",
    "gainx": "GainX Momentum",
    "rsi_macd": "RSI + MACD Confluence",
    "supertrend": "SuperTrend",
    "ichimoku": "Ichimoku Cloud Trend-Following",
    "vwap_rsi": "VWAP + RSI Intraday",
    "multi_indicator": "Multi-Indicator Confluence (12 Indicators)",
    "donchian_breakout": "Donchian Breakout (Turtle Trading)",
    "mean_reversion": "Mean Reversion (CCI+Stoch+WilliamsR)",
    "volume_flow": "Smart Money Volume Flow",
    "trend_rider": "Trend Rider (SAR+ADX+Keltner)",
    "fibonacci_swing": "Fibonacci Swing Trading",
    "pivot_intraday": "Pivot Point Intraday",
}

for strat_key, strat_name in strategy_names.items():
    signals = all_signals.get(strat_key, [])
    html_body += f"""
<div class="strategy-section">
    <div class="strategy-header">{strat_name} ({len(signals)} signal{'s' if len(signals) != 1 else ''})</div>
"""
    if signals:
        for sig in signals:
            action_class = "signal-buy" if sig["action"] == "BUY" else "signal-sell"
            badge_class = "badge-buy" if sig["action"] == "BUY" else "badge-sell"
            html_body += f"""
    <div class="signal-item {action_class}">
        <span class="stock-name">{sig['stock']}</span>
        <span class="badge {badge_class}">{sig['action']}</span>
        <div class="recommendation">{sig['recommendation']}</div>
    </div>
"""
    else:
        html_body += '<div class="no-signals">No signals generated for today.</div>\n'

    html_body += "</div>\n"

# Multi-strategy confluence highlight
confluence_stocks = {}
for strat_key, signals in all_signals.items():
    for sig in signals:
        stock_name = sig["stock"]
        if stock_name not in confluence_stocks:
            confluence_stocks[stock_name] = []
        confluence_stocks[stock_name].append(strat_key)

multi_strategy_stocks = {k: v for k, v in confluence_stocks.items() if len(v) >= 2}

if multi_strategy_stocks:
    html_body += """
<div class="strategy-section">
    <div class="strategy-header" style="background: #fff3e0;">
        MULTI-STRATEGY CONFLUENCE (High Confidence Signals)
    </div>
"""
    for stock_name, strats in multi_strategy_stocks.items():
        strat_names = ", ".join(strategy_names.get(s, s) for s in strats)
        html_body += f"""
    <div class="signal-item signal-buy">
        <span class="stock-name">{stock_name}</span>
        <span class="badge badge-buy">STRONG BUY</span>
        <div class="recommendation">
            Multiple strategies agree on this stock ({len(strats)} strategies: {strat_names}).
            This increases conviction. Consider allocating a slightly larger position with
            appropriate stop-loss.
        </div>
    </div>
"""
    html_body += "</div>\n"

html_body += f"""
<div class="footer">
    <strong>Risk Management Reminders:</strong><br>
    - Always use stop-loss orders (recommended: 4% for positional, 1-2% for intraday)<br>
    - Never risk more than 2% of total capital on a single trade<br>
    - Use trailing stops to lock in profits on winning trades<br>
    - Verify signals with your own analysis before placing orders
</div>

<div class="disclaimer">
    <strong>Disclaimer:</strong> This is auto-generated by TradeBot for informational purposes only.
    This does NOT constitute financial advice. Always do your own research (DYOR) before making
    investment decisions. Past performance does not guarantee future results. Trading involves
    significant risk of loss. The authors are not SEBI-registered advisors.
</div>

</body>
</html>
"""

# Also build plain text version
plain_body = f"TradeBot Daily Signal Report — {today_date}\n"
plain_body += f"Stocks Scanned: {len(companies)} | Total Signals: {total_signals}\n"
plain_body += f"Buy: {buy_signals} | Sell: {sell_signals}\n"
plain_body += "=" * 60 + "\n\n"

for strat_key, strat_name in strategy_names.items():
    signals = all_signals.get(strat_key, [])
    plain_body += f"--- {strat_name} ({len(signals)} signals) ---\n"
    if signals:
        for sig in signals:
            plain_body += f"  [{sig['action']}] {sig['stock']}\n"
            plain_body += f"  >> {sig['recommendation']}\n\n"
    else:
        plain_body += "  No signals for today.\n\n"

if multi_strategy_stocks:
    plain_body += "=== MULTI-STRATEGY CONFLUENCE ===\n"
    for stock_name, strats in multi_strategy_stocks.items():
        strat_names = ", ".join(strategy_names.get(s, s) for s in strats)
        plain_body += f"  STRONG BUY: {stock_name} ({strat_names})\n"

plain_body += "\nDisclaimer: Auto-generated. Not financial advice. DYOR.\n"

# ===== Send Email =====
sender_email = os.getenv("EMAIL_ADDRESS")
password = os.getenv("EMAIL_PASSWORD")
receiver_emails = os.getenv("RECEIVER_EMAILS")

if not sender_email or not password or not receiver_emails:
    logger.error("Missing EMAIL_ADDRESS, EMAIL_PASSWORD, or RECEIVER_EMAILS env vars.")
    print("Email credentials not configured. Printing report to console:")
    print(plain_body)
else:
    receiver_list = [email.strip() for email in receiver_emails.split(",")]

    msg = MIMEMultipart("alternative")
    msg["From"] = sender_email
    msg["To"] = ", ".join(receiver_list)
    msg["Subject"] = subject

    # Attach both plain text and HTML
    msg.attach(MIMEText(plain_body, "plain"))
    msg.attach(MIMEText(html_body, "html"))

    try:
        with smtplib.SMTP("smtp.gmail.com", 587) as server:
            server.starttls()
            server.login(sender_email, password)
            server.sendmail(sender_email, receiver_list, msg.as_string())
            logger.info("Email sent successfully")
            print("Email sent successfully!")
    except Exception as e:
        logger.error(f"Failed to send email: {e}")
        print(f"Failed to send email: {e}")
        print("Printing report to console instead:")
        print(plain_body)
