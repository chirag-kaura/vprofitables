"""
core/streaming.py — Redpanda / Kafka Streaming Event Adapter for Vprofitables
System Design:
  1. Producer publishes high-frequency ticks and trading signals to Redpanda topics.
  2. Consumers process ticks asynchronously for DuckDB writes and real-time alerts.
  3. Resilient Fallback: If Redpanda is unavailable, falls back gracefully without dropping requests.
"""

import os
import json
import logging
from typing import Optional, Dict, Any, Callable
from core.logger import get_logger

logger = get_logger("streaming")

# Default Redpanda broker address:
# If inside Docker: 'redpanda:9092'
# If on host: 'localhost:19092'
DEFAULT_BOOTSTRAP = os.environ.get("KAFKA_BOOTSTRAP_SERVERS", "localhost:19092")
ENABLE_STREAMING = os.environ.get("ENABLE_STREAMING", "true").lower() in ("true", "1", "yes")

_PRODUCER = None
_PRODUCER_INITIALIZED = False


def _init_producer():
    global _PRODUCER, _PRODUCER_INITIALIZED
    if _PRODUCER_INITIALIZED:
        return _PRODUCER
    _PRODUCER_INITIALIZED = True

    if not ENABLE_STREAMING:
        logger.info("Streaming disabled via ENABLE_STREAMING=false")
        return None

    try:
        from kafka import KafkaProducer
        _PRODUCER = KafkaProducer(
            bootstrap_servers=DEFAULT_BOOTSTRAP,
            value_serializer=lambda v: json.dumps(v).encode("utf-8"),
            key_serializer=lambda k: k.encode("utf-8") if k else None,
            acks=1,                     # Leader acknowledgement for low latency
            request_timeout_ms=3000,    # Don't hang if broker is down
            max_block_ms=3000,
            retries=2
        )
        logger.info(f"Connected to Redpanda streaming broker at {DEFAULT_BOOTSTRAP}")
    except Exception as e:
        logger.warning(f"Could not connect to Redpanda at {DEFAULT_BOOTSTRAP}: {e}. Operating in direct mode.")
        _PRODUCER = None
    return _PRODUCER


def publish_event(topic: str, key: str, payload: Dict[str, Any]) -> bool:
    """
    Publishes an event dictionary to a Redpanda topic asynchronously.
    Returns True if dispatched to broker buffer, False if falling back.
    """
    producer = _init_producer()
    if producer is None:
        return False

    try:
        producer.send(topic, key=key, value=payload)
        return True
    except Exception as e:
        logger.error(f"Error publishing event to topic {topic}: {e}")
        return False


def get_consumer(topic: str, group_id: str, auto_offset_reset: str = "latest"):
    """
    Creates and returns a KafkaConsumer subscribed to a topic.
    Returns None if streaming is disabled or client fails.
    """
    if not ENABLE_STREAMING:
        return None

    try:
        from kafka import KafkaConsumer
        consumer = KafkaConsumer(
            topic,
            bootstrap_servers=DEFAULT_BOOTSTRAP,
            group_id=group_id,
            auto_offset_reset=auto_offset_reset,
            enable_auto_commit=True,
            value_deserializer=lambda v: json.loads(v.decode("utf-8")),
            key_deserializer=lambda k: k.decode("utf-8") if k else None,
            consumer_timeout_ms=1000  # Poll non-blocking with 1s timeout
        )
        logger.info(f"Subscribed to topic '{topic}' with group_id='{group_id}'")
        return consumer
    except Exception as e:
        logger.warning(f"Failed to create consumer for {topic}: {e}")
        return None
