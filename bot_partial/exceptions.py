"""Custom exceptions used across the trading bot."""


class TradingBotError(Exception):
    """Base exception for all application-specific failures."""


class ValidationError(TradingBotError):
    """Raised when user input or symbol constraints are invalid."""


class ConfigurationError(TradingBotError):
    """Raised when required runtime configuration is missing."""


class NetworkError(TradingBotError):
    """Raised when the application cannot reach the Binance API."""

    def __init__(self, message: str, original_exception: Exception | None = None) -> None:
        super().__init__(message)
        self.original_exception = original_exception


class BinanceAPIError(TradingBotError):
    """Raised when Binance returns an API-level failure."""

    def __init__(
        self,
        message: str,
        *,
        code: int | None = None,
        status_code: int | None = None,
        payload: object | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.status_code = status_code
        self.payload = payload
