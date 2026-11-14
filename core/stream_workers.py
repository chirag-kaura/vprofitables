"""
core/stream_workers.py — Redpanda Background Consumer Workers
System Design:
  1. TickConsumer: Listens to 'market.ticks' topic, updates live in-memory cache.
  2. SignalConsumer: Listens to 'trade.signals' topic, dispatches alerts via core.notifier out-of-band.
"""

import time
import threading
from typing import Dict, Any
from core.logger import get_logger
from core.streaming import get_consumer

logger = get_logger("stream_workers")

# In-memory live tick cache: { "RELIANCE": { "close": 2980.5, "volume": 12050, "datetime": "..." } }
LIVE_TICK_CACHE: Dict[str, Dict[str, Any]] = {}

_CONSUMERS_RUNNING = False


def _tick_consumer_worker():
    """
    Subscribes to 'market.ticks' and updates the fast in-memory quote cache.
    """
    consumer = get_consumer(topic="market.ticks", group_id="tick_cache_group")
    if not consumer:
        logger.info("Tick streaming consumer not started (Redpanda inactive)")
        return

    logger.info("Tick streaming consumer active and polling 'market.ticks'...")
    while _CONSUMERS_RUNNING:
        try:
            records = consumer.poll(timeout_ms=1000)
            for topic_partition, messages in records.items():
                for msg in messages:
                    symbol = msg.key
                    tick_data = msg.value
                    if symbol and tick_data:
                        LIVE_TICK_CACHE[symbol] = tick_data
        except Exception as e:
            logger.error(f"Error in tick consumer loop: {e}")
            time.sleep(1)


def _signal_consumer_worker():
    """
    Subscribes to 'trade.signals' and delivers alerts asynchronously.
    """
    consumer = get_consumer(topic="trade.signals", group_id="signal_notifier_group")
    if not consumer:
        logger.info("Signal alert consumer not started (Redpanda inactive)")
        return

    logger.info("Signal alert consumer active and polling 'trade.signals'...")
    while _CONSUMERS_RUNNING:
        try:
            records = consumer.poll(timeout_ms=1000)
            for topic_partition, messages in records.items():
                for msg in messages:
                    signal = msg.value
                    symbol = msg.key
                    logger.info(f"Received trade signal from Redpanda for {symbol}: {signal.get('type')}")
                    # Asynchronous alert dispatch without blocking calculation threads
                    try:
                        from core.notifier import send_signal_alert
                        send_signal_alert(signal)
                    except Exception as _ne:
                        logger.error(f"Alert dispatch failed for {symbol}: {_ne}")
        except Exception as e:
            logger.error(f"Error in signal alert consumer loop: {e}")
            time.sleep(1)


def start_stream_workers():
    """
    Spawns background daemon threads for Redpanda streaming consumers.
    """
    global _CONSUMERS_RUNNING
    if _CONSUMERS_RUNNING:
        return
    _CONSUMERS_RUNNING = True

    t_ticks = threading.Thread(target=_tick_consumer_worker, name="RedpandaTickConsumer", daemon=True)
    t_signals = threading.Thread(target=_signal_consumer_worker, name="RedpandaSignalConsumer", daemon=True)

    t_ticks.start()
    t_signals.start()
    logger.info("Background Redpanda streaming consumer threads launched")
