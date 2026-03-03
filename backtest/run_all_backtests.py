"""
Comprehensive Strategy Backtester.
Runs all 13 strategies across a representative set of stocks,
generates individual CSV outputs and a final comparison report.

Usage:
    python -m backtest.run_all_backtests
"""

import csv
import datetime
import json
import os
import sys
import traceback

import pandas as pd

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backtest.generic_backtest import GenericBacktest
from data.datafetchers import ConfigurableStockData
from risk.risk_manager import RiskManager


def flatten_dataframe(df):
    """
    Flatten a DataFrame that has multi-level columns from yfinance
    and/or MultiIndex rows from ConfigurableStockData.

    yfinance v0.2+ returns columns like ('Close', 'RELIANCE.NS')
    ConfigurableStockData wraps rows in MultiIndex (Ticker, Date)

    This function normalises both so strategies get plain columns
    ('Close', 'Open', etc.) and a DatetimeIndex.
    """
    # Flatten multi-level columns -> take first level only
    if isinstance(df.columns, pd.MultiIndex):
        df = df.copy()
        df.columns = df.columns.get_level_values(0)

    # Flatten MultiIndex rows (Ticker, Date) -> keep Date index only
    if isinstance(df.index, pd.MultiIndex):
        df = df.copy()
        df = df.droplevel(0)  # drop Ticker level, keep Date

    return df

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

# ──────────────────────────────────────────────
# Configuration
# ──────────────────────────────────────────────

OUTPUT_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "backtest_results")

# Representative stocks across sectors (large-cap for reliable data)
TEST_STOCKS = [
    "RELIANCE.NS",   # Energy
    "INFY.NS",       # IT
    "HDFCBANK.NS",   # Banking
    "ICICIBANK.NS",  # Banking
    "TCS.NS",        # IT
    "SBIN.NS",       # PSU Banking
    "ITC.NS",        # FMCG
    "BHARTIARTL.NS", # Telecom
    "HCLTECH.NS",    # IT
    "LT.NS",         # Infrastructure
    "WIPRO.NS",      # IT
    "BAJFINANCE.NS", # NBFC
    "TATAMOTORS.NS", # Auto
    "SUNPHARMA.NS",  # Pharma
    "MARUTI.NS",     # Auto
]

START_DATE = datetime.datetime(2024, 1, 1)
END_DATE = datetime.datetime(2026, 3, 1)
INITIAL_CAPITAL = 100_000  # 1 Lakh INR


# ──────────────────────────────────────────────
# Strategy definitions
# ──────────────────────────────────────────────

def build_strategies(data, stocks, original_data=None):
    """Create all strategy instances for backtesting.

    Args:
        data: Flattened DataFrame (single-level columns, DatetimeIndex)
        stocks: List of stock tickers
        original_data: Original MultiIndex DataFrame for strategies that require it
                       (BB+VolOsc, GainX). Falls back to ``data`` if not provided.
    """
    strategies = {}
    mi_data = original_data if original_data is not None else data

    # 1. BB + Volume Oscillator (requires MultiIndex data)
    try:
        strategies["BB+VolOsc"] = BollingerBandsWithVolOsc(
            mi_data.copy(), stocks, window=22, std_dev=2,
            short_period=5, long_period=10, volm_thresholds=[2, 5, 9]
        )
    except Exception as e:
        print(f"  [SKIP] BB+VolOsc init error: {e}")

    # 2. GainX (requires MultiIndex data)
    try:
        strategies["GainX"] = GainX(mi_data.copy(), gainx=15, bounce=2)
    except Exception as e:
        print(f"  [SKIP] GainX init error: {e}")

    # 3. RSI + MACD
    try:
        strategies["RSI+MACD"] = RSIMACDStrategy(data.copy(), stocks)
    except Exception as e:
        print(f"  [SKIP] RSI+MACD init error: {e}")

    # 4. SuperTrend
    try:
        strategies["SuperTrend"] = SuperTrendStrategy(data.copy(), stocks)
    except Exception as e:
        print(f"  [SKIP] SuperTrend init error: {e}")

    # 5. Ichimoku
    try:
        strategies["Ichimoku"] = IchimokuStrategy(data.copy(), stocks)
    except Exception as e:
        print(f"  [SKIP] Ichimoku init error: {e}")

    # 6. VWAP + RSI
    try:
        strategies["VWAP+RSI"] = VWAPRSIStrategy(data.copy(), stocks)
    except Exception as e:
        print(f"  [SKIP] VWAP+RSI init error: {e}")

    # 7. Multi-Indicator Confluence
    try:
        strategies["MultiIndicator"] = MultiIndicatorConfluence(data.copy(), stocks)
    except Exception as e:
        print(f"  [SKIP] MultiIndicator init error: {e}")

    # 8. Donchian Breakout
    try:
        strategies["Donchian"] = DonchianBreakoutStrategy(data.copy(), stocks)
    except Exception as e:
        print(f"  [SKIP] Donchian init error: {e}")

    # 9. Mean Reversion
    try:
        strategies["MeanReversion"] = MeanReversionStrategy(data.copy(), stocks)
    except Exception as e:
        print(f"  [SKIP] MeanReversion init error: {e}")

    # 10. Volume Flow
    try:
        strategies["VolumeFlow"] = VolumeFlowStrategy(data.copy(), stocks)
    except Exception as e:
        print(f"  [SKIP] VolumeFlow init error: {e}")

    # 11. Trend Rider
    try:
        strategies["TrendRider"] = TrendRiderStrategy(data.copy(), stocks)
    except Exception as e:
        print(f"  [SKIP] TrendRider init error: {e}")

    # 12. Fibonacci Swing
    try:
        strategies["FibonacciSwing"] = FibonacciSwingStrategy(data.copy(), stocks)
    except Exception as e:
        print(f"  [SKIP] FibonacciSwing init error: {e}")

    # 13. Pivot Intraday
    try:
        strategies["PivotIntraday"] = PivotIntradayStrategy(data.copy(), stocks)
    except Exception as e:
        print(f"  [SKIP] PivotIntraday init error: {e}")

    return strategies


# ──────────────────────────────────────────────
# Backtest runner
# ──────────────────────────────────────────────

def run_backtest_for_stock(stock, data, strategies):
    """Run all strategies on a single stock. Returns dict of metrics."""
    results = {}
    risk_mgr = RiskManager(profit_target=0.10, loss_threshold=0.04, trailing_stop_pct=0.05)

    for name, strategy in strategies.items():
        try:
            bt = GenericBacktest(
                strategy=strategy,
                data=data,
                initial_balance=INITIAL_CAPITAL,
                risk_manager=risk_mgr,
                use_trailing_stop=True,
                trailing_stop_pct=0.05,
            )
            final_value, total_return, history, metrics = bt.run()
            metrics["stock"] = stock
            metrics["strategy"] = name
            results[name] = metrics
        except Exception as e:
            print(f"  [ERROR] {name} on {stock}: {e}")
            results[name] = {
                "stock": stock,
                "strategy": name,
                "final_value": INITIAL_CAPITAL,
                "total_return_pct": 0.0,
                "total_trades": 0,
                "winning_trades": 0,
                "losing_trades": 0,
                "win_rate": 0.0,
                "avg_win_pct": 0.0,
                "avg_loss_pct": 0.0,
                "max_drawdown": 0.0,
                "profit_factor": 0.0,
                "error": str(e),
            }
    return results


def aggregate_results(all_results):
    """Aggregate per-stock results into strategy-level summaries."""
    strategy_agg = {}

    for stock_results in all_results:
        for strat_name, metrics in stock_results.items():
            if strat_name not in strategy_agg:
                strategy_agg[strat_name] = {
                    "strategy": strat_name,
                    "stocks_tested": 0,
                    "total_return_sum": 0.0,
                    "total_trades_sum": 0,
                    "winning_trades_sum": 0,
                    "losing_trades_sum": 0,
                    "max_drawdown_worst": 0.0,
                    "profit_factor_sum": 0.0,
                    "all_returns": [],
                    "per_stock": [],
                }

            agg = strategy_agg[strat_name]
            agg["stocks_tested"] += 1
            agg["total_return_sum"] += metrics.get("total_return_pct", 0)
            agg["total_trades_sum"] += metrics.get("total_trades", 0)
            agg["winning_trades_sum"] += metrics.get("winning_trades", 0)
            agg["losing_trades_sum"] += metrics.get("losing_trades", 0)
            agg["max_drawdown_worst"] = max(agg["max_drawdown_worst"], metrics.get("max_drawdown", 0))
            pf = metrics.get("profit_factor", 0)
            if pf != float("inf"):
                agg["profit_factor_sum"] += pf
            agg["all_returns"].append(metrics.get("total_return_pct", 0))
            agg["per_stock"].append(metrics)

    # Calculate averages and scores
    summaries = []
    for strat_name, agg in strategy_agg.items():
        n = agg["stocks_tested"]
        total_trades = agg["total_trades_sum"]
        winning = agg["winning_trades_sum"]
        avg_return = agg["total_return_sum"] / n if n else 0
        win_rate = (winning / total_trades * 100) if total_trades > 0 else 0
        avg_pf = agg["profit_factor_sum"] / n if n else 0
        returns = agg["all_returns"]
        positive_stocks = sum(1 for r in returns if r > 0)
        consistency = (positive_stocks / n * 100) if n else 0

        # Confidence Score (weighted composite)
        # - 30% avg return
        # - 25% win rate
        # - 20% consistency (% of stocks profitable)
        # - 15% profit factor
        # - 10% inverse max drawdown
        score = (
            (min(avg_return, 30) / 30) * 30 +                            # cap at 30% return
            (win_rate / 100) * 25 +
            (consistency / 100) * 20 +
            (min(avg_pf, 3) / 3) * 15 +                                  # cap PF at 3
            (max(0, 1 - agg["max_drawdown_worst"] / 20)) * 10            # 0% DD = 10, 20%+ = 0
        )

        summaries.append({
            "strategy": strat_name,
            "avg_return_pct": round(avg_return, 2),
            "total_trades": total_trades,
            "win_rate_pct": round(win_rate, 2),
            "consistency_pct": round(consistency, 2),
            "avg_profit_factor": round(avg_pf, 2),
            "max_drawdown_pct": round(agg["max_drawdown_worst"], 2),
            "positive_stocks": positive_stocks,
            "stocks_tested": n,
            "confidence_score": round(score, 2),
            "per_stock": agg["per_stock"],
        })

    summaries.sort(key=lambda x: x["confidence_score"], reverse=True)
    return summaries


def write_outputs(summaries):
    """Write CSV and text outputs to backtest_results/ folder."""
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    # 1. Summary CSV
    summary_csv = os.path.join(OUTPUT_DIR, "strategy_comparison.csv")
    fields = [
        "rank", "strategy", "confidence_score", "avg_return_pct",
        "win_rate_pct", "consistency_pct", "total_trades",
        "avg_profit_factor", "max_drawdown_pct",
        "positive_stocks", "stocks_tested"
    ]
    with open(summary_csv, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        for i, s in enumerate(summaries, 1):
            row = {k: s.get(k, "") for k in fields}
            row["rank"] = i
            writer.writerow(row)
    print(f"\n[SAVED] {summary_csv}")

    # 2. Per-strategy CSV files
    for summary in summaries:
        strat_name = summary["strategy"].replace("+", "_").replace(" ", "_")
        strat_csv = os.path.join(OUTPUT_DIR, f"{strat_name}_details.csv")
        per_stock = summary["per_stock"]
        if per_stock:
            stock_fields = [
                "stock", "strategy", "final_value", "total_return_pct",
                "total_trades", "winning_trades", "losing_trades",
                "win_rate", "avg_win_pct", "avg_loss_pct",
                "max_drawdown", "profit_factor"
            ]
            with open(strat_csv, "w", newline="") as f:
                writer = csv.DictWriter(f, fieldnames=stock_fields, extrasaction="ignore")
                writer.writeheader()
                for ps in per_stock:
                    writer.writerow(ps)
            print(f"[SAVED] {strat_csv}")

    # 3. Summary text report
    report_file = os.path.join(OUTPUT_DIR, "BACKTEST_REPORT.txt")
    with open(report_file, "w") as f:
        f.write("=" * 70 + "\n")
        f.write("  TRADEBOT STRATEGY BACKTEST REPORT\n")
        f.write(f"  Period: {START_DATE.strftime('%Y-%m-%d')} to {END_DATE.strftime('%Y-%m-%d')}\n")
        f.write(f"  Stocks Tested: {len(TEST_STOCKS)}\n")
        f.write(f"  Initial Capital: Rs.{INITIAL_CAPITAL:,}\n")
        f.write(f"  Generated: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M')}\n")
        f.write("=" * 70 + "\n\n")

        f.write("RANKING (by Confidence Score)\n")
        f.write("-" * 70 + "\n")
        f.write(f"{'#':<4}{'Strategy':<22}{'Score':<8}{'Avg Ret%':<10}{'WinRate%':<10}"
                f"{'Trades':<8}{'Consist%':<10}{'MaxDD%':<8}\n")
        f.write("-" * 70 + "\n")

        for i, s in enumerate(summaries, 1):
            f.write(
                f"{i:<4}{s['strategy']:<22}{s['confidence_score']:<8.1f}"
                f"{s['avg_return_pct']:<10.2f}{s['win_rate_pct']:<10.2f}"
                f"{s['total_trades']:<8}{s['consistency_pct']:<10.1f}"
                f"{s['max_drawdown_pct']:<8.2f}\n"
            )

        f.write("\n" + "=" * 70 + "\n\n")

        # Top recommendation
        if summaries:
            best = summaries[0]
            f.write("* RECOMMENDED STRATEGY\n")
            f.write("-" * 70 + "\n")
            f.write(f"  {best['strategy']}\n")
            f.write(f"  Confidence Score : {best['confidence_score']}/100\n")
            f.write(f"  Avg Return       : {best['avg_return_pct']:.2f}%\n")
            f.write(f"  Win Rate         : {best['win_rate_pct']:.2f}%\n")
            f.write(f"  Consistency      : {best['consistency_pct']:.1f}% of stocks profitable\n")
            f.write(f"  Profit Factor    : {best['avg_profit_factor']:.2f}\n")
            f.write(f"  Max Drawdown     : {best['max_drawdown_pct']:.2f}%\n")
            f.write(f"  Total Trades     : {best['total_trades']}\n")
            f.write("\n")

            if len(summaries) > 1:
                runner_up = summaries[1]
                f.write("  Runner-up: " + runner_up["strategy"] +
                        f" (Score: {runner_up['confidence_score']:.1f})\n")

            f.write("\n")

            # Scoring methodology
            f.write("SCORING METHODOLOGY\n")
            f.write("-" * 70 + "\n")
            f.write("  Confidence Score = weighted composite of:\n")
            f.write("    30% - Average Return (capped at 30%)\n")
            f.write("    25% - Win Rate\n")
            f.write("    20% - Consistency (% of stocks that were profitable)\n")
            f.write("    15% - Profit Factor (capped at 3x)\n")
            f.write("    10% - Drawdown penalty (lower = better)\n")
            f.write("\n")

            f.write("NOTES\n")
            f.write("-" * 70 + "\n")
            f.write("  - Backtested on 15 large-cap stocks across sectors\n")
            f.write("  - Risk management: 10% profit target, 4% stop-loss, 5% trailing stop\n")
            f.write("  - Past performance does not guarantee future results\n")
            f.write("  - Consider using 2-3 top strategies for confluence signals\n")

    print(f"[SAVED] {report_file}")

    # 4. JSON output for programmatic use
    json_file = os.path.join(OUTPUT_DIR, "backtest_results.json")
    json_data = []
    for s in summaries:
        entry = {k: v for k, v in s.items() if k != "per_stock"}
        entry["per_stock_returns"] = [
            {"stock": ps.get("stock"), "return_pct": ps.get("total_return_pct", 0)}
            for ps in s["per_stock"]
        ]
        json_data.append(entry)
    with open(json_file, "w") as f:
        json.dump(json_data, f, indent=2)
    print(f"[SAVED] {json_file}")


# ──────────────────────────────────────────────
# Main
# ──────────────────────────────────────────────

def main():
    print("=" * 60)
    print("  TRADEBOT - RUNNING ALL STRATEGY BACKTESTS")
    print(f"  Period   : {START_DATE.date()} to {END_DATE.date()}")
    print(f"  Stocks   : {len(TEST_STOCKS)}")
    print(f"  Capital  : Rs.{INITIAL_CAPITAL:,}")
    print("=" * 60)

    all_results = []

    for idx, stock in enumerate(TEST_STOCKS, 1):
        print(f"\n[{idx}/{len(TEST_STOCKS)}] Processing {stock}...")
        stocks = [stock]

        try:
            stock_data_bot = ConfigurableStockData(
                stocks=stocks,
                start_date=START_DATE,
                end_date=END_DATE,
                columns="All",
            )
            data = stock_data_bot.fetch(file_name=stock)

            if data is None or data.empty:
                print(f"  [SKIP] No data for {stock}")
                continue

            # Flatten multi-level columns/index so most strategies work
            flat_data = flatten_dataframe(data)

            strategies = build_strategies(flat_data, stocks, original_data=data)
            print(f"  Running {len(strategies)} strategies...")
            stock_results = run_backtest_for_stock(stock, flat_data, strategies)
            all_results.append(stock_results)
            print(f"  Done - {len(stock_results)} strategies completed")

        except Exception as e:
            print(f"  [ERROR] Failed to process {stock}: {e}")
            traceback.print_exc()

    if not all_results:
        print("\nNo results collected. Check data fetching.")
        return

    print("\n" + "=" * 60)
    print("  AGGREGATING RESULTS...")
    print("=" * 60)

    summaries = aggregate_results(all_results)
    write_outputs(summaries)

    # Print final ranking to console
    print("\n" + "=" * 60)
    print("  FINAL STRATEGY RANKING")
    print("=" * 60)
    print(f"{'#':<4}{'Strategy':<22}{'Score':<8}{'Return%':<10}{'WinRate%':<10}{'Trades':<8}")
    print("-" * 62)
    for i, s in enumerate(summaries, 1):
        marker = " *" if i == 1 else ""
        print(f"{i:<4}{s['strategy']:<22}{s['confidence_score']:<8.1f}"
              f"{s['avg_return_pct']:<10.2f}{s['win_rate_pct']:<10.2f}"
              f"{s['total_trades']:<8}{marker}")

    print(f"\nResults saved to: {OUTPUT_DIR}/")
    print("Done!")


if __name__ == "__main__":
    main()
