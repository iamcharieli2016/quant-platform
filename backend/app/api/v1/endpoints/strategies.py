"""
Strategy management endpoints
"""

from typing import Any, List, Optional
from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from pydantic import BaseModel, Field
import structlog

from app.core.database import get_db_session
from app.core.exceptions import ValidationError, NotFoundError
from app.api.v1.endpoints.auth import get_current_active_user
from app.models.user import User
from app.models.strategy import Strategy, StrategyStatus, StrategyType, StrategyVersion
from app.services.backtest_engine import backtest_service

router = APIRouter()
logger = structlog.get_logger()


# Pydantic models
class StrategyCreate(BaseModel):
    name: str = Field(..., description="Strategy name")
    description: Optional[str] = Field(None, description="Strategy description")
    code: str = Field(..., description="Strategy code")
    strategy_type: StrategyType = Field(StrategyType.TECHNICAL, description="Strategy type")
    parameters: Optional[dict] = Field({}, description="Strategy parameters")
    initial_capital: float = Field(100000.0, description="Initial capital")
    commission: float = Field(0.001, description="Commission rate")
    slippage: float = Field(0.0005, description="Slippage rate")
    max_position_size: float = Field(0.1, description="Maximum position size")
    max_drawdown_threshold: float = Field(0.2, description="Maximum drawdown threshold")
    stop_loss_percentage: Optional[float] = Field(None, description="Stop loss percentage")
    take_profit_percentage: Optional[float] = Field(None, description="Take profit percentage")


class StrategyUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    parameters: Optional[dict] = None
    max_position_size: Optional[float] = None
    max_drawdown_threshold: Optional[float] = None
    stop_loss_percentage: Optional[float] = None
    take_profit_percentage: Optional[float] = None


class StrategyCodeUpdate(BaseModel):
    code: str = Field(..., description="New strategy code")
    change_notes: Optional[str] = Field(None, description="Change notes")


class StrategyResponse(BaseModel):
    id: UUID
    user_id: UUID
    name: str
    description: Optional[str]
    strategy_type: str
    status: str
    parameters: Optional[dict]
    initial_capital: float
    commission: float
    slippage: float
    max_position_size: float
    max_drawdown_threshold: float
    stop_loss_percentage: Optional[float]
    take_profit_percentage: Optional[float]
    total_return: Optional[float]
    sharpe_ratio: Optional[float]
    max_drawdown: Optional[float]
    win_rate: Optional[float]
    profit_factor: Optional[float]
    version: int
    created_at: datetime
    updated_at: datetime
    last_backtest_at: Optional[datetime]

    class Config:
        from_attributes = True


class StrategyListResponse(BaseModel):
    strategies: List[StrategyResponse]
    total: int
    page: int
    page_size: int


class StrategyExecutionRequest(BaseModel):
    symbols: List[str] = Field(..., description="Symbols to test")
    start_date: datetime = Field(..., description="Start date")
    end_date: datetime = Field(..., description="End date")
    parameters: Optional[dict] = Field({}, description="Strategy parameters")
    initial_capital: Optional[float] = Field(100000.0, description="Initial capital")


class StrategyExecutionResponse(BaseModel):
    strategy_id: UUID
    status: str
    message: str
    results: Optional[dict] = None
    execution_time: Optional[float] = None


@router.post("/", response_model=StrategyResponse, status_code=status.HTTP_201_CREATED)
async def create_strategy(
    strategy_data: StrategyCreate,
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_active_user),
) -> Any:
    """
    Create a new strategy
    """
    logger.info(
        "Creating strategy",
        user_id=str(current_user.id),
        name=strategy_data.name
    )

    # Validate strategy code (basic validation)
    if not strategy_data.code.strip():
        raise ValidationError("Strategy code cannot be empty")

    # Create strategy
    strategy = Strategy(
        user_id=current_user.id,
        name=strategy_data.name,
        description=strategy_data.description,
        code=strategy_data.code,
        strategy_type=strategy_data.strategy_type,
        parameters=strategy_data.parameters,
        initial_capital=strategy_data.initial_capital,
        commission=strategy_data.commission,
        slippage=strategy_data.slippage,
        max_position_size=strategy_data.max_position_size,
        max_drawdown_threshold=strategy_data.max_drawdown_threshold,
        stop_loss_percentage=strategy_data.stop_loss_percentage,
        take_profit_percentage=strategy_data.take_profit_percentage,
        status=StrategyStatus.DRAFT
    )

    db.add(strategy)
    await db.commit()
    await db.refresh(strategy)

    logger.info("Strategy created", strategy_id=str(strategy.id))

    return strategy


@router.get("/", response_model=StrategyListResponse)
async def list_strategies(
    skip: int = 0,
    limit: int = 50,
    status: Optional[str] = None,
    strategy_type: Optional[str] = None,
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_active_user),
) -> Any:
    """
    List strategies for the current user
    """
    query = select(Strategy).where(Strategy.user_id == current_user.id)

    if status:
        query = query.where(Strategy.status == status)

    if strategy_type:
        query = query.where(Strategy.strategy_type == strategy_type)

    query = query.order_by(Strategy.created_at.desc()).offset(skip).limit(limit)

    result = await db.execute(query)
    strategies = result.scalars().all()

    # Get total count
    count_query = select(func.count(Strategy.id)).where(Strategy.user_id == current_user.id)
    if status:
        count_query = count_query.where(Strategy.status == status)
    if strategy_type:
        count_query = count_query.where(Strategy.strategy_type == strategy_type)

    total_result = await db.execute(count_query)
    total = total_result.scalar()

    return StrategyListResponse(
        strategies=list(strategies),
        total=total,
        page=skip // limit + 1,
        page_size=limit,
    )


@router.get("/{strategy_id}", response_model=StrategyResponse)
async def get_strategy(
    strategy_id: UUID,
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_active_user),
) -> Any:
    """
    Get strategy details
    """
    result = await db.execute(
        select(Strategy).where(
            Strategy.id == strategy_id,
            Strategy.user_id == current_user.id
        )
    )
    strategy = result.scalar_one_or_none()

    if not strategy:
        raise NotFoundError("Strategy not found")

    return strategy


@router.get("/{strategy_id}/code", response_model=dict)
async def get_strategy_code(
    strategy_id: UUID,
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_active_user),
) -> Any:
    """
    Get strategy code
    """
    result = await db.execute(
        select(Strategy).where(
            Strategy.id == strategy_id,
            Strategy.user_id == current_user.id
        )
    )
    strategy = result.scalar_one_or_none()

    if not strategy:
        raise NotFoundError("Strategy not found")

    return {
        "id": str(strategy.id),
        "name": strategy.name,
        "code": strategy.code,
        "version": strategy.version,
        "updated_at": strategy.updated_at.isoformat() if strategy.updated_at else None
    }


@router.put("/{strategy_id}", response_model=StrategyResponse)
async def update_strategy(
    strategy_id: UUID,
    strategy_data: StrategyUpdate,
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_active_user),
) -> Any:
    """
    Update strategy (basic information only)
    """
    result = await db.execute(
        select(Strategy).where(
            Strategy.id == strategy_id,
            Strategy.user_id == current_user.id
        )
    )
    strategy = result.scalar_one_or_none()

    if not strategy:
        raise NotFoundError("Strategy not found")

    # Update fields
    update_data = strategy_data.dict(exclude_unset=True)
    for field, value in update_data.items():
        setattr(strategy, field, value)

    await db.commit()
    await db.refresh(strategy)

    logger.info("Strategy updated", strategy_id=str(strategy.id))

    return strategy


@router.put("/{strategy_id}/code", response_model=StrategyResponse)
async def update_strategy_code(
    strategy_id: UUID,
    code_update: StrategyCodeUpdate,
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_active_user),
) -> Any:
    """
    Update strategy code (creates new version)
    """
    result = await db.execute(
        select(Strategy).where(
            Strategy.id == strategy_id,
            Strategy.user_id == current_user.id
        )
    )
    strategy = result.scalar_one_or_none()

    if not strategy:
        raise NotFoundError("Strategy not found")

    # Create version record for current code
    version = StrategyVersion(
        strategy_id=strategy_id,
        version_number=strategy.version,
        code=strategy.code,
        parameters=strategy.parameters,
        change_notes=code_update.change_notes or "Code update"
    )
    db.add(version)

    # Update strategy code and increment version
    strategy.code = code_update.code
    strategy.version += 1
    strategy.status = StrategyStatus.DRAFT  # Reset to draft after code change

    await db.commit()
    await db.refresh(strategy)

    logger.info(
        "Strategy code updated",
        strategy_id=str(strategy.id),
        new_version=strategy.version
    )

    return strategy


@router.post("/{strategy_id}/activate", response_model=StrategyResponse)
async def activate_strategy(
    strategy_id: UUID,
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_active_user),
) -> Any:
    """
    Activate a strategy
    """
    result = await db.execute(
        select(Strategy).where(
            Strategy.id == strategy_id,
            Strategy.user_id == current_user.id
        )
    )
    strategy = result.scalar_one_or_none()

    if not strategy:
        raise NotFoundError("Strategy not found")

    # Validate strategy code before activation
    if not strategy.code.strip():
        raise ValidationError("Strategy code is empty")

    strategy.status = StrategyStatus.ACTIVE
    await db.commit()
    await db.refresh(strategy)

    logger.info("Strategy activated", strategy_id=str(strategy.id))

    return strategy


@router.post("/{strategy_id}/deactivate", response_model=StrategyResponse)
async def deactivate_strategy(
    strategy_id: UUID,
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_active_user),
) -> Any:
    """
    Deactivate a strategy
    """
    result = await db.execute(
        select(Strategy).where(
            Strategy.id == strategy_id,
            Strategy.user_id == current_user.id
        )
    )
    strategy = result.scalar_one_or_none()

    if not strategy:
        raise NotFoundError("Strategy not found")

    strategy.status = StrategyStatus.INACTIVE
    await db.commit()
    await db.refresh(strategy)

    logger.info("Strategy deactivated", strategy_id=str(strategy.id))

    return strategy


@router.post("/{strategy_id}/test", response_model=StrategyExecutionResponse)
async def test_strategy(
    strategy_id: UUID,
    test_request: StrategyExecutionRequest,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_active_user),
) -> Any:
    """
    Test a strategy with quick backtest
    """
    logger.info(
        "Testing strategy",
        strategy_id=str(strategy_id),
        user_id=str(current_user.id)
    )

    # Get strategy
    result = await db.execute(
        select(Strategy).where(
            Strategy.id == strategy_id,
            Strategy.user_id == current_user.id
        )
    )
    strategy = result.scalar_one_or_none()

    if not strategy:
        raise NotFoundError("Strategy not found")

    if not strategy.code.strip():
        raise ValidationError("Strategy code is empty")

    # Start test in background
    background_tasks.add_task(
        _run_strategy_test,
        strategy_id=strategy_id,
        test_request=test_request,
        user_id=current_user.id
    )

    return StrategyExecutionResponse(
        strategy_id=strategy_id,
        status="running",
        message="Strategy test started successfully"
    )


async def _run_strategy_test(
    strategy_id: UUID,
    test_request: StrategyExecutionRequest,
    user_id: UUID
) -> None:
    """Run strategy test in background"""
    from app.core.database import AsyncSessionLocal, get_timescale_session

    async with AsyncSessionLocal() as db:
        try:
            # Get strategy
            result = await db.execute(
                select(Strategy).where(Strategy.id == strategy_id)
            )
            strategy = result.scalar_one_or_none()

            if not strategy:
                logger.error(f"Strategy not found: {strategy_id}")
                return

            # Update strategy status
            strategy.status = StrategyStatus.TESTING
            await db.commit()

            # Load market data (simplified - use shorter period for testing)
            test_start_date = test_request.start_date
            test_end_date = min(test_request.end_date, test_start_date + timedelta(days=30))

            async with get_timescale_session() as timescale_db:
                from app.api.v1.endpoints.backtests import _load_market_data
                market_data = await _load_market_data(
                    timescale_db,
                    test_request.symbols[:5],  # Limit to 5 symbols for testing
                    test_start_date,
                    test_end_date,
                    "1d"
                )

            if market_data.empty:
                raise ValidationError("No market data available for testing")

            # Create backtest engine for testing
            risk_parameters = {
                "max_position_size": float(strategy.max_position_size),
                "max_drawdown_threshold": float(strategy.max_drawdown_threshold),
                "stop_loss_percentage": float(strategy.stop_loss_percentage) if strategy.stop_loss_percentage else None,
                "take_profit_percentage": float(strategy.take_profit_percentage) if strategy.take_profit_percentage else None,
            }

            engine = await backtest_service.create_backtest_engine(
                backtest_id=f"test_{strategy_id}",
                initial_capital=test_request.initial_capital or float(strategy.initial_capital),
                commission=float(strategy.commission),
                slippage=float(strategy.slippage),
                risk_parameters=risk_parameters
            )

            # Run test backtest
            test_parameters = {**strategy.parameters, **test_request.parameters}
            results = await engine.run_backtest(
                market_data=market_data,
                strategy_code=strategy.code,
                parameters=test_parameters
            )

            # Update strategy with test results
            strategy.status = StrategyStatus.DRAFT
            strategy.last_backtest_at = datetime.now()

            # Update performance metrics from test
            if results.get('total_return') is not None:
                strategy.total_return = results['total_return']
            if results.get('sharpe_ratio') is not None:
                strategy.sharpe_ratio = results['sharpe_ratio']
            if results.get('max_drawdown') is not None:
                strategy.max_drawdown = results['max_drawdown']
            if results.get('win_rate') is not None:
                strategy.win_rate = results['win_rate']
            if results.get('profit_factor') is not None:
                strategy.profit_factor = results.get('profit_factor')

            await db.commit()

            logger.info(
                "Strategy test completed",
                strategy_id=str(strategy_id),
                total_return=results.get('total_return'),
                total_trades=results.get('total_trades')
            )

        except Exception as e:
            logger.error(f"Strategy test failed: {strategy_id}", error=str(e))

            # Update strategy status
            result = await db.execute(
                select(Strategy).where(Strategy.id == strategy_id)
            )
            strategy = result.scalar_one_or_none()

            if strategy:
                strategy.status = StrategyStatus.ERROR
                await db.commit()


@router.get("/{strategy_id}/versions", response_model=List[dict])
async def get_strategy_versions(
    strategy_id: UUID,
    skip: int = 0,
    limit: int = 20,
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_active_user),
) -> Any:
    """
    Get strategy version history
    """
    # Verify strategy ownership
    result = await db.execute(
        select(Strategy).where(
            Strategy.id == strategy_id,
            Strategy.user_id == current_user.id
        )
    )
    strategy = result.scalar_one_or_none()

    if not strategy:
        raise NotFoundError("Strategy not found")

    # Get versions
    versions_result = await db.execute(
        select(StrategyVersion)
        .where(StrategyVersion.strategy_id == strategy_id)
        .order_by(StrategyVersion.version_number.desc())
        .offset(skip)
        .limit(limit)
    )
    versions = versions_result.scalars().all()

    return [
        {
            "id": str(version.id),
            "version_number": version.version_number,
            "change_notes": version.change_notes,
            "created_at": version.created_at.isoformat() if version.created_at else None,
            "code_preview": version.code[:500] + "..." if len(version.code) > 500 else version.code,
        }
        for version in versions
    ]


@router.get("/{strategy_id}/versions/{version_number}", response_model=dict)
async def get_strategy_version(
    strategy_id: UUID,
    version_number: int,
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_active_user),
) -> Any:
    """
    Get specific strategy version
    """
    # Verify strategy ownership
    result = await db.execute(
        select(Strategy).where(
            Strategy.id == strategy_id,
            Strategy.user_id == current_user.id
        )
    )
    strategy = result.scalar_one_or_none()

    if not strategy:
        raise NotFoundError("Strategy not found")

    # Get version
    result = await db.execute(
        select(StrategyVersion).where(
            StrategyVersion.strategy_id == strategy_id,
            StrategyVersion.version_number == version_number
        )
    )
    version = result.scalar_one_or_none()

    if not version:
        raise NotFoundError("Strategy version not found")

    return {
        "id": str(version.id),
        "strategy_id": str(version.strategy_id),
        "version_number": version.version_number,
        "code": version.code,
        "parameters": version.parameters,
        "change_notes": version.change_notes,
        "created_at": version.created_at.isoformat() if version.created_at else None,
    }


@router.delete("/{strategy_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_strategy(
    strategy_id: UUID,
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_active_user),
) -> Any:
    """
    Delete a strategy
    """
    result = await db.execute(
        select(Strategy).where(
            Strategy.id == strategy_id,
            Strategy.user_id == current_user.id
        )
    )
    strategy = result.scalar_one_or_none()

    if not strategy:
        raise NotFoundError("Strategy not found")

    # Check if strategy has running backtests
    from app.models.backtest import BacktestStatus
    if strategy.status == StrategyStatus.ACTIVE:
        raise ValidationError("Cannot delete active strategy")

    await db.delete(strategy)
    await db.commit()

    logger.info("Strategy deleted", strategy_id=str(strategy_id))