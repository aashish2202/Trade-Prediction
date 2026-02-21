"""
Risk Management Module
Manages position sizing, stop losses, take profits, and portfolio risk controls.
"""

import logging
from typing import Dict, Optional, Tuple
import pandas as pd
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass
class Position:
    """Represents a trading position."""
    symbol: str
    entry_price: float
    quantity: int
    entry_date: pd.Timestamp
    stop_loss: float
    take_profit: float
    position_size_pct: float
    
    @property
    def notional_value(self) -> float:
        """Calculate notional value of position."""
        return self.entry_price * self.quantity
    
    def __repr__(self) -> str:
        return f"Position({self.symbol}, qty={self.quantity}, entry={self.entry_price:.2f}, SL={self.stop_loss:.2f}, TP={self.take_profit:.2f})"


class RiskManager:
    """
    Manages trading risks including position sizing, stop losses, and exposure limits.
    """
    
    def __init__(
        self,
        account_size: float = 100000,
        max_position_size_pct: float = 0.1,
        max_portfolio_exposure_pct: float = 0.3,
        stop_loss_pct: float = 2.0,
        take_profit_pct: float = 5.0,
        atr_multiplier_sl: float = 2.0,
        atr_multiplier_tp: float = 3.0
    ):
        """
        Initialize RiskManager.
        
        Args:
            account_size: Total account size in currency
            max_position_size_pct: Maximum size per position (e.g., 0.1 = 10%)
            max_portfolio_exposure_pct: Maximum total exposure (e.g., 0.3 = 30%)
            stop_loss_pct: Default stop loss as percentage (e.g., 2.0 = 2%)
            take_profit_pct: Default take profit as percentage (e.g., 5.0 = 5%)
            atr_multiplier_sl: Use ATR * this for dynamic stop loss
            atr_multiplier_tp: Use ATR * this for dynamic take profit
        """
        self.account_size = account_size
        self.max_position_size_pct = max_position_size_pct
        self.max_portfolio_exposure_pct = max_portfolio_exposure_pct
        self.stop_loss_pct = stop_loss_pct
        self.take_profit_pct = take_profit_pct
        self.atr_multiplier_sl = atr_multiplier_sl
        self.atr_multiplier_tp = atr_multiplier_tp
        
        self.positions: Dict[str, Position] = {}
        
        logger.info(
            f"RiskManager initialized - Account: {account_size}, "
            f"MaxPosSize: {max_position_size_pct:.2%}, "
            f"MaxExposure: {max_portfolio_exposure_pct:.2%}"
        )
    
    def calculate_position_size(
        self,
        entry_price: float,
        stop_loss: float,
        signal_confidence: float = 0.5
    ) -> Tuple[int, float]:
        """
        Calculate position size based on risk per trade and stop loss level.
        
        Uses Kelly Criterion inspired approach but with adjustments.
        
        Args:
            entry_price: Entry price
            stop_loss: Stop loss price
            signal_confidence: Confidence level (0-1) of the signal
            
        Returns:
            Tuple of (quantity, notional_value)
        """
        try:
            # Calculate risk per trade (% of account)
            risk_per_trade_pct = 0.01  # 1% risk per trade base
            risk_per_trade_pct *= signal_confidence  # Adjust by confidence
            
            # Maximum position size
            max_position_value = self.account_size * self.max_position_size_pct
            
            # Risk amount in currency
            risk_amount = self.account_size * risk_per_trade_pct
            
            # Calculate stop loss percentage
            if entry_price <= stop_loss:
                logger.warning(f"Stop loss {stop_loss} >= entry price {entry_price}")
                return 0, 0.0
            
            stop_loss_pct = abs((stop_loss - entry_price) / entry_price)
            
            # Position size based on risk amount and stop loss
            position_size = risk_amount / (entry_price * stop_loss_pct)
            
            # Check against maximum position size
            notional_value = position_size * entry_price
            if notional_value > max_position_value:
                position_size = max_position_value / entry_price
            
            # Check portfolio exposure
            current_exposure = sum(p.notional_value for p in self.positions.values())
            max_exposure = self.account_size * self.max_portfolio_exposure_pct
            
            if current_exposure + notional_value > max_exposure:
                logger.warning(
                    f"Position would exceed max exposure. "
                    f"Current: {current_exposure:.0f}, New: {notional_value:.0f}, Max: {max_exposure:.0f}"
                )
                position_size = max(0, (max_exposure - current_exposure) / entry_price)
            
            quantity = int(position_size)
            notional_value = quantity * entry_price
            
            logger.debug(
                f"Position size calculated: qty={quantity}, "
                f"notional={notional_value:.0f}, risk={risk_amount:.0f}"
            )
            
            return quantity, notional_value
            
        except Exception as e:
            logger.error(f"Error calculating position size: {str(e)}")
            return 0, 0.0
    
    def calculate_stops(
        self,
        entry_price: float,
        atr: Optional[float] = None,
        use_atr: bool = True
    ) -> Tuple[float, float]:
        """
        Calculate stop loss and take profit levels.
        
        Args:
            entry_price: Entry price
            atr: Average True Range (optional)
            use_atr: Whether to use ATR for dynamic calculation
            
        Returns:
            Tuple of (stop_loss, take_profit)
        """
        try:
            if use_atr and atr is not None and atr > 0:
                # Dynamic stops based on ATR
                stop_loss = entry_price - (atr * self.atr_multiplier_sl)
                take_profit = entry_price + (atr * self.atr_multiplier_tp)
            else:
                # Fixed percentage stops
                stop_loss = entry_price * (1 - self.stop_loss_pct / 100)
                take_profit = entry_price * (1 + self.take_profit_pct / 100)
            
            return stop_loss, take_profit
            
        except Exception as e:
            logger.error(f"Error calculating stops: {str(e)}")
            return entry_price * 0.98, entry_price * 1.05
    
    def add_position(
        self,
        symbol: str,
        entry_price: float,
        quantity: int,
        stop_loss: float,
        take_profit: float,
        entry_date: pd.Timestamp
    ) -> bool:
        """
        Add a new position to the portfolio.
        
        Args:
            symbol: Stock symbol
            entry_price: Entry price
            quantity: Number of shares
            stop_loss: Stop loss price
            take_profit: Take profit price
            entry_date: Entry timestamp
            
        Returns:
            True if position added successfully, False otherwise
        """
        try:
            if quantity <= 0:
                logger.warning(f"Invalid quantity for {symbol}: {quantity}")
                return False
            
            notional_value = entry_price * quantity
            position = Position(
                symbol=symbol,
                entry_price=entry_price,
                quantity=quantity,
                entry_date=entry_date,
                stop_loss=stop_loss,
                take_profit=take_profit,
                position_size_pct=notional_value / self.account_size
            )
            
            self.positions[symbol] = position
            logger.info(f"Position added: {position}")
            return True
            
        except Exception as e:
            logger.error(f"Error adding position for {symbol}: {str(e)}")
            return False
    
    def close_position(self, symbol: str, exit_price: float) -> Optional[Dict]:
        """
        Close a position and return P&L details.
        
        Args:
            symbol: Stock symbol
            exit_price: Exit price
            
        Returns:
            Dictionary with trade results or None if position doesn't exist
        """
        try:
            if symbol not in self.positions:
                logger.warning(f"Position not found for {symbol}")
                return None
            
            position = self.positions[symbol]
            
            # Calculate P&L
            entry_value = position.entry_price * position.quantity
            exit_value = exit_price * position.quantity
            pnl = exit_value - entry_value
            pnl_pct = (pnl / entry_value * 100) if entry_value > 0 else 0
            
            result = {
                'symbol': symbol,
                'entry_price': position.entry_price,
                'exit_price': exit_price,
                'quantity': position.quantity,
                'entry_value': entry_value,
                'exit_value': exit_value,
                'pnl': pnl,
                'pnl_pct': pnl_pct,
                'hold_days': (pd.Timestamp.now() - position.entry_date).days
            }
            
            # Remove from positions
            del self.positions[symbol]
            
            logger.info(
                f"Position closed: {symbol}, PnL: {pnl:.2f} ({pnl_pct:.2f}%)"
            )
            
            return result
            
        except Exception as e:
            logger.error(f"Error closing position for {symbol}: {str(e)}")
            return None
    
    def check_position_status(
        self,
        symbol: str,
        current_price: float
    ) -> Optional[Dict]:
        """
        Check if a position has hit stop loss or take profit.
        
        Args:
            symbol: Stock symbol
            current_price: Current price
            
        Returns:
            Dictionary with status or None
        """
        try:
            if symbol not in self.positions:
                return None
            
            position = self.positions[symbol]
            
            status = {
                'symbol': symbol,
                'entry_price': position.entry_price,
                'current_price': current_price,
                'stop_loss': position.stop_loss,
                'take_profit': position.take_profit,
                'status': 'OPEN',
                'unrealized_pnl': (current_price - position.entry_price) * position.quantity,
                'unrealized_pnl_pct': (current_price - position.entry_price) / position.entry_price * 100
            }
            
            # Check for stop loss
            if current_price <= position.stop_loss:
                status['status'] = 'STOP_LOSS_HIT'
                logger.info(f"Stop loss hit for {symbol} at {current_price}")
            
            # Check for take profit
            elif current_price >= position.take_profit:
                status['status'] = 'TAKE_PROFIT_HIT'
                logger.info(f"Take profit hit for {symbol} at {current_price}")
            
            return status
            
        except Exception as e:
            logger.error(f"Error checking position status for {symbol}: {str(e)}")
            return None
    
    def get_portfolio_metrics(self) -> Dict:
        """
        Get overall portfolio metrics.
        
        Returns:
            Dictionary with portfolio statistics
        """
        try:
            total_exposure = sum(p.notional_value for p in self.positions.values())
            exposure_pct = (total_exposure / self.account_size * 100) if self.account_size > 0 else 0
            
            num_positions = len(self.positions)
            
            metrics = {
                'account_size': self.account_size,
                'total_exposure': total_exposure,
                'exposure_pct': round(exposure_pct, 2),
                'num_positions': num_positions,
                'max_exposure_pct': self.max_portfolio_exposure_pct * 100,
                'max_position_size_pct': self.max_position_size_pct * 100,
                'positions': {s: p.to_dict() for s, p in self.positions.items()} if num_positions > 0 else {}
            }
            
            return metrics
            
        except Exception as e:
            logger.error(f"Error calculating portfolio metrics: {str(e)}")
            return {}
    
    def position_to_dict(self, position: Position) -> Dict:
        """Convert Position object to dictionary."""
        return {
            'symbol': position.symbol,
            'entry_price': position.entry_price,
            'quantity': position.quantity,
            'entry_date': str(position.entry_date),
            'stop_loss': position.stop_loss,
            'take_profit': position.take_profit,
            'notional_value': position.notional_value,
            'position_size_pct': position.position_size_pct
        }
