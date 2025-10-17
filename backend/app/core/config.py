"""
Application configuration settings
"""

import os
from typing import List, Optional
from pydantic import BaseSettings, validator
from pydantic.networks import AnyHttpUrl


class Settings(BaseSettings):
    """Application settings"""

    # Project settings
    PROJECT_NAME: str = "Quant Platform Backend"
    VERSION: str = "0.1.0"
    DESCRIPTION: str = "Quantitative Trading Platform API"
    DEBUG: bool = False

    # API settings
    API_V1_STR: str = "/api/v1"
    HOST: str = "0.0.0.0"
    PORT: int = 8000

    # Security settings
    SECRET_KEY: str = os.getenv("SECRET_KEY", "your-secret-key-here-change-in-production")
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 7  # 7 days
    ALGORITHM: str = "HS256"

    # CORS settings
    BACKEND_CORS_ORIGINS: List[AnyHttpUrl] = []

    @validator("BACKEND_CORS_ORIGINS", pre=True)
    def assemble_cors_origins(cls, v: str | List[str]) -> List[str] | str:
        if isinstance(v, str) and not v.startswith("["):
            return [i.strip() for i in v.split(",")]
        elif isinstance(v, (list, str)):
            return v
        raise ValueError(v)

    # Database settings
    DATABASE_URL: str = os.getenv(
        "DATABASE_URL",
        "postgresql+asyncpg://quant_user:quant_pass@localhost:5432/quant_db",
    )
    DATABASE_POOL_SIZE: int = 10
    DATABASE_MAX_OVERFLOW: int = 20
    DATABASE_POOL_PRE_PING: bool = True

    # Redis settings
    REDIS_URL: str = os.getenv("REDIS_URL", "redis://localhost:6379/0")
    REDIS_PASSWORD: Optional[str] = os.getenv("REDIS_PASSWORD")
    REDIS_DB: int = 0
    REDIS_POOL_SIZE: int = 10

    # TimescaleDB settings
    TIMESCALE_DB_URL: str = os.getenv(
        "TIMESCALE_DB_URL",
        "postgresql+asyncpg://quant_user:quant_pass@localhost:5433/quant_timescale_db",
    )

    # Kafka settings
    KAFKA_BOOTSTRAP_SERVERS: str = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:9092")
    KAFKA_MARKET_DATA_TOPIC: str = "market-data"
    KAFKA_ORDER_TOPIC: str = "order-events"
    KAFKA_RISK_TOPIC: str = "risk-events"
    KAFKA_BACKTEST_TOPIC: str = "backtest-events"

    # Flink settings
    FLINK_JOBMANAGER_HOST: str = os.getenv("FLINK_JOBMANAGER_HOST", "localhost")
    FLINK_JOBMANAGER_PORT: int = int(os.getenv("FLINK_JOBMANAGER_PORT", "8081"))
    FLINK_REST_PORT: int = int(os.getenv("FLINK_REST_PORT", "8081"))

    # Tushare settings
    TUSHARE_TOKEN: str = os.getenv("TUSHARE_TOKEN", "your-tushare-token")
    TUSHARE_RATE_LIMIT: int = int(os.getenv("TUSHARE_RATE_LIMIT", "500"))

    # Spark settings
    SPARK_MASTER: str = os.getenv("SPARK_MASTER", "local[*]")
    SPARK_APP_NAME: str = "QuantPlatform"
    SPARK_DRIVER_MEMORY: str = "4g"
    SPARK_EXECUTOR_MEMORY: str = "4g"
    SPARK_EXECUTOR_CORES: int = 2

    # Celery settings
    CELERY_BROKER_URL: str = os.getenv("CELERY_BROKER_URL", "redis://localhost:6379/1")
    CELERY_RESULT_BACKEND: str = os.getenv("CELERY_RESULT_BACKEND", "redis://localhost:6379/2")
    CELERY_TASK_SERIALIZER: str = "json"
    CELERY_RESULT_SERIALIZER: str = "json"
    CELERY_ACCEPT_CONTENT: List[str] = ["json"]
    CELERY_TIMEZONE: str = "Asia/Shanghai"
    CELERY_ENABLE_UTC: bool = True

    # Monitoring settings
    PROMETHEUS_METRICS_PORT: int = int(os.getenv("PROMETHEUS_METRICS_PORT", "9090"))
    SENTRY_DSN: Optional[str] = os.getenv("SENTRY_DSN")
    ENABLE_METRICS: bool = os.getenv("ENABLE_METRICS", "true").lower() == "true"

    # File storage settings
    DATA_STORAGE_PATH: str = os.getenv("DATA_STORAGE_PATH", "./data")
    BACKTEST_RESULTS_PATH: str = os.getenv("BACKTEST_RESULTS_PATH", "./data/backtest/results")
    STRATEGY_STORAGE_PATH: str = os.getenv("STRATEGY_STORAGE_PATH", "./data/strategies")

    # Risk management settings
    MAX_POSITION_SIZE: float = float(os.getenv("MAX_POSITION_SIZE", "0.1"))  # 10% of portfolio
    MAX_DRAWDOWN_THRESHOLD: float = float(os.getenv("MAX_DRAWDOWN_THRESHOLD", "0.2"))  # 20%
    RISK_FREE_RATE: float = float(os.getenv("RISK_FREE_RATE", "0.03"))  # 3%

    # Backtest settings
    DEFAULT_INITIAL_CAPITAL: float = float(os.getenv("DEFAULT_INITIAL_CAPITAL", "100000"))
    DEFAULT_COMMISSION: float = float(os.getenv("DEFAULT_COMMISSION", "0.001"))  # 0.1%
    DEFAULT_SLIPPAGE: float = float(os.getenv("DEFAULT_SLIPPAGE", "0.0005"))  # 0.05%

    class Config:
        env_file = ".env"
        case_sensitive = True


# Create settings instance
settings = Settings()