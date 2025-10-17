"""
Analytics and reporting endpoints
"""

from typing import Any, List, Optional
from datetime import datetime, timedelta
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_, or_, text
from pydantic import BaseModel, Field
import structlog
import pandas as pd
import numpy as np

from app.core.database import get_db_session, get_timescale_session
from app.core.exceptions import ValidationError, NotFoundError
from app.api.v1.endpoints.auth import get_current_active_user
from app.models.user import User
from app.models.market_data import MarketDataDaily, StockInfo
from app.models.backtest import Backtest, BacktestTrade, BacktestDailyStats
from app.models.portfolio import Portfolio, PortfolioDailyStats

router = APIRouter()
logger = structlog.get_logger()


# Pydantic models
class PerformanceMetrics(BaseModel):
    total_return: float
    annualized_return: float
    volatility: float
    sharpe_ratio: float
    max_drawdown: float
    win_rate: float
    profit_factor: float
    total_trades: int
    winning_trades: int
    losing_trades: int


class RiskMetrics(BaseModel):
    var_95: float
    var_99: float
    expected_shortfall: float
    beta: float
    alpha: float
    tracking_error: float
    information_ratio: float


class CorrelationMatrix(BaseModel):
    symbols: List[str]
    matrix: List[List[float]]
    period: str


class TechnicalIndicators(BaseModel):
    symbol: str
    date: datetime
    sma_20: Optional[float]
    sma_50: Optional[float]
    sma_200: Optional[float]
    ema_12: Optional[float]
    ema_26: Optional[float]
    rsi: Optional[float]
    macd: Optional[float]
    macd_signal: Optional[float]
    bollinger_upper: Optional[float]
    bollinger_middle: Optional[float]
    bollinger_lower: Optional[float]
    volume_sma: Optional[float]


class MarketOverview(BaseModel):
    date: datetime
    total_stocks: int
    advancing_stocks: int
    declining_stocks: int
    unchanged_stocks: int
    total_volume: float
    total_turnover: float
    market_sentiment: str
    top_gainers: List[dict]
    top_losers: List[dict]
    most_active: List[dict]


class SectorPerformance(BaseModel):
    sector: str
    avg_return: float
    avg_volume: float
    stock_count: int
    top_performer: dict
    worst_performer: dict


@router.get("/performance/backtest/{backtest_id}")
async def get_backtest_performance(
    backtest_id: UUID,
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_active_user),
) -> Any:
    """
    Get detailed performance metrics for a backtest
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
        select(BacktestDailyStats).where(
            BacktestDailyStats.backtest_id == backtest_id
        ).order_by(BacktestDailyStats.date)
    )
    daily_stats = stats_result.scalars().all()

    if not daily_stats:
        return {"error": "No performance data available"}

    # Calculate performance metrics
    portfolio_values = [float(stat.portfolio_value) for stat in daily_stats]
    dates = [stat.date for stat in daily_stats]

    # Calculate returns
    returns = []
    for i in range(1, len(portfolio_values)):
        daily_return = (portfolio_values[i] - portfolio_values[i-1]) / portfolio_values[i-1]
        returns.append(daily_return)

    # Basic performance metrics
    total_return = (portfolio_values[-1] - portfolio_values[0]) / portfolio_values[0]

    # Annualized return
    days = len(portfolio_values)
    years = days / 252  # Trading days per year
    annualized_return = (1 + total_return) ** (1/years) - 1 if years > 0 else 0

    # Volatility
    volatility = np.std(returns) * np.sqrt(252) if returns else 0

    # Sharpe ratio
    risk_free_rate = 0.03  # 3% annual
    sharpe_ratio = (annualized_return - risk_free_rate) / volatility if volatility > 0 else 0

    # Max drawdown
    peak = portfolio_values[0]
    max_drawdown = 0
    for value in portfolio_values:
        if value > peak:
            peak = value
        drawdown = (peak - value) / peak if peak > 0 else 0
        max_drawdown = max(max_drawdown, drawdown)

    # Win rate from trades
    trades_result = await db.execute(
        select(BacktestTrade).where(BacktestTrade.backtest_id == backtest_id)
    )
    trades = trades_result.scalars().all()

    winning_trades = len([t for t in trades if t.pnl > 0])
    total_trades = len(trades)
    win_rate = winning_trades / total_trades if total_trades > 0 else 0

    return {
        "backtest_id": str(backtest_id),
        "period": {
            "start_date": dates[0].isoformat(),
            "end_date": dates[-1].isoformat(),
            "days": days
        },
        "performance_metrics": {
            "total_return": total_return,
            "annualized_return": annualized_return,
            "volatility": volatility,
            "sharpe_ratio": sharpe_ratio,
            "max_drawdown": max_drawdown,
            "win_rate": win_rate,
            "total_trades": total_trades,
            "winning_trades": winning_trades,
            "losing_trades": total_trades - winning_trades
        },
        "time_series": {
            "dates": [d.isoformat() for d in dates],
            "portfolio_values": portfolio_values,
            "cumulative_returns": [(v - portfolio_values[0]) / portfolio_values[0] for v in portfolio_values]
        }
    }


@router.get("/risk/backtest/{backtest_id}")
async def get_backtest_risk_metrics(
    backtest_id: UUID,
    confidence_level: float = Query(0.95, ge=0.9, le=0.99),
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_active_user),
) -> Any:
    """
    Get risk metrics for a backtest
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

    # Get daily returns
    stats_result = await db.execute(
        select(BacktestDailyStats).where(
            BacktestDailyStats.backtest_id == backtest_id
        ).order_by(BacktestDailyStats.date)
    )
    daily_stats = stats_result.scalars().all()

    if not daily_stats:
        return {"error": "No data available for risk calculation"}

    # Calculate daily returns
    portfolio_values = [float(stat.portfolio_value) for stat in daily_stats]
    returns = []
    for i in range(1, len(portfolio_values)):
        daily_return = (portfolio_values[i] - portfolio_values[i-1]) / portfolio_value[i-1]
        returns.append(daily_return)

    if not returns:
        return {"error": "Insufficient data for risk calculation"}

    # Calculate VaR
    returns_array = np.array(returns)
    var_95 = np.percentile(returns_array, 5)  # 5th percentile for 95% VaR
    var_99 = np.percentile(returns_array, 1)  # 1st percentile for 99% VaR

    # Expected Shortfall (Conditional VaR)
    expected_shortfall_95 = returns_array[returns_array <= var_95].mean()
    expected_shortfall_99 = returns_array[returns_array <= var_99].mean()

    # Volatility measures
    volatility = np.std(returns_array) * np.sqrt(252)  # Annualized
    downside_volatility = np.std(returns_array[returns_array < 0]) * np.sqrt(252)

    # Beta and correlation (would need benchmark data)
    beta = 0.0  # Placeholder
    correlation = 0.0  # Placeholder

    return {
        "backtest_id": str(backtest_id),
        "confidence_level": confidence_level,
        "var_metrics": {
            "var_95": var_95,
            "var_99": var_99,
            "expected_shortfall_95": expected_shortfall_95,
            "expected_shortfall_99": expected_shortfall_99
        },
        "volatility_metrics": {
            "total_volatility": volatility,
            "downside_volatility": downside_volatility,
            "upside_volatility": np.std(returns_array[returns_array > 0]) * np.sqrt(252)
        },
        "correlation_metrics": {
            "beta": beta,
            "correlation": correlation
        },
        "risk_adjusted_returns": {
            "sortino_ratio": (np.mean(returns_array) * 252 - 0.03) / downside_volatility if downside_volatility > 0 else 0,
            "calmar_ratio": (np.mean(returns_array) * 252) / abs(max_drawdown) if max_drawdown != 0 else 0
        }
    }


@router.get("/correlation/{symbols}")
async def get_correlation_matrix(
    symbols: str,
    start_date: datetime = Query(..., description="Start date"),
    end_date: datetime = Query(..., description="End date"),
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_active_user),
) -> Any:
    """
    Get correlation matrix for multiple symbols
    """
    symbol_list = symbols.split(",")

    if len(symbol_list) > 10:
        raise ValidationError("Maximum 10 symbols allowed for correlation analysis")

    if start_date >= end_date:
        raise ValidationError("Start date must be before end date")

    # Get price data for all symbols
    result = await db.execute(
        select(MarketDataDaily).where(
            and_(
                MarketDataDaily.symbol.in_(symbol_list),
                MarketDataDaily.date >= start_date,
                MarketDataDaily.date <= end_date
            )
        ).order_by(MarketDataDaily.symbol, MarketDataDaily.date)
    )
    data = result.scalars().all()

    if not data:
        return {"error": "No data available for correlation analysis"}

    # Create DataFrame
    df_data = []
    for item in data:
        df_data.append({
            'symbol': item.symbol,
            'date': item.date,
            'close': float(item.close)
        })

    df = pd.DataFrame(df_data)

    # Pivot to have symbols as columns
    price_df = df.pivot(index='date', columns='symbol', values='close')

    # Calculate returns
    returns_df = price_df.pct_change().dropna()

    # Calculate correlation matrix
    correlation_matrix = returns_df.corr()

    # Convert to list format
    matrix_list = correlation_matrix.values.tolist()

    return {
        "symbols": symbol_list,
        "matrix": matrix_list,
        "period": f"{start_date.date()} to {end_date.date()}",
        "data_points": len(returns_df),
        "correlations": {
            symbol: {
                "highest_corr_with": correlation_matrix.loc[symbol].drop(symbol).idxmax(),
                "highest_corr_value": correlation_matrix.loc[symbol].drop(symbol).max(),
                "lowest_corr_with": correlation_matrix.loc[symbol].drop(symbol).idxmin(),
                "lowest_corr_value": correlation_matrix.loc[symbol].drop(symbol).min(),
            }
            for symbol in symbol_list
        }
    }


@router.get("/technical/{symbol}")
async def get_technical_indicators(
    symbol: str,
    start_date: datetime = Query(..., description="Start date"),
    end_date: datetime = Query(..., description="End date"),
    indicators: List[str] = Query(["sma", "ema", "rsi", "macd", "bollinger"], description="Technical indicators to calculate"),
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_active_user),
) -> Any:
    """
    Calculate technical indicators for a symbol
    """
    if start_date >= end_date:
        raise ValidationError("Start date must be before end date")

    # Get market data
    result = await db.execute(
        select(MarketDataDaily).where(
            and_(
                MarketDataDaily.symbol == symbol,
                MarketDataDaily.date >= start_date,
                MarketDataDaily.date <= end_date
            )
        ).order_by(MarketDataDaily.date)
    )
    data = result.scalars().all()

    if not data:
        return {"error": "No data available for technical analysis"}

    # Create DataFrame
    df_data = []
    for item in data:
        df_data.append({
            'date': item.date,
            'open': float(item.open),
            'high': float(item.high),
            'low': float(item.low),
            'close': float(item.close),
            'volume': float(item.volume)
        })

    df = pd.DataFrame(df_data)
    df.set_index('date', inplace=True)

    # Calculate indicators
    indicators_data = []

    for i in range(len(df)):
        row_data = {
            'date': df.index[i].isoformat(),
            'close': float(df.iloc[i]['close']),
            'volume': float(df.iloc[i]['volume'])
        }

        # Simple Moving Averages
        if "sma" in indicators:
            if i >= 19:  # Need at least 20 data points for SMA20
                row_data['sma_20'] = float(df.iloc[i-19:i+1]['close'].mean())
            if i >= 49:  # Need at least 50 data points for SMA50
                row_data['sma_50'] = float(df.iloc[i-49:i+1]['close'].mean())
            if i >= 199:  # Need at least 200 data points for SMA200
                row_data['sma_200'] = float(df.iloc[i-199:i+1]['close'].mean())

        # Exponential Moving Averages
        if "ema" in indicators:
            if i >= 11:  # Need at least 12 data points for EMA12
                row_data['ema_12'] = float(df.iloc[i-11:i+1]['close'].ewm(span=12).mean().iloc[-1])
            if i >= 25:  # Need at least 26 data points for EMA26
                row_data['ema_26'] = float(df.iloc[i-25:i+1]['close'].ewm(span=26).mean().iloc[-1])

        # RSI
        if "rsi" in indicators and i >= 13:  # Need at least 14 data points for RSI
            delta = df.iloc[i-13:i+1]['close'].diff()
            gain = (delta.where(delta > 0, 0)).rolling(window=14).mean()
            loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
            rs = gain / loss
            rsi = 100 - (100 / (1 + rs))
            row_data['rsi'] = float(rsi.iloc[-1]) if not pd.isna(rsi.iloc[-1]) else None

        # MACD
        if "macd" in indicators and i >= 25:
            ema_12 = df.iloc[i-11:i+1]['close'].ewm(span=12).mean()
            ema_26 = df.iloc[i-25:i+1]['close'].ewm(span=26).mean()
            macd_line = ema_12 - ema_26
            signal_line = macd_line.ewm(span=9).mean()

            row_data['macd'] = float(macd_line.iloc[-1])
            row_data['macd_signal'] = float(signal_line.iloc[-1])

        # Bollinger Bands
        if "bollinger" in indicators and i >= 19:
            middle_band = df.iloc[i-19:i+1]['close'].rolling(window=20).mean()
            std_dev = df.iloc[i-19:i+1]['close'].rolling(window=20).std()
            upper_band = middle_band + (std_dev * 2)
            lower_band = middle_band - (std_dev * 2)

            row_data['bollinger_upper'] = float(upper_band.iloc[-1])
            row_data['bollinger_middle'] = float(middle_band.iloc[-1])
            row_data['bollinger_lower'] = float(lower_band.iloc[-1])

        # Volume SMA
        if "volume" in indicators and i >= 19:
            row_data['volume_sma'] = float(df.iloc[i-19:i+1]['volume'].mean())

        indicators_data.append(row_data)

    return {
        "symbol": symbol,
        "period": f"{start_date.date()} to {end_date.date()}",
        "indicators": indicators,
        "data": indicators_data,
        "summary": {
            "total_points": len(indicators_data),
            "indicators_calculated": [ind for ind in indicators if any(ind in row for row in indicators_data)]
        }
    }


@router.get("/market-overview/{date}")
async def get_market_overview(
    date: datetime,
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_active_user),
) -> Any:
    """
    Get market overview for a specific date
    """
    # Get all stocks data for the date
    result = await db.execute(
        select(MarketDataDaily).where(
            and_(
                MarketDataDaily.date == date.date(),
                MarketDataDaily.change_pct.is_not(None)
            )
        )
    )
    market_data = result.scalars().all()

    if not market_data:
        return {"error": "No market data available for the specified date"}

    # Calculate market statistics
    advancing = len([d for d in market_data if d.change_pct > 0])
    declining = len([d for d in market_data if d.change_pct < 0])
    unchanged = len([d for d in market_data if d.change_pct == 0])
    total_stocks = len(market_data)

    # Calculate total volume and turnover
    total_volume = sum(d.volume for d in market_data)
    total_turnover = sum(d.amount or 0 for d in market_data)

    # Top gainers and losers
    sorted_by_return = sorted(market_data, key=lambda x: x.change_pct or 0, reverse=True)
    top_gainers = sorted_by_return[:10]
    top_losers = sorted_by_return[-10:]

    # Most active by volume
    most_active = sorted(market_data, key=lambda x: x.volume, reverse=True)[:10]

    # Get stock info for better display
    symbols = [d.symbol for d in top_gainers + top_losers + most_active]
    stock_info_result = await db.execute(
        select(StockInfo).where(StockInfo.symbol.in_(symbols))
    )
    stock_info_dict = {s.symbol: s for s in stock_info_result.scalars().all()}

    def format_stock_data(data_item):
        stock_info = stock_info_dict.get(data_item.symbol)
        return {
            "symbol": data_item.symbol,
            "name": stock_info.name if stock_info else "Unknown",
            "close": float(data_item.close),
            "change_pct": float(data_item.change_pct) if data_item.change_pct else 0,
            "volume": float(data_item.volume),
            "amount": float(data_item.amount) if data_item.amount else 0
        }

    return {
        "date": date.isoformat(),
        "market_statistics": {
            "total_stocks": total_stocks,
            "advancing_stocks": advancing,
            "declining_stocks": declining,
            "unchanged_stocks": unchanged,
            "advance_decline_ratio": advancing / declining if declining > 0 else float('inf')
        },
        "volume_metrics": {
            "total_volume": float(total_volume),
            "total_turnover": float(total_turnover),
            "avg_volume_per_stock": float(total_volume / total_stocks) if total_stocks > 0 else 0
        },
        "top_gainers": [format_stock_data(d) for d in top_gainers],
        "top_losers": [format_stock_data(d) for d in top_losers],
        "most_active": [format_stock_data(d) for d in most_active],
        "market_sentiment": "Bullish" if advancing > declining else "Bearish" if declining > advancing else "Neutral"
    }


@router.get("/sector-performance/{date}")
async def get_sector_performance(
    date: datetime,
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_active_user),
) -> Any:
    """
    Get sector performance for a specific date
    """
    # Get market data with stock info
    result = await db.execute(
        select(MarketDataDaily, StockInfo).join(
            StockInfo, MarketDataDaily.symbol == StockInfo.symbol
        ).where(
            and_(
                MarketDataDaily.date == date.date(),
                MarketDataDaily.change_pct.is_not(None),
                StockInfo.industry.is_not(None)
            )
        )
    )
    data = result.fetchall()

    if not data:
        return {"error": "No sector data available for the specified date"}

    # Group by sector
    sector_data = {}
    for market_data, stock_info in data:
        sector = stock_info.industry or "Unknown"
        if sector not in sector_data:
            sector_data[sector] = []
        sector_data[sector].append({
            "symbol": market_data.symbol,
            "name": stock_info.name,
            "return": float(market_data.change_pct) if market_data.change_pct else 0,
            "volume": float(market_data.volume),
            "close": float(market_data.close)
        })

    # Calculate sector performance
    sector_performance = []
    for sector, stocks in sector_data.items():
        returns = [s["return"] for s in stocks]
        volumes = [s["volume"] for s in stocks]

        avg_return = np.mean(returns)
        avg_volume = np.mean(volumes)

        # Find top and worst performers
        sorted_stocks = sorted(stocks, key=lambda x: x["return"], reverse=True)
        top_performer = sorted_stocks[0]
        worst_performer = sorted_stocks[-1]

        sector_performance.append({
            "sector": sector,
            "avg_return": float(avg_return),
            "avg_volume": float(avg_volume),
            "stock_count": len(stocks),
            "top_performer": top_performer,
            "worst_performer": worst_performer
        })

    # Sort by average return
    sector_performance.sort(key=lambda x: x["avg_return"], reverse=True)

    return {
        "date": date.isoformat(),
        "sector_performance": sector_performance,
        "best_sector": sector_performance[0] if sector_performance else None,
        "worst_sector": sector_performance[-1] if sector_performance else None
    }


@router.get("/portfolio-analytics/{portfolio_id}")
async def get_portfolio_analytics(
    portfolio_id: UUID,
    period: str = Query("1M", regex="^(1D|1W|1M|3M|6M|1Y|ALL)$"),
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_active_user),
) -> Any:
    """
    Get comprehensive analytics for a portfolio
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

    # Determine date range based on period
    end_date = datetime.now()
    period_days = {
        "1D": 1,
        "1W": 7,
        "1M": 30,
        "3M": 90,
        "6M": 180,
        "1Y": 365,
        "ALL": None
    }

    start_date = end_date - timedelta(days=period_days[period]) if period != "ALL" else None

    # Get portfolio daily stats
    query = select(PortfolioDailyStats).where(
        PortfolioDailyStats.portfolio_id == portfolio_id
    )

    if start_date:
        query = query.where(PortfolioDailyStats.date >= start_date)

    query = query.order_by(PortfolioDailyStats.date)

    stats_result = await db.execute(query)
    daily_stats = stats_result.scalars().all()

    if not daily_stats:
        return {"error": "No portfolio data available for the specified period"}

    # Calculate analytics
    portfolio_values = [float(stat.total_value) for stat in daily_stats]
    dates = [stat.date for stat in daily_stats]

    # Performance metrics
    total_return = (portfolio_values[-1] - portfolio_values[0]) / portfolio_values[0]

    # Daily returns
    daily_returns = []
    for i in range(1, len(portfolio_values)):
        daily_return = (portfolio_values[i] - portfolio_values[i-1]) / portfolio_values[i-1]
        daily_returns.append(daily_return)

    # Risk metrics
    volatility = np.std(daily_returns) * np.sqrt(252) if daily_returns else 0
    downside_volatility = np.std([r for r in daily_returns if r < 0]) * np.sqrt(252)

    # Max drawdown
    peak = portfolio_values[0]
    max_drawdown = 0
    for value in portfolio_values:
        if value > peak:
            peak = value
        drawdown = (peak - value) / peak if peak > 0 else 0
        max_drawdown = max(max_drawdown, drawdown)

    # VaR calculation
    var_95 = np.percentile(daily_returns, 5) if daily_returns else 0
    var_99 = np.percentile(daily_returns, 1) if daily_returns else 0

    # Sharpe ratio
    avg_return = np.mean(daily_returns) * 252 if daily_returns else 0
    risk_free_rate = 0.03
    sharpe_ratio = (avg_return - risk_free_rate) / volatility if volatility > 0 else 0

    # Sortino ratio
    sortino_ratio = (avg_return - risk_free_rate) / downside_volatility if downside_volatility > 0 else 0

    return {
        "portfolio_id": str(portfolio_id),
        "period": period,
        "date_range": {
            "start": dates[0].isoformat(),
            "end": dates[-1].isoformat(),
            "days": len(dates)
        },
        "performance_summary": {
            "total_return": float(total_return),
            "annualized_return": float(avg_return),
            "volatility": float(volatility),
            "sharpe_ratio": float(sharpe_ratio),
            "sortino_ratio": float(sortino_ratio),
            "max_drawdown": float(max_drawdown)
        },
        "risk_metrics": {
            "var_95": float(var_95),
            "var_99": float(var_99),
            "downside_volatility": float(downside_volatility)
        },
        "time_series": {
            "dates": [d.isoformat() for d in dates],
            "portfolio_values": portfolio_values,
            "daily_returns": daily_returns
        }
    }


@router.get("/benchmark-comparison")
async def get_benchmark_comparison(
    portfolio_ids: List[UUID] = Query(..., description="Portfolio IDs to compare"),
    benchmark_symbol: str = Query("000001.SH", description="Benchmark symbol"),
    start_date: datetime = Query(..., description="Start date"),
    end_date: datetime = Query(..., description="End date"),
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_active_user),
) -> Any:
    """
    Compare multiple portfolios against a benchmark
    """
    if start_date >= end_date:
        raise ValidationError("Start date must be before end date")

    if len(portfolio_ids) > 10:
        raise ValidationError("Maximum 10 portfolios allowed for comparison")

    comparison_data = []

    for portfolio_id in portfolio_ids:
        # Verify portfolio ownership
        result = await db.execute(
            select(Portfolio).where(
                Portfolio.id == portfolio_id,
                Portfolio.user_id == current_user.id
            )
        )
        portfolio = result.scalar_one_or_none()

        if not portfolio:
            continue

        # Get portfolio daily stats
        stats_result = await db.execute(
            select(PortfolioDailyStats).where(
                and_(
                    PortfolioDailyStats.portfolio_id == portfolio_id,
                    PortfolioDailyStats.date >= start_date,
                    PortfolioDailyStats.date <= end_date
                )
            ).order_by(PortfolioDailyStats.date)
        )
        daily_stats = stats_result.scalars().all()

        if not daily_stats:
            continue

        # Calculate performance metrics
        portfolio_values = [float(stat.total_value) for stat in daily_stats]
        total_return = (portfolio_values[-1] - portfolio_values[0]) / portfolio_values[0]

        # Daily returns
        daily_returns = []
        for i in range(1, len(portfolio_values)):
            daily_return = (portfolio_values[i] - portfolio_values[i-1]) / portfolio_values[i-1]
            daily_returns.append(daily_return)

        # Risk metrics
        volatility = np.std(daily_returns) * np.sqrt(252) if daily_returns else 0
        max_drawdown = 0
        peak = portfolio_values[0]
        for value in portfolio_values:
            if value > peak:
                peak = value
            drawdown = (peak - value) / peak if peak > 0 else 0
            max_drawdown = max(max_drawdown, drawdown)

        comparison_data.append({
            "portfolio_id": str(portfolio_id),
            "portfolio_name": portfolio.name,
            "total_return": float(total_return),
            "volatility": float(volatility),
            "max_drawdown": float(max_drawdown),
            "sharpe_ratio": float((np.mean(daily_returns) * 252 - 0.03) / volatility) if volatility > 0 else 0
        })

    # Sort by total return
    comparison_data.sort(key=lambda x: x["total_return"], reverse=True)

    return {
        "benchmark_symbol": benchmark_symbol,
        "period": f"{start_date.date()} to {end_date.date()}",
        "portfolios": comparison_data,
        "best_performer": comparison_data[0] if comparison_data else None,
        "worst_performer": comparison_data[-1] if comparison_data else None
    }