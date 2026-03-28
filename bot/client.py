"""Binance Futures HTTP client."""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import time
from decimal import Decimal
from typing import Any
from urllib.parse import urlencode

import httpx

from bot.exceptions import BinanceAPIError, ConfigurationError, NetworkError

SENSITIVE_KEYS = {"api_key", "api_secret", "signature", "x-mbx-apikey"}


def build_query_string(params: dict[str, Any]) -> str:
    items = []
    for key, value in sorted(params.items()):
        if value is None:
            continue
        if isinstance(value, Decimal):
            value = format(value.normalize(), "f")
        items.append((key, str(value)))
    return urlencode(items)


def generate_signature(secret: str, params: dict[str, Any]) -> str:
    payload = build_query_string(params)
    return hmac.new(secret.encode(), payload.encode(), hashlib.sha256).hexdigest()


def mask_sensitive_data(data: Any) -> Any:
    if isinstance(data, dict):
        return {
            key: "***" if key.lower() in SENSITIVE_KEYS else mask_sensitive_data(value)
            for key, value in data.items()
        }
    if isinstance(data, list):
        return [mask_sensitive_data(item) for item in data]
    return data


class BinanceFuturesClient:
    """Thin wrapper around Binance Futures REST endpoints."""

    def __init__(
        self,
        *,
        api_key: str,
        api_secret: str,
        base_url: str = "https://testnet.binancefuture.com",
        recv_window: int = 5000,
        timeout: float = 10.0,
        logger: logging.Logger | None = None,
    ) -> None:
        if not api_key:
            raise ConfigurationError("BINANCE_API_KEY is required.")
        if not api_secret:
            raise ConfigurationError("BINANCE_API_SECRET is required.")
        self.api_secret = api_secret
        self.recv_window = recv_window
        self.logger = logger or logging.getLogger("trading_bot.client")
        self.time_offset_ms = 0
        self._time_synced = False
        self.http = httpx.Client(
            base_url=base_url.rstrip("/"),
            timeout=timeout,
            headers={"X-MBX-APIKEY": api_key, "Content-Type": "application/x-www-form-urlencoded"},
        )

    def close(self) -> None:
        self.http.close()

    def __enter__(self) -> "BinanceFuturesClient":
        return self

    def __exit__(self, exc_type: object, exc: object, exc_tb: object) -> None:
        self.close()

    def sync_time(self) -> dict[str, Any]:
        payload = self._request("GET", "/fapi/v1/time")
        self.time_offset_ms = int(payload["serverTime"]) - int(time.time() * 1000)
        self._time_synced = True
        self.logger.info("Time sync complete offset_ms=%s", self.time_offset_ms)
        return payload

    def _request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        signed: bool = False,
    ) -> dict[str, Any]:
        request_params = dict(params or {})
        if signed:
            if not self._time_synced:
                self.sync_time()
            request_params["recvWindow"] = self.recv_window
            request_params["timestamp"] = int(time.time() * 1000) + self.time_offset_ms
            request_params["signature"] = generate_signature(self.api_secret, request_params)
        self.logger.info("API request %s %s params=%s", method, path, mask_sensitive_data(request_params))
        try:
            if method.upper() == "GET":
                query = build_query_string(request_params)
                response = self.http.get(f"{path}?{query}" if query else path)
            else:
                response = self.http.request(method.upper(), path, content=build_query_string(request_params))
        except httpx.RequestError as exc:
            self.logger.exception("Network failure on %s %s", method, path)
            raise NetworkError(f"Unable to reach Binance API: {exc}", original_exception=exc) from exc
        try:
            payload: Any = response.json()
        except json.JSONDecodeError:
            payload = {"raw": response.text}
        self.logger.info("API response %s %s status=%s body=%s", method, path, response.status_code, mask_sensitive_data(payload))
        if response.status_code >= 400:
            code = payload.get("code") if isinstance(payload, dict) else None
            message = payload.get("msg") if isinstance(payload, dict) else None
            raise BinanceAPIError(
                f"Binance API error (status={response.status_code}, code={code}): {message or 'Unknown error'}",
                code=code,
                status_code=response.status_code,
                payload=payload,
            )
        if not isinstance(payload, dict):
            raise BinanceAPIError("Unexpected response received from Binance.", status_code=response.status_code, payload=payload)
        return payload

    def get_exchange_info(self) -> dict[str, Any]:
        return self._request("GET", "/fapi/v1/exchangeInfo")

    def get_symbol_price(self, symbol: str) -> Decimal:
        payload = self._request("GET", "/fapi/v1/ticker/price", params={"symbol": symbol})
        return Decimal(str(payload["price"]))

    def create_order(
        self,
        *,
        symbol: str,
        side: str,
        order_type: str,
        quantity: Decimal,
        price: Decimal | None = None,
    ) -> dict[str, Any]:
        params: dict[str, Any] = {"symbol": symbol, "side": side, "type": order_type, "quantity": quantity}
        if order_type == "LIMIT":
            params["price"] = price
            params["timeInForce"] = "GTC"
        return self._request("POST", "/fapi/v1/order", params=params, signed=True)

    def get_order(self, *, symbol: str, order_id: int | str) -> dict[str, Any]:
        return self._request("GET", "/fapi/v1/order", params={"symbol": symbol, "orderId": order_id}, signed=True)
