"""
core/error_tracker.py — Global Exception and Crash Tracking Engine
System Design:
  1. Hooks into sys.excepthook (catches main thread unhandled crashes).
  2. Hooks into threading.excepthook (catches silent background thread deaths).
  3. Writes structured CRITICAL crash entries into rotating logs.
  4. Pluggable Sentry SDK integration if SENTRY_DSN is configured in environment.
"""

import sys
import os
import threading
import traceback
from core.logger import get_logger

logger = get_logger("error_tracker")

_INITIALIZED = False


def _handle_unhandled_exception(exc_type, exc_value, exc_traceback, thread_name="MainThread"):
    """
    Central dispatcher for any uncaught exception across any thread.
    """
    # Ignore KeyboardInterrupt so Ctrl+C exits cleanly
    if issubclass(exc_type, KeyboardInterrupt):
        sys.__excepthook__(exc_type, exc_value, exc_traceback)
        return

    tb_lines = traceback.format_exception(exc_type, exc_value, exc_traceback)
    full_traceback = "".join(tb_lines).strip()

    logger.critical(
        f"UNHANDLED EXCEPTION in [{thread_name}]: {exc_type.__name__}: {exc_value}",
        exc_info=(exc_type, exc_value, exc_traceback),
        extra={
            "component": "error_tracker",
            "worker_thread": thread_name,
            "exception_type": exc_type.__name__,
            "exception_message": str(exc_value)
        }
    )


def _thread_excepthook(args):
    """
    Python 3.8+ hook for background thread crashes.
    """
    thread_name = args.thread.name if args.thread else "UnknownThread"
    _handle_unhandled_exception(args.exc_type, args.exc_value, args.exc_traceback, thread_name=thread_name)


def init_error_tracking():
    """
    Installs global exception handlers and initializes Sentry if configured.
    """
    global _INITIALIZED
    if _INITIALIZED:
        return
    _INITIALIZED = True

    # 1. Install global main-thread exception handler
    sys.excepthook = lambda t, v, tb: _handle_unhandled_exception(t, v, tb, thread_name="MainThread")

    # 2. Install global background-thread exception handler (Python 3.8+)
    if hasattr(threading, "excepthook"):
        threading.excepthook = _thread_excepthook

    logger.info("Global unhandled exception hooks registered for MainThread & BackgroundThreads")

    # 3. Optional Sentry integration via environment variable
    sentry_dsn = os.environ.get("SENTRY_DSN", "").strip()
    if sentry_dsn:
        try:
            import sentry_sdk
            sentry_sdk.init(
                dsn=sentry_dsn,
                traces_sample_rate=0.2,
                environment=os.environ.get("ENV", "production")
            )
            logger.info("Sentry error tracking initialized successfully")
        except ImportError:
            logger.warning("SENTRY_DSN provided, but 'sentry-sdk' is not installed. Install via pip install sentry-sdk")
        except Exception as e:
            logger.error(f"Failed to initialize Sentry: {e}")
