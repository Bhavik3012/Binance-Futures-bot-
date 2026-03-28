"""Tests for CLI-facing validation helpers."""

import unittest
from decimal import Decimal

from bot.exceptions import ValidationError
from bot.validators import validate_order_inputs


class ValidateOrderInputsTests(unittest.TestCase):
    def test_market_order_is_normalized(self) -> None:
        payload = validate_order_inputs(
            symbol="btcusdt",
            side="buy",
            order_type="market",
            quantity="0.001",
        )
        self.assertEqual(payload["symbol"], "BTCUSDT")
        self.assertEqual(payload["side"], "BUY")
        self.assertEqual(payload["order_type"], "MARKET")
        self.assertEqual(payload["quantity"], Decimal("0.001"))
        self.assertIsNone(payload["price"])

    def test_limit_order_requires_price(self) -> None:
        with self.assertRaisesRegex(ValidationError, "Price is required"):
            validate_order_inputs(
                symbol="BTCUSDT",
                side="BUY",
                order_type="LIMIT",
                quantity="0.001",
            )

    def test_market_order_rejects_price(self) -> None:
        with self.assertRaisesRegex(ValidationError, "must not be provided"):
            validate_order_inputs(
                symbol="BTCUSDT",
                side="BUY",
                order_type="MARKET",
                quantity="0.001",
                price="50000",
            )

    def test_invalid_side_is_rejected(self) -> None:
        with self.assertRaisesRegex(ValidationError, "Invalid side"):
            validate_order_inputs(
                symbol="BTCUSDT",
                side="HOLD",
                order_type="MARKET",
                quantity="0.001",
            )

    def test_quantity_must_be_positive(self) -> None:
        with self.assertRaisesRegex(ValidationError, "greater than zero"):
            validate_order_inputs(
                symbol="BTCUSDT",
                side="BUY",
                order_type="MARKET",
                quantity="0",
            )
