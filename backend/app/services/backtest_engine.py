"""
Event-driven backtesting engine based on Backtesting.py
"""

import asyncio
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional, Callable, Union
from dataclasses import dataclass, field
from abc import ABC, abstractmethod
from enum import Enum
import json
import structlog
from concurrent.futures import ThreadPoolExecutor
import traceback

from app.core.config import settings
from app.core.exceptions import BacktestError, ValidationError, InsufficientDataError
from app.core.logging import log_backtest_execution, get_logger
from app.models.backtest import Backtest, BacktestStatus, BacktestTrade, BacktestDailyStats
from app.models.market_data import MarketDataDaily

logger = get_logger(__name__)


class EventType(Enum):
    """Event types for the backtesting engine"""
    MARKET_OPEN = "market_open"
    MARKET_CLOSE = "market_close"
    BAR = "bar"
    TICK = "tick"
    ORDER_SUBMITTED = "order_submitted"
    ORDER_ACCEPTED = "order_accepted"
    ORDER_FILLED = "order_filled"
    ORDER_CANCELLED = "order_cancelled"
    ORDER_REJECTED = "order_rejected"
    POSITION_OPENED = "position_opened"
    POSITION_CLOSED = "position_closed"
    STRATEGY_SIGNAL = "strategy_signal"
    RISK_ALERT = "risk_alert"
    REBALANCE = "rebalance"


@dataclass
class Event:
    """Base event class"""
    event_type: EventType
    timestamp: datetime
    symbol: str = ""
    data: Dict[str, Any] = field(default_factory=dict)
    priority: int = 0  # Higher priority events are processed first

    def __lt__(self, other):
        """Compare events for priority queue"""
        if self.timestamp != other.timestamp:
            return self.timestamp < other.timestamp
        return self.priority > other.priority  # Higher priority first


@dataclass
class MarketDataEvent(Event):
    """Market data event"""
    def __init__(self, timestamp: datetime, symbol: str, **kwargs):
        super().__init__(EventType.BAR, timestamp, symbol, kwargs, priority=1)


@dataclass
class OrderEvent(Event):
    """Order event"""
    def __init__(self, timestamp: datetime, order_type: str, **kwargs):
        event_map = {
            "submitted": EventType.ORDER_SUBMITTED,
            "accepted": EventType.ORDER_ACCEPTED,
            "filled": EventType.ORDER_FILLED,
            "cancelled": EventType.ORDER_CANCELLED,
            "rejected": EventType.ORDER_REJECTED,
        }
        super().__init__(event_map.get(order_type, EventType.ORDER_SUBMITTED), timestamp, "", kwargs, priority=2)


@dataclass
class SignalEvent(Event):
    """Strategy signal event"""
    def __init__(self, timestamp: datetime, symbol: str, signal_type: str, **kwargs):
        kwargs['signal_type'] = signal_type
        super().__init__(EventType.STRATEGY_SIGNAL, timestamp, symbol, kwargs, priority=3)


@dataclass
class Position:
    """Position tracking"""
    symbol: str
    quantity: int
    entry_price: float
    entry_time: datetime
    current_price: float
    unrealized_pnl: float = 0.0
    realized_pnl: float = 0.0
    commission: float = 0.0
    metadata: Dict[str, Any] = field(default_factory=dict)

    @property
    def market_value(self) -> float:
        """Get current market value"""
        return self.quantity * self.current_price

    @property
    def total_pnl(self) -> float:
        """Get total P&L"""
        return self.unrealized_pnl + self.realized_pnl

    def update_price(self, new_price: float) -> None:
        """Update position with new price"""
        self.current_price = new_price
        self.unrealized_pnl = (new_price - self.entry_price) * self.quantity


@dataclass
class Order:
    """Order tracking"""
    order_id: str
    symbol: str
    order_type: str  # "buy", "sell"
    quantity: int
    price: float
    submitted_time: datetime
    status: str = "submitted"  # "submitted", "accepted", "filled", "cancelled", "rejected"
    filled_quantity: int = 0
    filled_price: float = 0.0
    commission: float = 0.0
    metadata: Dict[str, Any] = field(default_factory=dict)

    @property
    def is_filled(self) -> bool:
        """Check if order is completely filled"""
        return self.filled_quantity == self.quantity and self.status == "filled"

    @property
    def is_partially_filled(self) -> bool:
        """Check if order is partially filled"""
        return 0 < self.filled_quantity < self.quantity

    @property
    def remaining_quantity(self) -> int:
        """Get remaining quantity to fill"""
        return self.quantity - self.filled_quantity


class EventHandler(ABC):
    """Abstract base class for event handlers"""

    @abstractmethod
    async def on_event(self, event: Event, backtest_engine: 'BacktestEngine') -> None:
        """Handle an event"""
        pass


class Strategy(ABC):
    """Abstract base class for trading strategies"""

    def __init__(self, parameters: Dict[str, Any] = None):
        self.parameters = parameters or {}
        self.name = self.__class__.__name__
        self.backtest_engine = None

    def set_backtest_engine(self, backtest_engine: 'BacktestEngine') -> None:
        """Set backtest engine reference"""
        self.backtest_engine = backtest_engine

    @abstractmethod
    async def on_market_data(self, event: MarketDataEvent) -> None:
        """Process market data event"""
        pass

    @abstractmethod
    async def on_order_filled(self, event: OrderEvent) -> None:
        """Process order filled event"""
        pass

    async def generate_signal(self, symbol: str, signal_type: str, **kwargs) -> None:
        """Generate trading signal"""
        if self.backtest_engine:
            signal_event = SignalEvent(
                timestamp=self.backtest_engine.current_time,
                symbol=symbol,
                signal_type=signal_type,
                **kwargs
            )
            await self.backtest_engine.put_event(signal_event)

    async def place_order(
        self,
        symbol: str,
        order_type: str,
        quantity: int,
        price: Optional[float] = None,
        **kwargs
    ) -> str:
        """Place an order"""
        if not self.backtest_engine:
            raise BacktestError("Strategy not connected to backtest engine")

        return await self.backtest_engine.place_order(
            symbol=symbol,
            order_type=order_type,
            quantity=quantity,
            price=price,
            **kwargs
        )


class RiskManager:
    """Risk management component"""

    def __init__(self, parameters: Dict[str, Any] = None):
        self.parameters = parameters or {}
        self.max_position_size = self.parameters.get('max_position_size', 0.1)  # 10%
        self.max_drawdown_threshold = self.parameters.get('max_drawdown_threshold', 0.2)  # 20%
        self.stop_loss_percentage = self.parameters.get('stop_loss_percentage')
        self.take_profit_percentage = self.parameters.get('take_profit_percentage')

    def check_position_size(self, symbol: str, quantity: int, price: float, portfolio_value: float) -> bool:
        """Check if position size is within risk limits"""
        position_value = quantity * price
        position_percentage = position_value / portfolio_value

        if position_percentage > self.max_position_size:
            logger.warning(
                "Position size exceeds risk limit",
                symbol=symbol,
                position_percentage=position_percentage,
                max_allowed=self.max_position_size
            )
            return False

        return True

    def check_drawdown(self, current_value: float, peak_value: float) -> bool:
        """Check if drawdown is within limits"""
        if peak_value <= 0:
            return True

        drawdown = (peak_value - current_value) / peak_value

        if drawdown > self.max_drawdown_threshold:
            logger.warning(
                "Drawdown exceeds risk limit",
                drawdown=drawdown,
                max_allowed=self.max_drawdown_threshold,
                current_value=current_value,
                peak_value=peak_value
            )
            return False

        return True

    def check_stop_loss(self, position: Position) -> bool:
        """Check if stop loss should be triggered"""
        if not self.stop_loss_percentage:
            return False

        loss_percentage = (position.entry_price - position.current_price) / position.entry_price

        if loss_percentage >= self.stop_loss_percentage:
            logger.info(
                "Stop loss triggered",
                symbol=position.symbol,
                loss_percentage=loss_percentage,
                stop_loss_percentage=self.stop_loss_percentage
            )
            return True

        return False

    def check_take_profit(self, position: Position) -> bool:
        """Check if take profit should be triggered"""
        if not self.take_profit_percentage:
            return False

        profit_percentage = (position.current_price - position.entry_price) / position.entry_price

        if profit_percentage >= self.take_profit_percentage:
            logger.info(
                "Take profit triggered",
                symbol=position.symbol,
                profit_percentage=profit_percentage,
                take_profit_percentage=self.take_profit_percentage
            )
            return True

        return False


class ExecutionEngine:
    """Order execution engine"""

    def __init__(self, commission: float = 0.001, slippage: float = 0.0005):
        self.commission = commission
        self.slippage = slippage

    def execute_order(self, order: Order, current_price: float, current_time: datetime) -> Order:
        """Execute an order with commission and slippage"""
        # Apply slippage
        if order.order_type == "buy":
            executed_price = current_price * (1 + self.slippage)
        else:  # sell
            executed_price = current_price * (1 - self.slippage)

        # Calculate commission
        order_value = order.quantity * executed_price
        commission = order_value * self.commission

        # Update order
        order.filled_quantity = order.quantity
        order.filled_price = executed_price
        order.commission = commission
        order.status = "filled"

        logger.info(
            "Order executed",
            order_id=order.order_id,
            symbol=order.symbol,
            order_type=order.order_type,
            quantity=order.quantity,
            filled_price=executed_price,
            commission=commission
        )

        return order


class BacktestEngine:
    """Main backtesting engine"""

    def __init__(
        self,
        initial_capital: float = 100000.0,
        commission: float = 0.001,
        slippage: float = 0.0005,
        risk_manager: Optional[RiskManager] = None
    ):
        self.initial_capital = initial_capital
        self.current_capital = initial_capital
        self.commission = commission
        self.slippage = slippage
        self.risk_manager = risk_manager or RiskManager()

        # Engine state
        self.is_running = False
        self.current_time = None
        self.portfolio_value = initial_capital
        self.peak_value = initial_capital

        # Data structures
        self.event_queue = asyncio.PriorityQueue()
        self.positions: Dict[str, Position] = {}
        self.orders: Dict[str, Order] = {}
        self.trades: List[BacktestTrade] = []
        self.daily_stats: List[Dict[str, Any]] = []

        # Strategy and handlers
        self.strategy: Optional[Strategy] = None
        self.event_handlers: List[EventHandler] = []

        # Execution engine
        self.execution_engine = ExecutionEngine(commission, slippage)

        # Performance tracking
        self.order_counter = 0
        self.trade_counter = 0

        logger.info(
            "Backtest engine initialized",
            initial_capital=initial_capital,
            commission=commission,
            slippage=slippage
        )

    async def set_strategy(self, strategy: Strategy) -> None:
        """Set the trading strategy"""
        self.strategy = strategy
        strategy.set_backtest_engine(self)
        logger.info("Strategy set", strategy_name=strategy.name)

    def add_event_handler(self, handler: EventHandler) -> None:
        """Add an event handler"""
        self.event_handlers.append(handler)

    async def put_event(self, event: Event) -> None:
        """Put an event into the queue"""
        await self.event_queue.put(event)

    async def place_order(
        self,
        symbol: str,
        order_type: str,
        quantity: int,
        price: Optional[float] = None,
        **kwargs
    ) -> str:
        """Place an order"""
        # Generate order ID
        self.order_counter += 1
        order_id = f"order_{self.order_time.strftime('%Y%m%d_%H%M%S')}_{self.order_counter}"

        # Create order
        order = Order(
            order_id=order_id,
            symbol=symbol,
            order_type=order_type,
            quantity=quantity,
            price=price or 0.0,
            submitted_time=self.current_time,
            metadata=kwargs
        )

        # Add to orders dictionary
        self.orders[order_id] = order

        # Create order event
        order_event = OrderEvent(self.current_time, "submitted")
        order_event.data.update({
            'order_id': order_id,
            'symbol': symbol,
            'order_type': order_type,
            'quantity': quantity,
            'price': price
        })

        await self.put_event(order_event)

        logger.info(
            "Order placed",
            order_id=order_id,
            symbol=symbol,
            order_type=order_type,
            quantity=quantity,
            price=price
        )

        return order_id

    async def cancel_order(self, order_id: str) -> bool:
        """Cancel an order"""
        if order_id not in self.orders:
            return False

        order = self.orders[order_id]
        if order.status in ["filled", "cancelled", "rejected"]:
            return False

        order.status = "cancelled"

        # Create cancel event
        cancel_event = OrderEvent(self.current_time, "cancelled")
        cancel_event.data.update({'order_id': order_id})
        await self.put_event(cancel_event)

        logger.info("Order cancelled", order_id=order_id)
        return True

    def get_position(self, symbol: str) -> Optional[Position]:
        """Get position for a symbol"""
        return self.positions.get(symbol)

    def get_all_positions(self) -> Dict[str, Position]:
        """Get all positions"""
        return self.positions.copy()

    def get_portfolio_value(self) -> float:
        """Calculate current portfolio value"""
        positions_value = sum(pos.market_value for pos in self.positions.values())
        return self.current_capital + positions_value

    async def update_portfolio_value(self, current_prices: Dict[str, float]) -> None:
        """Update portfolio value with current prices"""
        for symbol, price in current_prices.items():
            if symbol in self.positions:
                self.positions[symbol].update_price(price)

        self.portfolio_value = self.get_portfolio_value()

        # Update peak value
        if self.portfolio_value > self.peak_value:
            self.peak_value = self.portfolio_value

    async def process_market_data(self, symbol: str, data: Dict[str, Any]) -> None:
        """Process incoming market data"""
        # Create market data event
        market_event = MarketDataEvent(
            timestamp=self.current_time,
            symbol=symbol,
            **data
        )

        await self.put_event(market_event)

        # Update position prices
        if symbol in self.positions:
            self.positions[symbol].update_price(data['close'])

    async def _process_event(self, event: Event) -> None:
        """Process a single event"""
        try:
            logger.debug("Processing event", event_type=event.event_type, timestamp=event.timestamp)

            # Handle different event types
            if event.event_type == EventType.BAR:
                await self._handle_market_data_event(event)
            elif event.event_type == EventType.STRATEGY_SIGNAL:
                await self._handle_signal_event(event)
            elif event.event_type == EventType.ORDER_SUBMITTED:
                await self._handle_order_submitted_event(event)
            elif event.event_type == EventType.ORDER_FILLED:
                await self._handle_order_filled_event(event)

            # Call custom event handlers
            for handler in self.event_handlers:
                await handler.on_event(event, self)

        except Exception as e:
            logger.error(
                "Error processing event",
                event_type=event.event_type,
                error=str(e),
                traceback=traceback.format_exc()
            )

    async def _handle_market_data_event(self, event: MarketDataEvent) -> None:
        """Handle market data event"""
        if self.strategy:
            await self.strategy.on_market_data(event)

        # Update portfolio value
        current_prices = {event.symbol: event.data['close']}
        await self.update_portfolio_value(current_prices)

        # Check risk limits
        await self._check_risk_limits()

    async def _handle_signal_event(self, event: SignalEvent) -> None:
        """Handle strategy signal event"""
        signal_type = event.data.get('signal_type')
        symbol = event.symbol

        if signal_type == "buy":
            quantity = event.data.get('quantity', 100)  # Default quantity
            await self.place_order(symbol, "buy", quantity)
        elif signal_type == "sell":
            position = self.get_position(symbol)
            if position and position.quantity > 0:
                quantity = min(event.data.get('quantity', position.quantity), position.quantity)
                await self.place_order(symbol, "sell", quantity)

    async def _handle_order_submitted_event(self, event: OrderEvent) -> None:
        """Handle order submitted event"""
        order_id = event.data['order_id']
        symbol = event.data['symbol']
        order_type = event.data['order_type']
        quantity = event.data['quantity']

        # Get current price
        current_price = event.data.get('current_price', 0.0)

        # Execute order (simplified - in reality you'd have more sophisticated execution)
        if order_id in self.orders:
            order = self.orders[order_id]
            executed_order = self.execution_engine.execute_order(order, current_price, self.current_time)

            # Create filled event
            filled_event = OrderEvent(self.current_time, "filled")
            filled_event.data.update({
                'order_id': order_id,
                'symbol': symbol,
                'filled_quantity': executed_order.filled_quantity,
                'filled_price': executed_order.filled_price,
                'commission': executed_order.commission
            })

            await self.put_event(filled_event)

    async def _handle_order_filled_event(self, event: OrderEvent) -> None:
        """Handle order filled event"""
        order_id = event.data['order_id']
        symbol = event.data['symbol']
        filled_quantity = event.data['filled_quantity']
        filled_price = event.data['filled_price']
        commission = event.data['commission']

        if order_id not in self.orders:
            return

        order = self.orders[order_id]

        # Update capital
        if order.order_type == "buy":
            self.current_capital -= (filled_quantity * filled_price + commission)
        else:  # sell
            self.current_capital += (filled_quantity * filled_price - commission)

        # Update positions
        if order.order_type == "buy":
            if symbol in self.positions:
                # Update existing position
                position = self.positions[symbol]
                total_quantity = position.quantity + filled_quantity
                total_cost = position.entry_price * position.quantity + filled_price * filled_quantity
                position.entry_price = total_cost / total_quantity
                position.quantity = total_quantity
            else:
                # Create new position
                self.positions[symbol] = Position(
                    symbol=symbol,
                    quantity=filled_quantity,
                    entry_price=filled_price,
                    entry_time=self.current_time,
                    current_price=filled_price,
                    commission=commission
                )
        else:  # sell
            if symbol in self.positions:
                position = self.positions[symbol]
                position.quantity -= filled_quantity
                position.realized_pnl += (filled_price - position.entry_price) * filled_quantity - commission

                if position.quantity == 0:
                    # Position closed
                    del self.positions[symbol]

        # Record trade
        self.trade_counter += 1
        trade = BacktestTrade(
            backtest_id=None,  # Will be set by the calling function
            symbol=symbol,
            trade_type=order.order_type,
            entry_time=self.current_time,
            entry_price=filled_price,
            quantity=filled_quantity,
            pnl=(filled_price - order.price) * filled_quantity if order.order_type == "sell" else 0,
            commission=commission,
            entry_reason=order.metadata.get('reason', ''),
            metadata={
                'order_id': order_id,
                'filled_quantity': filled_quantity,
                'filled_price': filled_price
            }
        )

        self.trades.append(trade)

        # Call strategy callback
        if self.strategy:
            await self.strategy.on_order_filled(event)

        logger.info(
            "Order filled processed",
            order_id=order_id,
            symbol=symbol,
            filled_quantity=filled_quantity,
            filled_price=filled_price,
            remaining_capital=self.current_capital
        )

    async def _check_risk_limits(self) -> None:
        """Check risk management limits"""
        # Check drawdown
        if not self.risk_manager.check_drawdown(self.portfolio_value, self.peak_value):
            # Trigger risk management actions
            logger.warning("Drawdown limit exceeded, triggering risk management")
            # Implement risk management logic here (e.g., close positions, stop trading)

        # Check individual positions
        for symbol, position in self.positions.items():
            if self.risk_manager.check_stop_loss(position):
                # Trigger stop loss
                logger.info(f"Stop loss triggered for {symbol}")
                await self.place_order(symbol, "sell", position.quantity, reason="stop_loss")

            if self.risk_manager.check_take_profit(position):
                # Trigger take profit
                logger.info(f"Take profit triggered for {symbol}")
                await self.place_order(symbol, "sell", position.quantity, reason="take_profit")

    async def record_daily_stats(self) -> None:
        """Record daily statistics"""
        if not self.current_time:
            return

        # Calculate daily metrics
        positions_value = sum(pos.market_value for pos in self.positions.values())
        total_value = self.current_capital + positions_value

        daily_stats = {
            'date': self.current_time.date(),
            'portfolio_value': total_value,
            'cash': self.current_capital,
            'positions_value': positions_value,
            'total_return': (total_value - self.initial_capital) / self.initial_capital,
            'positions': {symbol: {
                'quantity': pos.quantity,
                'entry_price': pos.entry_price,
                'current_price': pos.current_price,
                'unrealized_pnl': pos.unrealized_pnl,
                'market_value': pos.market_value
            } for symbol, pos in self.positions.items()}
        }

        self.daily_stats.append(daily_stats)

        logger.info(
            "Daily stats recorded",
            date=daily_stats['date'],
            portfolio_value=total_value,
            total_return=daily_stats['total_return']
        )

    async def run_backtest(
        self,
        market_data: pd.DataFrame,
        strategy_code: str,
        parameters: Dict[str, Any] = None
    ) -> Dict[str, Any]:
        """Run the backtest"""
        try:
            logger.info("Starting backtest execution")

            self.is_running = True
            start_time = datetime.now()

            # Parse and execute strategy code
            if strategy_code:
                strategy = await self._create_strategy_from_code(strategy_code, parameters)
                await self.set_strategy(strategy)

            if not self.strategy:
                raise BacktestError("No strategy provided for backtest")

            # Process market data
            for timestamp, row in market_data.iterrows():
                self.current_time = timestamp

                # Create market data event
                market_data_dict = {
                    'open': float(row.get('open', 0)),
                    'high': float(row.get('high', 0)),
                    'low': float(row.get('low', 0)),
                    'close': float(row.get('close', 0)),
                    'volume': float(row.get('volume', 0)),
                    'amount': float(row.get('amount', 0))
                }

                # Process all events for this timestamp
                await self.process_market_data(row.get('symbol', ''), market_data_dict)

                # Process any pending events
                await self._process_pending_events()

                # Record daily stats (if it's end of day)
                if timestamp.hour == 15 and timestamp.minute == 0:  # Assuming market close at 15:00
                    await self.record_daily_stats()

            # Process remaining events
            await self._process_pending_events()

            # Final calculations
            end_time = datetime.now()
            duration = (end_time - start_time).total_seconds()

            results = await self._calculate_results()
            results['duration_seconds'] = duration

            logger.info("Backtest execution completed", results=results)

            return results

        except Exception as e:
            logger.error("Backtest execution failed", error=str(e), traceback=traceback.format_exc())
            raise BacktestError(f"Backtest execution failed: {str(e)}")

        finally:
            self.is_running = False

    async def _process_pending_events(self) -> None:
        """Process all pending events in the queue"""
        events_to_process = []

        # Get all events from queue
        while not self.event_queue.empty():
            try:
                event = self.event_queue.get_nowait()
                events_to_process.append(event)
            except asyncio.QueueEmpty:
                break

        # Process events
        for event in sorted(events_to_process):
            await self._process_event(event)

    async def _create_strategy_from_code(self, strategy_code: str, parameters: Dict[str, Any] = None) -> Strategy:
        """Create strategy instance from code string"""
        try:
            # This is a simplified implementation
            # In a real system, you'd want to use a more secure approach
            # with proper sandboxing and validation

            # Create a namespace for the strategy
            strategy_namespace = {
                'Strategy': Strategy,
                'Event': Event,
                'MarketDataEvent': MarketDataEvent,
                'SignalEvent': SignalEvent,
                'pd': pd,
                'np': np,
                'asyncio': asyncio,
                'parameters': parameters or {}
            }

            # Execute the strategy code
            exec(strategy_code, strategy_namespace)

            # Find the strategy class
            strategy_class = None
            for name, obj in strategy_namespace.items():
                if (isinstance(obj, type) and
                    issubclass(obj, Strategy) and
                    obj != Strategy):
                    strategy_class = obj
                    break

            if not strategy_class:
                raise BacktestError("No valid strategy class found in code")

            # Create strategy instance
            strategy = strategy_class(parameters)

            return strategy

        except Exception as e:
            logger.error("Failed to create strategy from code", error=str(e))
            raise BacktestError(f"Strategy creation failed: {str(e)}")

    async def _calculate_results(self) -> Dict[str, Any]:
        """Calculate backtest results"""
        if not self.daily_stats:
            return {'error': 'No trading data available'}

        # Extract time series data
        dates = [stat['date'] for stat in self.daily_stats]
        portfolio_values = [stat['portfolio_value'] for stat in self.daily_stats]
        returns = [stat['total_return'] for stat in self.daily_stats]

        # Calculate performance metrics
        total_return = returns[-1] if returns else 0
        annualized_return = self._calculate_annualized_return(returns)
        volatility = self._calculate_volatility(returns)
        sharpe_ratio = self._calculate_sharpe_ratio(returns)
        max_drawdown = self._calculate_max_drawdown(portfolio_values)
        win_rate = self._calculate_win_rate()

        # Trade statistics
        total_trades = len(self.trades)
        winning_trades = len([t for t in self.trades if t.pnl > 0])
        losing_trades = len([t for t in self.trades if t.pnl < 0])

        results = {
            'total_return': total_return,
            'annualized_return': annualized_return,
            'volatility': volatility,
            'sharpe_ratio': sharpe_ratio,
            'max_drawdown': max_drawdown,
            'win_rate': win_rate,
            'total_trades': total_trades,
            'winning_trades': winning_trades,
            'losing_trades': losing_trades,
            'final_portfolio_value': portfolio_values[-1] if portfolio_values else self.initial_capital,
            'initial_capital': self.initial_capital,
            'daily_stats': self.daily_stats,
            'trades': [self._trade_to_dict(trade) for trade in self.trades]
        }

        return results

    def _calculate_annualized_return(self, returns: List[float]) -> float:
        """Calculate annualized return"""
        if not returns or len(returns) < 2:
            return 0.0

        total_return = returns[-1]
        days = len(returns)
        years = days / 252  # Trading days per year

        if years > 0:
            return (1 + total_return) ** (1 / years) - 1

        return 0.0

    def _calculate_volatility(self, returns: List[float]) -> float:
        """Calculate volatility"""
        if not returns or len(returns) < 2:
            return 0.0

        daily_returns = []
        for i in range(1, len(returns)):
            daily_return = (returns[i] - returns[i-1]) / (1 + returns[i-1]) if returns[i-1] != -1 else 0
            daily_returns.append(daily_return)

        if not daily_returns:
            return 0.0

        return np.std(daily_returns) * np.sqrt(252)  # Annualized

    def _calculate_sharpe_ratio(self, returns: List[float]) -> float:
        """Calculate Sharpe ratio"""
        annualized_return = self._calculate_annualized_return(returns)
        volatility = self._calculate_volatility(returns)

        if volatility > 0:
            risk_free_rate = settings.RISK_FREE_RATE
            return (annualized_return - risk_free_rate) / volatility

        return 0.0

    def _calculate_max_drawdown(self, portfolio_values: List[float]) -> float:
        """Calculate maximum drawdown"""
        if not portfolio_values or len(portfolio_values) < 2:
            return 0.0

        peak = portfolio_values[0]
        max_drawdown = 0.0

        for value in portfolio_values:
            if value > peak:
                peak = value

            drawdown = (peak - value) / peak if peak > 0 else 0
            max_drawdown = max(max_drawdown, drawdown)

        return max_drawdown

    def _calculate_win_rate(self) -> float:
        """Calculate win rate"""
        if not self.trades:
            return 0.0

        winning_trades = len([t for t in self.trades if t.pnl > 0])
        return winning_trades / len(self.trades)

    def _trade_to_dict(self, trade: BacktestTrade) -> Dict[str, Any]:
        """Convert trade to dictionary"""
        return {
            'symbol': trade.symbol,
            'trade_type': trade.trade_type,
            'entry_time': trade.entry_time.isoformat() if trade.entry_time else None,
            'entry_price': float(trade.entry_price) if trade.entry_price else 0,
            'quantity': trade.quantity,
            'pnl': float(trade.pnl) if trade.pnl else 0,
            'commission': float(trade.commission) if trade.commission else 0
        }

    def close(self) -> None:
        """Close the backtest engine"""
        self.is_running = False
        logger.info("Backtest engine closed")


class BacktestService:
    """Backtest service for managing backtest operations"""

    def __init__(self):
        self.active_backtests: Dict[str, BacktestEngine] = {}
        self.executor = ThreadPoolExecutor(max_workers=4)

    async def create_backtest_engine(
        self,
        backtest_id: str,
        initial_capital: float,
        commission: float,
        slippage: float,
        risk_parameters: Dict[str, Any] = None
    ) -> BacktestEngine:
        """Create a new backtest engine"""
        risk_manager = RiskManager(risk_parameters) if risk_parameters else RiskManager()

        engine = BacktestEngine(
            initial_capital=initial_capital,
            commission=commission,
            slippage=slippage,
            risk_manager=risk_manager
        )

        self.active_backtests[backtest_id] = engine
        logger.info("Backtest engine created", backtest_id=backtest_id)

        return engine

    async def run_backtest(
        self,
        backtest_id: str,
        market_data: pd.DataFrame,
        strategy_code: str,
        parameters: Dict[str, Any] = None
    ) -> Dict[str, Any]:
        """Run a backtest"""
        if backtest_id not in self.active_backtests:
            raise BacktestError(f"Backtest engine not found: {backtest_id}")

        engine = self.active_backtests[backtest_id]

        try:
            results = await engine.run_backtest(market_data, strategy_code, parameters)
            return results
        except Exception as e:
            logger.error(f"Backtest failed: {backtest_id}", error=str(e))
            raise

    async def get_backtest_status(self, backtest_id: str) -> Dict[str, Any]:
        """Get backtest status"""
        if backtest_id not in self.active_backtests:
            raise BacktestError(f"Backtest engine not found: {backtest_id}")

        engine = self.active_backtests[backtest_id]

        return {
            'is_running': engine.is_running,
            'current_time': engine.current_time.isoformat() if engine.current_time else None,
            'portfolio_value': engine.portfolio_value,
            'current_capital': engine.current_capital,
            'positions_count': len(engine.positions),
            'orders_count': len(engine.orders),
            'trades_count': len(engine.trades)
        }

    async def stop_backtest(self, backtest_id: str) -> None:
        """Stop a running backtest"""
        if backtest_id not in self.active_backtests:
            raise BacktestError(f"Backtest engine not found: {backtest_id}")

        engine = self.active_backtests[backtest_id]
        engine.is_running = False

        logger.info("Backtest stopped", backtest_id=backtest_id)

    async def cleanup_backtest(self, backtest_id: str) -> None:
        """Cleanup backtest resources"""
        if backtest_id in self.active_backtests:
            engine = self.active_backtests[backtest_id]
            engine.close()
            del self.active_backtests[backtest_id]

            logger.info("Backtest cleaned up", backtest_id=backtest_id)

    def shutdown(self) -> None:
        """Shutdown the backtest service"""
        for backtest_id in list(self.active_backtests.keys()):
            asyncio.create_task(self.cleanup_backtest(backtest_id))

        self.executor.shutdown(wait=True)
        logger.info("Backtest service shutdown")


# Global backtest service instance
backtest_service = BacktestService()