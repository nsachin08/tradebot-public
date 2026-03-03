from datetime import datetime

import pandas as pd

from data.datafetchers import ConfigurableStockData


async def fetch_stock_data(stock: str, start_date: datetime, end_date: datetime):
    stock_data_bot = ConfigurableStockData(
        stocks=[stock],
        start_date=start_date,
        end_date=end_date,
        columns="All",
    )
    return stock_data_bot.fetch(file_name=stock)


async def convert_stock_data_json(stock_data, stock_name):
    if isinstance(stock_data, pd.DataFrame) and not stock_data.empty:
        stock_data = stock_data.reset_index()
        ticker = stock_data["Ticker"].iloc[0]
        result = [
            {
                "date": row[("Date", "")].strftime("%Y-%m-%d"),
                "stock_name": stock_name,
                "close": row[("Close", ticker)],
                "high": row[("High", ticker)],
                "low": row[("Low", ticker)],
                "open": row[("Open", ticker)],
                "volume": row[("Volume", ticker)],
            }
            for _, row in stock_data.iterrows()
        ]

        return result

    return []
