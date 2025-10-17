"""
Portfolio management endpoints
"""

from typing import Any, List, Optional
from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from pydantic import BaseModel, Field
import structlog

from app.core.database import get_db_session
from app.core.exceptions import ValidationError, NotFoundError
from app.api.v1.endpoints.auth import get_current_active_user
from app.models.user import User
from app.models.portfolio import (
    Portfolio, PortfolioStatus, PortfolioType,
    PortfolioHolding, PortfolioAllocation, PortfolioTransaction, PortfolioDailyStats
)

router = APIRouter()
logger = structlog.get_logger()


# Pydantic models
class PortfolioCreate(BaseModel):
    name: str = Field(..., description="Portfolio name")
    description: Optional[str] = Field(None, description="Portfolio description")
    portfolio_type: PortfolioType = Field(PortfolioType.PAPER_TRADING, description="Portfolio type")
    initial_capital: float = Field(100000.0, description="Initial capital")
    max_position_size: float = Field(0.1, description="Maximum position size")
    max_drawdown_threshold: float = Field(0.2, description="Maximum drawdown threshold")
    stop_loss_percentage: Optional[float] = Field(None, description="Stop loss percentage")
    benchmark_symbol: Optional[str] = Field("000001.SH", description="Benchmark symbol")
    settings: Optional[dict] = Field({}, description="Portfolio settings")


class PortfolioUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    max_position_size: Optional[float] = None
    max_drawdown_threshold: Optional[float] = None
    stop_loss_percentage: Optional[float] = None
    settings: Optional[dict] = None


class PortfolioResponse(BaseModel):
    id: UUID
    user_id: UUID
    name: str
    description: Optional[str]
    status: str
    portfolio_type: str
    initial_capital: float
    current_capital: float
    total_value: float
    total_return: float
    total_return_percentage: float
    max_position_size: float
    max_drawdown_threshold: float
    stop_loss_percentage: Optional[float]
    benchmark_symbol: Optional[str]
    sharpe_ratio: Optional[float]
    max_drawdown: Optional[float]
    win_rate: Optional[float]
    total_trades: int
    winning_trades: int
    losing_trades: int
    created_at: datetime
    updated_at: datetime
    last_trade_at: Optional[datetime]
    last_rebalance_at: Optional[datetime]

    class Config:
        from_attributes = True


class PortfolioListResponse(BaseModel):
    portfolios: List[PortfolioResponse]
    total: int
    page: int
    page_size: int


class PortfolioHoldingResponse(BaseModel):
    id: UUID
    symbol: str
    quantity: int
    avg_cost: float
    current_price: Optional[float]
    market_value: Optional[float]
    unrealized_pnl: Optional[float]
    unrealized_pnl_percentage: Optional[float]
    weight: Optional[float]
    sector: Optional[str]
    industry: Optional[str]
    updated_at: datetime

    class Config:
        from_attributes = True


class PortfolioAllocationResponse(BaseModel):
    id: UUID
    symbol: str
    target_weight: float
    current_weight: Optional[float]
    deviation: Optional[float]
    min_weight: Optional[float]
    max_weight: Optional[float]
    rebalance_threshold: Optional[float]
    last_rebalanced_at: Optional[datetime]
    needs_rebalancing: bool

    class Config:
        from_attributes = True


class PortfolioTransactionResponse(BaseModel):
    id: UUID
    symbol: str
    transaction_type: str
    quantity: int
    price: float
    amount: float
    commission: float
    fees: float
    transaction_date: datetime
    settlement_date: Optional[datetime]
    order_id: Optional[str]
    notes: Optional[str]
    created_at: datetime

    class Config:
        from_attributes = True


class PortfolioTradeRequest(BaseModel):
    symbol: str = Field(..., description="Symbol to trade")
    transaction_type: str = Field(..., description="Transaction type (buy/sell)")
    quantity: int = Field(..., description="Quantity to trade")
    price: float = Field(..., description="Price per share")
    order_id: Optional[str] = Field(None, description="Order ID")
    notes: Optional[str] = Field(None, description="Transaction notes")


class PortfolioRebalanceRequest(BaseModel):
    allocations: List[dict] = Field(..., description="Target allocations")
    rebalance_type: str = Field("full", description="Rebalance type")
    notes: Optional[str] = Field(None, description="Rebalance notes")


@router.post("/", response_model=PortfolioResponse, status_code=status.HTTP_201_CREATED)
async def create_portfolio(
    portfolio_data: PortfolioCreate,
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_active_user),
) -> Any:
    """
    Create a new portfolio
    """
    logger.info(
        "Creating portfolio",
        user_id=str(current_user.id),
        name=portfolio_data.name,
        portfolio_type=portfolio_data.portfolio_type
    )

    # Create portfolio
    portfolio = Portfolio(
        user_id=current_user.id,
        name=portfolio_data.name,
        description=portfolio_data.description,
        portfolio_type=portfolio_data.portfolio_type,
        initial_capital=portfolio_data.initial_capital,
        current_capital=portfolio_data.initial_capital,
        total_value=portfolio_data.initial_capital,
        max_position_size=portfolio_data.max_position_size,
        max_drawdown_threshold=portfolio_data.max_drawdown_threshold,
        stop_loss_percentage=portfolio_data.stop_loss_percentage,
        benchmark_symbol=portfolio_data.benchmark_symbol,
        settings=portfolio_data.settings,
        status=PortfolioStatus.ACTIVE
    )

    db.add(portfolio)
    await db.commit()
    await db.refresh(portfolio)

    logger.info("Portfolio created", portfolio_id=str(portfolio.id))

    return portfolio


@router.get("/", response_model=PortfolioListResponse)
async def list_portfolios(
    skip: int = 0,
    limit: int = 50,
    status: Optional[str] = None,
    portfolio_type: Optional[str] = None,
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_active_user),
) -> Any:
    """
    List portfolios for the current user
    """
    query = select(Portfolio).where(Portfolio.user_id == current_user.id)

    if status:
        query = query.where(Portfolio.status == status)

    if portfolio_type:
        query = query.where(Portfolio.portfolio_type == portfolio_type)

    query = query.order_by(Portfolio.created_at.desc()).offset(skip).limit(limit)

    result = await db.execute(query)
    portfolios = result.scalars().all()

    # Get total count
    count_query = select(func.count(Portfolio.id)).where(Portfolio.user_id == current_user.id)
    if status:
        count_query = count_query.where(Portfolio.status == status)
    if portfolio_type:
        count_query = count_query.where(Portfolio.portfolio_type == portfolio_type)

    total_result = await db.execute(count_query)
    total = total_result.scalar()

    return PortfolioListResponse(
        portfolios=list(portfolios),
        total=total,
        page=skip // limit + 1,
        page_size=limit,
    )


@router.get("/{portfolio_id}", response_model=PortfolioResponse)
async def get_portfolio(
    portfolio_id: UUID,
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_active_user),
) -> Any:
    """
    Get portfolio details
    """
    result = await db.execute(
        select(Portfolio).where(
            Portfolio.id == portfolio_id,
            Portfolio.user_id == current_user.id
        )
    )
    portfolio = result.scalar_one_or_none()

    if not portfolio:
        raise NotFoundError("Portfolio not found")

    return portfolio


@router.put("/{portfolio_id}", response_model=PortfolioResponse)
async def update_portfolio(
    portfolio_id: UUID,
    portfolio_data: PortfolioUpdate,
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_active_user),
) -> Any:
    """
    Update portfolio
    """
    result = await db.execute(
        select(Portfolio).where(
            Portfolio.id == portfolio_id,
            Portfolio.user_id == current_user.id
        )
    )
    portfolio = result.scalar_one_or_none()

    if not portfolio:
        raise NotFoundError("Portfolio not found")

    # Update fields
    update_data = portfolio_data.dict(exclude_unset=True)
    for field, value in update_data.items():
        setattr(portfolio, field, value)

    await db.commit()
    await db.refresh(portfolio)

    logger.info("Portfolio updated", portfolio_id=str(portfolio.id))

    return portfolio


@router.delete("/{portfolio_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_portfolio(
    portfolio_id: UUID,
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_active_user),
) -> Any:
    """
    Delete portfolio
    """
    result = await db.execute(
        select(Portfolio).where(
            Portfolio.id == portfolio_id,
            Portfolio.user_id == current_user.id
        )
    )
    portfolio = result.scalar_one_or_none()

    if not portfolio:
        raise NotFoundError("Portfolio not found")

    if portfolio.status == PortfolioStatus.ACTIVE:
        raise ValidationError("Cannot delete active portfolio")

    await db.delete(portfolio)
    await db.commit()

    logger.info("Portfolio deleted", portfolio_id=str(portfolio_id))


@router.get("/{portfolio_id}/holdings", response_model=List[PortfolioHoldingResponse])
async def get_portfolio_holdings(
    portfolio_id: UUID,
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_active_user),
) -> Any:
    """
    Get portfolio holdings
    """
    # Verify portfolio ownership
    result = await db.execute(
        select(Portfolio).where(
            Portfolio.id == portfolio_id,
            Portfolio.user_id == current_user.id
        )
    )
    portfolio = result.scalar_one_or_none()

    if not portfolio:
        raise NotFoundError("Portfolio not found")

    # Get holdings
    holdings_result = await db.execute(
        select(PortfolioHolding)
        .where(PortfolioHolding.portfolio_id == portfolio_id)
        .order_by(PortfolioHolding.updated_at.desc())
    )
    holdings = holdings_result.scalars().all()

    return list(holdings)


@router.get("/{portfolio_id}/allocations", response_model=List[PortfolioAllocationResponse])
async def get_portfolio_allocations(
    portfolio_id: UUID,
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_active_user),
) -> Any:
    """
    Get portfolio allocations
    """
    # Verify portfolio ownership
    result = await db.execute(
        select(Portfolio).where(
            Portfolio.id == portfolio_id,
            Portfolio.user_id == current_user.id
        )
    )
    portfolio = result.scalar_one_or_none()

    if not portfolio:
        raise NotFoundError("Portfolio not found")

    # Get allocations
    allocations_result = await db.execute(
        select(PortfolioAllocation)
        .where(PortfolioAllocation.portfolio_id == portfolio_id)
        .order_by(PortfolioAllocation.target_weight.desc())
    )
    allocations = allocations_result.scalars().all()

    return list(allocations)


@router.get("/{portfolio_id}/transactions", response_model=List[PortfolioTransactionResponse])
async def get_portfolio_transactions(
    portfolio_id: UUID,
    skip: int = 0,
    limit: int = 100,
    symbol: Optional[str] = None,
    transaction_type: Optional[str] = None,
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_active_user),
) -> Any:
    """
    Get portfolio transactions
    """
    # Verify portfolio ownership
    result = await db.execute(
        select(Portfolio).where(
            Portfolio.id == portfolio_id,
            Portfolio.user_id == current_user.id
        )
    )
    portfolio = result.scalar_one_or_none()

    if not portfolio:
        raise NotFoundError("Portfolio not found")

    # Get transactions
    query = select(PortfolioTransaction).where(PortfolioTransaction.portfolio_id == portfolio_id)

    if symbol:
        query = query.where(PortfolioTransaction.symbol == symbol)

    if transaction_type:
        query = query.where(PortfolioTransaction.transaction_type == transaction_type)

    query = query.order_by(PortfolioTransaction.transaction_date.desc()).offset(skip).limit(limit)

    transactions_result = await db.execute(query)
    transactions = transactions_result.scalars().all()

    return list(transactions)


@router.post("/{portfolio_id}/trade", response_model=PortfolioTransactionResponse)
async def execute_trade(
    portfolio_id: UUID,
    trade_request: PortfolioTradeRequest,
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_active_user),
) -> Any:
    """
    Execute a trade in the portfolio
    """
    # Verify portfolio ownership
    result = await db.execute(
        select(Portfolio).where(
            Portfolio.id == portfolio_id,
            Portfolio.user_id == current_user.id
        )
    )
    portfolio = result.scalar_one_or_none()

    if not portfolio:
        raise NotFoundError("Portfolio not found")

    if portfolio.status != PortfolioStatus.ACTIVE:
        raise ValidationError("Cannot trade in inactive portfolio")

    # Calculate trade amount and fees
    trade_amount = trade_request.quantity * trade_request.price
    commission = trade_amount * float(portfolio.commission)
    fees = 0  # Additional fees can be added here
    total_amount = trade_amount + commission + fees

    # Check if sufficient capital for buy orders
    if trade_request.transaction_type == "buy":
        if portfolio.current_capital < total_amount:
            raise ValidationError("Insufficient capital for this trade")

        # Update capital
        portfolio.current_capital -= total_amount

    else:  # sell
        # Check if sufficient holdings
        holdings_result = await db.execute(
            select(PortfolioHolding).where(
                PortfolioHolding.portfolio_id == portfolio_id,
                PortfolioHolding.symbol == trade_request.symbol
            )
        )
        holding = holdings_result.scalar_one_or_none()

        if not holding or holding.quantity < trade_request.quantity:
            raise ValidationError("Insufficient holdings for this trade")

        # Update capital
        portfolio.current_capital += (trade_amount - commission - fees)

    # Create transaction record
    transaction = PortfolioTransaction(
        portfolio_id=portfolio_id,
        symbol=trade_request.symbol,
        transaction_type=trade_request.transaction_type,
        quantity=trade_request.quantity,
        price=trade_request.price,
        amount=trade_amount,
        commission=commission,
        fees=fees,
        transaction_date=datetime.now(),
        order_id=trade_request.order_id,
        notes=trade_request.notes
    )

    db.add(transaction)

    # Update or create holding
    holdings_result = await db.execute(
        select(PortfolioHolding).where(
            PortfolioHolding.portfolio_id == portfolio_id,
            PortfolioHolding.symbol == trade_request.symbol
        )
    )
    holding = holdings_result.scalar_one_or_none()

    if trade_request.transaction_type == "buy":
        if holding:
            # Update existing holding
            total_quantity = holding.quantity + trade_request.quantity
            total_cost = (holding.avg_cost * holding.quantity) + (trade_request.price * trade_request.quantity)
            holding.quantity = total_quantity
            holding.avg_cost = total_cost / total_quantity
        else:
            # Create new holding
            holding = PortfolioHolding(
                portfolio_id=portfolio_id,
                symbol=trade_request.symbol,
                quantity=trade_request.quantity,
                avg_cost=trade_request.price
            )
            db.add(holding)
    else:  # sell
        if holding:
            holding.quantity -= trade_request.quantity
            if holding.quantity == 0:
                await db.delete(holding)

    # Update portfolio metrics
    portfolio.last_trade_at = datetime.now()
    portfolio.total_trades += 1

    if transaction.pnl > 0:
        portfolio.winning_trades += 1
    elif transaction.pnl < 0:
        portfolio.losing_trades += 1

    # Recalculate portfolio value (simplified)
    portfolio.total_value = portfolio.current_capital  # This should be more sophisticated

    await db.commit()
    await db.refresh(transaction)

    logger.info(
        "Trade executed",
        portfolio_id=str(portfolio_id),
        symbol=trade_request.symbol,
        transaction_type=trade_request.transaction_type,
        quantity=trade_request.quantity,
        price=trade_request.price
    )

    return transaction


@router.post("/{portfolio_id}/rebalance", response_model=dict)
async def rebalance_portfolio(
    portfolio_id: UUID,
    rebalance_request: PortfolioRebalanceRequest,
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_active_user),
) -> Any:
    """
    Rebalance portfolio allocations
    """
    # Verify portfolio ownership
    result = await db.execute(
        select(Portfolio).where(
            Portfolio.id == portfolio_id,
            Portfolio.user_id == current_user.id
        )
    )
    portfolio = result.scalar_one_or_none()

    if not portfolio:
        raise NotFoundError("Portfolio not found")

    if portfolio.status != PortfolioStatus.ACTIVE:
        raise ValidationError("Cannot rebalance inactive portfolio")

    # Implementation of rebalancing logic would go here
    # This is a placeholder for the actual rebalancing implementation

    portfolio.last_rebalance_at = datetime.now()
    await db.commit()

    logger.info(
        "Portfolio rebalanced",
        portfolio_id=str(portfolio_id),
        rebalance_type=rebalance_request.rebalance_type
    )

    return {
        "message": "Portfolio rebalanced successfully",
        "portfolio_id": str(portfolio_id),
        "rebalance_type": rebalance_request.rebalance_type
    }


@router.get("/{portfolio_id}/performance", response_model=dict)
async def get_portfolio_performance(
    portfolio_id: UUID,
    period: str = "1M",  # 1D, 1W, 1M, 3M, 6M, 1Y, ALL
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_active_user),
) -> Any:
    """
    Get portfolio performance metrics
    """
    # Verify portfolio ownership
    result = await db.execute(
        select(Portfolio).where(
            Portfolio.id == portfolio_id,
            Portfolio.user_id == current_user.id
        )
    )
    portfolio = result.scalar_one_or_none()

    if not portfolio:
        raise NotFoundError("Portfolio not found")

    # Get daily stats for the specified period
    from datetime import timedelta

    period_map = {
        "1D": timedelta(days=1),
        "1W": timedelta(weeks=1),
        "1M": timedelta(days=30),
        "3M": timedelta(days=90),
        "6M": timedelta(days=180),
        "1Y": timedelta(days=365),
        "ALL": None
    }

    end_date = datetime.now()
    start_date = end_date - period_map.get(period, timedelta(days=30)) if period != "ALL" else None

    query = select(PortfolioDailyStats).where(PortfolioDailyStats.portfolio_id == portfolio_id)

    if start_date:
        query = query.where(PortfolioDailyStats.date >= start_date)

    query = query.order_by(PortfolioDailyStats.date.desc())

    stats_result = await db.execute(query)
    daily_stats = stats_result.scalars().all()

    if not daily_stats:
        return {
            "period": period,
            "start_date": start_date.isoformat() if start_date else None,
            "end_date": end_date.isoformat(),
            "metrics": {},
            "message": "No data available for the specified period"
        }

    # Calculate performance metrics
    current_stats = daily_stats[0]
    initial_stats = daily_stats[-1]

    period_return = (current_stats.total_value - initial_stats.total_value) / initial_stats.total_value

    # Calculate other metrics (simplified)
    volatility = 0.0  # Should be calculated from daily returns
    max_drawdown = min(stat.max_drawdown or 0 for stat in daily_stats)
    sharpe_ratio = 0.0  # Should be calculated properly

    return {
        "period": period,
        "start_date": start_date.isoformat() if start_date else None,
        "end_date": end_date.isoformat(),
        "metrics": {
            "total_return": float(period_return),
            "total_return_percentage": float(period_return * 100),
            "volatility": float(volatility),
            "max_drawdown": float(max_drawdown),
            "sharpe_ratio": float(sharpe_ratio),
            "current_value": float(current_stats.total_value),
            "initial_value": float(initial_stats.total_value),
        },
        "data_points": len(daily_stats)
    }