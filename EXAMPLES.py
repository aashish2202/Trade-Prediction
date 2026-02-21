"""
EXAMPLES.py - Code Examples for Trading Engine

This file demonstrates how to use each component of the trading engine.
Copy and modify these examples for your specific needs.
"""

from datetime import datetime, timedelta
import pandas as pd

from config import DataConfig, StrategyConfig, BacktestConfig
from core.data_fetcher import DataFetcher
from core.indicators import TechnicalIndicators
from core.strategies import EMAcrossoverStrategy, RSIVolumeBreakoutStrategy
from core.ranking_engine import RankingEngine
from core.risk_manager import RiskManager
from backtest.backtest_runner import BacktestRunner


# ============================================================================
# EXAMPLE 1: Fetch Historical Data
# ============================================================================

def example_fetch_data():
    """Fetch historical data for a single symbol."""
    print("\n" + "="*60)
    print("EXAMPLE 1: Fetch Historical Data")
    print("="*60)
    
    fetcher = DataFetcher(lookback_days=365)
    
    # Fetch data for a single symbol
    data = fetcher.fetch_data("AAPL")
    
    if data is not None:
        print(f"[OK] Fetched {len(data)} candles for AAPL")
        print(f"  Date range: {data.index[0].date()} to {data.index[-1].date()}")
        print(f"\n  Latest candle:")
        print(f"    Open:   ${data.iloc[-1]['open']:.2f}")
        print(f"    High:   ${data.iloc[-1]['high']:.2f}")
        print(f"    Low:    ${data.iloc[-1]['low']:.2f}")
        print(f"    Close:  ${data.iloc[-1]['close']:.2f}")
        print(f"    Volume: {int(data.iloc[-1]['volume']):,}")
    else:
        print("[FAIL] Failed to fetch data")
    
    return data


# ============================================================================
# EXAMPLE 2: Calculate Technical Indicators
# ============================================================================

def example_calculate_indicators(data):
    """Calculate all technical indicators."""
    print("\n" + "="*60)
    print("EXAMPLE 2: Calculate Technical Indicators")
    print("="*60)
    
    if data is None or data.empty:
        print("[FAIL] No data provided")
        return None
    
    # Add all indicators to dataframe
    data = TechnicalIndicators.add_indicators_to_dataframe(data, "AAPL")
    
    latest = data.iloc[-1]
    
    print("[OK] Calculated indicators for latest candle:")
    print(f"\n  Moving Averages:")
    print(f"    EMA 20:  ${latest.get('ema_20', 0):.2f}")
    print(f"    EMA 50:  ${latest.get('ema_50', 0):.2f}")
    print(f"    EMA 200: ${latest.get('ema_200', 0):.2f}")
    
    print(f"\n  Momentum Indicators:")
    print(f"    RSI 14:  {latest.get('rsi_14', 0):.2f}")
    print(f"    MACD:    {latest.get('macd_line', 0):.4f}")
    print(f"    MACD Signal: {latest.get('macd_signal', 0):.4f}")
    
    print(f"\n  Volatility:")
    print(f"    ATR 14:  ${latest.get('atr_14', 0):.2f}")
    print(f"    BB Upper: ${latest.get('bb_upper', 0):.2f}")
    print(f"    BB Lower: ${latest.get('bb_lower', 0):.2f}")
    
    print(f"\n  Volume:")
    print(f"    VWAP:    ${latest.get('vwap', 0):.2f}")
    print(f"    Vol SMA: {int(latest.get('volume_sma_20', 0)):,}")
    
    return data


# ============================================================================
# EXAMPLE 3: Generate Trading Signals
# ============================================================================

def example_generate_signals(data):
    """Generate trading signals using different strategies."""
    print("\n" + "="*60)
    print("EXAMPLE 3: Generate Trading Signals")
    print("="*60)
    
    if data is None or data.empty:
        print("[FAIL] No data provided")
        return
    
    # Strategy 1: EMA Crossover
    print("\n  Strategy 1: EMA Crossover")
    print("  -" * 30)
    
    ema_strategy = EMAcrossoverStrategy("AAPL", StrategyConfig.EMA_CROSSOVER)
    signal = ema_strategy.generate_signal(data)
    
    if signal:
        print(f"  [OK] Signal Generated!")
        print(f"    Type: {signal.signal_type.name}")
        print(f"    Entry Price: ${signal.entry_price:.2f}")
        print(f"    Confidence: {signal.confidence:.2%}")
        print(f"    EMA20: ${signal.indicators_snapshot.get('ema_20', 0):.2f}")
        print(f"    EMA50: ${signal.indicators_snapshot.get('ema_50', 0):.2f}")
    else:
        print(f"  • No signal generated (conditions not met)")
    
    # Strategy 2: RSI + Volume Breakout
    print("\n  Strategy 2: RSI + Volume Breakout")
    print("  -" * 30)
    
    rsi_strategy = RSIVolumeBreakoutStrategy("AAPL", StrategyConfig.RSI_VOLUME_BREAKOUT)
    signal = rsi_strategy.generate_signal(data)
    
    if signal:
        print(f"  [OK] Signal Generated!")
        print(f"    Type: {signal.signal_type.name}")
        print(f"    Entry Price: ${signal.entry_price:.2f}")
        print(f"    Confidence: {signal.confidence:.2%}")
        print(f"    RSI: {signal.indicators_snapshot.get('rsi', 0):.2f}")
        print(f"    Volume Ratio: {signal.indicators_snapshot.get('volume_ratio', 0):.2f}x")
    else:
        print(f"  • No signal generated (conditions not met)")


# ============================================================================
# EXAMPLE 4: Rank Multiple Stocks
# ============================================================================

def example_rank_stocks():
    """Rank multiple stocks using the ranking engine."""
    print("\n" + "="*60)
    print("EXAMPLE 4: Rank Multiple Stocks")
    print("="*60)
    
    fetcher = DataFetcher(lookback_days=365)
    
    # Fetch data for top 10 NIFTY stocks
    symbols = DataConfig.NIFTY_50_STOCKS[:10]
    print(f"\nFetching data for {len(symbols)} stocks...")
    
    stocks_data = fetcher.fetch_multiple(symbols)
    print(f"[OK] Successfully fetched {len(stocks_data)} stocks")
    
    # Add indicators to all stocks
    for symbol, data in stocks_data.items():
        stocks_data[symbol] = TechnicalIndicators.add_indicators_to_dataframe(data, symbol)
    
    # Rank stocks
    ranking_engine = RankingEngine(
        trend_weight=0.35,
        momentum_weight=0.30,
        volume_weight=0.20,
        risk_weight=0.15
    )
    
    top_stocks = ranking_engine.get_top_stocks(stocks_data, top_n=5)
    
    print(f"\n[OK] Top 5 Ranked Stocks:")
    print(f"\n{'Rank':<5} {'Symbol':<12} {'Score':<8} {'Trend':<8} {'Mom':<8} {'Vol':<8}")
    print("-" * 60)
    
    for i, stock in enumerate(top_stocks, 1):
        print(
            f"{i:<5} {stock.symbol:<12} {stock.overall_score:<8.3f} "
            f"{stock.trend_strength_score:<8.3f} {stock.momentum_score:<8.3f} "
            f"{stock.volume_surge_score:<8.3f}"
        )


# ============================================================================
# EXAMPLE 5: Risk Management & Position Sizing
# ============================================================================

def example_risk_management():
    """Demonstrate position sizing and risk management."""
    print("\n" + "="*60)
    print("EXAMPLE 5: Risk Management & Position Sizing")
    print("="*60)
    
    risk_manager = RiskManager(
        account_size=100000,
        max_position_size_pct=0.10,  # 10% max per trade
        max_portfolio_exposure_pct=0.30,  # 30% max total
        stop_loss_pct=2.0,
        take_profit_pct=5.0
    )
    
    # Calculate position size
    entry_price = 100.0
    stop_loss = 98.0  # 2% below entry
    signal_confidence = 0.8
    
    quantity, notional_value = risk_manager.calculate_position_size(
        entry_price=entry_price,
        stop_loss=stop_loss,
        signal_confidence=signal_confidence
    )
    
    print(f"\nPosition Sizing Results:")
    print(f"  Entry Price: ${entry_price:.2f}")
    print(f"  Stop Loss: ${stop_loss:.2f}")
    print(f"  Signal Confidence: {signal_confidence:.0%}")
    print(f"  Account Size: ${risk_manager.account_size:,.0f}")
    print(f"\n  -> Quantity: {quantity} shares")
    print(f"  -> Notional Value: ${notional_value:,.2f}")
    print(f"  -> Risk Amount: ${quantity * (entry_price - stop_loss):,.2f}")
    
    # Calculate dynamic stops
    atr = 2.5  # Average True Range
    sl, tp = risk_manager.calculate_stops(entry_price, atr, use_atr=True)
    
    print(f"\nDynamic Stops (ATR-based):")
    print(f"  ATR: ${atr:.2f}")
    print(f"  Stop Loss: ${sl:.2f}")
    print(f"  Take Profit: ${tp:.2f}")
    print(f"  Risk/Reward Ratio: 1:{(tp - entry_price)/(entry_price - sl):.2f}")


# ============================================================================
# EXAMPLE 6: Run Backtest
# ============================================================================

def example_backtest():
    """Run a backtest for a symbol using a specific strategy."""
    print("\n" + "="*60)
    print("EXAMPLE 6: Run Backtest")
    print("="*60)
    
    backtest_runner = BacktestRunner()
    
    print(f"\nRunning backtest for AAPL (EMA Crossover)...")
    
    result = backtest_runner.run_backtest(
        symbol="AAPL",
        strategy_name="ema_crossover",
        strategy_config=StrategyConfig.EMA_CROSSOVER,
        initial_cash=100000,
        commission=0.001  # 0.1%
    )
    
    print(f"\n[OK] Backtest Results:")
    print(f"\n  Performance:")
    print(f"    Initial Capital: ${result['initial_capital']:,.0f}")
    print(f"    Final Capital: ${result['final_capital']:,.0f}")
    print(f"    Total Return: {result['total_return_pct']:.2f}%")
    print(f"    CAGR: {result['cagr']:.2f}%")
    print(f"    Sharpe Ratio: {result['sharpe_ratio']:.2f}")
    print(f"    Max Drawdown: {result['max_drawdown_pct']:.2f}%")
    
    print(f"\n  Trade Statistics:")
    print(f"    Total Trades: {result['total_trades']}")
    print(f"    Winning Trades: {result['winning_trades']}")
    print(f"    Losing Trades: {result['losing_trades']}")
    print(f"    Win Rate: {result['win_rate']:.2f}%")
    
    if result['total_trades'] > 0:
        avg_profit = (result['final_capital'] - result['initial_capital']) / result['total_trades']
        print(f"    Avg Profit/Trade: ${avg_profit:,.2f}")


# ============================================================================
# EXAMPLE 7: Multi-Symbol Backtesting
# ============================================================================

def example_multi_symbol_backtest():
    """Run backtests for multiple symbols."""
    print("\n" + "="*60)
    print("EXAMPLE 7: Multi-Symbol Backtesting")
    print("="*60)
    
    backtest_runner = BacktestRunner()
    
    # Backtest multiple US stocks
    symbols = ["AAPL", "MSFT", "GOOGL", "AMZN"]
    
    print(f"\nBacktesting {len(symbols)} symbols with EMA Crossover strategy...")
    
    results = backtest_runner.backtest_multiple_symbols(
        symbols=symbols,
        strategy_name="ema_crossover"
    )
    
    print(f"\n[OK] Summary Results:")
    print(f"\n{'Symbol':<10} {'CAGR':<8} {'Sharpe':<8} {'Max DD':<10} {'Win%':<8} {'Trades':<8}")
    print("-" * 60)
    
    for symbol, result in results.items():
        print(
            f"{symbol:<10} {result['cagr']:<8.2f}% {result['sharpe_ratio']:<8.2f} "
            f"{result['max_drawdown_pct']:<10.2f}% {result['win_rate']:<8.2f}% {result['total_trades']:<8}"
        )


# ============================================================================
# EXAMPLE 8: Complete Workflow
# ============================================================================

def example_complete_workflow():
    """Run a complete workflow: fetch, analyze, signal, backtest."""
    print("\n" + "="*80)
    print("EXAMPLE 8: Complete Workflow")
    print("="*80)
    
    symbol = "AAPL"
    
    print(f"\n1. FETCHING DATA...")
    fetcher = DataFetcher(lookback_days=365)
    data = fetcher.fetch_data(symbol)
    if data is None:
        print(f"[FAIL] Failed to fetch data for {symbol}")
        return
    
    print(f"[OK] Fetched {len(data)} candles")
    
    print(f"\n2. CALCULATING INDICATORS...")
    data = TechnicalIndicators.add_indicators_to_dataframe(data, symbol)
    print(f"[OK] Added indicators to {len(data)} candles")
    
    print(f"\n3. GENERATING SIGNALS...")
    strategy = EMAcrossoverStrategy(symbol, StrategyConfig.EMA_CROSSOVER)
    signal = strategy.generate_signal(data)
    if signal:
        print(f"[OK] {signal.signal_type.name} signal generated (confidence: {signal.confidence:.0%})")
    else:
        print(f"• No signal currently active")
    
    print(f"\n4. CALCULATING RISK/POSITION...")
    risk_mgr = RiskManager(account_size=100000)
    latest_price = data.iloc[-1]['close']
    atr = data.iloc[-1].get('atr_14', 2.0)
    sl, tp = risk_mgr.calculate_stops(latest_price, atr, use_atr=True)
    qty, size = risk_mgr.calculate_position_size(latest_price, sl, signal.confidence if signal else 0.5)
    print(f"[OK] Position: {qty} shares @ ${latest_price:.2f}, SL=${sl:.2f}, TP=${tp:.2f}")
    
    print(f"\n5. RUNNING BACKTEST...")
    backtest_runner = BacktestRunner()
    result = backtest_runner.run_backtest(symbol, "ema_crossover")
    print(f"[OK] CAGR: {result['cagr']:.2f}%, Sharpe: {result['sharpe_ratio']:.2f}, Win Rate: {result['win_rate']:.0f}%")
    
    print(f"\n6. RANKING EVALUATION...")
    ranking_engine = RankingEngine()
    ranking = ranking_engine.rank_stock(data, symbol)
    print(f"[OK] Overall Score: {ranking.overall_score:.3f} (Trend:{ranking.trend_strength_score:.2f}, Momentum:{ranking.momentum_score:.2f}, Vol:{ranking.volume_surge_score:.2f})")
    
    print(f"\n{'='*80}")
    print(f"WORKFLOW COMPLETE! {symbol} is ready for trading analysis.")
    print(f"{'='*80}")


# ============================================================================
# RUN EXAMPLES
# ============================================================================

if __name__ == "__main__":
    print("\n" + "="*80)
    print("=" * 80)
    print("|" + " "*78 + "|")
    print("|" + "  TRADING ENGINE - USAGE EXAMPLES".center(78) + "|")
    print("|" + " "*78 + "|")
    print("=" * 80)
    print("=" * 80)
    
    # Uncomment the examples you want to run:
    
    data = example_fetch_data()
    data = example_calculate_indicators(data)
    example_generate_signals(data)
    example_rank_stocks()
    example_risk_management()
    example_backtest()
    # example_multi_symbol_backtest()  # Takes longer
    # example_complete_workflow()  # Full workflow
    
    print("\n" + "="*80)
    print("Examples completed! Check the output above for results.")
    print("="*80 + "\n")
