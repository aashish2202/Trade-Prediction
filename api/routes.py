"""
API Routes Module
FastAPI endpoints for the trading engine.
"""

import logging
from typing import List, Dict, Optional
from datetime import datetime
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import text
import json

from config import DataConfig, StrategyConfig
from core.data_fetcher import DataFetcher
from core.indicators import TechnicalIndicators
from core.strategies import EMAcrossoverStrategy, RSIVolumeBreakoutStrategy, VWAPIntradayStrategy
from core.ranking_engine import RankingEngine
from backtest.backtest_runner import BacktestRunner
from db.database import DatabaseManager
from db.models import BacktestResult, TradingSignal, StockRanking

logger = logging.getLogger(__name__)

# Pydantic models
class SignalResponse(BaseModel):
    symbol: str
    signal_type: str
    confidence: float
    entry_price: float
    timestamp: str
    indicators: Dict

class RankedStockResponse(BaseModel):
    symbol: str
    overall_score: float
    trend_strength: float
    momentum: float
    volume_surge: float
    risk_score: float

class BacktestResponse(BaseModel):
    symbol: str
    strategy_name: str
    total_return_pct: float
    cagr: float
    sharpe_ratio: float
    max_drawdown_pct: float
    total_trades: int
    win_rate: float
    winning_trades: int
    losing_trades: int

class HealthResponse(BaseModel):
    status: str
    app_name: str
    version: str
    database: str
    timestamp: str

# Create router
router = APIRouter()

# Initialize components
data_fetcher = DataFetcher(lookback_days=365)
ranking_engine = RankingEngine()
backtest_runner = BacktestRunner()


@router.get("/health", response_model=HealthResponse)
async def health_check():
    """
    Health check endpoint.
    Verifies API and database connectivity.
    """
    try:
        # Test database connection
        db_status = "OK"
        try:
            with DatabaseManager.get_session() as session:
                session.execute(text("SELECT 1"))
        except Exception as e:
            logger.error(f"Database health check failed: {str(e)}")
            db_status = "ERROR"
        
        return HealthResponse(
            status="HEALTHY" if db_status == "OK" else "DEGRADED",
            app_name="Trading Engine",
            version="1.0.0",
            database=db_status,
            timestamp=datetime.now().isoformat()
        )
    except Exception as e:
        logger.error(f"Health check failed: {str(e)}")
        raise HTTPException(status_code=500, detail="Health check failed")


@router.get("/signals/{symbol}", response_model=SignalResponse)
async def get_signals(symbol: str, strategy: str = Query("ema_crossover")):
    """
    Get trading signals for a specific symbol.
    
    Args:
        symbol: Stock symbol (e.g., AAPL, RELIANCE.NS)
        strategy: Strategy to use (ema_crossover, rsi_volume, vwap_intraday)
        
    Returns:
        Trading signal with confidence and indicators
    """
    try:
        logger.info(f"Fetching signals for {symbol} using {strategy}")
        
        # Fetch data
        data = data_fetcher.fetch_data(symbol)
        if data is None or data.empty:
            raise HTTPException(status_code=404, detail=f"No data available for {symbol}")
        
        # Validate data
        if not data_fetcher.validate_data(data, symbol):
            raise HTTPException(status_code=400, detail=f"Invalid data for {symbol}")
        
        # Add indicators
        data = TechnicalIndicators.add_indicators_to_dataframe(data, symbol)
        
        # Get strategy and signal
        if strategy == "ema_crossover":
            strat = EMAcrossoverStrategy(symbol, StrategyConfig.EMA_CROSSOVER)
        elif strategy == "rsi_volume":
            strat = RSIVolumeBreakoutStrategy(symbol, StrategyConfig.RSI_VOLUME_BREAKOUT)
        elif strategy == "vwap_intraday":
            strat = VWAPIntradayStrategy(symbol, StrategyConfig.VWAP_INTRADAY)
        else:
            raise HTTPException(status_code=400, detail=f"Unknown strategy: {strategy}")
        
        signal = strat.generate_signal(data)
        if signal is None:
            raise HTTPException(status_code=204, detail="No signal generated")
        
        return SignalResponse(
            symbol=signal.symbol,
            signal_type=signal.signal_type.name,
            confidence=signal.confidence,
            entry_price=signal.entry_price,
            timestamp=signal.timestamp.isoformat(),
            indicators=signal.indicators_snapshot
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting signals for {symbol}: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error processing signal: {str(e)}")


@router.get("/ranked-stocks")
async def get_ranked_stocks(
    count: int = Query(10, ge=1, le=100),
    min_score: float = Query(0.0, ge=0.0, le=1.0),
    stock_list: Optional[str] = Query(None)  # comma-separated list
):
    """
    Get top ranked stocks based on multiple criteria.
    
    Args:
        count: Number of stocks to return (default 10, max 100)
        min_score: Minimum overall score to include (0-1)
        stock_list: Comma-separated list of symbols to rank (uses default if None)
        
    Returns:
        List of ranked stocks
    """
    try:
        logger.info(f"Fetching ranked stocks (count={count}, min_score={min_score})")
        
        # Get symbols to analyze
        if stock_list:
            symbols = [s.strip().upper() for s in stock_list.split(',')]
        else:
            symbols = DataConfig.NIFTY_50_STOCKS[:20]  # Default to first 20
        
        # Fetch data for all symbols
        stocks_data = data_fetcher.fetch_multiple(symbols)
        
        if not stocks_data:
            raise HTTPException(status_code=204, detail="No data available for any symbols")
        
        # Add indicators
        for symbol, data in stocks_data.items():
            stocks_data[symbol] = TechnicalIndicators.add_indicators_to_dataframe(data, symbol)
        
        # Rank stocks
        rankings = ranking_engine.rank_stocks(stocks_data)
        
        # Filter by min_score and limit to count
        filtered = [r for r in rankings if r.overall_score >= min_score][:count]
        
        return [RankedStockResponse(
            symbol=r.symbol,
            overall_score=r.overall_score,
            trend_strength=r.trend_strength_score,
            momentum=r.momentum_score,
            volume_surge=r.volume_surge_score,
            risk_score=r.risk_score
        ) for r in filtered]
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error ranking stocks: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error rating stocks: {str(e)}")


@router.post("/backtest/{symbol}")
async def run_backtest(
    symbol: str,
    strategy: str = Query("ema_crossover"),
    days: int = Query(365, ge=30, le=3650)
):
    """
    Run backtest for a specific symbol and strategy.
    
    Args:
        symbol: Stock symbol
        strategy: Strategy name (ema_crossover, rsi_volume, vwap_intraday)
        days: Number of days to backtest (30-3650)
        
    Returns:
        Backtest results with performance metrics
    """
    try:
        logger.info(f"Running backtest for {symbol} using {strategy} ({days} days)")
        
        # Run backtest
        result = backtest_runner.run_backtest(
            symbol=symbol,
            strategy_name=strategy,
            start_date=None,  # Use DataFetcher's default
            end_date=None
        )
        
        if result.get('status') == 'FAILED':
            raise HTTPException(status_code=400, detail=result.get('error', 'Backtest failed'))
        
        return BacktestResponse(
            symbol=result['symbol'],
            strategy_name=result['strategy_name'],
            total_return_pct=result['total_return_pct'],
            cagr=result['cagr'],
            sharpe_ratio=result['sharpe_ratio'],
            max_drawdown_pct=result['max_drawdown_pct'],
            total_trades=result['total_trades'],
            win_rate=result['win_rate'],
            winning_trades=result['winning_trades'],
            losing_trades=result['losing_trades']
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error running backtest for {symbol}: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Backtest error: {str(e)}")


@router.get("/backtest-results/{symbol}")
async def get_backtest_results(
    symbol: str,
    limit: int = Query(10, ge=1, le=100)
):
    """
    Get recent backtest results for a symbol.
    
    Args:
        symbol: Stock symbol
        limit: Number of results to return
        
    Returns:
        List of backtest results
    """
    try:
        logger.info(f"Fetching backtest results for {symbol}")
        
        with DatabaseManager.get_session() as session:
            results = session.query(BacktestResult)\
                .filter(BacktestResult.symbol == symbol)\
                .order_by(BacktestResult.created_at.desc())\
                .limit(limit)\
                .all()
            
            if not results:
                raise HTTPException(status_code=404, detail=f"No backtest results for {symbol}")
            
            return [r.to_dict() for r in results]
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching backtest results for {symbol}: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error fetching results: {str(e)}")


@router.get("/indicators/{symbol}")
async def get_indicators(symbol: str):
    """
    Get current technical indicators for a symbol.
    
    Args:
        symbol: Stock symbol
        
    Returns:
        Dictionary of all technical indicators
    """
    try:
        logger.info(f"Fetching indicators for {symbol}")
        
        # Fetch data
        data = data_fetcher.fetch_data(symbol)
        if data is None or data.empty:
            raise HTTPException(status_code=404, detail=f"No data available for {symbol}")
        
        # Add indicators
        data = TechnicalIndicators.add_indicators_to_dataframe(data, symbol)
        
        # Get latest values
        latest = data.iloc[-1]
        
        indicators = {
            'symbol': symbol,
            'timestamp': data.index[-1].isoformat(),
            'close': float(latest['close']),
            'ema_20': float(latest.get('ema_20', 0)),
            'ema_50': float(latest.get('ema_50', 0)),
            'ema_200': float(latest.get('ema_200', 0)),
            'sma_20': float(latest.get('sma_20', 0)),
            'rsi_14': float(latest.get('rsi_14', 0)),
            'macd': {
                'line': float(latest.get('macd_line', 0)),
                'signal': float(latest.get('macd_signal', 0)),
                'histogram': float(latest.get('macd_hist', 0))
            },
            'bollinger_bands': {
                'upper': float(latest.get('bb_upper', 0)),
                'middle': float(latest.get('bb_middle', 0)),
                'lower': float(latest.get('bb_lower', 0))
            },
            'atr_14': float(latest.get('atr_14', 0)),
            'vwap': float(latest.get('vwap', 0)),
            'volume_sma_20': float(latest.get('volume_sma_20', 0)),
            'volume': float(latest['volume'])
        }
        
        return indicators
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching indicators for {symbol}: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error fetching indicators: {str(e)}")


@router.get("/available-symbols")
async def get_available_symbols(market: str = Query("nifty50")):
    """
    Get available symbols for analysis.
    
    Args:
        market: Market to get symbols for (nifty50, sensex, us)
        
    Returns:
        List of available symbols
    """
    try:
        if market.lower() == "nifty50":
            symbols = DataConfig.NIFTY_50_STOCKS
        elif market.lower() == "sensex":
            symbols = DataConfig.SENSEX_STOCKS
        elif market.lower() == "us":
            symbols = DataConfig.US_STOCKS
        else:
            raise HTTPException(status_code=400, detail=f"Unknown market: {market}")
        
        return {"market": market, "symbols": symbols, "count": len(symbols)}
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting symbols for {market}: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error fetching symbols: {str(e)}")
