"""CLI entry point for placing Binance Futures testnet orders."""

from __future__ import annotations

import os
from pathlib import Path

import typer
from dotenv import load_dotenv

from bot.client import BinanceFuturesClient
from bot.exceptions import ConfigurationError, TradingBotError
from bot.logging_config import setup_logging
from bot.orders import OrderService

app = typer.Typer(
    add_completion=False,
    no_args_is_help=True,
    help="Place MARKET and LIMIT orders on Binance Futures testnet.",
)


def _read_runtime_config() -> dict[str, str | int]:
    api_key = os.getenv("BINANCE_API_KEY")
    api_secret = os.getenv("BINANCE_API_SECRET")
    if not api_key or not api_secret:
        raise ConfigurationError("Set BINANCE_API_KEY and BINANCE_API_SECRET before running the CLI.")
    recv_window_value = os.getenv("BINANCE_RECV_WINDOW", "5000").strip()
    try:
        recv_window = int(recv_window_value)
    except ValueError as exc:
        raise ConfigurationError("BINANCE_RECV_WINDOW must be an integer.") from exc
    return {
        "api_key": api_key,
        "api_secret": api_secret,
        "base_url": os.getenv("BINANCE_BASE_URL", "https://testnet.binancefuture.com").strip(),
        "recv_window": recv_window,
    }


def _print_request_summary(
    *,
    symbol: str,
    side: str,
    order_type: str,
    quantity: str,
    price: str | None,
    log_path: Path,
) -> None:
    typer.echo("Order Request Summary")
    typer.echo("---------------------")
    typer.echo(f"Symbol: {symbol}")
    typer.echo(f"Side: {side}")
    typer.echo(f"Order Type: {order_type}")
    typer.echo(f"Quantity: {quantity}")
    typer.echo(f"Price: {price if price else 'N/A'}")
    typer.echo(f"Log File: {log_path}")
    typer.echo("")


def _print_order_result(order_payload: dict[str, object]) -> None:
    typer.echo("Order Response")
    typer.echo("--------------")
    typer.echo(f"orderId: {order_payload.get('orderId', 'N/A')}")
    typer.echo(f"status: {order_payload.get('status', 'UNKNOWN')}")
    typer.echo(f"executedQty: {order_payload.get('executedQty', 'N/A')}")
    typer.echo(f"avgPrice: {order_payload.get('avgPrice') or order_payload.get('avgFillPrice') or 'N/A'}")
    typer.echo("")
    typer.echo("Success: order request completed.")


@app.command("place-order")
def place_order(
    symbol: str = typer.Option(..., help="Trading symbol, for example BTCUSDT."),
    side: str = typer.Option(..., help="Order side: BUY or SELL."),
    order_type: str = typer.Option(..., "--order-type", help="Order type: MARKET or LIMIT."),
    quantity: str = typer.Option(..., help="Order quantity as a positive decimal."),
    price: str | None = typer.Option(None, help="Limit price. Required for LIMIT orders only."),
    log_file: str | None = typer.Option(
        None,
        help="Optional path to the log file. Defaults to logs/order_<timestamp>.log.",
    ),
) -> None:
    """Place a Binance Futures testnet order from the command line."""

    load_dotenv()
    logger, log_path = setup_logging(log_file)
    logger.info(
        "CLI invocation received symbol=%s side=%s order_type=%s quantity=%s price=%s",
        symbol,
        side,
        order_type,
        quantity,
        price,
    )
    _print_request_summary(
        symbol=symbol,
        side=side,
        order_type=order_type,
        quantity=quantity,
        price=price,
        log_path=log_path,
    )
    try:
        config = _read_runtime_config()
        with BinanceFuturesClient(
            api_key=str(config["api_key"]),
            api_secret=str(config["api_secret"]),
            base_url=str(config["base_url"]),
            recv_window=int(config["recv_window"]),
            logger=logger,
        ) as client:
            result = OrderService(client=client, logger=logger).place_order(
                symbol=symbol,
                side=side,
                order_type=order_type,
                quantity=quantity,
                price=price,
            )
        order_payload = result["order"]
        if not isinstance(order_payload, dict):
            raise TradingBotError("Unexpected order response received from the order service.")
        _print_order_result(order_payload)
        logger.info("CLI completed successfully order_id=%s", order_payload.get("orderId"))
    except TradingBotError as exc:
        logger.exception("Application error: %s", exc)
        typer.echo(f"Failure: {exc}", err=True)
        typer.echo(f"See log file: {log_path}", err=True)
        raise typer.Exit(code=1) from exc
    except Exception as exc:  # pragma: no cover
        logger.exception("Unexpected error: %s", exc)
        typer.echo(f"Failure: unexpected error: {exc}", err=True)
        typer.echo(f"See log file: {log_path}", err=True)
        raise typer.Exit(code=1) from exc


if __name__ == "__main__":
    app()
