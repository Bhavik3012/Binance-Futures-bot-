"""Logging configuration helpers."""

from __future__ import annotations

import logging
from datetime import datetime
from pathlib import Path


def build_log_path(log_file: str | None = None) -> Path:
    if log_file:
        return Path(log_file)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    return Path("logs") / f"order_{timestamp}.log"


def setup_logging(log_file: str | None = None) -> tuple[logging.Logger, Path]:
    log_path = build_log_path(log_file)
    log_path.parent.mkdir(parents=True, exist_ok=True)

    logger = logging.getLogger("trading_bot")
    logger.setLevel(logging.INFO)
    logger.handlers.clear()
    logger.propagate = False

    formatter = logging.Formatter(
        "%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    file_handler = logging.FileHandler(log_path, encoding="utf-8")
    file_handler.setLevel(logging.INFO)
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.WARNING)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    return logger, log_path
