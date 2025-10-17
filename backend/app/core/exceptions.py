"""
Custom exceptions for the Quant Platform
"""

from typing import Any, Dict, Optional


class QuantPlatformException(Exception):
    """Base exception for Quant Platform"""

    def __init__(
        self,
        message: str,
        error_code: str = "GENERAL_ERROR",
        status_code: int = 500,
        details: Optional[Dict[str, Any]] = None,
    ):
        self.message = message
        self.error_code = error_code
        self.status_code = status_code
        self.details = details or {}
        super().__init__(self.message)


class AuthenticationError(QuantPlatformException):
    """Authentication related errors"""

    def __init__(self, message: str = "Authentication failed", details: Optional[Dict[str, Any]] = None):
        super().__init__(
            message=message,
            error_code="AUTH_ERROR",
            status_code=401,
            details=details,
        )


class AuthorizationError(QuantPlatformException):
    """Authorization related errors"""

    def __init__(self, message: str = "Insufficient permissions", details: Optional[Dict[str, Any]] = None):
        super().__init__(
            message=message,
            error_code="AUTHZ_ERROR",
            status_code=403,
            details=details,
        )


class ValidationError(QuantPlatformException):
    """Validation related errors"""

    def __init__(self, message: str = "Validation failed", details: Optional[Dict[str, Any]] = None):
        super().__init__(
            message=message,
            error_code="VALIDATION_ERROR",
            status_code=400,
            details=details,
        )


class NotFoundError(QuantPlatformException):
    """Resource not found errors"""

    def __init__(self, message: str = "Resource not found", details: Optional[Dict[str, Any]] = None):
        super().__init__(
            message=message,
            error_code="NOT_FOUND",
            status_code=404,
            details=details,
        )


class DatabaseError(QuantPlatformException):
    """Database related errors"""

    def __init__(self, message: str = "Database operation failed", details: Optional[Dict[str, Any]] = None):
        super().__init__(
            message=message,
            error_code="DATABASE_ERROR",
            status_code=500,
            details=details,
        )


class ExternalServiceError(QuantPlatformException):
    """External service related errors"""

    def __init__(self, message: str = "External service error", details: Optional[Dict[str, Any]] = None):
        super().__init__(
            message=message,
            error_code="EXTERNAL_SERVICE_ERROR",
            status_code=503,
            details=details,
        )


class DataCollectionError(QuantPlatformException):
    """Data collection related errors"""

    def __init__(self, message: str = "Data collection failed", details: Optional[Dict[str, Any]] = None):
        super().__init__(
            message=message,
            error_code="DATA_COLLECTION_ERROR",
            status_code=500,
            details=details,
        )


class BacktestError(QuantPlatformException):
    """Backtesting related errors"""

    def __init__(self, message: str = "Backtest execution failed", details: Optional[Dict[str, Any]] = None):
        super().__init__(
            message=message,
            error_code="BACKTEST_ERROR",
            status_code=500,
            details=details,
        )


class StrategyError(QuantPlatformException):
    """Strategy related errors"""

    def __init__(self, message: str = "Strategy execution failed", details: Optional[Dict[str, Any]] = None):
        super().__init__(
            message=message,
            error_code="STRATEGY_ERROR",
            status_code=500,
            details=details,
        )


class RiskManagementError(QuantPlatformException):
    """Risk management related errors"""

    def __init__(self, message: str = "Risk management violation", details: Optional[Dict[str, Any]] = None):
        super().__init__(
            message=message,
            error_code="RISK_ERROR",
            status_code=400,
            details=details,
        )


class DataValidationError(QuantPlatformException):
    """Data validation related errors"""

    def __init__(self, message: str = "Data validation failed", details: Optional[Dict[str, Any]] = None):
        super().__init__(
            message=message,
            error_code="DATA_VALIDATION_ERROR",
            status_code=400,
            details=details,
        )


class InsufficientDataError(QuantPlatformException):
    """Insufficient data errors"""

    def __init__(self, message: str = "Insufficient data for operation", details: Optional[Dict[str, Any]] = None):
        super().__init__(
            message=message,
            error_code="INSUFFICIENT_DATA",
            status_code=400,
            details=details,
        )


class CalculationError(QuantPlatformException):
    """Calculation related errors"""

    def __init__(self, message: str = "Calculation failed", details: Optional[Dict[str, Any]] = None):
        super().__init__(
            message=message,
            error_code="CALCULATION_ERROR",
            status_code=500,
            details=details,
        )


class ConfigurationError(QuantPlatformException):
    """Configuration related errors"""

    def __init__(self, message: str = "Configuration error", details: Optional[Dict[str, Any]] = None):
        super().__init__(
            message=message,
            error_code="CONFIG_ERROR",
            status_code=500,
            details=details,
        )