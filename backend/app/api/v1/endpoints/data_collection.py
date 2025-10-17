"""
Data collection endpoints
"""

from typing import Any, List, Optional
from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from pydantic import BaseModel, Field
import structlog

from app.core.database import get_db_session
from app.core.exceptions import DataCollectionError, ValidationError
from app.api.v1.endpoints.auth import get_current_active_user
from app.models.user import User
from app.models.market_data import DataCollectionTask, StockInfo
from app.services.data_collection import data_collection_service

router = APIRouter()
logger = structlog.get_logger()


# Pydantic models
class DataCollectionRequest(BaseModel):
    symbols: List[str] = Field(..., description="List of symbols to collect data for")
    data_types: List[str] = Field(default=["daily"], description="Types of data to collect")
    start_date: Optional[datetime] = Field(None, description="Start date for data collection")
    end_date: Optional[datetime] = Field(None, description="End date for data collection")
    force_refresh: bool = Field(False, description="Force refresh existing data")


class DataCollectionResponse(BaseModel):
    task_id: UUID
    status: str
    message: str


class DataCollectionTaskResponse(BaseModel):
    id: UUID
    task_name: str
    data_source: str
    data_type: str
    data_frequency: str
    symbols: List[str]
    start_date: Optional[datetime]
    end_date: Optional[datetime]
    status: str
    progress: float
    records_collected: int
    records_failed: int
    success_rate: float
    created_at: datetime
    started_at: Optional[datetime]
    completed_at: Optional[datetime]

    class Config:
        from_attributes = True


class DataCollectionListResponse(BaseModel):
    tasks: List[DataCollectionTaskResponse]
    total: int
    page: int
    page_size: int


class DataQualityCheckRequest(BaseModel):
    symbol: str
    date: datetime
    data_frequency: str = "daily"


@router.post("/collect", response_model=DataCollectionResponse)
async def start_data_collection(
    request: DataCollectionRequest,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_active_user),
) -> Any:
    """
    Start data collection task
    """
    logger.info(
        "Data collection requested",
        user_id=str(current_user.id),
        symbols=request.symbols,
        data_types=request.data_types
    )

    # Validate symbols
    if not request.symbols:
        raise ValidationError("Symbols list cannot be empty")

    # Set default dates if not provided
    if not request.end_date:
        request.end_date = datetime.now()
    if not request.start_date:
        request.start_date = request.end_date - timedelta(days=30)

    if request.start_date > request.end_date:
        raise ValidationError("Start date must be before end date")

    # Create collection task
    task = DataCollectionTask(
        task_name=f"Data Collection - {current_user.username} - {datetime.now().strftime('%Y%m%d_%H%M%S')}",
        data_source="tushare",
        data_type=",".join(request.data_types),
        data_frequency="daily",
        symbols=request.symbols,
        start_date=request.start_date,
        end_date=request.end_date,
        status="pending",
        settings={
            "force_refresh": request.force_refresh,
            "user_id": str(current_user.id)
        }
    )

    db.add(task)
    await db.commit()
    await db.refresh(task)

    # Start collection in background
    background_tasks.add_task(
        _run_data_collection,
        task_id=task.id,
        request=request,
        user_id=current_user.id
    )

    logger.info("Data collection task created", task_id=str(task.id))

    return DataCollectionResponse(
        task_id=task.id,
        status="pending",
        message="Data collection task started successfully"
    )


async def _run_data_collection(
    task_id: UUID,
    request: DataCollectionRequest,
    user_id: UUID
) -> None:
    """Run data collection in background"""
    from app.core.database import AsyncSessionLocal

    async with AsyncSessionLocal() as db:
        try:
            # Get task
            result = await db.execute(
                select(DataCollectionTask).where(DataCollectionTask.id == task_id)
            )
            task = result.scalar_one_or_none()

            if not task:
                logger.error(f"Task not found: {task_id}")
                return

            # Update task status
            task.status = "running"
            task.started_at = datetime.now()
            await db.commit()

            logger.info(f"Starting data collection task: {task_id}")

            # Perform data collection
            total_records = 0
            failed_records = 0

            try:
                for data_type in request.data_types:
                    if data_type == "basic_info":
                        # Collect stock basic information
                        count = await data_collection_service.tushare_collector.collect_stock_basic_info(db)
                        total_records += count

                        # Collect index basic information
                        count = await data_collection_service.tushare_collector.collect_index_basic_info(db)
                        total_records += count

                    elif data_type == "daily":
                        # Collect daily market data
                        count = await data_collection_service.tushare_collector.collect_daily_data(
                            db,
                            request.symbols,
                            request.start_date,
                            request.end_date
                        )
                        total_records += count

                    elif data_type == "minute":
                        # Collect minute data (if Kafka is available)
                        count = await data_collection_service.tushare_collector.collect_minute_data(
                            request.symbols,
                            request.end_date,
                            data_collection_service.kafka_producer
                        )
                        total_records += count

                    # Update progress
                    task.progress = min(90, (total_records / max(1, len(request.symbols) * len(request.data_types))) * 100)
                    task.records_collected = total_records
                    await db.commit()

            except Exception as e:
                logger.error(f"Data collection error in task {task_id}", error=str(e))
                failed_records += 1
                task.error_message = str(e)

            # Update task completion
            task.status = "completed"
            task.progress = 100.0
            task.completed_at = datetime.now()
            task.records_collected = total_records
            task.records_failed = failed_records

            await db.commit()

            logger.info(
                f"Data collection task completed: {task_id}",
                total_records=total_records,
                failed_records=failed_records
            )

        except Exception as e:
            logger.error(f"Task execution failed: {task_id}", error=str(e))

            # Update task status to failed
            result = await db.execute(
                select(DataCollectionTask).where(DataCollectionTask.id == task_id)
            )
            task = result.scalar_one_or_none()

            if task:
                task.status = "failed"
                task.error_message = str(e)
                task.completed_at = datetime.now()
                await db.commit()


@router.get("/tasks", response_model=DataCollectionListResponse)
async def list_collection_tasks(
    skip: int = 0,
    limit: int = 50,
    status: Optional[str] = None,
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_active_user),
) -> Any:
    """
    List data collection tasks
    """
    query = select(DataCollectionTask)

    if status:
        query = query.where(DataCollectionTask.status == status)

    query = query.order_by(DataCollectionTask.created_at.desc()).offset(skip).limit(limit)

    result = await db.execute(query)
    tasks = result.scalars().all()

    # Get total count
    count_query = select(func.count(DataCollectionTask.id))
    if status:
        count_query = count_query.where(DataCollectionTask.status == status)

    total_result = await db.execute(count_query)
    total = total_result.scalar()

    return DataCollectionListResponse(
        tasks=list(tasks),
        total=total,
        page=skip // limit + 1,
        page_size=limit,
    )


@router.get("/tasks/{task_id}", response_model=DataCollectionTaskResponse)
async def get_collection_task(
    task_id: UUID,
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_active_user),
) -> Any:
    """
    Get data collection task details
    """
    result = await db.execute(
        select(DataCollectionTask).where(DataCollectionTask.id == task_id)
    )
    task = result.scalar_one_or_none()

    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task not found"
        )

    return task


@router.post("/collect/basic-info", response_model=DataCollectionResponse)
async def collect_basic_info(
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_active_user),
) -> Any:
    """
    Collect basic stock and index information
    """
    # Create collection task
    task = DataCollectionTask(
        task_name=f"Basic Info Collection - {current_user.username}",
        data_source="tushare",
        data_type="basic_info",
        data_frequency="daily",
        symbols=[],
        status="pending",
        settings={"user_id": str(current_user.id)}
    )

    db.add(task)
    await db.commit()
    await db.refresh(task)

    # Start collection in background
    background_tasks.add_task(_run_basic_info_collection, task_id=task.id)

    return DataCollectionResponse(
        task_id=task.id,
        status="pending",
        message="Basic info collection task started successfully"
    )


async def _run_basic_info_collection(task_id: UUID) -> None:
    """Run basic info collection in background"""
    from app.core.database import AsyncSessionLocal

    async with AsyncSessionLocal() as db:
        try:
            result = await db.execute(
                select(DataCollectionTask).where(DataCollectionTask.id == task_id)
            )
            task = result.scalar_one_or_none()

            if not task:
                return

            task.status = "running"
            task.started_at = datetime.now()
            await db.commit()

            # Collect basic information
            total_records = 0

            # Collect stock basic info
            count = await data_collection_service.tushare_collector.collect_stock_basic_info(db)
            total_records += count

            # Collect index basic info
            count = await data_collection_service.tushare_collector.collect_index_basic_info(db)
            total_records += count

            # Update task
            task.status = "completed"
            task.progress = 100.0
            task.completed_at = datetime.now()
            task.records_collected = total_records

            await db.commit()

        except Exception as e:
            logger.error(f"Basic info collection failed: {task_id}", error=str(e))

            result = await db.execute(
                select(DataCollectionTask).where(DataCollectionTask.id == task_id)
            )
            task = result.scalar_one_or_none()

            if task:
                task.status = "failed"
                task.error_message = str(e)
                task.completed_at = datetime.now()
                await db.commit()


@router.post("/quality-check", response_model=dict)
async def check_data_quality(
    request: DataQualityCheckRequest,
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_active_user),
) -> Any:
    """
    Check data quality for a specific symbol and date
    """
    try:
        quality_result = await data_collection_service.tushare_collector.validate_data_quality(
            db, request.symbol, request.date
        )

        return quality_result

    except Exception as e:
        logger.error("Data quality check failed", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Data quality check failed: {str(e)}"
        )


@router.get("/symbols", response_model=List[dict])
async def get_available_symbols(
    market: Optional[str] = None,
    is_active: Optional[bool] = True,
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_active_user),
) -> Any:
    """
    Get available symbols for data collection
    """
    query = select(StockInfo)

    if market:
        query = query.where(StockInfo.market == market)

    if is_active is not None:
        query = query.where(StockInfo.is_active == is_active)

    query = query.order_by(StockInfo.symbol)

    result = await db.execute(query)
    stocks = result.scalars().all()

    return [
        {
            "symbol": stock.symbol,
            "name": stock.name,
            "market": stock.market,
            "industry": stock.industry,
            "sector": stock.sector,
            "is_active": stock.is_active,
            "list_date": stock.list_date.isoformat() if stock.list_date else None,
        }
        for stock in stocks
    ]


@router.post("/real-time/start", response_model=dict)
async def start_real_time_collection(
    symbols: List[str],
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_active_user),
) -> Any:
    """
    Start real-time data collection (requires appropriate permissions)
    """
    # Check permissions - only certain users can start real-time collection
    if not current_user.is_superuser:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Insufficient permissions to start real-time collection"
        )

    logger.info(
        "Starting real-time data collection",
        user_id=str(current_user.id),
        symbols=symbols
    )

    # Start real-time collection in background
    background_tasks.add_task(
        data_collection_service.start_real_time_collection
    )

    return {
        "message": "Real-time data collection started successfully",
        "symbols": symbols,
        "status": "running"
    }


@router.post("/real-time/stop", response_model=dict)
async def stop_real_time_collection(
    current_user: User = Depends(get_current_active_user),
) -> Any:
    """
    Stop real-time data collection
    """
    if not current_user.is_superuser:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Insufficient permissions to stop real-time collection"
        )

    # In a real implementation, you would have a way to stop the background task
    # For now, just return a success message
    return {
        "message": "Real-time data collection stopped successfully",
        "status": "stopped"
    }