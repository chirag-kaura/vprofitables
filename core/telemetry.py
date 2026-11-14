"""
core/telemetry.py
=================
Enterprise OpenTelemetry Configuration for Vprofitables.
Provides:
1. Distributed Tracing via OTLP (sending to OTel Collector / Jaeger).
2. Metrics via OTel Meter (counters, histograms for Pandera drops, tool latencies).
3. Automatic database instrumentation (SQLite).
4. Ergonomic decorator `@trace_span(name)` with attribute tagging.
"""

import os
import functools
import logging
from typing import Optional, Callable, Any
from opentelemetry import trace, metrics
from opentelemetry.trace import StatusCode

logger = logging.getLogger("telemetry")

_TRACING_INITIALIZED = False
_TRACER = None
_METER = None

# Metrics definitions
pandera_rows_validated_counter = None
pandera_rows_dropped_counter = None
tool_latency_histogram = None
drift_alert_counter = None

def init_telemetry(service_name: str = "vprofitables-engine") -> bool:
    """
    Initializes OpenTelemetry TracerProvider and MeterProvider.
    Safe to call multiple times (idempotent).
    """
    global _TRACING_INITIALIZED, _TRACER, _METER
    global pandera_rows_validated_counter, pandera_rows_dropped_counter
    global tool_latency_histogram, drift_alert_counter

    if _TRACING_INITIALIZED:
        return True

    try:
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import BatchSpanProcessor
        from opentelemetry.sdk.resources import Resource
        from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter as OTLPHttpSpanExporter
        from opentelemetry.sdk.metrics import MeterProvider
        from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader
        from opentelemetry.exporter.otlp.proto.http.metric_exporter import OTLPMetricExporter as OTLPHttpMetricExporter

        # 1. Resource definition
        resource = Resource.create({
            "service.name": os.getenv("OTEL_SERVICE_NAME", service_name),
            "service.version": "3.6.0",
            "deployment.environment": os.getenv("APP_ENV", "production")
        })

        # 2. Tracer Provider setup
        tracer_provider = TracerProvider(resource=resource)
        otlp_endpoint = os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT", "http://localhost:4318")

        try:
            otlp_trace_exporter = OTLPHttpSpanExporter(endpoint=f"{otlp_endpoint}/v1/traces", timeout=1)
            tracer_provider.add_span_processor(BatchSpanProcessor(otlp_trace_exporter, max_export_batch_size=512))
        except Exception as e:
            logger.debug(f"[OTel] Exporter init notice: {e}")

        trace.set_tracer_provider(tracer_provider)
        _TRACER = trace.get_tracer(service_name)

        # 3. SQLite DB Instrumentation
        try:
            from opentelemetry.instrumentation.sqlite3 import SQLite3Instrumentor
            SQLite3Instrumentor().instrument()
        except Exception as e:
            logger.debug(f"[OTel] SQLite auto-instrumentation notice: {e}")

        # 4. Meter Provider setup (Metrics)
        try:
            otlp_metric_exporter = OTLPHttpMetricExporter(endpoint=f"{otlp_endpoint}/v1/metrics", timeout=1)
            metric_reader = PeriodicExportingMetricReader(otlp_metric_exporter, export_interval_millis=15000)
            meter_provider = MeterProvider(resource=resource, metric_readers=[metric_reader])
            metrics.set_meter_provider(meter_provider)
            _METER = metrics.get_meter(service_name)

            pandera_rows_validated_counter = _METER.create_counter(
                name="pandera_rows_validated_total",
                description="Total number of OHLCV rows validated by Pandera",
                unit="rows"
            )
            pandera_rows_dropped_counter = _METER.create_counter(
                name="pandera_rows_dropped_total",
                description="Total number of corrupted or weekend rows dropped by Pandera",
                unit="rows"
            )
            tool_latency_histogram = _METER.create_histogram(
                name="copilot_tool_duration_seconds",
                description="Execution duration of atomic tools",
                unit="s"
            )
            drift_alert_counter = _METER.create_counter(
                name="data_drift_alerts_total",
                description="Total critical feature data drift alerts triggered",
                unit="alerts"
            )
        except Exception as e:
            logger.debug(f"[OTel] Meter initialization notice: {e}")

        _TRACING_INITIALIZED = True
        return True
    except Exception as exc:
        logger.warning(f"[OTel] OpenTelemetry initialization fallback notice: {exc}")
        return False

def get_tracer():
    """Returns active tracer or fallback."""
    global _TRACER
    if _TRACER is None:
        init_telemetry()
    if _TRACER is None:
        return trace.get_tracer("vprofitables-local")
    return _TRACER

def trace_span(name: str, attributes: Optional[dict] = None):
    """
    Decorator to wrap any function in an OpenTelemetry trace span.
    """
    def decorator(func: Callable):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            tracer = get_tracer()
            with tracer.start_as_current_span(name) as span:
                if attributes:
                    for k, v in attributes.items():
                        span.set_attribute(k, str(v))
                try:
                    result = func(*args, **kwargs)
                    span.set_status(StatusCode.OK)
                    return result
                except Exception as ex:
                    span.record_exception(ex)
                    span.set_status(StatusCode.ERROR, str(ex))
                    raise ex
        return wrapper
    return decorator

def record_pandera_metrics(validated_count: int, dropped_count: int, reason: str = "generic"):
    """Record Pandera row validation/drop metrics."""
    global pandera_rows_validated_counter, pandera_rows_dropped_counter
    if pandera_rows_validated_counter:
        try:
            pandera_rows_validated_counter.add(validated_count)
            if dropped_count > 0 and pandera_rows_dropped_counter:
                pandera_rows_dropped_counter.add(dropped_count, {"reason": reason})
        except Exception:
            pass

def record_drift_alert(feature_name: str, psi: float, status: str):
    """Record data drift events to OTel."""
    global drift_alert_counter
    if drift_alert_counter and status.upper() in ["RED", "CRITICAL"]:
        try:
            drift_alert_counter.add(1, {"feature": feature_name, "status": status})
        except Exception:
            pass
