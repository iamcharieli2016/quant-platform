"""
Logging configuration for the Quant Platform
"""

import logging
import sys
from typing import Any, Dict
import structlog
from structlog.stdlib import LoggerFactory
from structlog.dev import ConsoleRenderer
import orjson


def setup_logging() -> None:
    """Setup structured logging configuration"""

    # Configure standard library logging
    logging.basicConfig(
        format="%(message)s",
        stream=sys.stdout,
        level=logging.INFO,
        force=True,
    )

    # Configure structlog
    structlog.configure(
        logger_factory=LoggerFactory(),
        processors=[
            structlog.stdlib.filter_by_level,
            structlog.stdlib.add_logger_name,
            structlog.stdlib.add_log_level,
            structlog.stdlib.PositionalArgumentsFormatter(),
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            structlog.processors.UnicodeDecoder(),
            structlog.processors.JSONRenderer(serializer=orjson.dumps),
        ],
        context_class=dict,
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=True,
    )


def get_logger(name: str) -> structlog.stdlib.BoundLogger:
    """Get a structured logger instance"""
    return structlog.get_logger(name)


class LoggingContext:
    """Context manager for structured logging"""

    def __init__(self, **kwargs: Any):
        self.context = kwargs
        self.logger = structlog.get_logger()

    def __enter__(self) -> "LoggingContext":
        self.logger = self.logger.bind(**self.context)
        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        if exc_type is not None:
            self.logger.error(
                "Context execution failed",
                exc_info=(exc_type, exc_val, exc_tb),
            )


def log_api_call(func_name: str, **kwargs: Any) -> Dict[str, Any]:
    """Log API call with structured data"""
    logger = get_logger("api")
    log_data = {
        "event": "api_call",
        "function": func_name,
        "params": kwargs,
    }
    logger.info(**log_data)
    return log_data


def log_data_operation(operation: str, table: str, rows_affected: int = 0, **kwargs: Any) -> None:
    """Log database operations"""
    logger = get_logger("database")
    logger.info(
        "Database operation",
        operation=operation,
        table=table,
        rows_affected=rows_affected,
        **kwargs,
    )


def log_backtest_execution(strategy_id: str, backtest_id: str, status: str, **kwargs: Any) -> None:
    """Log backtest execution events"""
    logger = get_logger("backtest")
    logger.info(
        "Backtest execution",
        strategy_id=strategy_id,
        backtest_id=backtest_id,
        status=status,
        **kwargs,
    )


def log_data_collection(source: str, data_type: str, records_count: int, **kwargs: Any) -> None:
    """Log data collection events"""
    logger = get_logger("data_collection")
    logger.info(
        "Data collection",
        source=source,
        data_type=data_type,
        records_count=records_count,
        **kwargs,
    )


def log_risk_event(event_type: str, severity: str, details: Dict[str, Any], **kwargs: Any) -> None:
    """Log risk management events"""
    logger = get_logger("risk")
    log_level = logging.WARNING if severity == "warning" else logging.ERROR
    logger.log(
        log_level,
        "Risk event",
        event_type=event_type,
        severity=severity,
        details=details,
        **kwargs,
    )