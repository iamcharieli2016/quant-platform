"""
Database configuration and session management
"""

from typing import AsyncGenerator
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase
import structlog

from app.core.config import settings
from app.core.exceptions import DatabaseError

logger = structlog.get_logger()


class Base(DeclarativeBase):
    """Base class for all database models"""
    pass


# Create async engine for PostgreSQL
engine = create_async_engine(
    settings.DATABASE_URL,
    pool_size=settings.DATABASE_POOL_SIZE,
    max_overflow=settings.DATABASE_MAX_OVERFLOW,
    pool_pre_ping=settings.DATABASE_POOL_PRE_PING,
    echo=settings.DEBUG,
    future=True,
)

# Create async session factory
AsyncSessionLocal = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=True,
    autocommit=False,
)

# Create TimescaleDB engine
timescale_engine = create_async_engine(
    settings.TIMESCALE_DB_URL,
    pool_size=settings.DATABASE_POOL_SIZE,
    max_overflow=settings.DATABASE_MAX_OVERFLOW,
    pool_pre_ping=settings.DATABASE_POOL_PRE_PING,
    echo=settings.DEBUG,
    future=True,
)

# Create TimescaleDB session factory
TimescaleSessionLocal = async_sessionmaker(
    timescale_engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=True,
    autocommit=False,
)


async def init_db() -> None:
    """Initialize database tables"""
    try:
        async with engine.begin() as conn:
            # Create all tables
            await conn.run_sync(Base.metadata.create_all)
        logger.info("Database tables created successfully")

        # Initialize TimescaleDB
        await init_timescale_db()

    except Exception as e:
        logger.error("Failed to initialize database", error=str(e))
        raise DatabaseError(f"Database initialization failed: {str(e)}")


async def init_timescale_db() -> None:
    """Initialize TimescaleDB extensions and hypertables"""
    try:
        async with timescale_engine.begin() as conn:
            # Create TimescaleDB extension
            await conn.execute("CREATE EXTENSION IF NOT EXISTS timescaledb;")

            # Create hypertables for market data
            await conn.execute("""
                CREATE TABLE IF NOT EXISTS market_data_1min (
                    time TIMESTAMPTZ NOT NULL,
                    symbol VARCHAR(20) NOT NULL,
                    open DECIMAL(10, 4),
                    high DECIMAL(10, 4),
                    low DECIMAL(10, 4),
                    close DECIMAL(10, 4),
                    volume BIGINT,
                    amount DECIMAL(20, 4),
                    created_at TIMESTAMPTZ DEFAULT NOW()
                );
            """)

            # Create hypertable
            await conn.execute("""
                SELECT create_hypertable('market_data_1min', 'time', if_not_exists => TRUE);
            """)

            # Create index
            await conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_market_data_symbol_time
                ON market_data_1min (symbol, time DESC);
            """)

            # Create tick data table
            await conn.execute("""
                CREATE TABLE IF NOT EXISTS tick_data (
                    time TIMESTAMPTZ NOT NULL,
                    symbol VARCHAR(20) NOT NULL,
                    price DECIMAL(10, 4),
                    volume INT,
                    turnover DECIMAL(20, 4),
                    bid_price DECIMAL(10, 4),
                    bid_volume INT,
                    ask_price DECIMAL(10, 4),
                    ask_volume INT,
                    created_at TIMESTAMPTZ DEFAULT NOW()
                );
            """)

            # Create tick data hypertable
            await conn.execute("""
                SELECT create_hypertable('tick_data', 'time', if_not_exists => TRUE);
            """)

            # Create index for tick data
            await conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_tick_data_symbol_time
                ON tick_data (symbol, time DESC);
            """)

        logger.info("TimescaleDB tables and hypertables created successfully")

    except Exception as e:
        logger.error("Failed to initialize TimescaleDB", error=str(e))
        raise DatabaseError(f"TimescaleDB initialization failed: {str(e)}")


async def get_db_session() -> AsyncGenerator[AsyncSession, None]:
    """Get database session"""
    async with AsyncSessionLocal() as session:
        try:
            yield session
        except Exception as e:
            logger.error("Database session error", error=str(e))
            await session.rollback()
            raise DatabaseError(f"Database session error: {str(e)}")
        finally:
            await session.close()


async def get_timescale_session() -> AsyncGenerator[AsyncSession, None]:
    """Get TimescaleDB session"""
    async with TimescaleSessionLocal() as session:
        try:
            yield session
        except Exception as e:
            logger.error("TimescaleDB session error", error=str(e))
            await session.rollback()
            raise DatabaseError(f"TimescaleDB session error: {str(e)}")
        finally:
            await session.close()


async def close_db_connections() -> None:
    """Close database connections"""
    try:
        await engine.dispose()
        await timescale_engine.dispose()
        logger.info("Database connections closed")
    except Exception as e:
        logger.error("Error closing database connections", error=str(e))


# Import models to ensure they are registered with Base
from app.models import user, strategy, backtest, portfolio, market_data  # noqa