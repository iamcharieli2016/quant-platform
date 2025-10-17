"""
Backtest management endpoints
"""

from typing import Any, List, Optional
from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from pydantic import BaseModel, Field
import structlog
import pandas as pd

from app.core.database import get_db_session, get_timescale_session
from app.core.exceptions import BacktestError, ValidationError, NotFoundError
from app.api.v1.endpoints.auth import get_current_active_user
from app.models.user import User
from app.models.backtest import Backtest, BacktestStatus, BacktestTrade, BacktestDailyStats
from app.models.market_data import MarketDataDaily
from app.services.backtest_engine import backtest_service

router = APIRouter()
logger = structlog.get_logger()


# Pydantic models
class BacktestCreate(BaseModel):
    name: str = Field(..., description="Backtest name")
    description: Optional[str] = Field(None, description="Backtest description")
    strategy_id: UUID = Field(..., description="Strategy ID")
    symbols: List[str] = Field(..., description="List of symbols to backtest")
    start_date: datetime = Field(..., description="Backtest start date")
    end_date: datetime = Field(..., description="Backtest end date")
    initial_capital: float = Field(100000.0, description="Initial capital")
    commission: float = Field(0.001, description="Commission rate")
    slippage: float = Field(0.0005, description="Slippage rate")
    data_frequency: str = Field("1d", description="Data frequency")
    benchmark_symbol: Optional[str] = Field("000001.SH", description="Benchmark symbol")
    max_position_size: float = Field(0.1, description="Maximum position size")
    max_drawdown_threshold: float = Field(0.2, description="Maximum drawdown threshold")
    stop_loss_percentage: Optional[float] = Field(None, description="Stop loss percentage")
    take_profit_percentage: Optional[float] = Field(None, description="Take profit percentage")
    parameters: Optional[dict] = Field({}, description="Strategy parameters")


class BacktestUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    parameters: Optional[dict] = None


class BacktestResponse(BaseModel):
    id: UUID
    user_id: UUID
    strategy_id: UUID
    name: str
    description: Optional[str]
    status: str
    start_date: datetime
    end_date: datetime
    initial_capital: float
    commission: float
    slippage: float
    symbols: List[str]
    data_frequency: str
    benchmark_symbol: Optional[str]
    max_position_size: float
    max_drawdown_threshold: float
    stop_loss_percentage: Optional[float]
    take_profit_percentage: Optional[float]
    parameters: Optional[dict]
    total_return: Optional[float]
    annualized_return: Optional[float]
    volatility: Optional[float]
    sharpe_ratio: Optional[float]
    max_drawdown: Optional[float]
    win_rate: Optional[float]
    total_trades: Optional[int]
    winning_trades: Optional[int]
    losing_trades: Optional[int]
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class BacktestListResponse(BaseModel):
    backtests: List[BacktestResponse]
    total: int
    page: int
    page_size: int


class BacktestExecutionRequest(BaseModel):
    backtest_id: UUID
    strategy_code: str = Field(..., description="Strategy code to execute")
    parameters: Optional[dict] = Field({}, description="Strategy parameters")


class BacktestExecutionResponse(BaseModel):
    backtest_id: UUID
    status: str
    message: str
    task_id: Optional[str] = None


class BacktestResultsResponse(BaseModel):
    backtest_id: UUID
    status: str
    results: Optional[dict] = None
    error_message: Optional[str] = None
    execution_time: Optional[float] = None


class BacktestStatusResponse(BaseModel):
    backtest_id: UUID
    is_running: bool
    current_time: Optional[datetime]
    portfolio_value: float
    current_capital: float
    positions_count: int
    orders_count: int
    trades_count: int
    progress: float


@router.post("/", response_model=BacktestResponse, status_code=status.HTTP_201_CREATED)
async def create_backtest(
    backtest_data: BacktestCreate,
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_active_user),
) -> Any:
    """
    Create a new backtest
    """
    logger.info(
        "Creating backtest",
        user_id=str(current_user.id),
        name=backtest_data.name,
        symbols=backtest_data.symbols
    )

    # Validate dates
    if backtest_data.start_date >= backtest_data.end_date:
        raise ValidationError("Start date must be before end date")

    # Create backtest
    backtest = Backtest(
        user_id=current_user.id,
        strategy_id=backtest_data.strategy_id,
        name=backtest_data.name,
        description=backtest_data.description,
        start_date=backtest_data.start_date,
        end_date=backtest_data.end_date,
        initial_capital=backtest_data.initial_capital,
        commission=backtest_data.commission,
        slippage=backtest_data.slippage,
        symbols=backtest_data.symbols,
        data_frequency=backtest_data.data_frequency,
        benchmark_symbol=backtest_data.benchmark_symbol,
        max_position_size=backtest_data.max_position_size,
        max_drawdown_threshold=backtest_data.max_drawdown_threshold,
        stop_loss_percentage=backtest_data.stop_loss_percentage,
        take_profit_percentage=backtest_data.take_profit_percentage,
        parameters=backtest_data.parameters,
        status=BacktestStatus.PENDING
    )

    db.add(backtest)
    await db.commit()
    await db.refresh(backtest)

    logger.info("Backtest created", backtest_id=str(backtest.id))

    return backtest


@router.get("/", response_model=BacktestListResponse)
async def list_backtests(
    skip: int = 0,
    limit: int = 50,
    status: Optional[str] = None,
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_active_user),
) -> Any:
    """
    List backtests for the current user
    """
    query = select(Backtest).where(Backtest.user_id == current_user.id)

    if status:
        query = query.where(Backtest.status == status)

    query = query.order_by(Backtest.created_at.desc()).offset(skip).limit(limit)

    result = await db.execute(query)
    backtests = result.scalars().all()

    # Get total count
    count_query = select(func.count(Backtest.id)).where(Backtest.user_id == current_user.id)
    if status:
        count_query = count_query.where(Backtest.status == status)

    total_result = await db.execute(count_query)
    total = total_result.scalar()

    return BacktestListResponse(
        backtests=list(backtests),
        total=total,
        page=skip // limit + 1,
        page_size=limit,
    )


@router.get("/{backtest_id}", response_model=BacktestResponse)
async def get_backtest(
    backtest_id: UUID,
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_active_user),
) -> Any:
    """
    Get backtest details
    """
    result = await db.execute(
        select(Backtest).where(
            Backtest.id == backtest_id,
            Backtest.user_id == current_user.id
        )
    )
    backtest = result.scalar_one_or_none()

    if not backtest:
        raise NotFoundError("Backtest not found")

    return backtest


@router.put("/{backtest_id}", response_model=BacktestResponse)
async def update_backtest(
    backtest_id: UUID,
    backtest_data: BacktestUpdate,
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_active_user),
) -> Any:
    """
    Update backtest (only if not running)
    """
    result = await db.execute(
        select(Backtest).where(
            Backtest.id == backtest_id,
            Backtest.user_id == current_user.id
        )
    )
    backtest = result.scalar_one_or_none()

    if not backtest:
        raise NotFoundError("Backtest not found")

    if backtest.status == BacktestStatus.RUNNING:
        raise ValidationError("Cannot update backtest while it's running")

    # Update fields
    update_data = backtest_data.dict(exclude_unset=True)
    for field, value in update_data.items():
        setattr(backtest, field, value)

    await db.commit()
    await db.refresh(backtest)

    logger.info("Backtest updated", backtest_id=str(backtest.id))

    return backtest


@router.delete("/{backtest_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_backtest(
    backtest_id: UUID,
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_active_user),
) -> Any:
    """
    Delete backtest (only if not running)
    """
    result = await db.execute(
        select(Backtest).where(
            Backtest.id == backtest_id,
            Backtest.user_id == current_user.id
        )
    )
    backtest = result.scalar_one_or_none()

    if not backtest:
        raise NotFoundError("Backtest not found")

    if backtest.status == BacktestStatus.RUNNING:
        raise ValidationError("Cannot delete backtest while it's running")

    await db.delete(backtest)
    await db.commit()

    logger.info("Backtest deleted", backtest_id=str(backtest_id))


@router.post("/{backtest_id}/execute", response_model=BacktestExecutionResponse)
async def execute_backtest(
    backtest_id: UUID,
    execution_request: BacktestExecutionRequest,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db_session),
    timescale_db: AsyncSession = Depends(get_timescale_session),
    current_user: User = Depends(get_current_active_user),
) -> Any:
    """
    Execute a backtest
    """
    logger.info(
        "Executing backtest",
        backtest_id=str(backtest_id),
        user_id=str(current_user.id)
    )

    # Get backtest
    result = await db.execute(
        select(Backtest).where(
            Backtest.id == backtest_id,
            Backtest.user_id == current_user.id
        )
    )
    backtest = result.scalar_one_or_none()

    if not backtest:
        raise NotFoundError("Backtest not found")

    if backtest.status == BacktestStatus.RUNNING:
        raise ValidationError("Backtest is already running")

    # Update status
    backtest.status = BacktestStatus.RUNNING
    backtest.start_time = datetime.now()
    await db.commit()

    # Start execution in background
    background_tasks.add_task(
        _run_backtest_execution,
        backtest_id=backtest_id,
        strategy_code=execution_request.strategy_code,
        parameters=execution_request.parameters,
        user_id=current_user.id
    )

    return BacktestExecutionResponse(
        backtest_id=backtest_id,
        status="running",
        message="Backtest execution started successfully",
        task_id=str(backtest_id)
    )


async def _run_backtest_execution(
    backtest_id: UUID,
    strategy_code: str,
    parameters: dict,
    user_id: UUID
) -> None:
    """Run backtest execution in background"""
    from app.core.database import AsyncSessionLocal, AsyncSession
    from app.core.database import get_timescale_session

    async with AsyncSessionLocal() as db:
        try:
            # Get backtest details
            result = await db.execute(
                select(Backtest).where(Backtest.id == backtest_id)
            )
            backtest = result.scalar_one_or_none()

            if not backtest:
                logger.error(f"Backtest not found: {backtest_id}")
                return

            # Get market data
            async with get_timescale_session() as timescale_db:
                market_data = await _load_market_data(
                    timescale_db,
                    backtest.symbols,
                    backtest.start_date,
                    backtest.end_date,
                    backtest.data_frequency
                )

            if market_data.empty:
                raise ValidationError("No market data available for the specified period")

            # Create backtest engine
            risk_parameters = {
                "max_position_size": backtest.max_position_size,
                "max_drawdown_threshold": backtest.max_drawdown_threshold,
                "stop_loss_percentage": backtest.stop_loss_percentage,
                "take_profit_percentage": backtest.take_profit_percentage,
            }

            engine = await backtest_service.create_backtest_engine(
                backtest_id=str(backtest_id),
                initial_capital=float(backtest.initial_capital),
                commission=float(backtest.commission),
                slippage=float(backtest.slippage),
                risk_parameters=risk_parameters
            )

            # Run backtest
            results = await engine.run_backtest(
                market_data=market_data,
                strategy_code=strategy_code,
                parameters=parameters
            )

            # Update backtest with results
            backtest.status = BacktestStatus.COMPLETED
            backtest.end_time = datetime.now()
            backtest.duration_seconds = results.get('duration_seconds', 0)

            # Update performance metrics
            backtest.total_return = results.get('total_return')
            backtest.annualized_return = results.get('annualized_return')
            backtest.volatility = results.get('volatility')
            backtest.sharpe_ratio = results.get('sharpe_ratio')
            backtest.max_drawdown = results.get('max_drawdown')
            backtest.win_rate = results.get('win_rate')
            backtest.total_trades = results.get('total_trades')
            backtest.winning_trades = results.get('winning_trades')
            backtest.losing_trades = results.get('losing_trades')

            await db.commit()

            # Save trades and daily stats
            await _save_backtest_results(db, backtest_id, results)

            logger.info(
                "Backtest execution completed",
                backtest_id=str(backtest_id),
                total_return=results.get('total_return'),
                total_trades=results.get('total_trades')
            )

        except Exception as e:
            logger.error(f"Backtest execution failed: {backtest_id}", error=str(e))

            # Update backtest status to failed
            result = await db.execute(
                select(Backtest).where(Backtest.id == backtest_id)
            )
            backtest = result.scalar_one_or_none()

            if backtest:
                backtest.status = BacktestStatus.FAILED
                backtest.error_message = str(e)
                backtest.end_time = datetime.now()
                await db.commit()


async def _load_market_data(
    db: AsyncSession,
    symbols: List[str],
    start_date: datetime,
    end_date: datetime,
    frequency: str
) -> pd.DataFrame:
    """Load market data for backtest"""
    try:
        # For daily data, use regular PostgreSQL
        if frequency == "1d":
            result = await db.execute(
                select(MarketDataDaily).where(
                    MarketDataDaily.symbol.in_(symbols),
                    MarketDataDaily.date >= start_date,
                    MarketDataDaily.date <= end_date
                ).order_by(MarketDataDaily.date)
            )
            data = result.scalars().all()

            if not data:
                return pd.DataFrame()

            # Convert to DataFrame
            df = pd.DataFrame([
                {
                    'symbol': item.symbol,
                    'date': item.date,
                    'open': float(item.open),
                    'high': float(item.high),
                    'low': float(item.low),
                    'close': float(item.close),
                    'volume': float(item.volume),
                    'amount': float(item.amount) if item.amount else 0,
                }
                for item in data
            ])

            # Pivot to have symbols as columns
            df = df.pivot_table(
                index='date',
                columns='symbol',
                values=['open', 'high', 'low', 'close', 'volume', 'amount']
            )

            # Flatten column names
            df.columns = [f'{col[1]}_{col[0]}' for col in df.columns]

            return df

        else:
            # For higher frequency data, would use TimescaleDB
            # This is a placeholder for minute data implementation
            logger.warning(f"Frequency {frequency} not implemented yet")
            return pd.DataFrame()

    except Exception as e:
        logger.error("Failed to load market data", error=str(e))
        raise BacktestError(f"Failed to load market data: {str(e)}")


async def _save_backtest_results(
    db: AsyncSession,
    backtest_id: UUID,
    results: dict
) -> None:
    """Save backtest results to database"""
    try:
        # Save trades
        trades_data = results.get('trades', [])
        for trade_data in trades_data:
            trade = BacktestTrade(
                backtest_id=backtest_id,
                symbol=trade_data['symbol'],
                trade_type=trade_data['trade_type'],
                entry_time=datetime.fromisoformat(trade_data['entry_time']),
                entry_price=trade_data['entry_price'],
                quantity=trade_data['quantity'],
                pnl=trade_data.get('pnl', 0),
                commission=trade_data.get('commission', 0),
                entry_reason=trade_data.get('entry_reason', ''),
                metadata=trade_data.get('metadata', {})
            )
            db.add(trade)

        # Save daily stats
        daily_stats_data = results.get('daily_stats', [])
        for stats_data in daily_stats_data:
            daily_stats = BacktestDailyStats(
                backtest_id=backtest_id,
                date=datetime.fromisoformat(stats_data['date']),
                portfolio_value=stats_data['portfolio_value'],
                cash=stats_data['cash'],
                positions_value=stats_data['positions_value'],
                daily_return=stats_data.get('daily_return'),
                cumulative_return=stats_data.get('cumulative_return'),
                max_drawdown=stats_data.get('max_drawdown'),
                trades_count=stats_data.get('trades_count', 0),
                turnover=stats_data.get('turnover'),
                holdings=stats_data.get('positions', {})
            )
            db.add(daily_stats)

        await db.commit()

        logger.info(f"Backtest results saved: {backtest_id}")

    except Exception as e:
        logger.error(f"Failed to save backtest results: {backtest_id}", error=str(e))
        await db.rollback()
        raise


@router.get("/{backtest_id}/status", response_model=BacktestStatusResponse)
async def get_backtest_status(
    backtest_id: UUID,
    current_user: User = Depends(get_current_active_user),
) -> Any:
    """
    Get backtest execution status
    """
    try:
        status_info = await backtest_service.get_backtest_status(str(backtest_id))

        # Get backtest from database for additional info
        async with get_db_session() as db:
            result = await db.execute(
                select(Backtest).where(
                    Backtest.id == backtest_id,
                    Backtest.user_id == current_user.id
                )
            )
            backtest = result.scalar_one_or_none()

            if not backtest:
                raise NotFoundError("Backtest not found")

        # Calculate progress based on date range
        if backtest.start_time and backtest.status == BacktestStatus.RUNNING:
            # This is a simplified progress calculation
            # In a real implementation, you'd track progress more accurately
            progress = 50.0  # Placeholder
        else:
            progress = 100.0 if backtest.status == BacktestStatus.COMPLETED else 0.0

        return BacktestStatusResponse(
            backtest_id=backtest_id,
            is_running=status_info['is_running'],
            current_time=status_info.get('current_time'),
            portfolio_value=status_info['portfolio_value'],
            current_capital=status_info['current_capital'],
            positions_count=status_info['positions_count'],
            orders_count=status_info['orders_count'],
            trades_count=status_info['trades_count'],
            progress=progress
        )

    except BacktestError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e)
        )


@router.get("/{backtest_id}/results", response_model=BacktestResultsResponse)
async def get_backtest_results(
    backtest_id: UUID,
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_active_user),
) -> Any:
    """
    Get backtest results
    """
    result = await db.execute(
        select(Backtest).where(
            Backtest.id == backtest_id,
            Backtest.user_id == current_user.id
        )
    )
    backtest = result.scalar_one_or_none()

    if not backtest:
        raise NotFoundError("Backtest not found")

    if backtest.status != BacktestStatus.COMPLETED:
        return BacktestResultsResponse(
            backtest_id=backtest_id,
            status=backtest.status,
            results=None,
            error_message="Backtest is not completed yet"
        )

    # Get trades
    trades_result = await db.execute(
        select(BacktestTrade).where(BacktestTrade.backtest_id == backtest_id)
    )
    trades = trades_result.scalars().all()

    # Get daily stats
    stats_result = await db.execute(
        select(BacktestDailyStats).where(BacktestDailyStats.backtest_id == backtest_id)
        .order_by(BacktestDailyStats.date)
    )
    daily_stats = stats_result.scalars().all()

    # Build results
    results = {
        "performance_metrics": {
            "total_return": float(backtest.total_return) if backtest.total_return else 0,
            "annualized_return": float(backtest.annualized_return) if backtest.annualized_return else 0,
            "volatility": float(backtest.volatility) if backtest.volatility else 0,
            "sharpe_ratio": float(backtest.sharpe_ratio) if backtest.sharpe_ratio else 0,
            "max_drawdown": float(backtest.max_drawdown) if backtest.max_drawdown else 0,
            "win_rate": float(backtest.win_rate) if backtest.win_rate else 0,
        },
        "trading_statistics": {
            "total_trades": backtest.total_trades or 0,
            "winning_trades": backtest.winning_trades or 0,
            "losing_trades": backtest.losing_trades or 0,
        },
        "trades": [
            {
                "symbol": trade.symbol,
                "trade_type": trade.trade_type,
                "entry_time": trade.entry_time.isoformat() if trade.entry_time else None,
                "entry_price": float(trade.entry_price) if trade.entry_price else 0,
                "quantity": trade.quantity,
                "pnl": float(trade.pnl) if trade.pnl else 0,
                "commission": float(trade.commission) if trade.commission else 0,
            }
            for trade in trades
        ],
        "daily_stats": [
            {
                "date": stat.date.isoformat(),
                "portfolio_value": float(stat.portfolio_value),
                "cash": float(stat.cash),
                "positions_value": float(stat.positions_value),
                "daily_return": float(stat.daily_return) if stat.daily_return else 0,
                "cumulative_return": float(stat.cumulative_return) if stat.cumulative_return else 0,
                "max_drawdown": float(stat.max_drawdown) if stat.max_drawdown else 0,
                "trades_count": stat.trades_count,
            }
            for stat in daily_stats
        ],
        "execution_info": {
            "duration_seconds": backtest.duration_seconds,
            "start_time": backtest.start_time.isoformat() if backtest.start_time else None,
            "end_time": backtest.end_time.isoformat() if backtest.end_time else None,
        }
    }

    return BacktestResultsResponse(
        backtest_id=backtest_id,
        status=backtest.status,
        results=results,
        execution_time=backtest.duration_seconds
    )


@router.post("/{backtest_id}/stop", response_model=dict)
async def stop_backtest(
    backtest_id: UUID,
    current_user: User = Depends(get_current_active_user),
) -> Any:
    """
    Stop a running backtest
    """
    try:
        await backtest_service.stop_backtest(str(backtest_id))

        # Update database status
        async with get_db_session() as db:
            result = await db.execute(
                select(Backtest).where(
                    Backtest.id == backtest_id,
                    Backtest.user_id == current_user.id
                )
            )
            backtest = result.scalar_one_or_none()

            if backtest and backtest.status == BacktestStatus.RUNNING:
                backtest.status = BacktestStatus.CANCELLED
                backtest.end_time = datetime.now()
                await db.commit()

        return {"message": "Backtest stopped successfully"}

    except BacktestError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e)
        )


@router.get("/{backtest_id}/trades", response_model=List[dict])
async def get_backtest_trades(
    backtest_id: UUID,
    skip: int = 0,
    limit: int = 100,
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_active_user),
) -> Any:
    """
    Get backtest trades
    """
    # Verify backtest ownership
    result = await db.execute(
        select(Backtest).where(
            Backtest.id == backtest_id,
            Backtest.user_id == current_user.id
        )
    )
    backtest = result.scalar_one_or_none()

    if not backtest:
        raise NotFoundError("Backtest not found")

    # Get trades
    trades_result = await db.execute(
        select(BacktestTrade)
        .where(BacktestTrade.backtest_id == backtest_id)
        .order_by(BacktestTrade.entry_time.desc())
        .offset(skip)
        .limit(limit)
    )
    trades = trades_result.scalars().all()

    return [
        {
            "id": str(trade.id),
            "symbol": trade.symbol,
            "trade_type": trade.trade_type,
            "entry_time": trade.entry_time.isoformat() if trade.entry_time else None,
            "exit_time": trade.exit_time.isoformat() if trade.exit_time else None,
            "entry_price": float(trade.entry_price) if trade.entry_price else 0,
            "exit_price": float(trade.exit_price) if trade.exit_price else 0,
            "quantity": trade.quantity,
            "pnl": float(trade.pnl) if trade.pnl else 0,
            "pnl_percentage": float(trade.pnl_percentage) if trade.pnl_percentage else 0,
            "commission": float(trade.commission) if trade.commission else 0,
            "entry_reason": trade.entry_reason,
            "exit_reason": trade.exit_reason,
        }
        for trade in trades
    ]


@router.get("/{backtest_id}/daily-stats", response_model=List[dict])
async def get_backtest_daily_stats(
    backtest_id: UUID,
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_active_user),
) -> Any:
    """
    Get backtest daily statistics
    """
    # Verify backtest ownership
    result = await db.execute(
        select(Backtest).where(
            Backtest.id == backtest_id,
            Backtest.user_id == current_user.id
        )
    )
    backtest = result.scalar_one_or_none()

    if not backtest:
        raise NotFoundError("Backtest not found")

    # Get daily stats
    stats_result = await db.execute(
        select(BacktestDailyStats)
        .where(BacktestDailyStats.backtest_id == backtest_id)
        .order_by(BacktestDailyStats.date)
    )
    daily_stats = stats_result.scalars().all()

    return [
        {
            "date": stat.date.isoformat(),
            "portfolio_value": float(stat.portfolio_value),
            "cash": float(stat.cash),
            "positions_value": float(stat.positions_value),
            "daily_return": float(stat.daily_return) if stat.daily_return else 0,
            "cumulative_return": float(stat.cumulative_return) if stat.cumulative_return else 0,
            "daily_volatility": float(stat.daily_volatility) if stat.daily_volatility else 0,
            "max_drawdown": float(stat.max_drawdown) if stat.max_drawdown else 0,
            "trades_count": stat.trades_count,
            "turnover": float(stat.turnover) if stat.turnover else 0,
            "positions_count": stat.positions_count,
            "holdings": stat.holdings or {},
        }
        for stat in daily_stats
    ]