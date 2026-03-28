"""Tests for order orchestration and exchange rule validation."""

import unittest
from decimal import Decimal

from bot.exceptions import BinanceAPIError, NetworkError, ValidationError
from bot.orders import OrderService


class FakeBinanceClient:
    def __init__(self) -> None:
        self.created_orders: list[dict[str, object]] = []

    def get_exchange_info(self) -> dict[str, object]:
        return {
            "symbols": [
                {
                    "symbol": "BTCUSDT",
                    "status": "TRADING",
                    "filters": [
                        {"filterType": "PRICE_FILTER", "minPrice": "0.10", "maxPrice": "1000000", "tickSize": "0.10"},
                        {"filterType": "LOT_SIZE", "minQty": "0.001", "maxQty": "100", "stepSize": "0.001"},
                        {"filterType": "MARKET_LOT_SIZE", "minQty": "0.001", "maxQty": "100", "stepSize": "0.001"},
                        {"filterType": "MIN_NOTIONAL", "notional": "100"},
                    ],
                }
            ]
        }

    def get_symbol_price(self, symbol: str) -> Decimal:
        if symbol != "BTCUSDT":
            raise AssertionError("Unexpected symbol")
        return Decimal("50000")

    def create_order(self, **kwargs: object) -> dict[str, object]:
        self.created_orders.append(kwargs)
        return {"orderId": 123456, "status": "NEW", "executedQty": "0.000"}

    def get_order(self, *, symbol: str, order_id: int | str) -> dict[str, object]:
        return {
            "symbol": symbol,
            "orderId": order_id,
            "status": "FILLED",
            "executedQty": "0.003",
            "avgPrice": "50000.0",
        }


class ErroringClient(FakeBinanceClient):
    def create_order(self, **kwargs: object) -> dict[str, object]:
        raise BinanceAPIError("boom", status_code=400)


class NetworkErrorClient(FakeBinanceClient):
    def create_order(self, **kwargs: object) -> dict[str, object]:
        raise NetworkError("network down")


class OrderServiceTests(unittest.TestCase):
    def test_market_order_flow_succeeds(self) -> None:
        client = FakeBinanceClient()
        result = OrderService(client).place_order(
            symbol="BTCUSDT",
            side="BUY",
            order_type="MARKET",
            quantity="0.003",
        )
        self.assertEqual(result["order"]["orderId"], 123456)
        self.assertEqual(result["order"]["status"], "FILLED")
        self.assertEqual(client.created_orders[0]["order_type"], "MARKET")

    def test_limit_order_flow_succeeds(self) -> None:
        client = FakeBinanceClient()
        result = OrderService(client).place_order(
            symbol="BTCUSDT",
            side="SELL",
            order_type="LIMIT",
            quantity="0.003",
            price="50000.0",
        )
        self.assertEqual(result["request"]["price"], Decimal("50000.0"))
        self.assertEqual(client.created_orders[0]["price"], Decimal("50000.0"))

    def test_invalid_step_size_is_rejected(self) -> None:
        with self.assertRaisesRegex(ValidationError, "step size"):
            OrderService(FakeBinanceClient()).place_order(
                symbol="BTCUSDT",
                side="BUY",
                order_type="MARKET",
                quantity="0.0035",
            )

    def test_min_notional_is_enforced(self) -> None:
        with self.assertRaisesRegex(ValidationError, "below the minimum"):
            OrderService(FakeBinanceClient()).place_order(
                symbol="BTCUSDT",
                side="BUY",
                order_type="LIMIT",
                quantity="0.001",
                price="10000",
            )

    def test_api_errors_propagate(self) -> None:
        with self.assertRaises(BinanceAPIError):
            OrderService(ErroringClient()).place_order(
                symbol="BTCUSDT",
                side="BUY",
                order_type="MARKET",
                quantity="0.003",
            )

    def test_network_errors_propagate(self) -> None:
        with self.assertRaises(NetworkError):
            OrderService(NetworkErrorClient()).place_order(
                symbol="BTCUSDT",
                side="BUY",
                order_type="MARKET",
                quantity="0.003",
            )
