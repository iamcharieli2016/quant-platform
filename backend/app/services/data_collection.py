"""
Data collection service for Tushare Pro API
"""

import asyncio
import pandas as pd
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, text
import tushare as ts
import structlog
from kafka import KafkaProducer
import json

from app.core.config import settings
from app.core.exceptions import DataCollectionError, ExternalServiceError
from app.core.logging import log_data_collection, get_logger
from app.models.market_data import (
    StockInfo, IndexInfo, MarketDataDaily, MarketDataMinute, TickData,
    DataCollectionTask, MarketDataQuality, DataSource, MarketDataType,
    DataFrequency, MarketDataQuality as DataQuality
)

logger = get_logger(__name__)


class TushareDataCollector:
    """Tushare Pro API data collector"""

    def __init__(self):
        self.token = settings.TUSHARE_TOKEN
        self.rate_limit = settings.TUSHARE_RATE_LIMIT
        self.pro = None
        self._initialize_api()

    def _initialize_api(self):
        """Initialize Tushare API"""
        try:
            ts.set_token(self.token)
            self.pro = ts.pro_api()
            logger.info("Tushare API initialized successfully")
        except Exception as e:
            logger.error("Failed to initialize Tushare API", error=str(e))
            raise ExternalServiceError(f"Tushare API initialization failed: {str(e)}")

    async def collect_stock_basic_info(self, db: AsyncSession) -> int:
        """Collect stock basic information"""
        try:
            logger.info("Collecting stock basic information")

            # Get stock basic info
            df = self.pro.stock_basic(
                exchange='',
                list_status='L',
                fields='ts_code,symbol,name,area,industry,list_date,market,exchange,is_hs'
            )

            if df.empty:
                logger.warning("No stock basic information returned from Tushare")
                return 0

            # Process and store data
            records_added = 0
            for _, row in df.iterrows():
                # Check if stock already exists
                result = await db.execute(
                    select(StockInfo).where(StockInfo.symbol == row['symbol'])
                )
                existing_stock = result.scalar_one_or_none()

                if not existing_stock:
                    # Create new stock info
                    stock_info = StockInfo(
                        symbol=row['symbol'],
                        name=row['name'],
                        full_name=row['name'],
                        market=row['market'],
                        industry=row['industry'],
                        sector=row['area'],
                        list_date=pd.to_datetime(row['list_date']) if pd.notna(row['list_date']) else None,
                        is_active=True,
                        metadata={
                            'ts_code': row['ts_code'],
                            'exchange': row['exchange'],
                            'is_hs': row['is_hs']
                        }
                    )
                    db.add(stock_info)
                    records_added += 1

            await db.commit()

            log_data_collection(
                source="tushare",
                data_type="stock_basic_info",
                records_count=records_added
            )

            logger.info(f"Stock basic information collection completed, {records_added} new stocks added")
            return records_added

        except Exception as e:
            logger.error("Failed to collect stock basic information", error=str(e))
            raise DataCollectionError(f"Stock basic info collection failed: {str(e)}")

    async def collect_index_basic_info(self, db: AsyncSession) -> int:
        """Collect index basic information"""
        try:
            logger.info("Collecting index basic information")

            # Get index basic info
            df = self.pro.index_basic(
                market='SSE',
                fields='ts_code,name,fullname,market,publisher,index_type,category,base_date,base_point,list_date,weight_rule,desc'
            )

            if df.empty:
                logger.warning("No index basic information returned from Tushare")
                return 0

            # Process and store data
            records_added = 0
            for _, row in df.iterrows():
                # Check if index already exists
                result = await db.execute(
                    select(IndexInfo).where(IndexInfo.symbol == row['ts_code'])
                )
                existing_index = result.scalar_one_or_none()

                if not existing_index:
                    # Create new index info
                    index_info = IndexInfo(
                        symbol=row['ts_code'],
                        name=row['name'],
                        full_name=row['fullname'],
                        market=row['market'],
                        index_type=row['index_type'],
                        base_date=pd.to_datetime(row['base_date']) if pd.notna(row['base_date']) else None,
                        base_value=row['base_point'],
                        is_active=True,
                        metadata={
                            'category': row['category'],
                            'list_date': row['list_date'],
                            'weight_rule': row['weight_rule'],
                            'description': row['desc']
                        }
                    )
                    db.add(index_info)
                    records_added += 1

            await db.commit()

            log_data_collection(
                source="tushare",
                data_type="index_basic_info",
                records_count=records_added
            )

            logger.info(f"Index basic information collection completed, {records_added} new indices added")
            return records_added

        except Exception as e:
            logger.error("Failed to collect index basic information", error=str(e))
            raise DataCollectionError(f"Index basic info collection failed: {str(e)}")

    async def collect_daily_data(
        self,
        db: AsyncSession,
        symbols: List[str],
        start_date: datetime,
        end_date: datetime
    ) -> int:
        """Collect daily market data"""
        try:
            logger.info(
                "Collecting daily market data",
                symbols_count=len(symbols),
                start_date=start_date.strftime('%Y-%m-%d'),
                end_date=end_date.strftime('%Y-%m-%d')
            )

            records_added = 0

            # Process symbols in batches to avoid rate limiting
            batch_size = 50
            for i in range(0, len(symbols), batch_size):
                batch_symbols = symbols[i:i + batch_size]

                for symbol in batch_symbols:
                    try:
                        # Get daily data for each symbol
                        df = self.pro.daily(
                            ts_code=symbol,
                            start_date=start_date.strftime('%Y%m%d'),
                            end_date=end_date.strftime('%Y%m%d')
                        )

                        if df.empty:
                            continue

                        # Process each day's data
                        for _, row in df.iterrows():
                            # Check if data already exists
                            trade_date = pd.to_datetime(row['trade_date'])
                            result = await db.execute(
                                select(MarketDataDaily).where(
                                    MarketDataDaily.symbol == symbol,
                                    MarketDataDaily.date == trade_date
                                )
                            )
                            existing_data = result.scalar_one_or_none()

                            if not existing_data:
                                # Create new daily data record
                                daily_data = MarketDataDaily(
                                    symbol=symbol,
                                    date=trade_date,
                                    open=row['open'],
                                    high=row['high'],
                                    low=row['low'],
                                    close=row['close'],
                                    volume=row['vol'],
                                    amount=row.get('amount', 0),
                                    change=row.get('change', 0),
                                    change_pct=row.get('pct_chg', 0),
                                    data_source=DataSource.TUSHARE,
                                    data_quality=DataQuality.GOOD
                                )
                                db.add(daily_data)
                                records_added += 1

                        # Small delay to respect rate limits
                        await asyncio.sleep(0.1)

                    except Exception as e:
                        logger.error(f"Failed to collect daily data for {symbol}", error=str(e))
                        continue

                # Commit after each batch
                await db.commit()

            log_data_collection(
                source="tushare",
                data_type="daily_market_data",
                records_count=records_added
            )

            logger.info(f"Daily market data collection completed, {records_added} new records added")
            return records_added

        except Exception as e:
            logger.error("Failed to collect daily market data", error=str(e))
            raise DataCollectionError(f"Daily market data collection failed: {str(e)}")

    async def collect_minute_data(
        self,
        symbols: List[str],
        date: datetime,
        kafka_producer: Optional[KafkaProducer] = None
    ) -> int:
        """Collect minute-level market data and optionally send to Kafka"""
        try:
            logger.info(
                "Collecting minute market data",
                symbols_count=len(symbols),
                date=date.strftime('%Y-%m-%d')
            )

            records_added = 0

            for symbol in symbols:
                try:
                    # Get minute data (this is a simplified example, actual implementation
                    # would depend on Tushare's minute data API availability)
                    df = self.pro.stk_mins(
                        ts_code=symbol,
                        start_date=date.strftime('%Y%m%d'),
                        end_date=date.strftime('%Y%m%d')
                    )

                    if df.empty:
                        continue

                    # Process minute data
                    for _, row in df.iterrows():
                        minute_data = {
                            'symbol': symbol,
                            'time': pd.to_datetime(row['trade_time']),
                            'open': row['open'],
                            'high': row['high'],
                            'low': row['low'],
                            'close': row['close'],
                            'volume': row['vol'],
                            'amount': row.get('amount', 0),
                            'data_source': DataSource.TUSHARE,
                            'data_quality': DataQuality.GOOD
                        }

                        # Send to Kafka if producer is available
                        if kafka_producer:
                            kafka_producer.send(
                                settings.KAFKA_MARKET_DATA_TOPIC,
                                value=json.dumps(minute_data, default=str).encode('utf-8'),
                                key=symbol.encode('utf-8')
                            )

                        records_added += 1

                    # Small delay to respect rate limits
                    await asyncio.sleep(0.1)

                except Exception as e:
                    logger.error(f"Failed to collect minute data for {symbol}", error=str(e))
                    continue

            # Flush Kafka producer
            if kafka_producer:
                kafka_producer.flush()

            log_data_collection(
                source="tushare",
                data_type="minute_market_data",
                records_count=records_added
            )

            logger.info(f"Minute market data collection completed, {records_added} new records added")
            return records_added

        except Exception as e:
            logger.error("Failed to collect minute market data", error=str(e))
            raise DataCollectionError(f"Minute market data collection failed: {str(e)}")

    async def validate_data_quality(
        self,
        db: AsyncSession,
        symbol: str,
        date: datetime
    ) -> Dict[str, Any]:
        """Validate data quality for a specific symbol and date"""
        try:
            # Get daily data for the symbol and date
            result = await db.execute(
                select(MarketDataDaily).where(
                    MarketDataDaily.symbol == symbol,
                    MarketDataDaily.date == date
                )
            )
            data = result.scalar_one_or_none()

            if not data:
                return {
                    'symbol': symbol,
                    'date': date,
                    'is_complete': False,
                    'issues': ['No data found'],
                    'overall_quality': DataQuality.BAD
                }

            # Perform quality checks
            issues = []

            # Check price validity
            is_price_valid = (
                data.open > 0 and data.high > 0 and
                data.low > 0 and data.close > 0 and
                data.high >= data.low and
                data.open >= data.low and data.open <= data.high and
                data.close >= data.low and data.close <= data.high
            )

            if not is_price_valid:
                issues.append('Invalid price data')

            # Check volume validity
            is_volume_valid = data.volume >= 0
            if not is_volume_valid:
                issues.append('Invalid volume data')

            # Check continuity (compare with previous day)
            prev_result = await db.execute(
                select(MarketDataDaily).where(
                    MarketDataDaily.symbol == symbol,
                    MarketDataDaily.date < date
                ).order_by(MarketDataDaily.date.desc()).limit(1)
            )
            prev_data = prev_result.scalar_one_or_none()

            is_continuous = True
            if prev_data:
                # Check for large gaps or suspicious changes
                price_change_pct = abs((data.close - prev_data.close) / prev_data.close * 100)
                if price_change_pct > 20:  # More than 20% change
                    is_continuous = False
                    issues.append(f'Large price change: {price_change_pct:.2f}%')

            # Determine overall quality
            if not issues:
                overall_quality = DataQuality.EXCELLENT
            elif len(issues) <= 1:
                overall_quality = DataQuality.GOOD
            elif len(issues) <= 2:
                overall_quality = DataQuality.FAIR
            else:
                overall_quality = DataQuality.POOR

            quality_check = {
                'symbol': symbol,
                'data_date': date,
                'data_frequency': DataFrequency.DAILY,
                'is_price_valid': is_price_valid,
                'is_volume_valid': is_volume_valid,
                'is_continuous': is_continuous,
                'is_complete': True,
                'issues': issues,
                'overall_quality': overall_quality,
                'check_parameters': {
                    'max_price_change_pct': 20,
                    'min_volume': 0
                }
            }

            return quality_check

        except Exception as e:
            logger.error(f"Failed to validate data quality for {symbol} on {date}", error=str(e))
            return {
                'symbol': symbol,
                'data_date': date,
                'is_complete': False,
                'issues': [f'Validation error: {str(e)}'],
                'overall_quality': DataQuality.BAD
            }

    def get_rate_limit_info(self) -> Dict[str, Any]:
        """Get current rate limit information"""
        # This is a simplified implementation
        # In a real implementation, you would track API usage
        return {
            'limit': self.rate_limit,
            'used': 0,  # Would be tracked in a real implementation
            'remaining': self.rate_limit,
            'reset_time': None
        }


class DataCollectionService:
    """Main data collection service"""

    def __init__(self):
        self.tushare_collector = TushareDataCollector()
        self.kafka_producer = None
        self._initialize_kafka()

    def _initialize_kafka(self):
        """Initialize Kafka producer"""
        try:
            self.kafka_producer = KafkaProducer(
                bootstrap_servers=settings.KAFKA_BOOTSTRAP_SERVERS.split(','),
                value_serializer=lambda v: json.dumps(v, default=str).encode('utf-8'),
                key_serializer=lambda k: k.encode('utf-8') if k else None,
                compression_type='gzip',
                batch_size=16384,
                linger_ms=10,
                acks=1,
                retries=3,
                max_in_flight_requests_per_connection=5
            )
            logger.info("Kafka producer initialized successfully")
        except Exception as e:
            logger.error("Failed to initialize Kafka producer", error=str(e))
            # Don't raise error, Kafka is optional for basic data collection

    async def start_full_collection(self, db: AsyncSession) -> Dict[str, Any]:
        """Start full data collection process"""
        try:
            logger.info("Starting full data collection process")

            results = {
                'stock_info': 0,
                'index_info': 0,
                'daily_data': 0,
                'minute_data': 0,
                'errors': []
            }

            # Collect basic information
            try:
                results['stock_info'] = await self.tushare_collector.collect_stock_basic_info(db)
            except Exception as e:
                results['errors'].append(f"Stock info collection failed: {str(e)}")

            try:
                results['index_info'] = await self.tushare_collector.collect_index_basic_info(db)
            except Exception as e:
                results['errors'].append(f"Index info collection failed: {str(e)}")

            # Collect daily data for the last 30 days
            end_date = datetime.now()
            start_date = end_date - timedelta(days=30)

            # Get all active stock symbols
            result = await db.execute(
                select(StockInfo.symbol).where(StockInfo.is_active == True)
            )
            symbols = [row[0] for row in result.fetchall()]

            if symbols:
                try:
                    results['daily_data'] = await self.tushare_collector.collect_daily_data(
                        db, symbols, start_date, end_date
                    )
                except Exception as e:
                    results['errors'].append(f"Daily data collection failed: {str(e)}")

            logger.info("Full data collection process completed", results=results)
            return results

        except Exception as e:
            logger.error("Full data collection process failed", error=str(e))
            raise DataCollectionError(f"Full data collection failed: {str(e)}")

    async def start_real_time_collection(self):
        """Start real-time data collection"""
        logger.info("Starting real-time data collection")

        # This would run continuously and collect real-time data
        # For now, it's a placeholder for the real implementation
        while True:
            try:
                # Collect real-time data logic here
                await asyncio.sleep(60)  # Collect every minute
            except Exception as e:
                logger.error("Real-time collection error", error=str(e))
                await asyncio.sleep(60)  # Wait before retrying

    def close(self):
        """Close resources"""
        if self.kafka_producer:
            self.kafka_producer.close()
            logger.info("Kafka producer closed")


# Global data collection service instance
data_collection_service = DataCollectionService()