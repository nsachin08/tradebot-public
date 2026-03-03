import bisect

import pandas as pd

from api.helper.helper import fetch_stock_data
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

STRATEGY_MAP = {
    BB_WITH_VOL_OSC: BollingerBandsWithVolOsc,
    GAIN_X: GainX,
    RSI_MACD: RSIMACDStrategy,
    SUPERTREND: SuperTrendStrategy,
    ICHIMOKU: IchimokuStrategy,
    VWAP_RSI: VWAPRSIStrategy,
    MULTI_INDICATOR: MultiIndicatorConfluence,
    DONCHIAN_BREAKOUT: DonchianBreakoutStrategy,
    MEAN_REVERSION: MeanReversionStrategy,
    VOLUME_FLOW: VolumeFlowStrategy,
    TREND_RIDER: TrendRiderStrategy,
    FIBONACCI_SWING: FibonacciSwingStrategy,
    PIVOT_INTRADAY: PivotIntradayStrategy,
}


async def calc_bbwithvolosc(
    result: pd.DataFrame, stock_data_json: dict, request_data: dict
):
    """
    Process the stock data using the Bollinger Bands with Volume Oscillator strategy.
    Returns the matching signals for the specified date.
    """
    stock_name = request_data["stock_name"]
    window = request_data["window"]
    std_dev = request_data["std_dev"]
    short_period = request_data["short_period"]
    long_period = request_data["long_period"]
    volm_thresholds = request_data["volm_thresholds"]
    trade_date = request_data["trade_date"]

    strategy = BollingerBandsWithVolOsc(
        result,
        [stock_name],
        window=window,
        std_dev=std_dev,
        short_period=short_period,
        long_period=long_period,
        volm_thresholds=volm_thresholds,
    )

    signals = strategy.generate_signals()

    matching_signals = {
        "prev": {},
        "curr": {},
        "future": {},
        "stockData": stock_data_json,
    }

    def format_signal(signal):
        action, _, price = signal
        return {
            "action": action,
            "date": pd.to_datetime(signal[1][1]).date(),
            "price": price.get(stock_name, None),
        }

    index = bisect.bisect_left(
        signals, trade_date, key=lambda x: pd.to_datetime(x[1][1]).date()
    )

    if index > 0:
        matching_signals["prev"] = format_signal(signals[index - 1])

    if index < len(signals):
        signal_date = pd.to_datetime(signals[index][1][1]).date()
        print(signal_date, trade_date)
        if signal_date == trade_date:
            matching_signals["curr"] = format_signal(signals[index])
            if index + 1 < len(signals):
                matching_signals["future"] = format_signal(signals[index + 1])
        else:
            matching_signals["future"] = format_signal(signals[index])

    return matching_signals


async def calc_gainx(result: pd.DataFrame, stock_data_json: dict, request_data: dict):
    """
    Process the stock data using the GainX strategy.
    Returns the matching signals for the specified date.
    """
    gainx = request_data["gainx"]
    trade_date = request_data["trade_date"]

    strategy = GainX(result, gainx=gainx)
    signals = strategy.generate_signals()

    matching_signals = {
        "prev": {},
        "curr": {},
        "future": {},
        "stockData": stock_data_json,
    }

    def format_signal(signal):
        return {
            "action": signal["Action"],
            "date": pd.to_datetime(signal["GainBuyDate"]).date(),
            "price": signal["Price"],
        }

    index = bisect.bisect_left(
        signals, trade_date, key=lambda x: pd.to_datetime(x["GainBuyDate"]).date()
    )

    matching_signals = {"prev": {}, "curr": {}, "future": {}}

    if index > 0:
        matching_signals["prev"] = format_signal(signals[index - 1])

    if index < len(signals):
        signal_date = pd.to_datetime(signals[index]["GainBuyDate"]).date()
        if signal_date == trade_date:
            matching_signals["curr"] = format_signal(signals[index])
            if index + 1 < len(signals):
                matching_signals["future"] = format_signal(signals[index + 1])
        else:
            matching_signals["future"] = format_signal(signals[index])

    return matching_signals


async def get_strategy_status_stock(strategy_name: str, request_data: dict):
    """
    Receives a strategy name and request data,
    processes the data using the corresponding strategy.
    Returns the result (matching signals or message).
    """
    strategy_name = strategy_name.lower()

    start_date = request_data["start_date"]
    end_date = request_data["end_date"]
    stock = request_data["stock_name"]

    stock_data = await fetch_stock_data(stock, start_date, end_date)
    stock_data_json = await calculate_stock_data_json(stock_data, stock)

    if strategy_name == BB_WITH_VOL_OSC:
        matching_signals = await calc_bbwithvolosc(
            stock_data, stock_data_json, request_data
        )
    elif strategy_name == GAIN_X:
        matching_signals = await calc_gainx(stock_data, stock_data_json, request_data)
    elif strategy_name in (
        RSI_MACD, SUPERTREND, ICHIMOKU, VWAP_RSI, MULTI_INDICATOR,
        DONCHIAN_BREAKOUT, MEAN_REVERSION, VOLUME_FLOW,
        TREND_RIDER, FIBONACCI_SWING, PIVOT_INTRADAY,
    ):
        matching_signals = await calc_generic_status(
            stock_data, stock_data_json, request_data, strategy_name, stock
        )
    else:
        return {"message": "Invalid strategy name."}

    return matching_signals


async def calc_generic_status(
    result: pd.DataFrame,
    stock_data_json: dict,
    request_data: dict,
    strategy_name: str,
    stock: str,
):
    """Process new strategies and return matching signals for the specified date."""
    trade_date = request_data.get("trade_date")

    if strategy_name == RSI_MACD:
        strategy = RSIMACDStrategy(result, [stock])
    elif strategy_name == SUPERTREND:
        strategy = SuperTrendStrategy(result, [stock])
    elif strategy_name == ICHIMOKU:
        strategy = IchimokuStrategy(result, [stock])
    elif strategy_name == VWAP_RSI:
        strategy = VWAPRSIStrategy(result, [stock])
    elif strategy_name == MULTI_INDICATOR:
        strategy = MultiIndicatorConfluence(result, [stock])
    elif strategy_name == DONCHIAN_BREAKOUT:
        strategy = DonchianBreakoutStrategy(result, [stock])
    elif strategy_name == MEAN_REVERSION:
        strategy = MeanReversionStrategy(result, [stock])
    elif strategy_name == VOLUME_FLOW:
        strategy = VolumeFlowStrategy(result, [stock])
    elif strategy_name == TREND_RIDER:
        strategy = TrendRiderStrategy(result, [stock])
    elif strategy_name == FIBONACCI_SWING:
        strategy = FibonacciSwingStrategy(result, [stock])
    elif strategy_name == PIVOT_INTRADAY:
        strategy = PivotIntradayStrategy(result, [stock])
    else:
        return {"message": "Invalid strategy name."}

    signals = strategy.generate_signals()

    matching_signals = {
        "prev": {},
        "curr": {},
        "future": {},
        "stockData": stock_data_json,
    }

    def format_tuple_signal(sig):
        action, name, price = sig
        if isinstance(name, tuple):
            date_val = pd.to_datetime(name[1]).date()
        else:
            date_val = pd.to_datetime(name).date()
        return {"action": action, "date": date_val, "price": price}

    def format_dict_signal(sig):
        return {
            "action": sig.get("Action", ""),
            "date": pd.to_datetime(sig.get("Date")).date() if sig.get("Date") else None,
            "price": sig.get("Price"),
            "confidence": sig.get("Confidence", 0),
            "reasons": sig.get("Indicators") or sig.get("Reasons", []),
        }

    # Normalize and sort signals
    normalized = []
    for sig in signals:
        if isinstance(sig, dict):
            formatted = format_dict_signal(sig)
        elif isinstance(sig, (tuple, list)):
            formatted = format_tuple_signal(sig)
        else:
            continue
        if formatted.get("date"):
            normalized.append(formatted)

    normalized.sort(key=lambda x: x["date"])

    if trade_date and normalized:
        if isinstance(trade_date, str):
            trade_date = pd.to_datetime(trade_date).date()
        index = bisect.bisect_left(normalized, trade_date, key=lambda x: x["date"])

        if index > 0:
            matching_signals["prev"] = normalized[index - 1]
        if index < len(normalized):
            if normalized[index]["date"] == trade_date:
                matching_signals["curr"] = normalized[index]
                if index + 1 < len(normalized):
                    matching_signals["future"] = normalized[index + 1]
            else:
                matching_signals["future"] = normalized[index]

    return matching_signals


async def calculate_stock_data_json(stock_data, stock_name):
    if isinstance(stock_data, pd.DataFrame) and not stock_data.empty:
        stock_data = stock_data.reset_index()
        ticker = stock_data["Ticker"].iloc[0]

        if len(stock_data) < 2:
            return {}

        last_row = stock_data.iloc[-1]
        prev_row = stock_data.iloc[-2]

        last_close = float(last_row[("Close", ticker)])
        prev_close = float(prev_row[("Close", ticker)])

        percent_change = ((last_close - prev_close) / prev_close) * 100

        result = {
            "date": last_row[("Date", "")].strftime("%Y-%m-%d"),
            "stockName": stock_name,
            "close": last_close,
            "high": float(last_row[("High", ticker)]),
            "low": float(last_row[("Low", ticker)]),
            "open": float(last_row[("Open", ticker)]),
            "volume": int(last_row[("Volume", ticker)]),
            "percentChange": round(percent_change, 2),
        }

        return result

    return {}
