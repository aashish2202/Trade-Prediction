"""
Backtest Runner Module
Implements backtesting engine using Backtrader framework.
"""

import logging
from typing import Dict, List, Optional, Tuple
from datetime import datetime
import pandas as pd
import numpy as np
import backtrader as bt
import json

from config import BacktestConfig, StrategyConfig
from core.data_fetcher import DataFetcher
from core.indicators import TechnicalIndicators
from core.strategies import EMAcrossoverStrategy, RSIVolumeBreakoutStrategy, VWAPIntradayStrategy, SignalType
from db.models import BacktestResult, TradeLog

logger = logging.getLogger(__name__)


class BacktraderStrategy(bt.Strategy):
    """Base Backtrader strategy wrapper for backtesting."""
    
    params = (
        ('custom_strategy', None),
        ('symbol', ''),
    )
    
    def __init__(self):
        self.strategy = self.params.custom_strategy
        self.symbol = self.params.symbol
        self.entry_price = None
        self.entry_date = None
        self.trades_list = []
        
        # Add indicators for basic strategy logic
        self.ema_20 = bt.indicators.EMA(self.data, period=20)
        self.ema_50 = bt.indicators.EMA(self.data, period=50)
        self.ema_200 = bt.indicators.EMA(self.data, period=200)
        self.rsi = bt.indicators.RSI(self.data, period=14)
        
        logger.debug(f"Initialized Backtrader strategy for {self.symbol}")
    
    def next(self):
        """Called for each bar."""
        # Simple EMA crossover strategy for backtesting
        # Buy when EMA20 > EMA50 and EMA50 > EMA200
        # Sell when EMA20 < EMA50
        
        if len(self) < 200:  # Need enough data for EMA200
            return
        
        try:
            if not self.position:
                # Check buy condition
                if self.ema_20[0] > self.ema_50[0] > self.ema_200[0] and self.rsi[0] < 70:
                    size = int((self.broker.getcash() * 0.9) / self.data.close[0])
                    if size > 0:
                        self.buy(size=size)
                        self.entry_price = self.data.close[0]
                        logger.debug(f"BUY signal for {self.symbol} at {self.entry_price}")
            else:
                # Check sell condition
                if self.ema_20[0] < self.ema_50[0]:
                    self.sell(size=self.position.size)
                    logger.debug(f"SELL signal for {self.symbol}")
                    
        except Exception as e:
            logger.error(f"Error in strategy next() for {self.symbol}: {str(e)}")
    
    def notify_trade(self, trade):
        """Called when a trade is closed."""
        if trade.isclosed:
            # Calculate P&L percentage
            pnl_pct = 0
            if trade.price != 0 and trade.size != 0:
                pnl_pct = (trade.pnl / (abs(trade.price * trade.size))) * 100
            
            self.trades_list.append({
                'entry_date': None,
                'exit_date': None,
                'entry_price': trade.price,
                'exit_price': trade.price,
                'pnl': trade.pnl,
                'pnl_pct': pnl_pct,
                'size': trade.size
            })


class BacktestRunner:
    """
    Runs backtests for trading strategies using Backtrader.
    Calculates comprehensive performance metrics.
    """
    
    def __init__(self):
        self.data_fetcher = DataFetcher(lookback_days=365)
        logger.info("BacktestRunner initialized")
    
    def run_backtest(
        self,
        symbol: str,
        strategy_name: str,
        strategy_config: Dict = None,
        start_date: datetime = None,
        end_date: datetime = None,
        initial_cash: float = None,
        commission: float = None
    ) -> Dict:
        """
        Run backtest for a symbol using a specific strategy.
        
        Args:
            symbol: Stock symbol
            strategy_name: Name of strategy (ema_crossover, rsi_volume, vwap_intraday)
            strategy_config: Configuration dict for strategy
            start_date: Start date for backtest
            end_date: End date for backtest
            initial_cash: Initial capital (default from config)
            commission: Commission per trade (default from config)
            
        Returns:
            Dictionary with backtest results
        """
        try:
            initial_cash = initial_cash or BacktestConfig.INITIAL_CASH
            commission = commission or BacktestConfig.COMMISSION
            
            logger.info(f"Starting backtest for {symbol} using {strategy_name}")
            
            # Fetch data
            data = self.data_fetcher.fetch_data(symbol, start_date, end_date)
            if data is None or data.empty:
                logger.error(f"No data available for {symbol}")
                return self._create_empty_result(symbol, strategy_name)
            
            # Validate data
            if not self.data_fetcher.validate_data(data, symbol):
                logger.error(f"Data validation failed for {symbol}")
                return self._create_empty_result(symbol, strategy_name)
            
            # Add indicators to data
            data = TechnicalIndicators.add_indicators_to_dataframe(data, symbol)
            
            # Get strategy
            strategy = self._get_strategy(symbol, strategy_name, strategy_config or {})
            if strategy is None:
                return self._create_empty_result(symbol, strategy_name)
            
            # Create Backtrader cerebro
            cerebro = bt.Cerebro()
            
            # Add strategy
            cerebro.addstrategy(BacktraderStrategy, custom_strategy=strategy, symbol=symbol)
            
            # Add data
            data_feed = self._create_data_feed(data, symbol)
            cerebro.adddata(data_feed)
            
            # Set broker parameters
            cerebro.broker.setcash(initial_cash)
            cerebro.broker.setcommission(commission=commission)
            
            # Add analyzers for metrics
            cerebro.addanalyzer(bt.analyzers.Returns, _name='returns')
            cerebro.addanalyzer(bt.analyzers.SharpeRatio, _name='sharpe')
            cerebro.addanalyzer(bt.analyzers.DrawDown, _name='drawdown')
            cerebro.addanalyzer(bt.analyzers.TradeAnalyzer, _name='trades')
            
            # Run backtest
            results = cerebro.run()
            strat = results[0]
            
            # Extract metrics
            backtest_result = self._extract_results(
                symbol=symbol,
                strategy_name=strategy_name,
                cerebro=cerebro,
                strat=strat,
                start_date=data.index[0],
                end_date=data.index[-1],
                initial_cash=initial_cash,
                commission=commission,
                strategy_config=strategy_config
            )
            
            logger.info(
                f"Backtest completed for {symbol}: "
                f"CAGR={backtest_result['cagr']:.2f}%, "
                f"Sharpe={backtest_result['sharpe_ratio']:.2f}"
            )
            
            return backtest_result
            
        except Exception as e:
            logger.error(f"Error running backtest for {symbol}: {str(e)}")
            return self._create_empty_result(symbol, strategy_name)
    
    def _get_strategy(self, symbol: str, strategy_name: str, config: Dict):
        """Get strategy instance based on name."""
        try:
            if strategy_name == 'ema_crossover':
                return EMAcrossoverStrategy(symbol, config or StrategyConfig.EMA_CROSSOVER)
            elif strategy_name == 'rsi_volume':
                return RSIVolumeBreakoutStrategy(symbol, config or StrategyConfig.RSI_VOLUME_BREAKOUT)
            elif strategy_name == 'vwap_intraday':
                return VWAPIntradayStrategy(symbol, config or StrategyConfig.VWAP_INTRADAY)
            else:
                logger.error(f"Unknown strategy: {strategy_name}")
                return None
        except Exception as e:
            logger.error(f"Error creating strategy {strategy_name}: {str(e)}")
            return None
    
    def _create_data_feed(self, data: pd.DataFrame, symbol: str) -> bt.feeds.PandasData:
        """Create Backtrader data feed from DataFrame."""
        # Prepare a copy with the right column names for backtrader
        data_copy = data[['open', 'high', 'low', 'close', 'volume']].copy()
        data_copy.index = pd.to_datetime(data_copy.index)
        
        # Create Pandas data feed directly
        data_feed = bt.feeds.PandasData(
            dataname=data_copy,
            openinterest=None,  # We don't have open interest data
            fromdate=data.index[0],
            todate=data.index[-1]
        )
        
        return data_feed
    
    def _extract_results(
        self,
        symbol: str,
        strategy_name: str,
        cerebro,
        strat,
        start_date,
        end_date,
        initial_cash: float,
        commission: float,
        strategy_config: Dict
    ) -> Dict:
        """Extract and calculate metrics from backtest results."""
        try:
            final_value = cerebro.broker.getvalue()
            
            # Calculate returns
            total_return = final_value - initial_cash
            total_return_pct = (total_return / initial_cash * 100) if initial_cash > 0 else 0
            
            # Days
            days = (end_date - start_date).days
            years = days / 365.25
            
            # CAGR
            if final_value > 0 and years > 0:
                cagr = ((final_value / initial_cash) ** (1 / years) - 1) * 100
            else:
                cagr = 0
            
            # Get analyzers
            returns_analyzer = strat.analyzers.returns
            sharpe_analyzer = strat.analyzers.sharpe
            drawdown_analyzer = strat.analyzers.drawdown
            trades_analyzer = strat.analyzers.trades
            
            # Metrics
            try:
                sharpe_ratio = sharpe_analyzer.rets['sharperatio'] if sharpe_analyzer.rets and 'sharperatio' in sharpe_analyzer.rets else 0
            except (KeyError, TypeError):
                sharpe_ratio = 0
            max_drawdown = drawdown_analyzer.max.drawdown if hasattr(drawdown_analyzer, 'max') else 0
            
            # Trade analysis
            trades_data = trades_analyzer.get_analysis()
            total_trades = trades_data.get('total', {}).get('total', 0)
            winning_trades = trades_data.get('won', {}).get('total', 0)
            losing_trades = trades_data.get('lost', {}).get('total', 0)
            
            win_rate = (winning_trades / total_trades * 100) if total_trades > 0 else 0
            
            result = {
                'symbol': symbol,
                'strategy_name': strategy_name,
                'start_date': start_date,
                'end_date': end_date,
                'initial_capital': initial_cash,
                'final_capital': final_value,
                'total_return_pct': round(total_return_pct, 2),
                'cagr': round(cagr, 2),
                'sharpe_ratio': round(sharpe_ratio, 2),
                'max_drawdown_pct': round(max_drawdown * 100, 2),
                'total_trades': total_trades,
                'winning_trades': winning_trades,
                'losing_trades': losing_trades,
                'win_rate': round(win_rate, 2),
                'commission_pct': commission * 100,
                'parameters': json.dumps(strategy_config) if strategy_config else '{}'
            }
            
            return result
            
        except Exception as e:
            logger.error(f"Error extracting results: {str(e)}")
            return self._create_empty_result(symbol, strategy_name)
    
    def _create_empty_result(self, symbol: str, strategy_name: str) -> Dict:
        """Create empty/failed backtest result."""
        return {
            'symbol': symbol,
            'strategy_name': strategy_name,
            'status': 'FAILED',
            'error': 'Backtest failed',
            'initial_capital': BacktestConfig.INITIAL_CASH,
            'final_capital': BacktestConfig.INITIAL_CASH,
            'total_return_pct': 0.0,
            'cagr': 0.0,
            'sharpe_ratio': 0.0,
            'max_drawdown_pct': 0.0,
            'total_trades': 0,
            'winning_trades': 0,
            'losing_trades': 0,
            'win_rate': 0.0
        }
    
    def backtest_multiple_symbols(
        self,
        symbols: List[str],
        strategy_name: str,
        strategy_config: Dict = None
    ) -> Dict[str, Dict]:
        """
        Run backtest for multiple symbols.
        
        Args:
            symbols: List of symbols
            strategy_name: Strategy to use
            strategy_config: Strategy configuration
            
        Returns:
            Dictionary with symbol as key and backtest results as value
        """
        results = {}
        
        for symbol in symbols:
            logger.info(f"Backtesting {symbol} ({symbols.index(symbol)+1}/{len(symbols)})")
            result = self.run_backtest(symbol, strategy_name, strategy_config)
            results[symbol] = result
        
        logger.info(f"Completed backtesting {len(symbols)} symbols")
        return results
