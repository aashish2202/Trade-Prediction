# Quick Start Guide

## 5-Minute Setup

### Prerequisites Check

**Python Check:**

```bash
python --version  # Should be 3.11+
```

**PostgreSQL Check (choose based on your OS):**

**Windows:**

```powershell
# If PostgreSQL is installed and in PATH:
psql --version

# If not found, you need to install PostgreSQL first (see below)
```

**Linux/Mac:**

```bash
postgres --version  # or psql --version
```

### Install PostgreSQL (if not already installed)

**Windows:**

1. Download from: https://www.postgresql.org/download/windows/
2. Run the installer and follow the setup wizard
3. Remember the password you set for the `postgres` user
4. PostgreSQL will be installed, typically at `C:\Program Files\PostgreSQL\15\`
5. After installation, restart your terminal and verify: `psql --version`

**Linux (Debian/Ubuntu):**

```bash
sudo apt-get update
sudo apt-get install postgresql postgresql-contrib
```

**Mac:**

```bash
brew install postgresql
```

### 1. Install Dependencies

```bash
pip install -r requirements.txt
```

### 2. Create PostgreSQL Database

**Windows:**

```powershell
# First, verify PostgreSQL is running (Services > PostgreSQL)
# Then open PostgreSQL command line:
psql -U postgres

# In the psql prompt, run:
CREATE DATABASE trading_engine;
\q

# Or do it in one command:
psql -U postgres -c "CREATE DATABASE trading_engine;"
```

**Linux/Mac:**

```bash
createdb trading_engine -U postgres
```

### 3. Configure Environment

```bash
cp .env.example .env
```

Edit `.env` with the credentials you used during PostgreSQL installation:

```env
# Minimum required settings:
DB_HOST=localhost
DB_PORT=5432
DB_NAME=trading_engine
DB_USER=postgres
DB_PASSWORD=your_password  # The password you set during PostgreSQL install
```

**Windows Tip:** Use a text editor like VS Code to edit the `.env` file.

### 4. Initialize Database

```bash
python -c "from db.database import DatabaseManager; DatabaseManager.create_tables()"
```

### 5. Start the API

```bash
python main.py
```

### 6. Test the API

```bash
# In another terminal
curl http://127.0.0.1:8000/health
```

## Common Commands

### Get Trading Signal

```bash
curl "http://127.0.0.1:8000/signals/AAPL?strategy=ema_crossover"
```

### Run Backtest

```bash
curl -X POST "http://127.0.0.1:8000/backtest/AAPL?strategy=ema_crossover"
```

### Get Ranked Stocks

```bash
curl "http://127.0.0.1:8000/ranked-stocks?count=5"
```

### View API Documentation

```
Open in browser: http://127.0.0.1:8000/docs
```

## Troubleshooting

### Error: 'psql' is not recognized (Windows)

This means PostgreSQL isn't in your system PATH. Solutions:

**Option 1: Add PostgreSQL to PATH (Permanent)**

1. Open "Environment Variables" (search in Start menu)
2. Click "Environment Variables" button
3. Under "System variables", find "Path" and click "Edit"
4. Click "New" and add: `C:\Program Files\PostgreSQL\15\bin\`
5. Click OK, then restart PowerShell
6. Verify with: `psql --version`

**Option 2: Use Full Path (Temporary)**

```powershell
"C:\Program Files\PostgreSQL\15\bin\psql" -U postgres
```

**Option 3: Install PostgreSQL if not already installed**

- Download from: https://www.postgresql.org/download/windows/
- Run installer with default options
- Check "Add PostgreSQL bin directory to PATH" during installation
- Restart your terminal

### Error: Database connection failed

Check the .env file has correct database credentials:

```env
DB_HOST=localhost
DB_PORT=5432
DB_NAME=trading_engine
DB_USER=postgres
DB_PASSWORD=your_password
```

Verify PostgreSQL is running:

- **Windows:** Check Services (services.msc) for "postgresql-x64-XX" service
- **Linux:** `sudo systemctl status postgresql`
- **Mac:** `brew services list | grep postgres`

### Error: No module named 'pandas_ta'

```bash
pip install pandas-ta
```

### Error: Port 8000 already in use

```bash
python main.py --port 8001
```

## Next Steps

1. Read [README.md](README.md) for full documentation
2. Explore API documentation at `/docs`
3. Modify strategies in `core/strategies.py`
4. Run backtests on different symbols
5. Customize parameters in `config.py`

## Architecture Overview

```
Client Request
    ↓
FastAPI Router (routes.py)
    ↓
Strategy/Analysis Components
    ├─ DataFetcher (core/data_fetcher.py)
    ├─ TechnicalIndicators (core/indicators.py)
    ├─ Strategy Engines (core/strategies.py)
    ├─ RankingEngine (core/ranking_engine.py)
    └─ RiskManager (core/risk_manager.py)
    ↓
Backtest Engine (backtest/backtest_runner.py)
    ↓
Database Layer (db/models.py, db/database.py)
    ↓
PostgreSQL
```

## Key Files to Understand

1. **config.py** - Configuration and parameters
2. **core/strategies.py** - Trading logic
3. **backtest/backtest_runner.py** - Backtesting engine
4. **api/routes.py** - API endpoints
5. **db/models.py** - Database schema

## Performance Tips

- Use `.env.example` as template to avoid mistakes
- Keep LOOKBACK_DAYS reasonable (365 is safe)
- Run backtests on subsets before full portfolio
- Monitor logs for errors and warnings
- Use cache for frequently used symbols

## Support

If you encounter issues:

1. Check logs in `logs/trading_engine.log`
2. Review error messages in terminal
3. Verify database connection
4. Test with simpler queries first

---

**Ready to trade?** Start with the API endpoints and explore the capabilities! 🚀
