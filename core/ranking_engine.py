"""
Ranking Engine Module
Ranks stocks based on multiple criteria: trend strength, momentum, volume surge, and risk.
"""

import logging
from typing import Dict, List, Tuple, Optional
import pandas as pd
import numpy as np
from core.indicators import TechnicalIndicators

logger = logging.getLogger(__name__)


class StockRankingScore:
    """Represents a stock's overall ranking score and components."""
    
    def __init__(self, symbol: str):
        self.symbol = symbol
        self.trend_strength_score = 0.0  # 0-1
        self.momentum_score = 0.0  # 0-1
        self.volume_surge_score = 0.0  # 0-1
        self.risk_score = 0.0  # 0-1 (lower is better)
        self.overall_score = 0.0  # 0-1
        self.components = {}
    
    def __repr__(self) -> str:
        return f"StockRank({self.symbol}, score={self.overall_score:.3f})"
    
    def __lt__(self, other):
        return self.overall_score < other.overall_score
    
    def __gt__(self, other):
        return self.overall_score > other.overall_score
    
    def to_dict(self) -> Dict:
        """Convert to dictionary for JSON serialization."""
        return {
            'symbol': self.symbol,
            'overall_score': round(self.overall_score, 4),
            'trend_strength': round(self.trend_strength_score, 4),
            'momentum': round(self.momentum_score, 4),
            'volume_surge': round(self.volume_surge_score, 4),
            'risk_score': round(self.risk_score, 4),
            'components': self.components
        }


class RankingEngine:
    """
    Ranks stocks based on multiple technical criteria.
    Uses weighted scoring system for comprehensive ranking.
    """
    
    def __init__(
        self,
        trend_weight: float = 0.35,
        momentum_weight: float = 0.30,
        volume_weight: float = 0.20,
        risk_weight: float = 0.15
    ):
        """
        Initialize RankingEngine with weights.
        
        Args:
            trend_weight: Weight for trend strength (default 0.35)
            momentum_weight: Weight for momentum (default 0.30)
            volume_weight: Weight for volume surge (default 0.20)
            risk_weight: Weight for risk/volatility (default 0.15)
        """
        # Validate weights sum to 1.0
        total_weight = trend_weight + momentum_weight + volume_weight + risk_weight
        if not (0.99 <= total_weight <= 1.01):
            logger.warning(f"Weights don't sum to 1.0: {total_weight}. Normalizing...")
            total_weight = total_weight if total_weight > 0 else 1.0
            trend_weight /= total_weight
            momentum_weight /= total_weight
            volume_weight /= total_weight
            risk_weight /= total_weight
        
        self.trend_weight = trend_weight
        self.momentum_weight = momentum_weight
        self.volume_weight = volume_weight
        self.risk_weight = risk_weight
        
        logger.info(
            f"RankingEngine initialized with weights - "
            f"Trend: {trend_weight:.2%}, Momentum: {momentum_weight:.2%}, "
            f"Volume: {volume_weight:.2%}, Risk: {risk_weight:.2%}"
        )
    
    def calculate_trend_strength(self, data: pd.DataFrame) -> Tuple[float, Dict]:
        """
        Calculate trend strength score (0-1).
        
        Based on EMA alignment and price position relative to EMAs.
        
        Args:
            data: OHLCV DataFrame with indicators
            
        Returns:
            Tuple of (score, components dict)
        """
        try:
            components = {}
            
            if data.empty or len(data) < 200:
                return 0.0, components
            
            # Ensure indicators exist
            if 'ema_20' not in data.columns:
                data = TechnicalIndicators.add_indicators_to_dataframe(data)
            
            current_price = data.iloc[-1]['close']
            ema_20 = data.iloc[-1].get('ema_20')
            ema_50 = data.iloc[-1].get('ema_50')
            ema_200 = data.iloc[-1].get('ema_200')
            
            if pd.isna([current_price, ema_20, ema_50, ema_200]).any():
                return 0.0, components
            
            # Check EMA alignment (uptrend: 20 > 50 > 200)
            ema_alignment = 0.0
            if ema_20 > ema_50 > ema_200:
                ema_alignment = 1.0  # Perfect uptrend
            elif ema_20 > ema_50:
                ema_alignment = 0.5  # Partial uptrend
            elif ema_50 > ema_200:
                ema_alignment = 0.3  # Weak uptrend
            
            # Check price position (price above EMAs is bullish)
            if ema_200 > 0:
                price_position_pct = ((current_price - ema_200) / ema_200) * 100
                # Normalize: 0% = 0 score, 5% = 1.0 score
                price_position_score = min(1.0, max(0.0, price_position_pct / 5.0))
            else:
                price_position_score = 0.0
            
            # Calculate final trend strength
            trend_strength = (ema_alignment * 0.6 + price_position_score * 0.4)
            
            components = {
                'ema_alignment': round(ema_alignment, 3),
                'price_position_score': round(price_position_score, 3),
                'price_position_pct': round(price_position_pct, 2) if ema_200 > 0 else 0
            }
            
            return trend_strength, components
            
        except Exception as e:
            logger.error(f"Error calculating trend strength: {str(e)}")
            return 0.0, {}
    
    def calculate_momentum_score(self, data: pd.DataFrame) -> Tuple[float, Dict]:
        """
        Calculate momentum score (0-1).
        
        Based on RSI and MACD signals.
        
        Args:
            data: OHLCV DataFrame with indicators
            
        Returns:
            Tuple of (score, components dict)
        """
        try:
            components = {}
            
            if data.empty or len(data) < 30:
                return 0.0, components
            
            # Ensure indicators exist
            if 'rsi_14' not in data.columns:
                data = TechnicalIndicators.add_indicators_to_dataframe(data)
            
            rsi = data.iloc[-1].get('rsi_14')
            macd_hist = data.iloc[-1].get('macd_hist')
            
            if pd.isna([rsi, macd_hist]).any():
                return 0.0, components
            
            # RSI Score: 50-70 is good momentum (0.6 score), 70+ is strong (0.9)
            if rsi >= 70:
                rsi_score = 0.9
            elif rsi >= 60:
                rsi_score = 0.8
            elif rsi >= 50:
                rsi_score = 0.6
            elif rsi >= 40:
                rsi_score = 0.3
            else:
                rsi_score = 0.1
            
            # MACD Score: positive and increasing
            macd_score = 0.0
            if macd_hist > 0:
                # Positive MACD histogram
                if len(data) >= 2 and data.iloc[-2].get('macd_hist', 0) < macd_hist:
                    macd_score = 0.8  # Increasing
                else:
                    macd_score = 0.5  # Positive but not increasing
            elif len(data) >= 2 and data.iloc[-2].get('macd_hist', 0) > 0:
                macd_score = 0.2  # Just turned negative
            
            # Final momentum score
            momentum = (rsi_score * 0.6 + macd_score * 0.4)
            
            components = {
                'rsi_score': round(rsi_score, 3),
                'rsi_value': round(rsi, 2),
                'macd_score': round(macd_score, 3),
                'macd_histogram': round(macd_hist, 6)
            }
            
            return momentum, components
            
        except Exception as e:
            logger.error(f"Error calculating momentum score: {str(e)}")
            return 0.0, {}
    
    def calculate_volume_surge(self, data: pd.DataFrame) -> Tuple[float, Dict]:
        """
        Calculate volume surge score (0-1).
        
        Based on current volume vs average volume.
        
        Args:
            data: OHLCV DataFrame with indicators
            
        Returns:
            Tuple of (score, components dict)
        """
        try:
            components = {}
            
            if data.empty or len(data) < 20:
                return 0.0, components
            
            current_volume = data.iloc[-1]['volume']
            volume_sma = data['volume'].tail(20).mean()
            
            if volume_sma <= 0 or current_volume <= 0:
                return 0.0, components
            
            volume_ratio = current_volume / volume_sma
            
            # Scoring: 1.0x = 0 score, 2.0x = 1.0 score, >2.0x = max 1.0
            volume_surge_score = min(1.0, max(0.0, (volume_ratio - 1.0) / 1.0))
            
            components = {
                'volume_ratio': round(volume_ratio, 3),
                'current_volume': int(current_volume),
                'volume_sma_20': round(volume_sma, 0)
            }
            
            return volume_surge_score, components
            
        except Exception as e:
            logger.error(f"Error calculating volume surge: {str(e)}")
            return 0.0, {}
    
    def calculate_risk_score(self, data: pd.DataFrame) -> Tuple[float, Dict]:
        """
        Calculate risk score (0-1, where lower is better = lower volatility).
        
        Based on ATR volatility measure.
        
        Args:
            data: OHLCV DataFrame with indicators
            
        Returns:
            Tuple of (score, components dict) - Lower score = Lower risk = Better
        """
        try:
            components = {}
            
            if data.empty or len(data) < 14:
                return 0.5, components  # Neutral risk
            
            # Ensure indicators exist
            if 'atr_14' not in data.columns:
                data = TechnicalIndicators.add_indicators_to_dataframe(data)
            
            atr = data.iloc[-1].get('atr_14')
            close = data.iloc[-1]['close']
            
            if pd.isna([atr, close]).any() or close <= 0:
                return 0.5, components
            
            # Volatility as percentage
            volatility_pct = (atr / close) * 100
            
            # Risk scoring: 1% = low risk (0.2), 5% = moderate (0.5), 10%+ = high (1.0)
            if volatility_pct <= 1.0:
                risk_score = 0.2
            elif volatility_pct <= 2.5:
                risk_score = 0.4
            elif volatility_pct <= 5.0:
                risk_score = 0.6
            elif volatility_pct <= 7.5:
                risk_score = 0.8
            else:
                risk_score = 1.0
            
            components = {
                'volatility_pct': round(volatility_pct, 2),
                'atr': round(atr, 4),
                'risk_level': 'Low' if risk_score < 0.4 else 'Medium' if risk_score < 0.7 else 'High'
            }
            
            return risk_score, components
            
        except Exception as e:
            logger.error(f"Error calculating risk score: {str(e)}")
            return 0.5, {}
    
    def rank_stock(self, data: pd.DataFrame, symbol: str) -> StockRankingScore:
        """
        Calculate overall ranking score for a stock.
        
        Args:
            data: OHLCV DataFrame with indicators
            symbol: Stock symbol
            
        Returns:
            StockRankingScore object
        """
        ranking = StockRankingScore(symbol)
        
        try:
            # Calculate component scores
            trend_score, trend_components = self.calculate_trend_strength(data)
            momentum_score, momentum_components = self.calculate_momentum_score(data)
            volume_score, volume_components = self.calculate_volume_surge(data)
            risk_score, risk_components = self.calculate_risk_score(data)
            
            # Store component scores
            ranking.trend_strength_score = trend_score
            ranking.momentum_score = momentum_score
            ranking.volume_surge_score = volume_score
            ranking.risk_score = risk_score  # Lower is better
            
            # Calculate overall weighted score
            # Note: Subtract risk_score (inverse weighting - lower risk is better)
            ranking.overall_score = (
                trend_score * self.trend_weight +
                momentum_score * self.momentum_weight +
                volume_score * self.volume_weight +
                (1 - risk_score) * self.risk_weight  # Invert risk score
            )
            
            # Store components for detailed analysis
            ranking.components = {
                'trend': trend_components,
                'momentum': momentum_components,
                'volume': volume_components,
                'risk': risk_components
            }
            
            logger.debug(f"Ranked {symbol}: Overall={ranking.overall_score:.3f}")
            
        except Exception as e:
            logger.error(f"Error ranking stock {symbol}: {str(e)}")
        
        return ranking
    
    def rank_stocks(self, stocks_data: Dict[str, pd.DataFrame]) -> List[StockRankingScore]:
        """
        Rank multiple stocks.
        
        Args:
            stocks_data: Dictionary with symbol as key and DataFrame as value
            
        Returns:
            List of StockRankingScore objects sorted by overall_score (descending)
        """
        rankings = []
        
        for symbol, data in stocks_data.items():
            if data is None or data.empty:
                logger.warning(f"Skipping {symbol}: No data")
                continue
            
            ranking = self.rank_stock(data, symbol)
            rankings.append(ranking)
        
        # Sort by overall_score descending
        rankings.sort(reverse=True)
        
        logger.info(f"Ranked {len(rankings)} stocks")
        return rankings
    
    def get_top_stocks(
        self,
        stocks_data: Dict[str, pd.DataFrame],
        top_n: int = 10
    ) -> List[StockRankingScore]:
        """
        Get top ranked stocks.
        
        Args:
            stocks_data: Dictionary with symbol as key and DataFrame as value
            top_n: Number of top stocks to return
            
        Returns:
            List of top StockRankingScore objects
        """
        rankings = self.rank_stocks(stocks_data)
        return rankings[:top_n]
