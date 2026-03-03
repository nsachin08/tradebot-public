import datetime
import hashlib
import os
import time
from concurrent.futures import ThreadPoolExecutor
from typing import Dict,List,Optional,Union

import pandas as pd
import yfinance as yf

from utils.queueLogger import logger

class DataCache:
    """ Thread safe in-memory cache for storing stock data. """
    
    def __init__(self, ttl_seconds: int = 300):
        self.cache: Dict[str, tuple] = {}
        self._ttl = ttl_seconds

    def _make_key(self,ticker:str,start:str , end:str,columns:str) -> str:
        raw = f"{ticker}|{start}|{end}|{columns}"
        return hashlib.md5(raw.encode()).hexdigest()

    def get(self,ticker:str,start:str , end:str,columns:str) -> Optional[pd.DataFrame]:
        key = self._make_key(ticker,start,end,columns)
        if key in self.cache:
            data, ts = self.cache[key]
            if time.time() - ts < self._ttl:
                logger.info(f"Cache hit for {ticker}")
                return data.copy()
            else:
                logger.info(f"Cache expired for {ticker}")
                del self.cache[key]
        return None
    
    def set(self,ticket:str, start:str , end:str, columns: str , data: pd.DataFrame):
        key = self._make_key(ticket,start,end,columns)
        self.cache[key] = (data.copy(), time.time())
        logger.info(f"Data cached for {ticket}")

    def clear(self):
        self.cache.clear()
        logger.info("Cache cleared")
    
    @property
    def size(self) -> int:
        return len(self.cache)

#Global cache instance
_data_cache = DataCache(ttl_seconds=300)  # Cache entries expire after 5 minutes           

class StockDataFetcher:
    """Fetches stock data for a given ticker with caching and batch support ."""

    def __init__(self, start_date, end_date):
        self.start_date = start_date
        self.end_date = end_date

    def fetch_data(self, ticker, columns="Close"):
        """Fetch stock data for a single ticker and specified columns."""
        col_key = str(columns) 
        cached = _data_cache.get(ticker, str(self.start_date), str(self.end_date), col_key)
        if cached is not None:
            return cached
        logger.info(f"Fetching data for {ticker} for columns: {columns}")
        try:
            data = yf.download(ticker, start=self.start_date, end=self.end_date,progress=False, threads=False)
            if data.empty:
                logger.warning(f"No data found for {ticker}")
                return pd.DataFrame()  # Return empty DataFrame if no data
            
            if isinstance(columns, list) and "All" not in columns:
                available_cols = [c for c in columns if c in data.columns]
                data = data[available_cols] if available_cols else data 
            elif isinstance(columns, str) and columns not in ("All", "all"):
                if columns in data.columns:
                    data = data[[columns]]
            
            _data_cache.set(ticker, str(self.start_date), str(self.end_date), col_key, data)
            return data
        except Exception as e:
            logger.error(f"Error fetching data for {ticker}: {e}")
            return pd.DataFrame()  # Return empty DataFrame on error
    
    def fetch_batch(self, tickers: List[str], columns="Close") -> Dict[str, pd.DataFrame]:
        """ Batch download multiple tickers in a single yfinance call. """
        col_key = str(columns)
        # Check cache for all tickers first
        results = {}
        tickers_to_fetch = []
        for ticker in tickers:
            cached = _data_cache.get(ticker, str(self.start_date), str(self.end_date), col_key)
            if cached is not None:
                results[ticker] = cached
            else:
                tickers_to_fetch.append(ticker)
        
        if tickers_to_fetch:
            logger.info(f"Batch fetching {len(tickers_to_fetch)} tickers")
            try:    
                batch_data = yf.download(tickers_to_fetch, start=self.start_date, end=self.end_date, progress=False, threads=True,group_by='ticker') 
                if len(tickers_to_fetch) == 1:
                    batch_data = tickers_to_fetch[0]
                    if not batch_data.empty:
                        _data_cache.set(tickers_to_fetch[0], str(self.start_date), str(self.end_date), col_key, batch_data)
                        results[ticker] = batch_data
                else:
                    for ticker in tickers_to_fetch:
                        try:
                            ticker_data = batch_data[ticker].dropna(how='all')  # Drop rows where all values are NaN
                            if not ticker_data.empty:
                                _data_cache.set(ticker, str(self.start_date), str(self.end_date), col_key, ticker_data)
                                results[ticker] = ticker_data
                        except (KeyError, Exception) as e: 
                            logger.warning(f"No data found for {ticker} in batch response: {e}")
            except Exception as e:
                logger.error(f"Error during batch fetch: {e}")

        return results

class StockDataProcessor:
    """Processes and stores the stock data."""

    def __init__(self, stocks, start_date, end_date, columns):
        self.stocks = stocks
        self.start_date = start_date
        self.end_date = end_date
        self.columns = columns
        self.fetcher = StockDataFetcher(start_date, end_date)

    def fetch_all_stocks_data(self):
        """Fetch stock data for all tickers using parallel execution."""
        start_time = time.time()  # Record the start time

        if len(self.stocks) > 1:
            batch_results = self.fetcher.fetch_batch(self.stocks, self.columns)
            results = [batch_results.get(stock,pd.DataFrame()) for stock in self.stocks]
        else: 
            with ThreadPoolExecutor(max_workers=min(4, max(1, len(self.stocks)))) as executor:
                results = list(executor.map(
                    self.fetcher.fetch_data,
                    self.stocks,
                    [self.columns] * len(self.stocks),
                ))
        
        time_taken =  time.time() - start_time  # Calculate the time taken
        logger.info(
            f"Time taken to fetch data for {len(self.stocks)} stocks: "
            f"{time_taken: .2f} seconds"
        )

        return results

    def save_to_file(self, stock_data, file_name):
        """Save stock data to a CSV file."""
        if not os.path.exists("output"):
            os.makedirs("output")

        file_path = os.path.join("output", f"{file_name}.csv")
        stock_data.to_csv(file_path)
        logger.info(f"Data saved to {file_path}")

    def read_from_file(self, file_name):
        """Read stock data from a CSV file."""
        file_path = os.path.join("output", f"{file_name}.csv")

        if os.path.exists(file_path):
            stock_data = pd.read_csv(file_path, index_col=0, parse_dates=True)
            logger.info(f"Data loaded from {file_path}")
            return stock_data
        else:
            logger.error(f"File {file_path} does not exist.")
            return None


class ConfigurableStockData:
    """Allows flexible configurations for fetching stock data."""

    def __init__(self, stocks, start_date=None, end_date=None, columns="Close"):
        self.stocks = stocks
        self.start_date = (
            start_date
            if start_date
            else datetime.datetime.today() - datetime.timedelta(30)
        )
        self.end_date = end_date if end_date else datetime.datetime.today()
        self.end_date += datetime.timedelta(days=1)
        self.columns = columns # Columns to fetch: Open, High, Low, Close, or All
        self.processor = StockDataProcessor(
            self.stocks, self.start_date, self.end_date, self.columns
        )

    def fetch(self, file_name="stocks_data"):
        """Fetch stock data and return as combined DataFrame """
        stock_data = self.processor.fetch_all_stocks_data()
   
        valid_data = [
            (stock,data) for stock,data in zip(self.stocks, stock_data)
            if isinstance(data, pd.DataFrame) and not data.empty
        ]

        if not valid_data:
            logger.warning("No valid stock data fetched for any ticker.")
            return pd.DataFrame()  # Return empty DataFrame if no valid data
        
        stocks, data_list = zip(*valid_data)  # Unzip into separate lists

        # Combine all the results into a single DataFrame
        combined_data = pd.concat(
            data_list, keys=stocks, names=["Ticker", "Date"]
        )

        # Optionally, save data to a file (commented out)
        # self.processor.save_to_file(combined_data, file_name)

        return combined_data

    def load_saved_data(self, file_name="stocks_data"):
        """Load previously saved stock data from a file."""
        return self.processor.read_from_file(file_name)
    
def clear_cache():
    """Utility function to clear the data cache."""
    _data_cache.clear()
    logger.info("Data cache cleared.")

def get_cache_size():
    """Utility function to get the current size of the data cache."""
    size = _data_cache.size
    logger.info(f"Current cache size: {size} entries.")
    return size


if __name__ == "__main__":
    # Configuration
    stocks = [
        "AMZN"
        # Example: Adding more stocks
    ]  # You can add more stocks here, like ['AMZN', 'GOOG', 'MSFT']
    start_date = datetime.datetime(2024, 12, 1) # Example: Start from Dec 1, 2024
    end_date = datetime.datetime.today()

    # Instantiate the ConfigurableStockData class with parameters
    stock_data_bot = ConfigurableStockData(
        stocks=stocks,
        start_date=start_date,
        end_date=end_date,
        columns="All",
    )

    # Fetch the stock data
    result = stock_data_bot.fetch(file_name="nse_stocks")
    print(result)
