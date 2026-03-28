# Binance Futures Testnet Trading Bot

A small Python CLI application that places `MARKET` and `LIMIT` orders on Binance USD-M Futures testnet with structured logging, validation, and reusable client/service layers.

## Features

- Places `MARKET` and `LIMIT` orders
- Supports both `BUY` and `SELL`
- Uses direct signed REST calls with `httpx`
- Validates CLI input and Binance exchange filters before order submission
- Logs API requests, responses, and failures to per-run log files
- Prints a clean request summary and response summary in the terminal

## Project Structure

```text
bot/
  __init__.py
  client.py
  exceptions.py
  logging_config.py
  orders.py
  validators.py
tests/
  test_client.py
  test_orders.py
  test_validators.py
cli.py
README.md
requirements.txt
```

## Setup

1. Create and activate a virtual environment.

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

2. Install dependencies.

```powershell
python -m pip install -r requirements.txt
```

3. Create a `.env` file from `.env.example` and add your Binance Futures testnet credentials.

```env
BINANCE_API_KEY=your_testnet_api_key
BINANCE_API_SECRET=your_testnet_api_secret
BINANCE_BASE_URL=https://testnet.binancefuture.com
BINANCE_RECV_WINDOW=5000
```

## Running The CLI

### MARKET order

```powershell
python cli.py place-order --symbol BTCUSDT --side BUY --order-type MARKET --quantity 0.003
```

### LIMIT order

```powershell
python cli.py place-order --symbol BTCUSDT --side SELL --order-type LIMIT --quantity 0.003 --price 50000
```

### Custom log path

```powershell
python cli.py place-order --symbol BTCUSDT --side BUY --order-type MARKET --quantity 0.003 --log-file logs\market_order.log
```

## Running Tests

```powershell
python -m unittest discover -s tests -v
```

## Assumptions

- The default API base URL is `https://testnet.binancefuture.com` because that is the task requirement.
- Binance's official USD-M Futures docs currently document `https://demo-fapi.binance.com` for demo/testnet access, so `BINANCE_BASE_URL` can be overridden if your account is configured there.
- Credentials are loaded from environment variables via `.env`.
- For `LIMIT` orders, the app treats statuses such as `NEW`, `PARTIALLY_FILLED`, and `FILLED` as valid placement outcomes.
- The app fetches the order after submission so the CLI can display stable `executedQty` and `avgPrice` fields.

## Deliverables Notes

- Real log files for one `MARKET` order and one `LIMIT` order should be saved under `logs/` after successful testnet runs.
- If Binance rejects a request, check the generated log file for the full API response and validation trail.
