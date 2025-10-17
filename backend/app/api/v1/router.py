"""
API v1 router configuration
"""

from fastapi import APIRouter

from app.api.v1.endpoints import (
    auth,
    users,
    strategies,
    backtests,
    portfolios,
    market_data,
    data_collection,
    analytics,
    health,
)

api_router = APIRouter()

# Health check
api_router.include_router(health.router, tags=["health"])

# Authentication
api_router.include_router(auth.router, prefix="/auth", tags=["authentication"])

# Users
api_router.include_router(users.router, prefix="/users", tags=["users"])

# Strategies
api_router.include_router(strategies.router, prefix="/strategies", tags=["strategies"])

# Backtests
api_router.include_router(backtests.router, prefix="/backtests", tags=["backtests"])

# Portfolios
api_router.include_router(portfolios.router, prefix="/portfolios", tags=["portfolios"])

# Market Data
api_router.include_router(market_data.router, prefix="/market-data", tags=["market-data"])

# Data Collection
api_router.include_router(data_collection.router, prefix="/data-collection", tags=["data-collection"])

# Analytics
api_router.include_router(analytics.router, prefix="/analytics", tags=["analytics"])