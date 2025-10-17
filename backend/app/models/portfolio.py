"""
Portfolio model and schemas
"""

from datetime import datetime
from typing import Optional, Dict, Any
from sqlalchemy import Column, Integer, String, Boolean, DateTime, Text, JSON, ForeignKey, Numeric
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
import uuid
import enum

from app.core.database import Base


class PortfolioStatus(str, enum.Enum):
    """Portfolio status enumeration"""
    ACTIVE = "active"
    INACTIVE = "inactive"
    ARCHIVED = "archived"


class PortfolioType(str, enum.Enum):
    """Portfolio type enumeration"""
    BACKTEST = "backtest"
    PAPER_TRADING = "paper_trading"
    LIVE_TRADING = "live_trading"


class Portfolio(Base):
    __tablename__ = "portfolios"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    name = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    status = Column(String(50), default=PortfolioStatus.ACTIVE, nullable=False)
    portfolio_type = Column(String(50), default=PortfolioType.PAPER_TRADING, nullable=False)

    # Portfolio configuration
    initial_capital = Column(Numeric(15, 2), default=100000.00, nullable=False)
    current_capital = Column(Numeric(15, 2), nullable=False)
    total_value = Column(Numeric(15, 2), nullable=False)

    # Risk management
    max_position_size = Column(Numeric(5, 4), default=0.1, nullable=False)  # 10%
    max_drawdown_threshold = Column(Numeric(5, 4), default=0.2, nullable=False)  # 20%
    stop_loss_percentage = Column(Numeric(5, 4), nullable=True)

    # Performance metrics
    total_return = Column(Numeric(10, 4), default=0, nullable=False)
    total_return_percentage = Column(Numeric(8, 4), default=0, nullable=False)
    daily_return = Column(Numeric(8, 4), nullable=True)
    weekly_return = Column(Numeric(8, 4), nullable=True)
    monthly_return = Column(Numeric(8, 4), nullable=True)
    annualized_return = Column(Numeric(8, 4), nullable=True)

    # Risk metrics
    volatility = Column(Numeric(8, 4), nullable=True)
    sharpe_ratio = Column(Numeric(8, 4), nullable=True)
    sortino_ratio = Column(Numeric(8, 4), nullable=True)
    max_drawdown = Column(Numeric(8, 4), nullable=True)
    max_drawdown_date = Column(DateTime, nullable=True)
    var_95 = Column(Numeric(8, 4), nullable=True)
    var_99 = Column(Numeric(8, 4), nullable=True)

    # Trading metrics
    total_trades = Column(Integer, default=0, nullable=False)
    winning_trades = Column(Integer, default=0, nullable=False)
    losing_trades = Column(Integer, default=0, nullable=False)
    win_rate = Column(Numeric(5, 4), nullable=True)
    avg_trade_return = Column(Numeric(8, 4), nullable=True)
    profit_factor = Column(Numeric(8, 4), nullable=True)

    # Configuration
    settings = Column(JSON, default=dict, nullable=True)
    metadata = Column(JSON, default=dict, nullable=True)
    tags = Column(JSON, default=list, nullable=True)

    # Benchmark
    benchmark_symbol = Column(String(20), default="000001.SH", nullable=True)
    benchmark_return = Column(Numeric(8, 4), nullable=True)
    alpha = Column(Numeric(8, 4), nullable=True)
    beta = Column(Numeric(8, 4), nullable=True)

    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    last_trade_at = Column(DateTime, nullable=True)
    last_rebalance_at = Column(DateTime, nullable=True)

    # Relationships
    user = relationship("User", back_populates="portfolios")
    holdings = relationship("PortfolioHolding", back_populates="portfolio", cascade="all, delete-orphan")
    allocations = relationship("PortfolioAllocation", back_populates="portfolio", cascade="all, delete-orphan")
    transactions = relationship("PortfolioTransaction", back_populates="portfolio", cascade="all, delete-orphan")
    daily_stats = relationship("PortfolioDailyStats", back_populates="portfolio", cascade="all, delete-orphan")

    def __repr__(self) -> str:
        return f"<Portfolio(id={self.id}, name={self.name}, type={self.portfolio_type})>"

    @property
    def is_active(self) -> bool:
        """Check if portfolio is active"""
        return self.status == PortfolioStatus.ACTIVE

    @property
    def cash_percentage(self) -> float:
        """Get cash percentage of total value"""
        if self.total_value and self.total_value > 0:
            return float((self.current_capital / self.total_value) * 100)
        return 0.0

    @property
    def positions_value(self) -> float:
        """Get total positions value"""
        return float(self.total_value - self.current_capital)

    def get_performance_summary(self) -> Dict[str, Any]:
        """Get performance summary"""
        return {
            "total_return": float(self.total_return) if self.total_return else 0.0,
            "total_return_percentage": float(self.total_return_percentage) if self.total_return_percentage else 0.0,
            "daily_return": float(self.daily_return) if self.daily_return else None,
            "weekly_return": float(self.weekly_return) if self.weekly_return else None,
            "monthly_return": float(self.monthly_return) if self.monthly_return else None,
            "annualized_return": float(self.annualized_return) if self.annualized_return else None,
            "volatility": float(self.volatility) if self.volatility else None,
            "sharpe_ratio": float(self.sharpe_ratio) if self.sharpe_ratio else None,
            "sortino_ratio": float(self.sortino_ratio) if self.sortino_ratio else None,
            "max_drawdown": float(self.max_drawdown) if self.max_drawdown else None,
        }

    def get_risk_metrics(self) -> Dict[str, Any]:
        """Get risk metrics"""
        return {
            "volatility": float(self.volatility) if self.volatility else None,
            "sharpe_ratio": float(self.sharpe_ratio) if self.sharpe_ratio else None,
            "sortino_ratio": float(self.sortino_ratio) if self.sortino_ratio else None,
            "max_drawdown": float(self.max_drawdown) if self.max_drawdown else None,
            "var_95": float(self.var_95) if self.var_95 else None,
            "var_99": float(self.var_99) if self.var_99 else None,
        }

    def get_trading_metrics(self) -> Dict[str, Any]:
        """Get trading metrics"""
        return {
            "total_trades": self.total_trades,
            "winning_trades": self.winning_trades,
            "losing_trades": self.losing_trades,
            "win_rate": float(self.win_rate) if self.win_rate else None,
            "avg_trade_return": float(self.avg_trade_return) if self.avg_trade_return else None,
            "profit_factor": float(self.profit_factor) if self.profit_factor else None,
        }

    def update_performance_metrics(self, metrics: Dict[str, Any]) -> None:
        """Update performance metrics"""
        performance_fields = [
            "total_return", "total_return_percentage", "daily_return", "weekly_return",
            "monthly_return", "annualized_return", "volatility", "sharpe_ratio",
            "sortino_ratio", "max_drawdown", "max_drawdown_date"
        ]

        for field in performance_fields:
            if field in metrics and metrics[field] is not None:
                setattr(self, field, metrics[field])

    def update_risk_metrics(self, metrics: Dict[str, Any]) -> None:
        """Update risk metrics"""
        risk_fields = ["var_95", "var_99"]

        for field in risk_fields:
            if field in metrics and metrics[field] is not None:
                setattr(self, field, metrics[field])

    def update_trading_metrics(self, metrics: Dict[str, Any]) -> None:
        """Update trading metrics"""
        trading_fields = [
            "total_trades", "winning_trades", "losing_trades", "win_rate",
            "avg_trade_return", "profit_factor"
        ]

        for field in trading_fields:
            if field in metrics and metrics[field] is not None:
                setattr(self, field, metrics[field])

    def update_benchmark_metrics(self, metrics: Dict[str, Any]) -> None:
        """Update benchmark comparison metrics"""
        benchmark_fields = ["benchmark_return", "alpha", "beta"]

        for field in benchmark_fields:
            if field in metrics and metrics[field] is not None:
                setattr(self, field, metrics[field])


class PortfolioHolding(Base):
    __tablename__ = "portfolio_holdings"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    portfolio_id = Column(UUID(as_uuid=True), ForeignKey("portfolios.id"), nullable=False)
    symbol = Column(String(20), nullable=False)
    quantity = Column(Integer, nullable=False)
    avg_cost = Column(Numeric(10, 4), nullable=False)
    current_price = Column(Numeric(10, 4), nullable=True)
    market_value = Column(Numeric(15, 2), nullable=True)
    unrealized_pnl = Column(Numeric(10, 4), nullable=True)
    unrealized_pnl_percentage = Column(Numeric(8, 4), nullable=True)
    weight = Column(Numeric(5, 4), nullable=True)  # Percentage of portfolio

    # Additional data
    sector = Column(String(100), nullable=True)
    industry = Column(String(100), nullable=True)
    market_cap = Column(Numeric(15, 2), nullable=True)
    metadata = Column(JSON, nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    # Relationships
    portfolio = relationship("Portfolio", back_populates="holdings")

    def __repr__(self) -> str:
        return f"<PortfolioHolding(id={self.id}, portfolio_id={self.portfolio_id}, symbol={self.symbol})>"

    @property
    def total_cost(self) -> float:
        """Get total cost of position"""
        return float(self.avg_cost * self.quantity)

    def update_market_value(self, current_price: float) -> None:
        """Update market value and P&L based on current price"""
        self.current_price = current_price
        self.market_value = current_price * self.quantity
        self.unrealized_pnl = self.market_value - self.total_cost
        if self.total_cost > 0:
            self.unrealized_pnl_percentage = (self.unrealized_pnl / self.total_cost) * 100


class PortfolioAllocation(Base):
    __tablename__ = "portfolio_allocations"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    portfolio_id = Column(UUID(as_uuid=True), ForeignKey("portfolios.id"), nullable=False)
    strategy_id = Column(UUID(as_uuid=True), ForeignKey("strategies.id"), nullable=True)
    symbol = Column(String(20), nullable=False)
    target_weight = Column(Numeric(5, 4), nullable=False)  # Target percentage
    current_weight = Column(Numeric(5, 4), nullable=True)  # Current percentage
    deviation = Column(Numeric(5, 4), nullable=True)  # Deviation from target

    # Rebalancing rules
    min_weight = Column(Numeric(5, 4), nullable=True)
    max_weight = Column(Numeric(5, 4), nullable=True)
    rebalance_threshold = Column(Numeric(5, 4), nullable=True)  # Rebalance when deviation exceeds this

    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    last_rebalanced_at = Column(DateTime, nullable=True)

    # Relationships
    portfolio = relationship("Portfolio", back_populates="allocations")
    strategy = relationship("Strategy")

    def __repr__(self) -> str:
        return f"<PortfolioAllocation(id={self.id}, portfolio_id={self.portfolio_id}, symbol={self.symbol})>"

    @property
    def needs_rebalancing(self) -> bool:
        """Check if allocation needs rebalancing"""
        if self.rebalance_threshold and self.deviation:
            return abs(self.deviation) > self.rebalance_threshold
        return False


class PortfolioTransaction(Base):
    __tablename__ = "portfolio_transactions"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    portfolio_id = Column(UUID(as_uuid=True), ForeignKey("portfolios.id"), nullable=False)
    symbol = Column(String(20), nullable=False)
    transaction_type = Column(String(20), nullable=False)  # "buy", "sell", "dividend", "split"
    quantity = Column(Integer, nullable=False)
    price = Column(Numeric(10, 4), nullable=False)
    amount = Column(Numeric(15, 2), nullable=False)
    commission = Column(Numeric(10, 4), default=0, nullable=False)
    fees = Column(Numeric(10, 4), default=0, nullable=False)

    # Additional data
    transaction_date = Column(DateTime, nullable=False)
    settlement_date = Column(DateTime, nullable=True)
    order_id = Column(String(100), nullable=True)
    notes = Column(Text, nullable=True)
    metadata = Column(JSON, nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    # Relationships
    portfolio = relationship("Portfolio", back_populates="transactions")

    def __repr__(self) -> str:
        return f"<PortfolioTransaction(id={self.id}, portfolio_id={self.portfolio_id}, symbol={self.symbol})>"


class PortfolioDailyStats(Base):
    __tablename__ = "portfolio_daily_stats"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    portfolio_id = Column(UUID(as_uuid=True), ForeignKey("portfolios.id"), nullable=False)
    date = Column(DateTime, nullable=False)

    # Portfolio values
    total_value = Column(Numeric(15, 2), nullable=False)
    cash_value = Column(Numeric(15, 2), nullable=False)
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

    # Holdings summary
    positions_count = Column(Integer, default=0, nullable=False)
    holdings_data = Column(JSON, default=dict, nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    # Relationships
    portfolio = relationship("Portfolio", back_populates="daily_stats")

    def __repr__(self) -> str:
        return f"<PortfolioDailyStats(id={self.id}, portfolio_id={self.portfolio_id}, date={self.date})>"

    @property
    def cash_percentage(self) -> float:
        """Get cash percentage"""
        if self.total_value and self.total_value > 0:
            return float((self.cash_value / self.total_value) * 100)
        return 0.0