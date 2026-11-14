"""
core/logger.py — Centralized Structured Logging Engine for Vprofitables
System Design:
  1. JSON Formatter for machine parsing / centralized log aggregation.
  2. Rotating File Handler to prevent unbounded disk growth.
  3. Console Handler for real-time local / container stdout streaming.
"""

import os
import sys
import json
import logging
from logging.handlers import RotatingFileHandler
from datetime import datetime, timezone, timedelta

# Default IST Timezone (+5:30)
_IST = timezone(timedelta(hours=5, minutes=30))

LOGS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "logs")
os.makedirs(LOGS_DIR, exist_ok=True)
LOG_FILE_PATH = os.path.join(LOGS_DIR, "app.log")


class JSONFormatter(logging.Formatter):
    """
    Formats log records into single-line JSON objects:
    {"timestamp": "...", "level": "INFO", "logger": "quant_engine", "message": "...", ...}
    """
    def format(self, record: logging.LogRecord) -> str:
        ist_now = datetime.fromtimestamp(record.created, tz=_IST).isoformat()
        log_entry = {
            "timestamp": ist_now,
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "module": record.module,
            "line": record.lineno,
        }
        # Capture custom extra fields (e.g., symbol, latency_ms, user_id)
        if hasattr(record, "symbol"):
            log_entry["symbol"] = record.symbol
        if hasattr(record, "latency_ms"):
            log_entry["latency_ms"] = record.latency_ms
        if hasattr(record, "component"):
            log_entry["component"] = record.component
        if hasattr(record, "worker_thread"):
            log_entry["worker_thread"] = record.worker_thread
        if hasattr(record, "exception_type"):
            log_entry["exception_type"] = record.exception_type
        if hasattr(record, "exception_message"):
            log_entry["exception_message"] = record.exception_message

        if record.exc_info:
            log_entry["exception"] = self.formatException(record.exc_info)

        return json.dumps(log_entry)


class ConsoleFormatter(logging.Formatter):
    """
    Clean, human-readable terminal output for development & docker logs.
    """
    def format(self, record: logging.LogRecord) -> str:
        ist_time = datetime.fromtimestamp(record.created, tz=_IST).strftime("%Y-%m-%d %H:%M:%S")
        level = f"[{record.levelname:<5}]"
        name = f"[{record.name}]"
        base = f"{ist_time} {level} {name} {record.getMessage()}"
        if record.exc_info:
            base += f"\n{self.formatException(record.exc_info)}"
        return base


def get_logger(name: str = "vprofitables") -> logging.Logger:
    """
    Factory function to retrieve a standardized logger with rotating file and console handlers.
    """
    logger = logging.getLogger(name)
    if logger.handlers:
        return logger  # Already configured

    logger.setLevel(logging.INFO)
    logger.propagate = False

    # 1. Console Handler (Human-readable for stdout / Docker Desktop)
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(ConsoleFormatter())
    logger.addHandler(console_handler)

    # 2. Rotating File Handler (Structured JSON format, max 10MB x 5 backups)
    file_handler = RotatingFileHandler(
        LOG_FILE_PATH,
        maxBytes=10 * 1024 * 1024,  # 10 MB per file
        backupCount=5,
        encoding="utf-8"
    )
    file_handler.setLevel(logging.INFO)
    file_handler.setFormatter(JSONFormatter())
    logger.addHandler(file_handler)

    return logger
