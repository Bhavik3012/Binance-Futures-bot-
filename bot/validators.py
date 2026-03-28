"""CLI-facing validation helpers."""

from __future__ import annotations

from decimal import Decimal, InvalidOperation

from bot.exceptions import ValidationError

VALID_SIDES = {"BUY", "SELL"}
VALID_ORDER_TYPES = {"MARKET", "LIMIT"}


def normalize_symbol(symbol: str) -> str:
    normalized = (symbol or "").strip().upper()
    if not normalized:
        raise ValidationError("Symbol is required.")
    return normalized


def validate_side(side: str) -> str:
    normalized = (side or "").strip().upper()
    if normalized not in VALID_SIDES:
        raise ValidationError(f"Invalid side '{side}'. Use BUY or SELL.")
    return normalized


def validate_order_type(order_type: str) -> str:
    normalized = (order_type or "").strip().upper()
    if normalized not in VALID_ORDER_TYPES:
        raise ValidationError(f"Invalid order type '{order_type}'. Use MARKET or LIMIT.")
    return normalized


def parse_positive_decimal(value: str | int | float | Decimal | None, field_name: str) -> Decimal:
    if value in (None, ""):
        raise ValidationError(f"{field_name} is required.")
    try:
        parsed = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError) as exc:
        raise ValidationError(f"{field_name} must be a valid number.") from exc
    if parsed <= 0:
        raise ValidationError(f"{field_name} must be greater than zero.")
    return parsed


def validate_order_inputs(
    *,
    symbol: str,
    side: str,
    order_type: str,
    quantity: str | int | float | Decimal,
    price: str | int | float | Decimal | None = None,
) -> dict[str, Decimal | str | None]:
    parsed_price = None if price in (None, "") else parse_positive_decimal(price, "Price")
    payload: dict[str, Decimal | str | None] = {
        "symbol": normalize_symbol(symbol),
        "side": validate_side(side),
        "order_type": validate_order_type(order_type),
        "quantity": parse_positive_decimal(quantity, "Quantity"),
        "price": parsed_price,
    }
    if payload["order_type"] == "LIMIT" and parsed_price is None:
        raise ValidationError("Price is required for LIMIT orders.")
    if payload["order_type"] == "MARKET" and parsed_price is not None:
        raise ValidationError("Price must not be provided for MARKET orders.")
    return payload
