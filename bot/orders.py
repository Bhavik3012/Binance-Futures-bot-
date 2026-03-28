"""Order placement orchestration and exchange filter validation."""

from __future__ import annotations

import logging
from decimal import Decimal
from typing import Any

from bot.exceptions import ValidationError
from bot.validators import validate_order_inputs


class OrderService:
    """Validates and submits orders through the Binance client."""

    def __init__(self, client: Any, logger: logging.Logger | None = None) -> None:
        self.client = client
        self.logger = logger or logging.getLogger("trading_bot.orders")

    def place_order(
        self,
        *,
        symbol: str,
        side: str,
        order_type: str,
        quantity: str | int | float | Decimal,
        price: str | int | float | Decimal | None = None,
    ) -> dict[str, Any]:
        validated = validate_order_inputs(
            symbol=symbol,
            side=side,
            order_type=order_type,
            quantity=quantity,
            price=price,
        )
        symbol_info = self._get_symbol_info(str(validated["symbol"]))
        self._validate_symbol_constraints(symbol_info, validated)
        create_response = self.client.create_order(
            symbol=str(validated["symbol"]),
            side=str(validated["side"]),
            order_type=str(validated["order_type"]),
            quantity=validated["quantity"],
            price=validated["price"],
        )
        order_id = create_response.get("orderId")
        order_response = (
            self.client.get_order(symbol=str(validated["symbol"]), order_id=order_id)
            if order_id is not None
            else create_response
        )
        self.logger.info(
            "Order completed symbol=%s side=%s order_type=%s order_id=%s",
            validated["symbol"],
            validated["side"],
            validated["order_type"],
            order_id,
        )
        return {"request": validated, "create_response": create_response, "order": order_response}

    def _get_symbol_info(self, symbol: str) -> dict[str, Any]:
        for symbol_info in self.client.get_exchange_info().get("symbols", []):
            if symbol_info.get("symbol") == symbol:
                return symbol_info
        raise ValidationError(f"Symbol '{symbol}' was not found on Binance Futures.")

    def _validate_symbol_constraints(
        self,
        symbol_info: dict[str, Any],
        order_request: dict[str, Decimal | str | None],
    ) -> None:
        if symbol_info.get("status") != "TRADING":
            raise ValidationError(
                f"Symbol {symbol_info.get('symbol')} is not tradable right now (status={symbol_info.get('status')})."
            )
        filters = {
            filter_item["filterType"]: filter_item
            for filter_item in symbol_info.get("filters", [])
            if "filterType" in filter_item
        }
        quantity = order_request["quantity"]
        order_type = order_request["order_type"]
        price = order_request["price"]
        lot_size = filters.get("MARKET_LOT_SIZE" if order_type == "MARKET" else "LOT_SIZE")
        if lot_size:
            self._validate_range_and_step(
                value=quantity,
                field_name="Quantity",
                min_value=lot_size.get("minQty"),
                max_value=lot_size.get("maxQty"),
                step_size=lot_size.get("stepSize"),
            )
        if order_type == "LIMIT" and filters.get("PRICE_FILTER"):
            price_filter = filters["PRICE_FILTER"]
            self._validate_range_and_step(
                value=price,
                field_name="Price",
                min_value=price_filter.get("minPrice"),
                max_value=price_filter.get("maxPrice"),
                step_size=price_filter.get("tickSize"),
            )
        notional_filter = filters.get("MIN_NOTIONAL") or filters.get("NOTIONAL")
        if notional_filter:
            min_notional_raw = notional_filter.get("notional") or notional_filter.get("minNotional")
            if min_notional_raw is not None:
                min_notional = Decimal(str(min_notional_raw))
                order_notional = self._calculate_notional(
                    symbol=str(order_request["symbol"]),
                    quantity=quantity,
                    order_type=str(order_type),
                    price=price,
                )
                if order_notional < min_notional:
                    raise ValidationError(
                        f"Order notional {self._display_decimal(order_notional)} is below the minimum "
                        f"{self._display_decimal(min_notional)} for {order_request['symbol']}."
                    )

    def _calculate_notional(
        self,
        *,
        symbol: str,
        quantity: Decimal,
        order_type: str,
        price: Decimal | None,
    ) -> Decimal:
        effective_price = price if order_type == "LIMIT" else self.client.get_symbol_price(symbol)
        return quantity * effective_price

    def _validate_range_and_step(
        self,
        *,
        value: Decimal | str | None,
        field_name: str,
        min_value: str | None,
        max_value: str | None,
        step_size: str | None,
    ) -> None:
        if value is None:
            raise ValidationError(f"{field_name} is required.")
        decimal_value = Decimal(str(value))
        minimum = Decimal(str(min_value)) if min_value not in (None, "0", "0.0") else None
        maximum = Decimal(str(max_value)) if max_value not in (None, "0", "0.0") else None
        step = Decimal(str(step_size)) if step_size not in (None, "0", "0.0") else None
        if minimum is not None and decimal_value < minimum:
            raise ValidationError(f"{field_name} must be at least {self._display_decimal(minimum)}.")
        if maximum is not None and decimal_value > maximum:
            raise ValidationError(f"{field_name} must be at most {self._display_decimal(maximum)}.")
        if step is not None and not self._is_step_aligned(decimal_value, step):
            raise ValidationError(f"{field_name} must align to step size {self._display_decimal(step)}.")

    @staticmethod
    def _is_step_aligned(value: Decimal, step: Decimal) -> bool:
        quotient = value / step
        return quotient == quotient.to_integral_value()

    @staticmethod
    def _display_decimal(value: Decimal) -> str:
        text = format(value.normalize(), "f")
        if "." in text:
            text = text.rstrip("0").rstrip(".")
        return text or "0"
