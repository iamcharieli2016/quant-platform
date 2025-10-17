"""
Health check endpoints
"""

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
import redis.asyncio as redis
import structlog

from app.core.config import settings
from app.core.database import get_db_session
from app.core.redis import get_redis_client
from app.core.exceptions import ExternalServiceError

router = APIRouter()
logger = structlog.get_logger()


@router.get("/health")
async def health_check(
    db: AsyncSession = Depends(get_db_session),
    redis_client: redis.Redis = Depends(get_redis_client),
):
    """
    Comprehensive health check endpoint
    """
    health_status = {
        "status": "healthy",
        "service": settings.PROJECT_NAME,
        "version": settings.VERSION,
        "timestamp": None,
        "checks": {},
    }

    # Database health check
    try:
        await db.execute("SELECT 1")
        health_status["checks"]["database"] = {"status": "healthy", "message": "Database connection OK"}
    except Exception as e:
        logger.error("Database health check failed", error=str(e))
        health_status["checks"]["database"] = {"status": "unhealthy", "message": f"Database error: {str(e)}"}
        health_status["status"] = "unhealthy"

    # Redis health check
    try:
        await redis_client.ping()
        health_status["checks"]["redis"] = {"status": "healthy", "message": "Redis connection OK"}
    except Exception as e:
        logger.error("Redis health check failed", error=str(e))
        health_status["checks"]["redis"] = {"status": "unhealthy", "message": f"Redis error: {str(e)}"}
        health_status["status"] = "unhealthy"

    # TimescaleDB health check
    try:
        from app.core.database import timescale_engine
        async with timescale_engine.begin() as conn:
            await conn.execute("SELECT 1")
        health_status["checks"]["timescaledb"] = {"status": "healthy", "message": "TimescaleDB connection OK"}
    except Exception as e:
        logger.error("TimescaleDB health check failed", error=str(e))
        health_status["checks"]["timescaledb"] = {"status": "unhealthy", "message": f"TimescaleDB error: {str(e)}"}
        health_status["status"] = "unhealthy"

    # External services health check (optional)
    if settings.TUSHARE_TOKEN:
        try:
            import tushare as ts
            ts.set_token(settings.TUSHARE_TOKEN)
            pro = ts.pro_api()
            pro.stock_basic(exchange='', list_status='L', fields='ts_code,symbol,name,area,industry,list_date', limit=1)
            health_status["checks"]["tushare"] = {"status": "healthy", "message": "Tushare API OK"}
        except Exception as e:
            logger.error("Tushare health check failed", error=str(e))
            health_status["checks"]["tushare"] = {"status": "unhealthy", "message": f"Tushare error: {str(e)}"}
            health_status["status"] = "unhealthy"

    # Kafka health check (optional)
    try:
        from kafka import KafkaProducer
        producer = KafkaProducer(bootstrap_servers=settings.KAFKA_BOOTSTRAP_SERVERS.split(','), request_timeout_ms=5000)
        producer.close()
        health_status["checks"]["kafka"] = {"status": "healthy", "message": "Kafka connection OK"}
    except Exception as e:
        logger.error("Kafka health check failed", error=str(e))
        health_status["checks"]["kafka"] = {"status": "unhealthy", "message": f"Kafka error: {str(e)}"}
        health_status["status"] = "unhealthy"

    # Flink health check (optional)
    try:
        import httpx
        async with httpx.AsyncClient() as client:
            response = await client.get(f"http://{settings.FLINK_JOBMANAGER_HOST}:{settings.FLINK_REST_PORT}/config", timeout=5.0)
            if response.status_code == 200:
                health_status["checks"]["flink"] = {"status": "healthy", "message": "Flink cluster OK"}
            else:
                raise Exception(f"Flink returned status {response.status_code}")
    except Exception as e:
        logger.error("Flink health check failed", error=str(e))
        health_status["checks"]["flink"] = {"status": "unhealthy", "message": f"Flink error: {str(e)}"}
        health_status["status"] = "unhealthy"

    from datetime import datetime
    health_status["timestamp"] = datetime.utcnow().isoformat()

    return health_status


@router.get("/ready")
async def readiness_check():
    """
    Simple readiness check
    """
    return {"status": "ready", "service": settings.PROJECT_NAME}


@router.get("/live")
async def liveness_check():
    """
    Simple liveness check
    """
    return {"status": "alive", "service": settings.PROJECT_NAME}


@router.get("/metrics")
async def metrics_check():
    """
    Basic metrics endpoint
    """
    import psutil
    import os

    # System metrics
    cpu_percent = psutil.cpu_percent(interval=1)
    memory = psutil.virtual_memory()
    disk = psutil.disk_usage('/')

    # Process metrics
    process = psutil.Process(os.getpid())
    memory_info = process.memory_info()

    metrics = {
        "system": {
            "cpu_percent": cpu_percent,
            "memory_percent": memory.percent,
            "memory_available_gb": memory.available / (1024**3),
            "disk_percent": disk.percent,
            "disk_free_gb": disk.free / (1024**3),
        },
        "process": {
            "memory_rss_mb": memory_info.rss / (1024**2),
            "memory_vms_mb": memory_info.vms / (1024**2),
            "num_threads": process.num_threads(),
            "cpu_percent": process.cpu_percent(),
        },
        "timestamp": None,
    }

    from datetime import datetime
    metrics["timestamp"] = datetime.utcnow().isoformat()

    return metrics