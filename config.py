"""
Configuration module for the trading engine.
Manages environment variables, API settings, and strategy parameters.
"""

import os
from typing import List
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()


class DatabaseConfig:
    """Database configuration settings."""
    
    DB_HOST = os.getenv("DB_HOST", "localhost")
    DB_PORT = int(os.getenv("DB_PORT", "5432"))
    DB_NAME = os.getenv("DB_NAME", "trading_engine")
    DB_USER = os.getenv("DB_USER", "postgres")
    DB_PASSWORD = os.getenv("DB_PASSWORD", "Nabhyav2017")
    
    @classmethod
    def get_connection_string(cls) -> str:
        """Generate PostgreSQL connection string."""
        return f"postgresql://{cls.DB_USER}:{cls.DB_PASSWORD}@{cls.DB_HOST}:{cls.DB_PORT}/{cls.DB_NAME}"


class DataConfig:
    """Data fetching configuration."""
    
    # Stock symbols
    NIFTY_50_STOCKS: List[str] = [
        "RELIANCE.NS", "TCS.NS", "INFOSY.NS", "HINDUNILVR.NS", "ICICIBANK.NS",
        "SBIN.NS", "BAJAJFINSV.NS", "LT.NS", "KOTAKBANK.NS", "ITC.NS",
        "HCLTECH.NS", "MARUTI.NS", "AIRTEL.NS", "DMART.NS", "WIPRO.NS",
        "POWERGRID.NS", "SUNPHARMA.NS", "NESTLEIND.NS", "ADANIPOWER.NS", "TITAN.NS",
        "ASIANPAINT.NS", "HDFCBANK.NS", "JSWSTEEL.NS", "BAJAJ-AUTO.NS", "INDIGO.NS",
        "BRITANNIA.NS", "DIVISLAB.NS", "TECHM.NS", "APOLLOHOSP.NS", "SBILIFE.NS",
        "ADANIGREEN.NS", "ONGC.NS", "COALINDIA.NS", "NTPC.NS", "TATACONSUM.NS",
        "TATASTEEL.NS", "ULTRACEMCO.NS", "BPCL.NS", "HEROMOTOCO.NS", "DRREDDY.NS",
        "PIDILITIND.NS", "CONTAINER.NS", "MANAPPURAM.NS", "CHOLAFIN.NS", "LTIM.NS",
        "AUROPHARMA.NS", "BIOCON.NS", "CDSL.NS", "AXISBANK.NS", "GRASIM.NS"
    ]
    
    SENSEX_STOCKS: List[str] = [
        "RELIANCE.BO", "TCS.BO", "INFOSY.BO", "HINDUNILVR.BO", "ICICIBANK.BO",
        "SBIN.BO", "BAJAJFINSV.BO", "LT.BO", "KOTAKBANK.BO", "ITC.BO"
    ]
    
    US_STOCKS: List[str] = [
        "AAPL", "MSFT", "GOOGL", "AMZN", "TSLA",
        "NVDA", "META", "ADBE", "NFLX", "PYPL"
    ]
    
    # Data parameters
    DATA_SOURCE = os.getenv("DATA_SOURCE", "yfinance")
    INTERVAL = os.getenv("INTERVAL", "1d")  # 1d, 1h, 5m, etc.
    LOOKBACK_DAYS = int(os.getenv("LOOKBACK_DAYS", "365"))


class TechnicalIndicatorConfig:
    """Technical indicator parameters."""
    
    # EMA periods
    EMA_SHORT = 20
    EMA_MEDIUM = 50
    EMA_LONG = 200
    
    # RSI parameters
    RSI_PERIOD = 14
    RSI_OVERBOUGHT = 70
    RSI_OVERSOLD = 30
    
    # MACD parameters
    MACD_FAST = 12
    MACD_SLOW = 26
    MACD_SIGNAL = 9
    
    # Bollinger Bands
    BB_PERIOD = 20
    BB_STD_DEV = 2
    
    # Volume analysis
    VOLUME_PERIOD = 20
    
    # VWAP parameters
    VWAP_PERIOD = 20


class StrategyConfig:
    """Strategy parameters."""
    
    # EMA Crossover Strategy
    EMA_CROSSOVER = {
        "fast_ema": 20,
        "slow_ema": 50,
        "long_ema": 200,
        "min_volume_sma_ratio": 1.0  # Volume should be >= SMA
    }
    
    # RSI + Volume Breakout Strategy
    RSI_VOLUME_BREAKOUT = {
        "rsi_period": 14,
        "rsi_oversold": 30,
        "rsi_overbought": 70,
        "volume_multiplier": 1.5,  # Volume > 1.5x average
        "price_breakout_percent": 2.0  # Price breakout > 2%
    }
    
    # VWAP Intraday Strategy
    VWAP_INTRADAY = {
        "vwap_period": 20,
        "deviation_percent": 1.0,  # Price deviation from VWAP
        "min_volume_sma_ratio": 1.2
    }


class RankingConfig:
    """Ranking engine parameters."""
    
    # Weights for ranking scores (sum should = 1.0)
    TREND_STRENGTH_WEIGHT = 0.35
    MOMENTUM_SCORE_WEIGHT = 0.30
    VOLUME_SURGE_WEIGHT = 0.20
    RISK_SCORE_WEIGHT = 0.15  # Lower risk is better
    
    # Thresholds
    MIN_TREND_STRENGTH = 0.5
    MIN_MOMENTUM_SCORE = 0.4
    MIN_VOLUME_SURGE = 1.2


class BacktestConfig:
    """Backtesting configuration."""
    
    # Backtest parameters
    INITIAL_CASH = float(os.getenv("INITIAL_CASH", "100000"))
    COMMISSION = float(os.getenv("COMMISSION", "0.001"))  # 0.1% per trade
    SLIPPAGE = float(os.getenv("SLIPPAGE", "0.001"))  # 0.1% slippage
    
    # Risk management
    MAX_POSITION_SIZE = float(os.getenv("MAX_POSITION_SIZE", "0.1"))  # 10% per trade
    STOP_LOSS_PERCENT = float(os.getenv("STOP_LOSS_PERCENT", "2.0"))  # 2% stop loss
    TAKE_PROFIT_PERCENT = float(os.getenv("TAKE_PROFIT_PERCENT", "5.0"))  # 5% take profit


class APIConfig:
    """API configuration."""
    
    HOST = os.getenv("API_HOST", "127.0.0.1")
    PORT = int(os.getenv("API_PORT", "8000"))
    DEBUG = os.getenv("DEBUG", "False").lower() == "true"
    RELOAD = os.getenv("RELOAD", "True").lower() == "true"


class AppConfig:
    """Main application configuration."""
    
    APP_NAME = "Trading Engine"
    APP_VERSION = "1.0.0"
    
    # Logging
    LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
    LOG_DIR = "logs"
    
    # Scheduler
    SCHEDULER_ENABLED = os.getenv("SCHEDULER_ENABLED", "True").lower() == "true"
    ANALYSIS_SCHEDULE_HOUR = int(os.getenv("ANALYSIS_SCHEDULE_HOUR", "15"))  # 3 PM
    ANALYSIS_SCHEDULE_MINUTE = int(os.getenv("ANALYSIS_SCHEDULE_MINUTE", "30"))  # 30 minutes
    
    # Database
    DATABASE_URL = DatabaseConfig.get_connection_string()


# Convenience access
config = {
    "database": DatabaseConfig,
    "data": DataConfig,
    "indicators": TechnicalIndicatorConfig,
    "strategy": StrategyConfig,
    "ranking": RankingConfig,
    "backtest": BacktestConfig,
    "api": APIConfig,
    "app": AppConfig,
}
