"""
Data Fetcher Module
Handles fetching historical OHLCV data from yfinance and caching it.
"""

import logging
from typing import Dict, Optional
from datetime import datetime, timedelta
import pandas as pd
import yfinance as yf

logger = logging.getLogger(__name__)


class DataFetcher:
    """
    Fetches and caches historical market data for stocks.
    Supports multiple data sources and intervals.
    """
    
    def __init__(self, lookback_days: int = 365, cache_enabled: bool = True):
        """
        Initialize DataFetcher.
        
        Args:
            lookback_days: Number of days of historical data to fetch
            cache_enabled: Whether to cache fetched data in memory
        """
        self.lookback_days = lookback_days
        self.cache_enabled = cache_enabled
        self._data_cache: Dict[str, pd.DataFrame] = {}
        logger.info(f"DataFetcher initialized with {lookback_days} days lookback")
    
    def fetch_data(
        self,
        symbol: str,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        interval: str = "1d"
    ) -> Optional[pd.DataFrame]:
        """
        Fetch historical OHLCV data for a stock.
        
        Args:
            symbol: Stock symbol (e.g., "AAPL", "RELIANCE.NS")
            start_date: Start date (default: lookback_days ago)
            end_date: End date (default: today)
            interval: Data interval (1d, 1h, 5m, etc.)
            
        Returns:
            DataFrame with OHLCV data or None if fetch fails
        """
        # Set default dates
        if end_date is None:
            end_date = datetime.now()
        
        if start_date is None:
            start_date = end_date - timedelta(days=self.lookback_days)
        
        # Check cache first
        cache_key = f"{symbol}_{interval}_{start_date.date()}_{end_date.date()}"
        if self.cache_enabled and cache_key in self._data_cache:
            logger.debug(f"Cache hit for {symbol}")
            return self._data_cache[cache_key]
        
        try:
            logger.info(f"Fetching data for {symbol} from {start_date.date()} to {end_date.date()}")
            
            # Download data using yfinance
            data = yf.download(
                symbol,
                start=start_date,
                end=end_date,
                interval=interval,
                progress=False
            )
            
            if data.empty:
                logger.warning(f"No data fetched for {symbol}")
                return None
            
            # Handle multi-level columns (yfinance returns MultiIndex with (Price, Ticker))
            if isinstance(data.columns, pd.MultiIndex):
                # yfinance returns MultiIndex like (Price, Ticker) - extract symbol column
                # The second level contains the ticker names
                if symbol in data.columns.get_level_values(1):
                    # Extract just this symbol's data
                    data = data.loc[:, data.columns.get_level_values(1) == symbol]
                    # Drop the ticker level and reset column names
                    data.columns = data.columns.get_level_values(0)
                else:
                    logger.warning(f"Symbol {symbol} not found in yfinance data")
                    return None
            
            # Ensure consistent column naming (now safe to call on regular Index)
            data.columns = data.columns.str.lower()
            
            # Sort by date ascending
            data = data.sort_index()
            
            # Add volume validation
            if 'volume' not in data.columns:
                logger.warning(f"Volume column missing for {symbol}, adding zeros")
                data['volume'] = 0
            
            # Cache the data
            if self.cache_enabled:
                self._data_cache[cache_key] = data
            
            logger.info(f"Successfully fetched {len(data)} candles for {symbol}")
            return data
            
        except Exception as e:
            logger.error(f"Error fetching data for {symbol}: {str(e)}")
            return None
    
    def fetch_multiple(
        self,
        symbols: list,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        interval: str = "1d"
    ) -> Dict[str, pd.DataFrame]:
        """
        Fetch data for multiple symbols.
        
        Args:
            symbols: List of stock symbols
            start_date: Start date
            end_date: End date
            interval: Data interval
            
        Returns:
            Dictionary with symbol as key and DataFrame as value
        """
        data_dict = {}
        
        for symbol in symbols:
            data = self.fetch_data(symbol, start_date, end_date, interval)
            if data is not None:
                data_dict[symbol] = data
            else:
                logger.warning(f"Failed to fetch data for {symbol}")
        
        return data_dict
    
    def validate_data(self, data: pd.DataFrame, symbol: str = "UNKNOWN") -> bool:
        """
        Validate fetched data for quality and completeness.
        
        Args:
            data: DataFrame to validate
            symbol: Symbol for logging
            
        Returns:
            True if data is valid, False otherwise
        """
        if data is None or data.empty:
            logger.warning(f"Data validation failed for {symbol}: empty dataframe")
            return False
        
        required_columns = ['open', 'high', 'low', 'close', 'volume']
        missing_columns = [col for col in required_columns if col not in data.columns]
        
        if missing_columns:
            logger.warning(f"Missing columns for {symbol}: {missing_columns}")
            return False
        
        # Check for NaN values
        if data[required_columns].isnull().any().any():
            logger.warning(f"NaN values found in data for {symbol}")
            # Forward fill then backward fill to handle NaN
            data = data.fillna(method='ffill').fillna(method='bfill')
        
        # Check for zero or negative prices
        if (data[['open', 'high', 'low', 'close']] <= 0).any().any():
            logger.warning(f"Invalid price data (zero/negative) for {symbol}")
            return False
        
        # Check high >= low
        if (data['high'] < data['low']).any():
            logger.warning(f"Invalid OHLC data for {symbol}: high < low")
            return False
        
        logger.info(f"Data validation passed for {symbol}")
        return True
    
    def clear_cache(self, symbol: Optional[str] = None):
        """
        Clear cached data.
        
        Args:
            symbol: If provided, clears only that symbol's cache. 
                   If None, clears entire cache.
        """
        if symbol is None:
            self._data_cache.clear()
            logger.info("Entire data cache cleared")
        else:
            keys_to_remove = [k for k in self._data_cache.keys() if k.startswith(symbol)]
            for key in keys_to_remove:
                del self._data_cache[key]
            logger.info(f"Cache cleared for {symbol}")
    
    def get_cache_info(self) -> Dict[str, int]:
        """
        Get information about cached data.
        
        Returns:
            Dictionary with cache statistics
        """
        return {
            "cached_items": len(self._data_cache),
            "cache_size_mb": sum(df.memory_usage(deep=True).sum() 
                               for df in self._data_cache.values()) / 1024 / 1024
        }
