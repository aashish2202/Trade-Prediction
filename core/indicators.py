"""
Technical Indicators Module
Calculates various technical indicators used for trading strategies.
"""

import logging
import pandas as pd
import numpy as np
import pandas_ta as ta
from typing import Dict, Tuple, Optional

logger = logging.getLogger(__name__)


class TechnicalIndicators:
    """
    Comprehensive technical indicators calculator.
    Uses pandas-ta for efficient calculation of indicators.
    """
    
    @staticmethod
    def ema(data: pd.DataFrame, period: int = 20, column: str = 'close') -> pd.Series:
        """
        Calculate Exponential Moving Average (EMA).
        
        Args:
            data: OHLCV DataFrame
            period: EMA period
            column: Column to calculate on ('close', 'close', etc.)
            
        Returns:
            Series with EMA values
        """
        try:
            ema = ta.ema(data[column], length=period)
            return ema
        except Exception as e:
            logger.error(f"Error calculating EMA: {str(e)}")
            return pd.Series(index=data.index, dtype=float)
    
    @staticmethod
    def sma(data: pd.DataFrame, period: int = 20, column: str = 'close') -> pd.Series:
        """
        Calculate Simple Moving Average (SMA).
        
        Args:
            data: OHLCV DataFrame
            period: SMA period
            column: Column to calculate on
            
        Returns:
            Series with SMA values
        """
        try:
            sma = ta.sma(data[column], length=period)
            return sma
        except Exception as e:
            logger.error(f"Error calculating SMA: {str(e)}")
            return pd.Series(index=data.index, dtype=float)
    
    @staticmethod
    def rsi(data: pd.DataFrame, period: int = 14, column: str = 'close') -> pd.Series:
        """
        Calculate Relative Strength Index (RSI).
        
        Args:
            data: OHLCV DataFrame
            period: RSI period
            column: Column to calculate on
            
        Returns:
            Series with RSI values (0-100)
        """
        try:
            rsi = ta.rsi(data[column], length=period)
            return rsi
        except Exception as e:
            logger.error(f"Error calculating RSI: {str(e)}")
            return pd.Series(index=data.index, dtype=float)
    
    @staticmethod
    def macd(
        data: pd.DataFrame,
        fast: int = 12,
        slow: int = 26,
        signal: int = 9,
        column: str = 'close'
    ) -> Tuple[pd.Series, pd.Series, pd.Series]:
        """
        Calculate MACD (Moving Average Convergence Divergence).
        
        Args:
            data: OHLCV DataFrame
            fast: Fast EMA period
            slow: Slow EMA period
            signal: Signal line period
            column: Column to calculate on
            
        Returns:
            Tuple of (MACD line, Signal line, Histogram)
        """
        try:
            macd = ta.macd(data[column], fast=fast, slow=slow, signal=signal)
            
            # macd returns DataFrame with columns: MACD_*, MACDh_*, MACDs_*
            macd_line = macd.iloc[:, 0]
            macd_signal = macd.iloc[:, 1]
            macd_hist = macd.iloc[:, 2]
            
            return macd_line, macd_signal, macd_hist
        except Exception as e:
            logger.error(f"Error calculating MACD: {str(e)}")
            return (
                pd.Series(index=data.index, dtype=float),
                pd.Series(index=data.index, dtype=float),
                pd.Series(index=data.index, dtype=float)
            )
    
    @staticmethod
    def bollinger_bands(
        data: pd.DataFrame,
        period: int = 20,
        std_dev: float = 2.0,
        column: str = 'close'
    ) -> Tuple[pd.Series, pd.Series, pd.Series]:
        """
        Calculate Bollinger Bands.
        
        Args:
            data: OHLCV DataFrame
            period: SMA period
            std_dev: Number of standard deviations
            column: Column to calculate on
            
        Returns:
            Tuple of (Upper Band, Middle Band, Lower Band)
        """
        try:
            bb = ta.bbands(data[column], length=period, std=std_dev)
            
            # bb returns DataFrame with columns: BBL_*, BBM_*, BBU_*
            upper = bb.iloc[:, 2]
            middle = bb.iloc[:, 1]
            lower = bb.iloc[:, 0]
            
            return upper, middle, lower
        except Exception as e:
            logger.error(f"Error calculating Bollinger Bands: {str(e)}")
            return (
                pd.Series(index=data.index, dtype=float),
                pd.Series(index=data.index, dtype=float),
                pd.Series(index=data.index, dtype=float)
            )
    
    @staticmethod
    def vwap(data: pd.DataFrame) -> pd.Series:
        """
        Calculate Volume Weighted Average Price (VWAP).
        
        Args:
            data: OHLCV DataFrame
            
        Returns:
            Series with VWAP values
        """
        try:
            # VWAP = Cumsum(TP * Volume) / Cumsum(Volume)
            # TP = (High + Low + Close) / 3
            typical_price = (data['high'] + data['low'] + data['close']) / 3
            vwap = (typical_price * data['volume']).cumsum() / data['volume'].cumsum()
            return vwap
        except Exception as e:
            logger.error(f"Error calculating VWAP: {str(e)}")
            return pd.Series(index=data.index, dtype=float)
    
    @staticmethod
    def volume_sma(data: pd.DataFrame, period: int = 20) -> pd.Series:
        """
        Calculate Volume Simple Moving Average.
        
        Args:
            data: OHLCV DataFrame
            period: Period for SMA
            
        Returns:
            Series with volume SMA values
        """
        try:
            vol_sma = ta.sma(data['volume'], length=period)
            return vol_sma
        except Exception as e:
            logger.error(f"Error calculating Volume SMA: {str(e)}")
            return pd.Series(index=data.index, dtype=float)
    
    @staticmethod
    def atr(data: pd.DataFrame, period: int = 14) -> pd.Series:
        """
        Calculate Average True Range (ATR) for volatility measurement.
        
        Args:
            data: OHLCV DataFrame
            period: ATR period
            
        Returns:
            Series with ATR values
        """
        try:
            atr = ta.atr(high=data['high'], low=data['low'], close=data['close'], length=period)
            return atr
        except Exception as e:
            logger.error(f"Error calculating ATR: {str(e)}")
            return pd.Series(index=data.index, dtype=float)
    
    @staticmethod
    def calculate_all_indicators(data: pd.DataFrame, symbol: str = "UNKNOWN") -> Dict[str, pd.Series]:
        """
        Calculate all technical indicators at once for comprehensive analysis.
        
        Args:
            data: OHLCV DataFrame
            symbol: Stock symbol for logging
            
        Returns:
            Dictionary with all indicator names and their Series
        """
        try:
            logger.info(f"Calculating all indicators for {symbol}")
            
            indicators = {
                # Moving Averages
                'ema_20': TechnicalIndicators.ema(data, 20),
                'ema_50': TechnicalIndicators.ema(data, 50),
                'ema_200': TechnicalIndicators.ema(data, 200),
                'sma_20': TechnicalIndicators.sma(data, 20),
                'sma_50': TechnicalIndicators.sma(data, 50),
                'sma_200': TechnicalIndicators.sma(data, 200),
                
                # Momentum Indicators
                'rsi_14': TechnicalIndicators.rsi(data, 14),
                
                # Volatility
                'atr_14': TechnicalIndicators.atr(data, 14),
                
                # Volume
                'volume_sma_20': TechnicalIndicators.volume_sma(data, 20),
                'vwap': TechnicalIndicators.vwap(data),
            }
            
            # MACD
            macd_line, macd_signal, macd_hist = TechnicalIndicators.macd(data)
            indicators['macd_line'] = macd_line
            indicators['macd_signal'] = macd_signal
            indicators['macd_hist'] = macd_hist
            
            # Bollinger Bands
            bb_upper, bb_middle, bb_lower = TechnicalIndicators.bollinger_bands(data)
            indicators['bb_upper'] = bb_upper
            indicators['bb_middle'] = bb_middle
            indicators['bb_lower'] = bb_lower
            
            logger.info(f"All indicators calculated successfully for {symbol}")
            return indicators
            
        except Exception as e:
            logger.error(f"Error calculating all indicators for {symbol}: {str(e)}")
            return {}
    
    @staticmethod
    def add_indicators_to_dataframe(data: pd.DataFrame, symbol: str = "UNKNOWN") -> pd.DataFrame:
        """
        Add all calculated indicators as columns to the DataFrame.
        
        Args:
            data: OHLCV DataFrame (will be modified)
            symbol: Stock symbol for logging
            
        Returns:
            DataFrame with added indicator columns
        """
        try:
            indicators = TechnicalIndicators.calculate_all_indicators(data, symbol)
            
            for indicator_name, indicator_series in indicators.items():
                data[indicator_name] = indicator_series
            
            logger.info(f"Added {len(indicators)} indicators to dataframe for {symbol}")
            return data
            
        except Exception as e:
            logger.error(f"Error adding indicators to dataframe for {symbol}: {str(e)}")
            return data
