"""Tests for Binance client helper functions."""

import hmac
import unittest
from hashlib import sha256

from bot.client import build_query_string, generate_signature, mask_sensitive_data


class ClientHelperTests(unittest.TestCase):
    def test_build_query_string_sorts_keys(self) -> None:
        query = build_query_string({"symbol": "BTCUSDT", "side": "BUY", "quantity": "0.001"})
        self.assertEqual(query, "quantity=0.001&side=BUY&symbol=BTCUSDT")

    def test_generate_signature_matches_hmac(self) -> None:
        params = {"symbol": "BTCUSDT", "side": "BUY", "timestamp": 1700000000000}
        expected = hmac.new(
            b"secret",
            b"side=BUY&symbol=BTCUSDT&timestamp=1700000000000",
            sha256,
        ).hexdigest()
        self.assertEqual(generate_signature("secret", params), expected)

    def test_mask_sensitive_data_redacts_nested_payloads(self) -> None:
        masked = mask_sensitive_data(
            {
                "signature": "abc",
                "nested": {"api_secret": "def"},
                "normal": "value",
            }
        )
        self.assertEqual(masked["signature"], "***")
        self.assertEqual(masked["nested"]["api_secret"], "***")
        self.assertEqual(masked["normal"], "value")
