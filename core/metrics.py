"""
core/metrics.py — Lightweight Prometheus & Health Metrics Engine
System Design:
  1. /healthz endpoint: Kubernetes Liveness/Readiness probe (checks process & SQLite DB).
  2. /metrics endpoint: Standard Prometheus text format (scraped by Prometheus/Grafana).
  3. Low-overhead in-memory counters (no heavy external dependencies required).
"""

import os
import time
import sqlite3
from datetime import datetime, timezone, timedelta
from typing import Dict, Any, Tuple
from core.paths import DB_PATH

_IST = timezone(timedelta(hours=5, minutes=30))
_START_TIME = time.time()

# In-memory metric counters
_REQUEST_COUNTS: Dict[str, int] = {}
_REQUEST_STATUS: Dict[int, int] = {}


def record_http_request(path: str, status_code: int):
    """
    Records an HTTP request and status code for Prometheus monitoring.
    """
    # Normalize paths to prevent cardinality explosion (e.g., strip query params)
    clean_path = path.split("?")[0] if path else "/"
    _REQUEST_COUNTS[clean_path] = _REQUEST_COUNTS.get(clean_path, 0) + 1
    _REQUEST_STATUS[status_code] = _REQUEST_STATUS.get(status_code, 0) + 1


def get_process_memory_mb() -> float:
    """
    Get current Python process Resident Set Size (RSS) memory in Megabytes.
    """
    try:
        # Cross-platform check without requiring psutil
        import resource
        return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0
    except (ImportError, AttributeError):
        try:
            # Windows fallback
            import ctypes
            from ctypes import wintypes
            class PROCESS_MEMORY_COUNTERS(ctypes.Structure):
                _fields_ = [
                    ('cb', wintypes.DWORD),
                    ('PageFaultCount', wintypes.DWORD),
                    ('PeakWorkingSetSize', ctypes.c_size_t),
                    ('WorkingSetSize', ctypes.c_size_t),
                    ('QuotaPeakPagedPoolUsage', ctypes.c_size_t),
                    ('QuotaPagedPoolUsage', ctypes.c_size_t),
                    ('QuotaPeakNonPagedPoolUsage', ctypes.c_size_t),
                    ('QuotaNonPagedPoolUsage', ctypes.c_size_t),
                    ('PagefileUsage', ctypes.c_size_t),
                    ('PeakPagefileUsage', ctypes.c_size_t),
                ]
            counters = PROCESS_MEMORY_COUNTERS()
            counters.cb = ctypes.sizeof(PROCESS_MEMORY_COUNTERS)
            handle = ctypes.windll.kernel32.GetCurrentProcess()
            if ctypes.windll.psapi.GetProcessMemoryInfo(handle, ctypes.byref(counters), counters.cb):
                return counters.WorkingSetSize / (1024.0 * 1024.0)
        except Exception:
            pass
    return 0.0


def check_health() -> Tuple[bool, Dict[str, Any]]:
    """
    Performs readiness check:
      - Validates process uptime
      - Pings the SQLite database
    Returns (is_healthy, status_details)
    """
    uptime_seconds = round(time.time() - _START_TIME, 1)
    db_healthy = False
    db_error = None

    try:
        conn = sqlite3.connect(DB_PATH, timeout=2.0)
        conn.execute("SELECT 1").fetchone()
        conn.close()
        db_healthy = True
    except Exception as e:
        db_error = str(e)

    healthy = db_healthy
    details = {
        "status": "healthy" if healthy else "unhealthy",
        "timestamp": datetime.now(_IST).isoformat(),
        "uptime_seconds": uptime_seconds,
        "database": {
            "status": "connected" if db_healthy else "disconnected",
            "path": DB_PATH,
            "error": db_error
        },
        "memory_mb": round(get_process_memory_mb(), 2)
    }
    return healthy, details


def generate_prometheus_metrics() -> str:
    """
    Generates metrics adhering to the Prometheus text-based exposition format.
    """
    uptime = time.time() - _START_TIME
    memory_mb = get_process_memory_mb()
    memory_bytes = memory_mb * 1024 * 1024

    lines = [
        "# HELP vprofitables_uptime_seconds Total time the process has been running in seconds.",
        "# TYPE vprofitables_uptime_seconds counter",
        f"vprofitables_uptime_seconds {uptime:.2f}",
        "",
        "# HELP vprofitables_memory_bytes Resident memory size in bytes.",
        "# TYPE vprofitables_memory_bytes gauge",
        f"vprofitables_memory_bytes {memory_bytes:.0f}",
        "",
        "# HELP vprofitables_http_requests_total Total number of HTTP requests handled.",
        "# TYPE vprofitables_http_requests_total counter"
    ]

    for path, count in _REQUEST_COUNTS.items():
        lines.append(f'vprofitables_http_requests_total{{path="{path}"}} {count}')

    lines.append("")
    lines.append("# HELP vprofitables_http_responses_total Total number of HTTP responses by status code.")
    lines.append("# TYPE vprofitables_http_responses_total counter")
    for code, count in _REQUEST_STATUS.items():
        lines.append(f'vprofitables_http_responses_total{{code="{code}"}} {count}')

    lines.append("")
    return "\n".join(lines)
