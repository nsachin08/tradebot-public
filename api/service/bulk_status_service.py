import asyncio
from typing import Any, Dict

import pandas as pd

from api.helper.helper import fetch_stock_data
from companies.final import companies
from strategy.bbwithvolosc import BollingerBandsWithVolOsc
from strategy.gainx import GainX
from strategy.SMAs import SMAsStrategy
from utils.queueLogger import logger


async def get_strategy_status_all_stock(strategy_name: str, request_data: dict):
    strategy_name = strategy_name.lower()
    match strategy_name:
        case "bbwithvolosc":
            return await get_bbwithvolosc_status_all_stock(request_data)
        case "gainx":
            return await get_gainx_status_all_stock(request_data)
        case "sma":
            return await get_sma_status_all_stock(request_data)

    return {"message": "not implemented"}


async def get_bbwithvolosc_status_all_stock(request_data: dict):
    start_date = request_data["start_date"]
    end_date = request_data["end_date"]
    trade_date = request_data["trade_date"].strftime("%Y-%m-%d")
    window = request_data["window"]
    std_dev = request_data["std_dev"]
    short_period = request_data["short_period"]
    long_period = request_data["long_period"]
    volm_thresholds = request_data["volm_thresholds"]

    semaphore = asyncio.Semaphore(100)

    async def process_status(stock: str) -> Dict[str, Any]:
        try:
            async with semaphore:
                logger.info(f"Processing {stock}")
                stock_data = await fetch_stock_data(stock, start_date, end_date)
                strategy = BollingerBandsWithVolOsc(
                    stock_data,
                    [stock],
                    window=window,
                    std_dev=std_dev,
                    short_period=short_period,
                    long_period=long_period,
                    volm_thresholds=volm_thresholds,
                )
                signals = strategy.generate_signals()
                for signal in signals:
                    signal_date = pd.to_datetime(signal[1][1]).date()
                    action, signal_date_str, price = signal
                    if signal_date == trade_date:
                        return {
                            "stock": stock,
                            "action": action,
                            "date": signal_date_str,
                            "price": price,
                        }
        except Exception as e:
            print(f"Error processing stock {stock}: {e}")
            pass

    tasks = [process_status(stock) for stock in companies]
    status_results = await asyncio.gather(*tasks)
    status_results = [result for result in status_results if result is not None]
    # status_results = []
    # for stock in companies:
    #     status_result = await process_status(stock)
    #     if status_result:
    #         status_results.append(status_result)
    return status_results


async def get_gainx_status_all_stock(request_data: dict):
    start_date = request_data["start_date"]
    end_date = request_data["end_date"]
    gainx = request_data["gainx"]
    trade_date = request_data["trade_date"]
    bounce = request_data["bounce"]

    semaphore = asyncio.Semaphore(100)

    async def process_status(stock: str) -> Dict[str, Any]:
        try:
            async with semaphore:
                logger.info(f"Processing {stock}")
                stock_data = await fetch_stock_data(stock, start_date, end_date)
                # print(stock_data)
                strategy = GainX(stock_data, gainx=gainx, bounce=bounce)
                signals = strategy.generate_signals()
                filtered_signals = [
                    signal
                    for signal in signals
                    if signal.get("GainBuyDate") == trade_date
                ]
                if filtered_signals:
                    return {
                        "stock": stock,
                        "action": filtered_signals[0]["Action"],
                        "gainmadedate": filtered_signals[0]["GainMadeDate"],
                        "level": filtered_signals[0]["Level"],
                        "price": filtered_signals[0]["Price"],
                        "gainbuydate": filtered_signals[0]["GainBuyDate"],
                    }
        except Exception as e:
            print(f"Error processing stock {stock}: {e}")
            pass

    tasks = [process_status(stock) for stock in companies]
    status_results = await asyncio.gather(*tasks)
    status_results = [result for result in status_results if result is not None]
    return status_results


async def get_sma_status_all_stock(request_data: dict):
    start_date = request_data["start_date"]
    end_date = request_data["end_date"]
    trade_date = request_data["trade_date"]
    periods = request_data["periods"]
    smas_line_diff_threshold = request_data["smas_line_diff_threshold"]

    semaphore = asyncio.Semaphore(100)

    async def process_status(stock: str) -> Dict[str, Any]:
        try:
            async with semaphore:
                logger.info(f"Processing {stock}")
                stock_data = await fetch_stock_data(stock, start_date, end_date)
                strategy = SMAsStrategy(
                    stock_data,
                    date=trade_date,
                    periods=periods,
                    smas_line_diff_threshold=smas_line_diff_threshold,
                )
                signals = strategy.generate_signals()
                if signals:
                    return {"stock": stock, "signals": signals}
        except Exception as e:
            print(f"Error processing stock {stock}: {e}")
            pass

    tasks = [process_status(stock) for stock in companies]
    status_results = await asyncio.gather(*tasks)
    status_results = [result for result in status_results if result is not None]

    return status_results
