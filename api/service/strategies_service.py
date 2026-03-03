import pandas as pd

from backtest.backtest import Backtest
from backtest.backtestgainx import BacktestGainX
from backtest.generic_backtest import GenericBacktest
from constants.constants import (
    BB_WITH_VOL_OSC,
    DONCHIAN_BREAKOUT,
    FIBONACCI_SWING,
    GAIN_X,
    ICHIMOKU,
    MEAN_REVERSION,
    MULTI_INDICATOR,
    PIVOT_INTRADAY,
    RSI_MACD,
    SUPERTREND,
    TREND_RIDER,
    VOLUME_FLOW,
    VWAP_RSI,
)
from data.datafetchers import ConfigurableStockData
from risk.risk_manager import RiskManager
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


def calc_bbvolosc_backtest(result: pd.DataFrame, request_data: dict):
    """
    Process the stock data using the Bollinger Bands with Volume Oscillator Backtest.
    Returns the final value , total_return , history.
    """
    stock_name = request_data["stock_name"]
    window = request_data["window"]
    std_dev = request_data["std_dev"]
    short_period = request_data["short_period"]
    long_period = request_data["long_period"]
    volm_thresholds = request_data["volm_thresholds"]
    profit_target = request_data["profit_target"]
    loss_threshold = request_data["loss_threshold"]
    initial_amount = request_data["initial_amount"]

    strategy = BollingerBandsWithVolOsc(
        result,
        [stock_name],
        window=window,
        std_dev=std_dev,
        short_period=short_period,
        long_period=long_period,
        volm_thresholds=volm_thresholds,
    )
    risk_manager = RiskManager(
        profit_target=profit_target, loss_threshold=loss_threshold
    )
    backtest = Backtest(
        strategy, result, initial_balance=initial_amount, risk_manager=risk_manager
    )
    final_value, total_return, history = backtest.run()

    return final_value, total_return, history


def calc_gainx_backtest(result: pd.DataFrame, request_data: dict):
    """
    Process the stock data using the GainX Strategy Backtest.
    Returns the final value, total_return, history.
    """
    gainx = request_data["gainx"]
    bounce = request_data["bounce"]
    profit_target = request_data["profit_target"]
    loss_threshold = request_data["loss_threshold"]
    initial_amount = request_data["initial_amount"]

    strategy = GainX(result, gainx=gainx, bounce=bounce)
    risk_manager = RiskManager(
        profit_target=profit_target, loss_threshold=loss_threshold
    )
    backtest = BacktestGainX(
        strategy, result, initial_balance=initial_amount, risk_manager=risk_manager
    )
    final_value, total_return, history = 0, 0, 0
    final_value, total_return, history = backtest.run()
    # final_value, total_return, history = 0,0,0

    return final_value, total_return, history


async def get_strategy_backtest_status(strategy_name: str, request_data: dict):
    strategy_name = strategy_name.lower()

    start_date = request_data["start_date"]
    end_date = request_data["end_date"]
    stock = request_data["stock_name"]

    stock_data_bot = ConfigurableStockData(
        stocks=[stock],
        start_date=start_date,
        end_date=end_date,
        columns="All",
    )

    result = stock_data_bot.fetch(file_name=stock)

    if strategy_name == BB_WITH_VOL_OSC:
        final_value, total_return, history = calc_bbvolosc_backtest(
            result, request_data
        )
        return {
            "final_value": final_value,
            "total_return": total_return,
            "history": history,
        }
    elif strategy_name == GAIN_X:
        final_value, total_return, history = calc_gainx_backtest(result, request_data)
        return {
            "final_value": final_value,
            "total_return": total_return,
            "history": history,
        }
    elif strategy_name == RSI_MACD:
        return calc_generic_backtest(result, request_data, RSI_MACD, stock)
    elif strategy_name == SUPERTREND:
        return calc_generic_backtest(result, request_data, SUPERTREND, stock)
    elif strategy_name == ICHIMOKU:
        return calc_generic_backtest(result, request_data, ICHIMOKU, stock)
    elif strategy_name == VWAP_RSI:
        return calc_generic_backtest(result, request_data, VWAP_RSI, stock)
    elif strategy_name == MULTI_INDICATOR:
        return calc_generic_backtest(result, request_data, MULTI_INDICATOR, stock)
    elif strategy_name == DONCHIAN_BREAKOUT:
        return calc_generic_backtest(result, request_data, DONCHIAN_BREAKOUT, stock)
    elif strategy_name == MEAN_REVERSION:
        return calc_generic_backtest(result, request_data, MEAN_REVERSION, stock)
    elif strategy_name == VOLUME_FLOW:
        return calc_generic_backtest(result, request_data, VOLUME_FLOW, stock)
    elif strategy_name == TREND_RIDER:
        return calc_generic_backtest(result, request_data, TREND_RIDER, stock)
    elif strategy_name == FIBONACCI_SWING:
        return calc_generic_backtest(result, request_data, FIBONACCI_SWING, stock)
    elif strategy_name == PIVOT_INTRADAY:
        return calc_generic_backtest(result, request_data, PIVOT_INTRADAY, stock)
    else:
        return {"message": "Invalid strategy name."}


def calc_generic_backtest(
    result: pd.DataFrame, request_data: dict, strategy_type: str, stock: str
):
    """
    Process backtest for new strategies using the GenericBacktest engine.
    """
    profit_target = request_data.get("profit_target", 0.10)
    loss_threshold = request_data.get("loss_threshold", 0.04)
    initial_amount = request_data.get("initial_amount", 100000)
    use_trailing_stop = request_data.get("use_trailing_stop", True)
    trailing_stop_pct = request_data.get("trailing_stop_pct", 0.05)

    # Build strategy based on type
    if strategy_type == RSI_MACD:
        strategy = RSIMACDStrategy(
            result,
            [stock],
            rsi_period=request_data.get("rsi_period", 14),
            macd_fast=request_data.get("macd_fast", 12),
            macd_slow=request_data.get("macd_slow", 26),
            macd_signal=request_data.get("macd_signal", 9),
        )
    elif strategy_type == SUPERTREND:
        strategy = SuperTrendStrategy(
            result,
            [stock],
            period=request_data.get("period", 10),
            multiplier=request_data.get("multiplier", 3.0),
        )
    elif strategy_type == ICHIMOKU:
        strategy = IchimokuStrategy(
            result,
            [stock],
            tenkan=request_data.get("tenkan", 9),
            kijun=request_data.get("kijun", 26),
            senkou_b=request_data.get("senkou_b", 52),
        )
    elif strategy_type == VWAP_RSI:
        strategy = VWAPRSIStrategy(
            result,
            [stock],
            rsi_period=request_data.get("rsi_period", 14),
        )
    elif strategy_type == MULTI_INDICATOR:
        strategy = MultiIndicatorConfluence(
            result,
            [stock],
            min_buy_signals=request_data.get("min_buy_signals", 5),
            min_sell_signals=request_data.get("min_sell_signals", 5),
        )
    elif strategy_type == DONCHIAN_BREAKOUT:
        strategy = DonchianBreakoutStrategy(
            result,
            [stock],
            donchian_period=request_data.get("donchian_period", 20),
            exit_period=request_data.get("exit_period", 10),
            ema_period=request_data.get("ema_period", 50),
        )
    elif strategy_type == MEAN_REVERSION:
        strategy = MeanReversionStrategy(
            result,
            [stock],
            cci_period=request_data.get("cci_period", 20),
            stoch_k=request_data.get("stoch_k", 14),
            williams_period=request_data.get("williams_period", 14),
            min_agreement=request_data.get("min_agreement", 3),
        )
    elif strategy_type == VOLUME_FLOW:
        strategy = VolumeFlowStrategy(
            result,
            [stock],
            cmf_period=request_data.get("cmf_period", 20),
            mfi_period=request_data.get("mfi_period", 14),
            min_agreement=request_data.get("min_agreement", 3),
        )
    elif strategy_type == TREND_RIDER:
        strategy = TrendRiderStrategy(
            result,
            [stock],
            adx_period=request_data.get("adx_period", 14),
            adx_threshold=request_data.get("adx_threshold", 25.0),
            ema_period=request_data.get("ema_period", 50),
        )
    elif strategy_type == FIBONACCI_SWING:
        strategy = FibonacciSwingStrategy(
            result,
            [stock],
            fib_lookback=request_data.get("fib_lookback", 50),
            stoch_k=request_data.get("stoch_k", 14),
            ema_period=request_data.get("ema_period", 50),
        )
    elif strategy_type == PIVOT_INTRADAY:
        strategy = PivotIntradayStrategy(
            result,
            [stock],
            pivot_method=request_data.get("pivot_method", "standard"),
            rsi_period=request_data.get("rsi_period", 14),
            ema_period=request_data.get("ema_period", 21),
        )
    else:
        return {"message": "Invalid strategy type."}

    risk_manager = RiskManager(
        profit_target=profit_target,
        loss_threshold=loss_threshold,
        trailing_stop_pct=trailing_stop_pct if use_trailing_stop else None,
    )
    bt = GenericBacktest(
        strategy,
        result,
        initial_balance=initial_amount,
        risk_manager=risk_manager,
        use_trailing_stop=use_trailing_stop,
        trailing_stop_pct=trailing_stop_pct,
    )
    final_value, total_return, history, metrics = bt.run()

    return {
        "final_value": final_value,
        "total_return": total_return,
        "history": history,
        "metrics": metrics,
    }
