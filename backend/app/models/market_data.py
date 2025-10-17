"""
Market data models and schemas
"""

from datetime import datetime
from typing import Optional, Dict, Any
from sqlalchemy import Column, Integer, String, Boolean, DateTime, Text, JSON, Numeric, Index
from sqlalchemy.dialects.postgresql import UUID
import uuid
import enum

from app.core.database import Base


class DataSource(str, enum.Enum):
    """Data source enumeration"""
    TUSHARE = "tushare"
    SINA = "sina"
    NETEASE = "netease"
    TENCENT = "tencent"
    EASTMONEY = "eastmoney"
    MANUAL = "manual"


class MarketDataType(str, enum.Enum):
    """Market data type enumeration"""
    STOCK = "stock"
    INDEX = "index"
    FUND = "fund"
    FUTURES = "futures"
    OPTIONS = "options"
    BOND = "bond"


class DataFrequency(str, enum.Enum):
    """Data frequency enumeration"""
    TICK = "tick"
    MINUTE_1 = "1min"
    MINUTE_5 = "5min"
    MINUTE_15 = "15min"
    MINUTE_30 = "30min"
    HOUR_1 = "1h"
    DAILY = "1d"
    WEEKLY = "1w"
    MONTHLY = "1M"


class MarketDataQuality(str, enum.Enum):
    """Market data quality enumeration"""
    EXCELLENT = "excellent"
    GOOD = "good"
    FAIR = "fair"
    POOR = "poor"
    BAD = "bad"


class StockInfo(Base):
    """Stock basic information"""
    __tablename__ = "stock_info"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    symbol = Column(String(20), unique=True, nullable=False, index=True)
    name = Column(String(100), nullable=False)
    full_name = Column(String(200), nullable=True)

    # Basic information
    market = Column(String(50), nullable=False)  # "SH", "SZ", "BJ"
    market_type = Column(String(50), nullable=True)  # "主板", "科创板", "创业板", etc.
    list_date = Column(DateTime, nullable=True)
    delist_date = Column(DateTime, nullable=True)

    # Company information
    industry = Column(String(100), nullable=True)
    sector = Column(String(100), nullable=True)
    business_scope = Column(Text, nullable=True)

    # Financial metrics
    total_shares = Column(Numeric(20, 2), nullable=True)
    float_shares = Column(Numeric(20, 2), nullable=True)
    market_cap = Column(Numeric(20, 2), nullable=True)

    # Status
    is_active = Column(Boolean, default=True, nullable=False)

    # Metadata
    metadata = Column(JSON, nullable=True)

    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    def __repr__(self) -> str:
        return f"<StockInfo(symbol={self.symbol}, name={self.name})>"

    @property
    def is_listed(self) -> bool:
        """Check if stock is currently listed"""
        return self.is_active and self.delist_date is None


class IndexInfo(Base):
    """Index basic information"""
    __tablename__ = "index_info"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    symbol = Column(String(20), unique=True, nullable=False, index=True)
    name = Column(String(100), nullable=False)
    full_name = Column(String(200), nullable=True)

    # Index information
    market = Column(String(50), nullable=False)
    index_type = Column(String(50), nullable=True)  # "股票指数", "债券指数", etc.
    base_date = Column(DateTime, nullable=True)
    base_value = Column(Numeric(10, 4), nullable=True)

    # Component information
    component_count = Column(Integer, nullable=True)

    # Status
    is_active = Column(Boolean, default=True, nullable=False)

    # Metadata
    metadata = Column(JSON, nullable=True)

    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    def __repr__(self) -> str:
        return f"<IndexInfo(symbol={self.symbol}, name={self.name})>"


class MarketDataDaily(Base):
    """Daily market data"""
    __tablename__ = "market_data_daily"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    symbol = Column(String(20), nullable=False, index=True)
    date = Column(DateTime, nullable=False, index=True)

    # Price data
    open = Column(Numeric(10, 4), nullable=False)
    high = Column(Numeric(10, 4), nullable=False)
    low = Column(Numeric(10, 4), nullable=False)
    close = Column(Numeric(10, 4), nullable=False)

    # Volume data
    volume = Column(Numeric(20, 2), nullable=False)
    amount = Column(Numeric(20, 2), nullable=True)

    # Adjusted prices
    adj_open = Column(Numeric(10, 4), nullable=True)
    adj_high = Column(Numeric(10, 4), nullable=True)
    adj_low = Column(Numeric(10, 4), nullable=True)
    adj_close = Column(Numeric(10, 4), nullable=True)
    adj_factor = Column(Numeric(10, 6), nullable=True)

    # Additional data
    change = Column(Numeric(10, 4), nullable=True)
    change_pct = Column(Numeric(8, 4), nullable=True)

    # Data source and quality
    data_source = Column(String(50), default=DataSource.TUSHARE, nullable=False)
    data_quality = Column(String(20), default=MarketDataQuality.GOOD, nullable=False)

    # Metadata
    metadata = Column(JSON, nullable=True)

    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    __table_args__ = (
        Index('idx_symbol_date', 'symbol', 'date'),
        Index('idx_date_symbol', 'date', 'symbol'),
    )

    def __repr__(self) -> str:
        return f"<MarketDataDaily(symbol={self.symbol}, date={self.date}, close={self.close})>"

    @property
    def price_range(self) -> float:
        """Get price range (high - low)"""
        return float(self.high - self.low) if self.high and self.low else 0.0

    @property
    def is_limit_up(self) -> bool:
        """Check if stock hit limit up"""
        if self.change_pct is not None:
            return self.change_pct >= 9.9  # Approximate limit up
        return False

    @property
    def is_limit_down(self) -> bool:
        """Check if stock hit limit down"""
        if self.change_pct is not None:
            return self.change_pct <= -9.9  # Approximate limit down
        return False


class MarketDataMinute(Base):
    """Minute-level market data (stored in TimescaleDB)"""
    __tablename__ = "market_data_1min"

    symbol = Column(String(20), nullable=False, index=True)
    time = Column(DateTime, nullable=False, index=True)

    open = Column(Numeric(10, 4), nullable=False)
    high = Column(Numeric(10, 4), nullable=False)
    low = Column(Numeric(10, 4), nullable=False)
    close = Column(Numeric(10, 4), nullable=False)
    volume = Column(Numeric(20, 2), nullable=False)
    amount = Column(Numeric(20, 2), nullable=True)

    # Data source and quality
    data_source = Column(String(50), default=DataSource.TUSHARE, nullable=False)
    data_quality = Column(String(20), default=MarketDataQuality.GOOD, nullable=False)

    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    __table_args__ = (
        Index('idx_symbol_time', 'symbol', 'time'),
        Index('idx_time_symbol', 'time', 'symbol'),
        {'timescaledb_hypertable': {'time_column_name': 'time'}}
    )

    def __repr__(self) -> str:
        return f"<MarketDataMinute(symbol={self.symbol}, time={self.time}, close={self.close})>"


class TickData(Base):
    """Tick-by-tick market data (stored in TimescaleDB)"""
    __tablename__ = "tick_data"

    symbol = Column(String(20), nullable=False, index=True)
    time = Column(DateTime, nullable=False, index=True)

    # Price data
    price = Column(Numeric(10, 4), nullable=False)
    volume = Column(Integer, nullable=False)
    turnover = Column(Numeric(20, 2), nullable=True)

    # Bid/Ask data
    bid_price = Column(Numeric(10, 4), nullable=True)
    bid_volume = Column(Integer, nullable=True)
    ask_price = Column(Numeric(10, 4), nullable=True)
    ask_volume = Column(Integer, nullable=True)

    # Data source and quality
    data_source = Column(String(50), default=DataSource.TUSHARE, nullable=False)
    data_quality = Column(String(20), default=MarketDataQuality.GOOD, nullable=False)

    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    __table_args__ = (
        Index('idx_symbol_time', 'symbol', 'time'),
        Index('idx_time_symbol', 'time', 'symbol'),
        {'timescaledb_hypertable': {'time_column_name': 'time'}}
    )

    def __repr__(self) -> str:
        return f"<TickData(symbol={self.symbol}, time={self.time}, price={self.price})>"

    @property
    def spread(self) -> Optional[float]:
        """Get bid-ask spread"""
        if self.ask_price and self.bid_price:
            return float(self.ask_price - self.bid_price)
        return None


class DataCollectionTask(Base):
    """Data collection task tracking"""
    __tablename__ = "data_collection_tasks"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    task_name = Column(String(100), nullable=False)
    data_source = Column(String(50), nullable=False)
    data_type = Column(String(50), nullable=False)
    data_frequency = Column(String(20), nullable=False)

    # Task parameters
    symbols = Column(JSON, default=list, nullable=False)
    start_date = Column(DateTime, nullable=True)
    end_date = Column(DateTime, nullable=True)

    # Task status
    status = Column(String(50), nullable=False)  # "pending", "running", "completed", "failed"
    progress = Column(Numeric(5, 2), default=0, nullable=False)  # Percentage

    # Results
    records_collected = Column(Integer, default=0, nullable=False)
    records_failed = Column(Integer, default=0, nullable=False)
    error_message = Column(Text, nullable=True)

    # Configuration
    settings = Column(JSON, default=dict, nullable=True)

    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    started_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)

    def __repr__(self) -> str:
        return f"<DataCollectionTask(id={self.id}, task_name={self.task_name}, status={self.status})>"

    @property
    def is_completed(self) -> bool:
        """Check if task is completed"""
        return self.status == "completed"

    @property
    def is_running(self) -> bool:
        """Check if task is running"""
        return self.status == "running"

    @property
    def success_rate(self) -> float:
        """Get success rate"""
        total = self.records_collected + self.records_failed
        if total > 0:
            return (self.records_collected / total) * 100
        return 0.0


class MarketDataQualityCheck(Base):
    """Market data quality checks"""
    __tablename__ = "market_data_quality_checks"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    symbol = Column(String(20), nullable=False, index=True)
    data_date = Column(DateTime, nullable=False, index=True)
    data_frequency = Column(String(20), nullable=False)

    # Quality checks
    is_price_valid = Column(Boolean, nullable=False)
    is_volume_valid = Column(Boolean, nullable=False)
    is_continuous = Column(Boolean, nullable=False)
    is_complete = Column(Boolean, nullable=False)

    # Issues found
    issues = Column(JSON, default=list, nullable=True)

    # Overall quality
    overall_quality = Column(String(20), nullable=False)

    # Metadata
    check_parameters = Column(JSON, default=dict, nullable=True)

    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    __table_args__ = (
        Index('idx_symbol_date_frequency', 'symbol', 'data_date', 'data_frequency'),
    )

    def __repr__(self) -> str:
        return f"<MarketDataQualityCheck(symbol={self.symbol}, date={self.data_date}, quality={self.overall_quality})>"

    @property
    def has_issues(self) -> bool:
        """Check if data has issues"""
        return bool(self.issues) or not (self.is_price_valid and self.is_volume_valid and self.is_continuous and self.is_complete)