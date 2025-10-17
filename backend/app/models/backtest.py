"""
Backtest model and schemas
"""

from datetime import datetime
from typing import Optional, Dict, Any
from sqlalchemy import Column, Integer, String, Boolean, DateTime, Text, JSON, ForeignKey, Numeric
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
import uuid
import enum

from app.core.database import Base


class BacktestStatus(str, enum.Enum):
    """Backtest status enumeration"""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    TIMEOUT = "timeout"


class Backtest(Base):
    __tablename__ = "backtests"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    strategy_id = Column(UUID(as_uuid=True), ForeignKey("strategies.id"), nullable=False)
    name = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    status = Column(String(50), default=BacktestStatus.PENDING, nullable=False)

    # Backtest configuration
    start_date = Column(DateTime, nullable=False)
    end_date = Column(DateTime, nullable=False)
    initial_capital = Column(Numeric(15, 2), default=100000.00, nullable=False)
    commission = Column(Numeric(5, 4), default=0.001, nullable=False)  # 0.1%
    slippage = Column(Numeric(5, 4), default=0.0005, nullable=False)  # 0.05%

    # Data configuration
    symbols = Column(JSON, default=list, nullable=False)  # List of symbols to backtest
    data_frequency = Column(String(20), default="1d", nullable=False)  # "1m", "5m", "1d", etc.
    benchmark_symbol = Column(String(20), default="000001.SH", nullable=True)

    # Risk management
    max_position_size = Column(Numeric(5, 4), default=0.1, nullable=False)  # 10%
    max_drawdown_threshold = Column(Numeric(5, 4), default=0.2, nullable=False)  # 20%
    stop_loss_percentage = Column(Numeric(5, 4), nullable=True)
    take_profit_percentage = Column(Numeric(5, 4), nullable=True)

    # Performance metrics
    total_return = Column(Numeric(10, 4), nullable=True)
    annualized_return = Column(Numeric(10, 4), nullable=True)
    volatility = Column(Numeric(8, 4), nullable=True)
    sharpe_ratio = Column(Numeric(8, 4), nullable=True)
    sortino_ratio = Column(Numeric(8, 4), nullable=True)
    max_drawdown = Column(Numeric(8, 4), nullable=True)
    max_drawdown_duration = Column(Integer, nullable=True)  # Days
    win_rate = Column(Numeric(5, 4), nullable=True)
    profit_factor = Column(Numeric(8, 4), nullable=True)
    total_trades = Column(Integer, nullable=True)
    winning_trades = Column(Integer, nullable=True)
    losing_trades = Column(Integer, nullable=True)
    avg_win = Column(Numeric(10, 4), nullable=True)
    avg_loss = Column(Numeric(10, 4), nullable=True)
    largest_win = Column(Numeric(10, 4), nullable=True)
    largest_loss = Column(Numeric(10, 4), nullable=True)
    consecutive_wins = Column(Integer, nullable=True)
    consecutive_losses = Column(Integer, nullable=True)

    # Benchmark comparison
    benchmark_return = Column(Numeric(10, 4), nullable=True)
    alpha = Column(Numeric(8, 4), nullable=True)
    beta = Column(Numeric(8, 4), nullable=True)
    information_ratio = Column(Numeric(8, 4), nullable=True)
    tracking_error = Column(Numeric(8, 4), nullable=True)

    # Risk metrics
    var_95 = Column(Numeric(8, 4), nullable=True)  # Value at Risk (95%)
    var_99 = Column(Numeric(8, 4), nullable=True)  # Value at Risk (99%)
    expected_shortfall = Column(Numeric(8, 4), nullable=True)
    calmar_ratio = Column(Numeric(8, 4), nullable=True)

    # Execution metrics
    start_time = Column(DateTime, nullable=True)
    end_time = Column(DateTime, nullable=True)
    duration_seconds = Column(Integer, nullable=True)

    # Error information
    error_message = Column(Text, nullable=True)
    error_details = Column(JSON, nullable=True)

    # Results storage
    results_path = Column(String(500), nullable=True)  # Path to detailed results file
    trades_path = Column(String(500), nullable=True)  # Path to trades file
    equity_curve_path = Column(String(500), nullable=True)  # Path to equity curve file

    # Configuration and metadata
    parameters = Column(JSON, default=dict, nullable=True)  # Backtest-specific parameters
    settings = Column(JSON, default=dict, nullable=True)
    tags = Column(JSON, default=list, nullable=True)

    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    # Relationships
    user = relationship("User", back_populates="backtests")
    strategy = relationship("Strategy", back_populates="backtests")
    trades = relationship("BacktestTrade", back_populates="backtest", cascade="all, delete-orphan")
    daily_stats = relationship("BacktestDailyStats", back_populates="backtest", cascade="all, delete-orphan")

    def __repr__(self) -> str:
        return f"<Backtest(id={self.id}, name={self.name}, status={self.status})>"

    @property
    def is_completed(self) -> bool:
        """Check if backtest is completed"""
        return self.status == BacktestStatus.COMPLETED

    @property
    def is_running(self) -> bool:
        """Check if backtest is running"""
        return self.status == BacktestStatus.RUNNING

    @property
    def duration_display(self) -> str:
        """Get duration in human readable format"""
        if not self.duration_seconds:
            return "N/A"

        hours = self.duration_seconds // 3600
        minutes = (self.duration_seconds % 3600) // 60
        seconds = self.duration_seconds % 60

        if hours > 0:
            return f"{hours}h {minutes}m {seconds}s"
        elif minutes > 0:
            return f"{minutes}m {seconds}s"
        else:
            return f"{seconds}s"

    def get_performance_summary(self) -> Dict[str, Any]:
        """Get performance summary"""
        return {
            "total_return": float(self.total_return) if self.total_return else None,
            "annualized_return": float(self.annualized_return) if self.annualized_return else None,
            "volatility": float(self.volatility) if self.volatility else None,
            "sharpe_ratio": float(self.sharpe_ratio) if self.sharpe_ratio else None,
            "sortino_ratio": float(self.sortino_ratio) if self.sortino_ratio else None,
            "max_drawdown": float(self.max_drawdown) if self.max_drawdown else None,
            "win_rate": float(self.win_rate) if self.win_rate else None,
            "profit_factor": float(self.profit_factor) if self.profit_factor else None,
            "total_trades": self.total_trades,
            "winning_trades": self.winning_trades,
            "losing_trades": self.losing_trades,
        }

    def get_risk_metrics(self) -> Dict[str, Any]:
        """Get risk metrics"""
        return {
            "var_95": float(self.var_95) if self.var_95 else None,
            "var_99": float(self.var_99) if self.var_99 else None,
            "expected_shortfall": float(self.expected_shortfall) if self.expected_shortfall else None,
            "max_drawdown": float(self.max_drawdown) if self.max_drawdown else None,
            "calmar_ratio": float(self.calmar_ratio) if self.calmar_ratio else None,
            "volatility": float(self.volatility) if self.volatility else None,
        }

    def update_performance_metrics(self, metrics: Dict[str, Any]) -> None:
        """Update performance metrics"""
        performance_fields = [
            "total_return", "annualized_return", "volatility", "sharpe_ratio",
            "sortino_ratio", "max_drawdown", "max_drawdown_duration", "win_rate",
            "profit_factor", "total_trades", "winning_trades", "losing_trades",
            "avg_win", "avg_loss", "largest_win", "largest_loss",
            "consecutive_wins", "consecutive_losses"
        ]

        for field in performance_fields:
            if field in metrics and metrics[field] is not None:
                setattr(self, field, metrics[field])

    def update_benchmark_metrics(self, metrics: Dict[str, Any]) -> None:
        """Update benchmark comparison metrics"""
        benchmark_fields = [
            "benchmark_return", "alpha", "beta", "information_ratio", "tracking_error"
        ]

        for field in benchmark_fields:
            if field in metrics and metrics[field] is not None:
                setattr(self, field, metrics[field])

    def update_risk_metrics(self, metrics: Dict[str, Any]) -> None:
        """Update risk metrics"""
        risk_fields = [
            "var_95", "var_99", "expected_shortfall", "calmar_ratio"
        ]

        for field in risk_fields:
            if field in metrics and metrics[field] is not None:
                setattr(self, field, metrics[field])


class BacktestTrade(Base):
    __tablename__ = "backtest_trades"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    backtest_id = Column(UUID(as_uuid=True), ForeignKey("backtests.id"), nullable=False)
    symbol = Column(String(20), nullable=False)
    trade_type = Column(String(10), nullable=False)  # "buy", "sell"

    entry_time = Column(DateTime, nullable=False)
    exit_time = Column(DateTime, nullable=True)
    entry_price = Column(Numeric(10, 4), nullable=False)
    exit_price = Column(Numeric(10, 4), nullable=True)
    quantity = Column(Integer, nullable=False)

    # Trade metrics
    pnl = Column(Numeric(10, 4), nullable=True)  # Profit/Loss
    pnl_percentage = Column(Numeric(8, 4), nullable=True)
    commission = Column(Numeric(10, 4), nullable=False, default=0)
    slippage = Column(Numeric(10, 4), nullable=False, default=0)

    # Additional data
    entry_reason = Column(Text, nullable=True)
    exit_reason = Column(Text, nullable=True)
    metadata = Column(JSON, nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    # Relationships
    backtest = relationship("Backtest", back_populates="trades")

    def __repr__(self) -> str:
        return f"<BacktestTrade(id={self.id}, symbol={self.symbol}, type={self.trade_type})>"

    @property
    def is_closed(self) -> bool:
        """Check if trade is closed"""
        return self.exit_time is not None and self.exit_price is not None


class BacktestDailyStats(Base):
    __tablename__ = "backtest_daily_stats"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    backtest_id = Column(UUID(as_uuid=True), ForeignKey("backtests.id"), nullable=False)
    date = Column(DateTime, nullable=False)

    # Portfolio values
    portfolio_value = Column(Numeric(15, 2), nullable=False)
    cash = Column(Numeric(15, 2), nullable=False)
    positions_value = Column(Numeric(15, 2), nullable=False)

    # Daily metrics
    daily_return = Column(Numeric(8, 4), nullable=True)
    cumulative_return = Column(Numeric(10, 4), nullable=True)

    # Risk metrics
    daily_volatility = Column(Numeric(8, 4), nullable=True)
    max_drawdown = Column(Numeric(8, 4), nullable=True)

    # Trading activity
    trades_count = Column(Integer, default=0, nullable=False)
    turnover = Column(Numeric(10, 4), nullable=True)

    # Holdings
    holdings = Column(JSON, default=dict, nullable=True)  # {symbol: quantity}

    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    # Relationships
    backtest = relationship("Backtest", back_populates="daily_stats")

    def __repr__(self) -> str:
        return f"<BacktestDailyStats(id={self.id}, date={self.date}, portfolio_value={self.portfolio_value})>"

    @property
    def positions_count(self) -> int:
        """Get number of positions"""
        return len(self.holdings) if self.holdings else 0