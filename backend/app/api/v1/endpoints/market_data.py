"""
Market data endpoints
"""

from typing import Any, List, Optional
from datetime import datetime, timedelta
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_, or_
from pydantic import BaseModel, Field
import structlog
import pandas as pd

from app.core.database import get_db_session, get_timescale_session
from app.core.exceptions import ValidationError, NotFoundError
from app.api.v1.endpoints.auth import get_current_active_user
from app.models.user import User
from app.models.market_data import (
    StockInfo, IndexInfo, MarketDataDaily, MarketDataMinute, TickData,
    DataSource, MarketDataType, DataFrequency
)

router = APIRouter()
logger = structlog.get_logger()


# Pydantic models
class StockInfoResponse(BaseModel):
    id: UUID
    symbol: str
    name: str
    full_name: Optional[str]
    market: str
    market_type: Optional[str]
    list_date: Optional[datetime]
    delist_date: Optional[datetime]
    industry: Optional[str]
    sector: Optional[str]
    total_shares: Optional[float]
    float_shares: Optional[float]
    market_cap: Optional[float]
    is_active: bool
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class IndexInfoResponse(BaseModel):
    id: UUID
    symbol: str
    name: str
    full_name: Optional[str]
    market: str
    index_type: Optional[str]
    base_date: Optional[datetime]
    base_value: Optional[float]
    component_count: Optional[int]
    is_active: bool
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class MarketDataResponse(BaseModel):
    symbol: str
    date: datetime
    open: float
    high: float
    low: float
    close: float
    volume: float
    amount: Optional[float]
    change: Optional[float]
    change_pct: Optional[float]
    adj_close: Optional[float]
    data_source: str
    data_quality: str

    class Config:
        from_attributes = True


class MarketDataListResponse(BaseModel):
    data: List[MarketDataResponse]
    symbol: str
    start_date: datetime
    end_date: datetime
    count: int
    frequency: str


class MarketDataMinuteResponse(BaseModel):
    symbol: str
    time: datetime
    open: float
    high: float
    low: float
    close: float
    volume: float
    amount: Optional[float]
    data_source: str
    data_quality: str

    class Config:
        from_attributes = True


class MarketDataSearchRequest(BaseModel):
    symbols: List[str] = Field(..., description="List of symbols to search")
    start_date: datetime = Field(..., description="Start date")
    end_date: datetime = Field(..., description="End date")
    frequency: str = Field("1d", description="Data frequency")
    fields: Optional[List[str]] = Field(None, description="Fields to return")
    fill_missing: bool = Field(True, description="Fill missing dates")


@router.get("/stocks", response_model=List[StockInfoResponse])
async def list_stocks(
    skip: int = 0,
    limit: int = 100,
    market: Optional[str] = None,
    industry: Optional[str] = None,
    is_active: Optional[bool] = True,
    search: Optional[str] = None,
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_active_user),
) -> Any:
    """
    List stock basic information
    """
    query = select(StockInfo)

    if market:
        query = query.where(StockInfo.market == market)

    if industry:
        query = query.where(StockInfo.industry.ilike(f"%{industry}%"))

    if is_active is not None:
        query = query.where(StockInfo.is_active == is_active)

    if search:
        query = query.where(
            or_(
                StockInfo.symbol.ilike(f"%{search}%"),
                StockInfo.name.ilike(f"%{search}%"),
                StockInfo.full_name.ilike(f"%{search}%")
            )
        )

    query = query.order_by(StockInfo.symbol).offset(skip).limit(limit)

    result = await db.execute(query)
    stocks = result.scalars().all()

    return list(stocks)


@router.get("/stocks/{symbol}", response_model=StockInfoResponse)
async def get_stock_info(
    symbol: str,
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_active_user),
) -> Any:
    """
    Get stock basic information
    """
    result = await db.execute(
        select(StockInfo).where(StockInfo.symbol == symbol)
    )
    stock = result.scalar_one_or_none()

    if not stock:
        raise NotFoundError("Stock not found")

    return stock


@router.get("/indices", response_model=List[IndexInfoResponse])
async def list_indices(
    skip: int = 0,
    limit: int = 100,
    market: Optional[str] = None,
    is_active: Optional[bool] = True,
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_active_user),
) -> Any:
    """
    List index basic information
    """
    query = select(IndexInfo)

    if market:
        query = query.where(IndexInfo.market == market)

    if is_active is not None:
        query = query.where(IndexInfo.is_active == is_active)

    query = query.order_by(IndexInfo.symbol).offset(skip).limit(limit)

    result = await db.execute(query)
    indices = result.scalars().all()

    return list(indices)


@router.get("/indices/{symbol}", response_model=IndexInfoResponse)
async def get_index_info(
    symbol: str,
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_active_user),
) -> Any:
    """
    Get index basic information
    """
    result = await db.execute(
        select(IndexInfo).where(IndexInfo.symbol == symbol)
    )
    index = result.scalar_one_or_none()

    if not index:
        raise NotFoundError("Index not found")

    return index


@router.get("/daily/{symbol}", response_model=MarketDataListResponse)
async def get_daily_market_data(
    symbol: str,
    start_date: datetime = Query(..., description="Start date"),
    end_date: datetime = Query(..., description="End date"),
    fill_missing: bool = Query(True, description="Fill missing dates"),
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_active_user),
) -> Any:
    """
    Get daily market data for a symbol
    """
    if start_date > end_date:
        raise ValidationError("Start date must be before end date")

    # Limit date range to prevent excessive queries
    max_days = 365 * 5  # 5 years max
    if (end_date - start_date).days > max_days:
        raise ValidationError(f"Date range cannot exceed {max_days} days")

    result = await db.execute(
        select(MarketDataDaily).where(
            MarketDataDaily.symbol == symbol,
            MarketDataDaily.date >= start_date,
            MarketDataDaily.date <= end_date
        ).order_by(MarketDataDaily.date)
    )
    data = result.scalars().all()

    if not data:
        return MarketDataListResponse(
            data=[],
            symbol=symbol,
            start_date=start_date,
            end_date=end_date,
            count=0,
            frequency="1d"
        )

    return MarketDataListResponse(
        data=list(data),
        symbol=symbol,
        start_date=start_date,
        end_date=end_date,
        count=len(data),
        frequency="1d"
    )


@router.post("/daily/search", response_model=MarketDataListResponse)
async def search_daily_market_data(
    search_request: MarketDataSearchRequest,
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_active_user),
) -> Any:
    """
    Search daily market data for multiple symbols
    """
    if search_request.start_date > search_request.end_date:
        raise ValidationError("Start date must be before end date")

    # Limit symbols to prevent excessive queries
    if len(search_request.symbols) > 50:
        raise ValidationError("Cannot query more than 50 symbols at once")

    # Limit date range
    max_days = 365 * 2  # 2 years max for multiple symbols
    if (search_request.end_date - search_request.start_date).days > max_days:
        raise ValidationError(f"Date range cannot exceed {max_days} days for multiple symbols")

    result = await db.execute(
        select(MarketDataDaily).where(
            MarketDataDaily.symbol.in_(search_request.symbols),
            MarketDataDaily.date >= search_request.start_date,
            MarketDataDaily.date <= search_request.end_date
        ).order_by(MarketDataDaily.symbol, MarketDataDaily.date)
    )
    data = result.scalars().all()

    if not data:
        return MarketDataListResponse(
            data=[],
            symbol=",".join(search_request.symbols),
            start_date=search_request.start_date,
            end_date=search_request.end_date,
            count=0,
            frequency=search_request.frequency
        )

    return MarketDataListResponse(
        data=list(data),
        symbol=",".join(search_request.symbols),
        start_date=search_request.start_date,
        end_date=search_request.end_date,
        count=len(data),
        frequency=search_request.frequency
    )


@router.get("/minute/{symbol}", response_model=List[MarketDataMinuteResponse])
async def get_minute_market_data(
    symbol: str,
    start_time: datetime = Query(..., description="Start time"),
    end_time: datetime = Query(..., description="End time"),
    limit: int = Query(1000, le=5000, description="Maximum number of records"),
    db: AsyncSession = Depends(get_timescale_session),
    current_user: User = Depends(get_current_active_user),
) -> Any:
    """
    Get minute-level market data for a symbol
    """
    if start_time > end_time:
        raise ValidationError("Start time must be before end time")

    # Limit time range
    max_hours = 24  # 1 day max for minute data
    if (end_time - start_time).total_seconds() / 3600 > max_hours:
        raise ValidationError(f"Time range cannot exceed {max_hours} hours for minute data")

    result = await db.execute(
        select(MarketDataMinute).where(
            MarketDataMinute.symbol == symbol,
            MarketDataMinute.time >= start_time,
            MarketDataMinute.time <= end_time
        ).order_by(MarketDataMinute.time).limit(limit)
    )
    data = result.scalars().all()

    return list(data)


@router.get("/tick/{symbol}", response_model=List[dict])
async def get_tick_data(
    symbol: str,
    start_time: datetime = Query(..., description="Start time"),
    end_time: datetime = Query(..., description="End time"),
    limit: int = Query(1000, le=5000, description="Maximum number of records"),
    db: AsyncSession = Depends(get_timescale_session),
    current_user: User = Depends(get_current_active_user),
) -> Any:
    """
    Get tick data for a symbol
    """
    if start_time > end_time:
        raise ValidationError("Start time must be before end time")

    # Limit time range
    max_minutes = 60  # 1 hour max for tick data
    if (end_time - start_time).total_seconds() / 60 > max_minutes:
        raise ValidationError(f"Time range cannot exceed {max_minutes} minutes for tick data")

    result = await db.execute(
        select(TickData).where(
            TickData.symbol == symbol,
            TickData.time >= start_time,
            TickData.time <= end_time
        ).order_by(TickData.time).limit(limit)
    )
    data = result.scalars().all()

    # Convert to dict format
    return [
        {
            "symbol": tick.symbol,
            "time": tick.time.isoformat(),
            "price": float(tick.price),
            "volume": tick.volume,
            "turnover": float(tick.turnover) if tick.turnover else 0,
            "bid_price": float(tick.bid_price) if tick.bid_price else None,
            "bid_volume": tick.bid_volume,
            "ask_price": float(tick.ask_price) if tick.ask_price else None,
            "ask_volume": tick.ask_volume,
            "spread": tick.spread,
        }
        for tick in data
    ]


@router.get("/latest/{symbol}", response_model=MarketDataResponse)
async def get_latest_market_data(
    symbol: str,
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_active_user),
) -> Any:
    """
    Get latest market data for a symbol
    """
    result = await db.execute(
        select(MarketDataDaily).where(
            MarketDataDaily.symbol == symbol
        ).order_by(MarketDataDaily.date.desc()).limit(1)
    )
    data = result.scalar_one_or_none()

    if not data:
        raise NotFoundError("No market data found for symbol")

    return data


@router.get("/symbols/search", response_model=List[dict])
async def search_symbols(
    query: str = Query(..., description="Search query"),
    limit: int = Query(20, le=100, description="Maximum number of results"),
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_active_user),
) -> Any:
    """
    Search for symbols by name or symbol
    """
    if len(query) < 2:
        raise ValidationError("Search query must be at least 2 characters")

    # Search in both stocks and indices
    stock_result = await db.execute(
        select(StockInfo).where(
            and_(
                StockInfo.is_active == True,
                or_(
                    StockInfo.symbol.ilike(f"%{query}%"),
                    StockInfo.name.ilike(f"%{query}%"),
                    StockInfo.full_name.ilike(f"%{query}%")
                )
            )
        ).order_by(StockInfo.symbol).limit(limit // 2)
    )
    stocks = stock_result.scalars().all()

    index_result = await db.execute(
        select(IndexInfo).where(
            and_(
                IndexInfo.is_active == True,
                or_(
                    IndexInfo.symbol.ilike(f"%{query}%"),
                    IndexInfo.name.ilike(f"%{query}%"),
                    IndexInfo.full_name.ilike(f"%{query}%")
                )
            )
        ).order_by(IndexInfo.symbol).limit(limit // 2)
    )
    indices = index_result.scalars().all()

    results = []

    # Add stocks
    for stock in stocks:
        results.append({
            "symbol": stock.symbol,
            "name": stock.name,
            "type": "stock",
            "market": stock.market,
            "industry": stock.industry,
            "sector": stock.sector,
        })

    # Add indices
    for index in indices:
        results.append({
            "symbol": index.symbol,
            "name": index.name,
            "type": "index",
            "market": index.market,
        })

    return results


@router.get("/market-overview", response_model=dict)
async def get_market_overview(
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_active_user),
) -> Any:
    """
    Get market overview statistics
    """
    # Get today's date
    today = datetime.now().date()

    # Get market statistics
    # Total active stocks
    total_stocks_result = await db.execute(
        select(func.count(StockInfo.id)).where(StockInfo.is_active == True)
    )
    total_stocks = total_stocks_result.scalar()

    # Total active indices
    total_indices_result = await db.execute(
        select(func.count(IndexInfo.id)).where(IndexInfo.is_active == True)
    )
    total_indices = total_indices_result.scalar()

    # Recent market data records
    recent_data_result = await db.execute(
        select(func.count(MarketDataDaily.id)).where(
            MarketDataDaily.date >= today - timedelta(days=1)
        )
    )
    recent_records = recent_data_result.scalar()

    # Data sources
    data_sources_result = await db.execute(
        select(MarketDataDaily.data_source, func.count(MarketDataDaily.id))
        .group_by(MarketDataDaily.data_source)
    )
    data_sources = dict(data_sources_result.fetchall())

    return {
        "total_stocks": total_stocks,
        "total_indices": total_indices,
        "recent_records": recent_records,
        "data_sources": data_sources,
        "last_updated": datetime.now().isoformat()
    }


@router.get("/statistics", response_model=dict)
async def get_data_statistics(
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_active_user),
) -> Any:
    """
    Get data collection statistics
    """
    # Daily data statistics
    daily_stats_result = await db.execute(
        select(
            func.count(MarketDataDaily.id),
            func.min(MarketDataDaily.date),
            func.max(MarketDataDaily.date),
            func.count(func.distinct(MarketDataDaily.symbol))
        )
    )
    daily_stats = daily_stats_result.fetchone()

    # Symbol coverage
    symbols_with_data_result = await db.execute(
        select(func.count(func.distinct(MarketDataDaily.symbol)))
    )
    symbols_with_data = symbols_with_data_result.scalar()

    # Date range
    date_range_result = await db.execute(
        select(
            func.min(MarketDataDaily.date),
            func.max(MarketDataDaily.date)
        )
    )
    min_date, max_date = date_range_result.fetchone()

    return {
        "daily_data": {
            "total_records": daily_stats[0] if daily_stats[0] else 0,
            "min_date": min_date.isoformat() if min_date else None,
            "max_date": max_date.isoformat() if max_date else None,
            "unique_symbols": daily_stats[3] if daily_stats[3] else 0,
        },
        "coverage": {
            "symbols_with_data": symbols_with_data,
            "coverage_percentage": (symbols_with_data / total_stocks * 100) if total_stocks > 0 else 0
        },
        "last_updated": datetime.now().isoformat()
    }