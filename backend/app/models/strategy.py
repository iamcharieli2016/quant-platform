"""
Strategy model and schemas
"""

from datetime import datetime
from typing import Optional, Dict, Any
from sqlalchemy import Column, Integer, String, Boolean, DateTime, Text, JSON, ForeignKey, Numeric
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
import uuid
import enum

from app.core.database import Base


class StrategyStatus(str, enum.Enum):
    """Strategy status enumeration"""
    DRAFT = "draft"
    ACTIVE = "active"
    INACTIVE = "inactive"
    TESTING = "testing"
    ERROR = "error"


class StrategyType(str, enum.Enum):
    """Strategy type enumeration"""
    TECHNICAL = "technical"
    FUNDAMENTAL = "fundamental"
    QUANTITATIVE = "quantitative"
    ML_BASED = "ml_based"
    HIGH_FREQUENCY = "high_frequency"


class Strategy(Base):
    __tablename__ = "strategies"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    name = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    code = Column(Text, nullable=False)  # Strategy code
    parameters = Column(JSON, default=dict, nullable=True)  # Strategy parameters
    status = Column(String(50), default=StrategyStatus.DRAFT, nullable=False)
    strategy_type = Column(String(50), default=StrategyType.TECHNICAL, nullable=False)

    # Strategy configuration
    initial_capital = Column(Numeric(15, 2), default=100000.00, nullable=False)
    commission = Column(Numeric(5, 4), default=0.001, nullable=False)  # 0.1%
    slippage = Column(Numeric(5, 4), default=0.0005, nullable=False)  # 0.05%

    # Risk management
    max_position_size = Column(Numeric(5, 4), default=0.1, nullable=False)  # 10%
    max_drawdown_threshold = Column(Numeric(5, 4), default=0.2, nullable=False)  # 20%
    stop_loss_percentage = Column(Numeric(5, 4), nullable=True)
    take_profit_percentage = Column(Numeric(5, 4), nullable=True)

    # Performance metrics
    total_return = Column(Numeric(10, 4), nullable=True)
    sharpe_ratio = Column(Numeric(8, 4), nullable=True)
    max_drawdown = Column(Numeric(8, 4), nullable=True)
    win_rate = Column(Numeric(5, 4), nullable=True)
    profit_factor = Column(Numeric(8, 4), nullable=True)

    # Metadata
    tags = Column(JSON, default=list, nullable=True)
    settings = Column(JSON, default=dict, nullable=True)
    version = Column(Integer, default=1, nullable=False)

    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    last_backtest_at = Column(DateTime, nullable=True)
    last_executed_at = Column(DateTime, nullable=True)

    # Relationships
    user = relationship("User", back_populates="strategies")
    backtests = relationship("Backtest", back_populates="strategy", cascade="all, delete-orphan")
    portfolio_allocations = relationship("PortfolioAllocation", back_populates="strategy")

    def __repr__(self) -> str:
        return f"<Strategy(id={self.id}, name={self.name}, status={self.status})>"

    @property
    def is_active(self) -> bool:
        """Check if strategy is active"""
        return self.status == StrategyStatus.ACTIVE

    @property
    def can_execute(self) -> bool:
        """Check if strategy can be executed"""
        return self.status in [StrategyStatus.ACTIVE, StrategyStatus.TESTING]

    def get_parameters_dict(self) -> Dict[str, Any]:
        """Get strategy parameters as dictionary"""
        return self.parameters or {}

    def update_parameters(self, params: Dict[str, Any]) -> None:
        """Update strategy parameters"""
        current_params = self.get_parameters_dict()
        current_params.update(params)
        self.parameters = current_params

    def get_risk_settings(self) -> Dict[str, Any]:
        """Get risk management settings"""
        return {
            "max_position_size": float(self.max_position_size),
            "max_drawdown_threshold": float(self.max_drawdown_threshold),
            "stop_loss_percentage": float(self.stop_loss_percentage) if self.stop_loss_percentage else None,
            "take_profit_percentage": float(self.take_profit_percentage) if self.take_profit_percentage else None,
        }

    def update_performance_metrics(self, metrics: Dict[str, Any]) -> None:
        """Update performance metrics"""
        if "total_return" in metrics:
            self.total_return = metrics["total_return"]
        if "sharpe_ratio" in metrics:
            self.sharpe_ratio = metrics["sharpe_ratio"]
        if "max_drawdown" in metrics:
            self.max_drawdown = metrics["max_drawdown"]
        if "win_rate" in metrics:
            self.win_rate = metrics["win_rate"]
        if "profit_factor" in metrics:
            self.profit_factor = metrics["profit_factor"]


class StrategyVersion(Base):
    __tablename__ = "strategy_versions"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    strategy_id = Column(UUID(as_uuid=True), ForeignKey("strategies.id"), nullable=False)
    version_number = Column(Integer, nullable=False)
    code = Column(Text, nullable=False)
    parameters = Column(JSON, default=dict, nullable=True)
    change_notes = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    # Relationships
    strategy = relationship("Strategy")

    def __repr__(self) -> str:
        return f"<StrategyVersion(strategy_id={self.strategy_id}, version={self.version_number})>"


class StrategyExecution(Base):
    __tablename__ = "strategy_executions"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    strategy_id = Column(UUID(as_uuid=True), ForeignKey("strategies.id"), nullable=False)
    execution_type = Column(String(50), nullable=False)  # "backtest", "live", "paper"
    status = Column(String(50), nullable=False)  # "running", "completed", "failed", "cancelled"

    # Execution parameters
    start_time = Column(DateTime, nullable=False)
    end_time = Column(DateTime, nullable=True)
    parameters = Column(JSON, default=dict, nullable=True)

    # Results
    result_summary = Column(JSON, nullable=True)
    error_message = Column(Text, nullable=True)

    # Performance metrics
    total_trades = Column(Integer, nullable=True)
    winning_trades = Column(Integer, nullable=True)
    losing_trades = Column(Integer, nullable=True)
    total_return = Column(Numeric(10, 4), nullable=True)
    sharpe_ratio = Column(Numeric(8, 4), nullable=True)
    max_drawdown = Column(Numeric(8, 4), nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    # Relationships
    strategy = relationship("Strategy")

    def __repr__(self) -> str:
        return f"<StrategyExecution(id={self.id}, strategy_id={self.strategy_id}, status={self.status})>"