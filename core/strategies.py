"""
Trading Strategies Module
Implements multiple trading strategies using technical indicators.
Uses OOP to allow flexible strategy composition.
"""

import logging
from abc import ABC, abstractmethod
from enum import Enum
from typing import Dict, Tuple, Optional
import pandas as pd
from core.indicators import TechnicalIndicators

logger = logging.getLogger(__name__)


class SignalType(Enum):
    """Enum for trading signals."""
    BUY = 1
    SELL = -1
    HOLD = 0


class TradeSignal:
    """Represents a trading signal."""
    
    def __init__(
        self,
        symbol: str,
        signal_type: SignalType,
        timestamp: pd.Timestamp,
        entry_price: float,
        confidence: float = 0.5,
        indicators_snapshot: Optional[Dict] = None
    ):
        """
        Initialize a trade signal.
        
        Args:
            symbol: Stock symbol
            signal_type: Type of signal (BUY, SELL, HOLD)
            timestamp: When the signal was generated
            entry_price: Price at signal generation
            confidence: Confidence level (0-1)
            indicators_snapshot: Dictionary of indicator values at signal time
        """
        self.symbol = symbol
        self.signal_type = signal_type
        self.timestamp = timestamp
        self.entry_price = entry_price
        self.confidence = max(0, min(1, confidence))  # Clamp between 0 and 1
        self.indicators_snapshot = indicators_snapshot or {}
    
    def __repr__(self) -> str:
        return f"Signal({self.symbol}, {self.signal_type.name}, {self.entry_price:.2f}, conf={self.confidence:.2f})"


class BaseStrategy(ABC):
    """
    Abstract base class for all trading strategies.
    Enforces implementation of key methods.
    """
    
    def __init__(self, symbol: str, config: Dict = None):
        """
        Initialize base strategy.
        
        Args:
            symbol: Stock symbol to trade
            config: Strategy configuration dictionary
        """
        self.symbol = symbol
        self.config = config or {}
        logger.info(f"Initialized {self.__class__.__name__} for {symbol}")
    
    @abstractmethod
    def generate_signal(self, data: pd.DataFrame) -> Optional[TradeSignal]:
        """
        Generate trading signal based on the strategy.
        
        Args:
            data: OHLCV DataFrame with indicators
            
        Returns:
            TradeSignal or None
        """
        pass
    
    @abstractmethod
    def validate(self) -> bool:
        """Validate strategy configuration."""
        pass


class EMAcrossoverStrategy(BaseStrategy):
    """
    EMA Crossover Strategy (Trend Following).
    
    Logic:
    - BUY: When EMA20 crosses above EMA50, and EMA50 > EMA200 (uptrend)
    - SELL: When EMA20 crosses below EMA50 (trend loss)
    """
    
    def __init__(self, symbol: str, config: Dict = None):
        super().__init__(symbol, config)
        
        # Strategy parameters
        self.fast_ema = self.config.get('fast_ema', 20)
        self.slow_ema = self.config.get('slow_ema', 50)
        self.long_ema = self.config.get('long_ema', 200)
        self.min_volume_sma_ratio = self.config.get('min_volume_sma_ratio', 1.0)
    
    def validate(self) -> bool:
        """Validate EMA configuration."""
        if not (self.fast_ema < self.slow_ema < self.long_ema):
            logger.error("Invalid EMA periods: fast < slow < long required")
            return False
        return True
    
    def generate_signal(self, data: pd.DataFrame) -> Optional[TradeSignal]:
        """
        Generate BUY/SELL signal based on EMA crossover.
        
        Args:
            data: OHLCV DataFrame with indicators
            
        Returns:
            TradeSignal or None
        """
        if len(data) < 2 or data.empty:
            return None
        
        try:
            # Get latest values
            latest = data.iloc[-1]
            previous = data.iloc[-2]
            
            # Check if indicators exist, calculate if not
            if 'ema_20' not in data.columns:
                data = TechnicalIndicators.add_indicators_to_dataframe(data, self.symbol)
                latest = data.iloc[-1]
                previous = data.iloc[-2]
            
            # Get EMA values
            ema_fast = latest.get('ema_20')
            ema_slow = latest.get('ema_50')
            ema_long = latest.get('ema_200')
            ema_fast_prev = previous.get('ema_20')
            ema_slow_prev = previous.get('ema_50')
            
            # Check for NaN
            if pd.isna([ema_fast, ema_slow, ema_long, ema_fast_prev, ema_slow_prev]).any():
                return None
            
            # Get volume data
            volume = latest['volume']
            volume_sma = latest.get('volume_sma_20')
            if pd.isna(volume_sma):
                volume_sma = data['volume'].tail(20).mean()
            
            volume_ratio = volume / volume_sma if volume_sma > 0 else 0
            
            # BUY Signal: EMA crossover with volume confirmation
            if (ema_fast_prev <= ema_slow_prev and ema_fast > ema_slow and
                ema_slow > ema_long and volume_ratio >= self.min_volume_sma_ratio):
                
                confidence = min(0.95, 0.6 + (volume_ratio - 1.0) * 0.1)  # Max 95%
                
                return TradeSignal(
                    symbol=self.symbol,
                    signal_type=SignalType.BUY,
                    timestamp=data.index[-1],
                    entry_price=float(latest['close']),
                    confidence=confidence,
                    indicators_snapshot={
                        'ema_20': float(ema_fast),
                        'ema_50': float(ema_slow),
                        'ema_200': float(ema_long),
                        'volume_ratio': volume_ratio
                    }
                )
            
            # SELL Signal: EMA crossover with trend loss
            elif ema_fast_prev >= ema_slow_prev and ema_fast < ema_slow:
                
                confidence = 0.7
                
                return TradeSignal(
                    symbol=self.symbol,
                    signal_type=SignalType.SELL,
                    timestamp=data.index[-1],
                    entry_price=float(latest['close']),
                    confidence=confidence,
                    indicators_snapshot={
                        'ema_20': float(ema_fast),
                        'ema_50': float(ema_slow),
                        'ema_200': float(ema_long)
                    }
                )
            
            return None
            
        except Exception as e:
            logger.error(f"Error in EMA crossover strategy for {self.symbol}: {str(e)}")
            return None


class RSIVolumeBreakoutStrategy(BaseStrategy):
    """
    RSI + Volume Breakout Strategy.
    
    Logic:
    - BUY: RSI oversold + Price breakout + Volume surge
    - SELL: RSI overbought or breakout reversal
    """
    
    def __init__(self, symbol: str, config: Dict = None):
        super().__init__(symbol, config)
        
        # Strategy parameters
        self.rsi_period = self.config.get('rsi_period', 14)
        self.rsi_oversold = self.config.get('rsi_oversold', 30)
        self.rsi_overbought = self.config.get('rsi_overbought', 70)
        self.volume_multiplier = self.config.get('volume_multiplier', 1.5)
        self.price_breakout_percent = self.config.get('price_breakout_percent', 2.0)
    
    def validate(self) -> bool:
        """Validate RSI configuration."""
        if not (0 < self.rsi_oversold < self.rsi_overbought < 100):
            logger.error("Invalid RSI thresholds")
            return False
        if self.volume_multiplier <= 1.0:
            logger.error("Volume multiplier must be > 1.0")
            return False
        return True
    
    def generate_signal(self, data: pd.DataFrame) -> Optional[TradeSignal]:
        """
        Generate BUY/SELL signal based on RSI and volume breakout.
        
        Args:
            data: OHLCV DataFrame with indicators
            
        Returns:
            TradeSignal or None
        """
        if len(data) < 21 or data.empty:
            return None
        
        try:
            latest = data.iloc[-1]
            previous = data.iloc[-2]
            
            # Calculate indicators if not present
            if 'rsi_14' not in data.columns:
                data = TechnicalIndicators.add_indicators_to_dataframe(data, self.symbol)
                latest = data.iloc[-1]
                previous = data.iloc[-2]
            
            # Get RSI
            rsi = latest.get('rsi_14')
            rsi_prev = previous.get('rsi_14')
            
            if pd.isna([rsi, rsi_prev]).any():
                return None
            
            # Get volume data
            current_price = latest['close']
            previous_price = previous['close']
            volume = latest['volume']
            volume_sma = latest.get('volume_sma_20', data['volume'].tail(20).mean())
            
            price_change_pct = ((current_price - previous_price) / previous_price * 100) if previous_price > 0 else 0
            volume_ratio = volume / volume_sma if volume_sma > 0 else 0
            
            # BUY Signal: RSI oversold + Price breakup + Volume
            if (rsi < self.rsi_oversold and rsi_prev >= rsi and 
                price_change_pct > self.price_breakout_percent and
                volume_ratio >= self.volume_multiplier):
                
                confidence = min(0.9, 0.5 + (volume_ratio - self.volume_multiplier) * 0.1)
                
                return TradeSignal(
                    symbol=self.symbol,
                    signal_type=SignalType.BUY,
                    timestamp=data.index[-1],
                    entry_price=float(current_price),
                    confidence=confidence,
                    indicators_snapshot={
                        'rsi': float(rsi),
                        'price_change_pct': price_change_pct,
                        'volume_ratio': volume_ratio
                    }
                )
            
            # SELL Signal: RSI overbought
            elif rsi > self.rsi_overbought and rsi_prev <= rsi:
                
                return TradeSignal(
                    symbol=self.symbol,
                    signal_type=SignalType.SELL,
                    timestamp=data.index[-1],
                    entry_price=float(current_price),
                    confidence=0.65,
                    indicators_snapshot={'rsi': float(rsi)}
                )
            
            return None
            
        except Exception as e:
            logger.error(f"Error in RSI Volume Breakout strategy for {self.symbol}: {str(e)}")
            return None


class VWAPIntradayStrategy(BaseStrategy):
    """
    VWAP Intraday Strategy.
    
    Logic:
    - BUY: Price bounces off VWAP with volume surge
    - SELL: Price breaks below VWAP significantly
    
    Note: Most effective for 1-hour or shorter timeframes
    """
    
    def __init__(self, symbol: str, config: Dict = None):
        super().__init__(symbol, config)
        
        # Strategy parameters
        self.deviation_percent = self.config.get('deviation_percent', 1.0)
        self.min_volume_sma_ratio = self.config.get('min_volume_sma_ratio', 1.2)
    
    def validate(self) -> bool:
        """Validate VWAP configuration."""
        if self.deviation_percent <= 0:
            logger.error("Deviation percent must be > 0")
            return False
        return True
    
    def generate_signal(self, data: pd.DataFrame) -> Optional[TradeSignal]:
        """
        Generate BUY/SELL signal based on VWAP.
        
        Args:
            data: OHLCV DataFrame with indicators
            
        Returns:
            TradeSignal or None
        """
        if len(data) < 21 or data.empty:
            return None
        
        try:
            latest = data.iloc[-1]
            previous = data.iloc[-2]
            
            # Calculate VWAP if not present
            if 'vwap' not in data.columns:
                data = TechnicalIndicators.add_indicators_to_dataframe(data, self.symbol)
                latest = data.iloc[-1]
                previous = data.iloc[-2]
            
            # Get VWAP
            vwap = latest.get('vwap')
            vwap_prev = previous.get('vwap')
            
            if pd.isna([vwap, vwap_prev]).any():
                return None
            
            # Get price and volume
            current_price = latest['close']
            previous_price = previous['close']
            volume = latest['volume']
            volume_sma = latest.get('volume_sma_20', data['volume'].tail(20).mean())
            
            volume_ratio = volume / volume_sma if volume_sma > 0 else 0
            
            # Calculate deviation
            vwap_deviation_pct = ((current_price - vwap) / vwap * 100) if vwap > 0 else 0
            
            # BUY Signal: Price below VWAP, bounces up + Volume
            if (previous_price < vwap_prev and current_price >= vwap and
                vwap_deviation_pct <= self.deviation_percent and
                volume_ratio >= self.min_volume_sma_ratio):
                
                confidence = min(0.85, 0.6 + (volume_ratio - self.min_volume_sma_ratio) * 0.1)
                
                return TradeSignal(
                    symbol=self.symbol,
                    signal_type=SignalType.BUY,
                    timestamp=data.index[-1],
                    entry_price=float(current_price),
                    confidence=confidence,
                    indicators_snapshot={
                        'vwap': float(vwap),
                        'vwap_deviation_pct': vwap_deviation_pct,
                        'volume_ratio': volume_ratio
                    }
                )
            
            # SELL Signal: Price breaks below VWAP significantly
            elif (vwap_prev > 0 and vwap_deviation_pct < -self.deviation_percent):
                
                return TradeSignal(
                    symbol=self.symbol,
                    signal_type=SignalType.SELL,
                    timestamp=data.index[-1],
                    entry_price=float(current_price),
                    confidence=0.65,
                    indicators_snapshot={
                        'vwap': float(vwap),
                        'vwap_deviation_pct': vwap_deviation_pct
                    }
                )
            
            return None
            
        except Exception as e:
            logger.error(f"Error in VWAP Intraday strategy for {self.symbol}: {str(e)}")
            return None
