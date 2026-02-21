# Trading Engine - Architecture & Implementation Guide

## System Architecture

### High-Level Data Flow

```
┌─────────────────────────────────────────────────────────────────┐
│                      REST API Clients                           │
│                    (HTTP Requests/JSON)                         │
└──────────────────────────┬──────────────────────────────────────┘
                           │
┌──────────────────────────▼──────────────────────────────────────┐
│                    FastAPI Application                          │
│                 (main.py + routes.py)                           │
│  ┌────────────────────────────────────────────────────────────┐ │
│  │  Endpoints:                                                │ │
│  │  - /health                (/signals/{symbol}              │ │
│  │  - /backtest/{symbol}     /ranked-stocks                  │ │
│  │  - /indicators/{symbol}   /backtest-results/{symbol}     │ │
│  └────────────────────────────────────────────────────────────┘ │
└──────────────────────────┬──────────────────────────────────────┘
                           │
                ┌──────────┴──────────┐
                │                     │
┌───────────────▼──────┐  ┌──────────▼─────────────┐
│  Analysis Pipeline   │  │  Backtest Engine      │
│                      │  │                       │
│ 1. DataFetcher       │  │ 1. DataFetcher        │
│ 2. Indicators        │  │ 2. Indicators         │
│ 3. Strategies        │  │ 3. Backtrader Engine  │
│ 4. RankingEngine     │  │ 4. Metrics Calculator │
│ 5. RiskManager       │  │ 5. Trade Logger       │
│                      │  │                       │
└───────────────┬──────┘  └──────────┬─────────────┘
                │                     │
                │    ┌────────────────┘
                │    │
┌───────────────▼────▼───────────────────────────────┐
│          Database & Storage Layer                  │
│         (SQLAlchemy + PostgreSQL)                  │
│  ┌────────────────────────────────────────────┐   │
│  │ Models:                                    │   │
│  │ - BacktestResult   - StockRanking         │   │
│  │ - TradeLog         - TradingSignal        │   │
│  │ - AnalysisLog      - StrategyPerformance  │   │
│  └────────────────────────────────────────────┘   │
└────────────────────────────────────────────────────┘
                      │
┌─────────────────────▼──────────────────────────────┐
│        External Data Sources                       │
│         (yfinance APIs)                            │
│                                                     │
│  - NIFTY 50 stocks (NSE India)                    │
│  - SENSEX stocks (BSE India)                      │
│  - US stocks (NASDAQ, NYSE)                       │
└──────────────────────────────────────────────────────┘
```

## Module Responsibilities

### 1. **config.py** - Configuration Management

- Centralized configuration from environment variables
- Configuration classes for each subsystem
- Default values for all parameters
- Environment-aware settings (dev, test, prod)

**Key Classes:**

- `DatabaseConfig` - Database connection settings
- `DataConfig` - Stock symbols and data parameters
- `TechnicalIndicatorConfig` - Indicator periods and thresholds
- `StrategyConfig` - Strategy-specific parameters
- `BacktestConfig` - Backtesting parameters
- `APIConfig` - API server settings

### 2. **core/data_fetcher.py** - Data Acquisition

- Fetches historical OHLCV data from yfinance
- Implements caching mechanism
- Data validation and quality checks
- Multi-symbol batch fetching
- Error handling and retry logic

**Key Methods:**

- `fetch_data()` - Single symbol data fetch
- `fetch_multiple()` - Batch fetch for multiple symbols
- `validate_data()` - Quality and completeness checks
- `clear_cache()` - Memory management

### 3. **core/indicators.py** - Technical Analysis

- Calculates all technical indicators
- Uses pandas-ta for efficient computation
- Vectorized operations for performance
- Handles missing data gracefully

**Indicators Implemented:**

- Moving Averages: EMA, SMA
- Momentum: RSI, MACD
- Volatility: Bollinger Bands, ATR
- Volume: Volume SMA, VWAP

**Key Methods:**

- `ema()`, `sma()`, `rsi()` - Individual indicators
- `macd()`, `bollinger_bands()`, `vwap()` - Complex indicators
- `calculate_all_indicators()` - Batch calculation

### 4. **core/strategies.py** - Trading Logic

- Abstract base class `BaseStrategy` for extensibility
- Three concrete implementations
- Signal generation with confidence scoring
- Indicator-agnostic design

**Implemented Strategies:**

#### **EMAcrossoverStrategy**

```
Entry Logic:
  - EMA20 crosses above EMA50
  - EMA50 > EMA200 (uptrend)
  - Volume > Volume SMA

Exit Logic:
  - EMA20 crosses below EMA50
```

#### **RSIVolumeBreakoutStrategy**

```
Entry Logic:
  - RSI < 30 (oversold)
  - Price breakout > 2%
  - Volume > 1.5x SMA

Exit Logic:
  - RSI > 70 (overbought)
```

#### **VWAPIntradayStrategy**

```
Entry Logic:
  - Price < VWAP (mean reverting)
  - Price bounces back to VWAP
  - Volume surge

Exit Logic:
  - Price breaks below VWAP significantly
```

### 5. **core/ranking_engine.py** - Stock Scoring

- Multi-criteria ranking system
- Weighted scoring methodology
- Component-level detail breakdown
- Extensible for new criteria

**Scoring Weights:**

- Trend Strength: 35%
- Momentum Score: 30%
- Volume Surge: 20%
- Risk Score: 15% (inverse)

**Score Calculation:**

```
Overall Score =
  (Trend × 0.35) +
  (Momentum × 0.30) +
  (Volume × 0.20) +
  ((1 - Risk) × 0.15)
```

### 6. **core/risk_manager.py** - Risk Controls

- Position sizing algorithms
- Dynamic stop loss/take profit
- Portfolio exposure management
- Position tracking and P&L calculation

**Key Features:**

- Kelly Criterion-inspired position sizing
- ATR-based stop losses
- Portfolio limits (max 30% exposure)
- Per-position limits (max 10% per trade)

### 7. **backtest/backtest_runner.py** - Backtesting Engine

- Integrates Backtrader framework
- Metric calculation and aggregation
- Trade logging
- Multi-symbol backtesting

**Calculated Metrics:**

- CAGR (Compound Annual Growth Rate)
- Sharpe Ratio (risk-adjusted returns)
- Sortino Ratio (downside risk)
- Max Drawdown (worst peak-to-trough)
- Win Rate (% profitable trades)
- Profit Factor (gross profit / gross loss)

### 8. **db/models.py** - Data Models

- SQLAlchemy ORM models
- Comprehensive data persistence
- Relationships between entities

**Tables:**

- `backtest_results` - Backtest run results
- `trade_logs` - Individual trade details
- `trading_signals` - Generated signals
- `stock_rankings` - Periodic rankings
- `strategy_performance` - Aggregate metrics
- `analysis_logs` - Audit trail

### 9. **db/database.py** - Database Management

- Connection pooling
- Session management
- Repository pattern implementation
- Transaction handling

**Key Classes:**

- `DatabaseManager` - Connection lifecycle
- `BaseRepository` - CRUD operations

### 10. **api/routes.py** - REST API

- FastAPI endpoint definitions
- Request/response schemas (Pydantic)
- Error handling
- Input validation

**Endpoints:**

- `GET /health` - Health check
- `GET /signals/{symbol}` - Get trading signals
- `POST /backtest/{symbol}` - Run backtest
- `GET /ranked-stocks` - Get ranked stocks
- `GET /indicators/{symbol}` - Get technical indicators
- `GET /available-symbols` - Available symbols
- `GET /backtest-results/{symbol}` - Historical results

### 11. **main.py** - Application Entry Point

- FastAPI app initialization
- Middleware setup (CORS, logging)
- Lifecycle management
- Server startup/shutdown

**Features:**

- CORS enabled for API access
- Request logging middleware
- Exception handling
- Database initialization

## Data Flow Examples

### Example 1: Getting a Trading Signal

```
User Request
  ↓
GET /signals/AAPL?strategy=ema_crossover
  ↓
DataFetcher.fetch_data("AAPL") [365 days]
  ↓
TechnicalIndicators.add_indicators_to_dataframe(data)
  ↓
EMAcrossoverStrategy.generate_signal(data)
  ↓
Check: EMA20 > EMA50 > EMA200
       Volume > Volume SMA
  ↓
Return: TradeSignal(
    symbol="AAPL",
    signal_type=SignalType.BUY,
    entry_price=182.50,
    confidence=0.78
)
  ↓
API returns JSON response
```

### Example 2: Running a Backtest

```
User Request
  ↓
POST /backtest/AAPL?strategy=ema_crossover
  ↓
BacktestRunner.run_backtest()
  ↓
1. Fetch 365 days historical data
2. Add all technical indicators
3. Initialize Backtrader engine
4. Define strategy candle-by-candle
5. On each bar: generate_signal()
6. Execute trades (BUY/SELL)
7. Track positions and P&L
8. Calculate performance metrics
  ↓
Extract Results:
  - Total Return: 45.32%
  - CAGR: 12.58%
  - Sharpe Ratio: 1.85
  - Max Drawdown: -8.25%
  - Win Rate: 75.0%
  - Total Trades: 12
  ↓
Return: BacktestResponse
  ↓
API returns JSON response
```

### Example 3: Ranking Stocks

```
User Request
  ↓
GET /ranked-stocks?count=10
  ↓
For each of 20 NIFTY stocks:
  1. Fetch data
  2. Add indicators
  3. Calculate trend_strength
  4. Calculate momentum_score
  5. Calculate volume_surge
  6. Calculate risk_score
  7. Compute weighted overall_score
  ↓
Sort by overall_score descending
  ↓
Return top 10 stocks
  ↓
API returns JSON response
```

## Error Handling Strategy

### Levels of Error Handling

1. **Data Layer** (data_fetcher.py)
   - Check for empty data
   - Validate OHLC relationships
   - Handle missing values

2. **Indicator Layer** (indicators.py)
   - Check for NaN values
   - Fallback for insufficient data
   - Handle division by zero

3. **Strategy Layer** (strategies.py)
   - Validate indicator values
   - Handle edge cases
   - Return None for no signal

4. **API Layer** (routes.py)
   - HTTP exception handling
   - Input validation
   - Graceful degradation

### Common Error Scenarios

| Error              | Cause                | Solution                        |
| ------------------ | -------------------- | ------------------------------- |
| No data for symbol | Invalid symbol       | Use /available-symbols          |
| ORM/SQL Error      | Database issue       | Check PostgreSQL connection     |
| NaN in indicators  | Insufficient data    | Use more historical days        |
| Port in use        | Already running      | Use different port              |
| Import errors      | Missing dependencies | pip install -r requirements.txt |

## Performance Optimization

### Caching Strategy

- Data caching in memory (DataFetcher)
- Database query optimization (indexes)
- Indicator calculation vectorization

### Scalability Considerations

- Batch processing for multiple symbols
- Connection pooling (QueuePool)
- Background job processing (APScheduler for Phase 2)
- Async API endpoints (FastAPI)

### Benchmarks (Single 365-day backtest)

- Data fetch: 50-100ms
- Indicator calculation: 10-50ms
- Signal generation: 1-5ms
- Backtest run: 2-10 seconds
- Ranking 50 stocks: 500-1000ms

## Extension Points

### Adding a New Strategy

1. Inherit from `BaseStrategy`
2. Implement `generate_signal()`
3. Add to `StrategyConfig` in config.py
4. Update API routes and BacktestRunner

### Adding a New Indicator

1. Add static method to `TechnicalIndicators`
2. Call from strategy if needed
3. Update database models if storing

### Adding a New Data Source

1. Extend `DataFetcher` class
2. Implement fetch_data() for new source
3. Handle format conversion to standard OHLCV

## Testing Strategy

### Unit Testing

- Test each strategy independently
- Verify indicator calculations
- Test risk manager logic

### Integration Testing

- End-to-end API tests
- Database persistence tests
- Strategy + backtest integration

### Backtesting Validation

- Verify against known results
- Compare with other platforms
- Check edge cases (splits, dividends)

---

**This architecture is designed for:**

- ✅ Modularity and extensibility
- ✅ Production reliability
- ✅ Easy testing and debugging
- ✅ Scalability to live trading
- ✅ Clear separation of concerns
