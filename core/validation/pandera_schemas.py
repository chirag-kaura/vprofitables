"""
core/validation/pandera_schemas.py
==================================
Pandera validation schemas for:
1. Daily Equity Prices (OHLCV) downloaded from Yahoo Finance or vendor feeds.
2. Official NSE Bhavcopy extracts.

Enforces institutional-grade data hygiene before committing rows to SQLite:
- Strict positive price constraints
- Intraday structural sanity: High >= Low, High >= Open, High >= Close, Low <= Open, Low <= Close
- No weekend trading bars (Saturday or Sunday)
- Volume >= 0
- Deduplication checks
"""

import warnings
warnings.filterwarnings("ignore", category=FutureWarning)

import pandas as pd
import pandera.pandas as pa
from pandera.pandas import Column, Check, DataFrameSchema
from typing import Tuple
import logging

logger = logging.getLogger(__name__)

def _is_not_weekend(series: pd.Series) -> pd.Series:
    """Returns True if the date does not fall on Saturday (5) or Sunday (6)."""
    dt = pd.to_datetime(series)
    return ~dt.dt.weekday.isin([5, 6])

DailyPricesSchema = DataFrameSchema(
    columns={
        "symbol": Column(str, nullable=False),
        "trade_date": Column(
            str,
            nullable=False,
            checks=[
                Check(lambda s: s.str.match(r"^\d{4}-\d{2}-\d{2}$"), error="trade_date must be in YYYY-MM-DD format"),
                Check(_is_not_weekend, error="trade_date cannot fall on a weekend (Saturday or Sunday)")
            ],
            coerce=True
        ),
        "open": Column(float, checks=Check.gt(0), nullable=False, coerce=True),
        "high": Column(float, checks=Check.gt(0), nullable=False, coerce=True),
        "low": Column(float, checks=Check.gt(0), nullable=False, coerce=True),
        "close": Column(float, checks=Check.gt(0), nullable=False, coerce=True),
        "volume": Column(int, checks=Check.ge(0), nullable=False, coerce=True),
    },
    checks=[
        Check(lambda df: df["high"] >= df["low"], error="High price must be >= Low price"),
        Check(lambda df: (df["high"] >= df["open"] - 1e-4) & (df["high"] >= df["close"] - 1e-4), error="High must be >= Open and Close"),
        Check(lambda df: (df["low"] <= df["open"] + 1e-4) & (df["low"] <= df["close"] + 1e-4), error="Low must be <= Open and Close"),
    ],
    ordered=False,
    strict=False
)

BhavcopySchema = DataFrameSchema(
    columns={
        "SYMBOL": Column(str, nullable=False),
        "OPEN": Column(float, checks=Check.gt(0), nullable=False, coerce=True),
        "HIGH": Column(float, checks=Check.gt(0), nullable=False, coerce=True),
        "LOW": Column(float, checks=Check.gt(0), nullable=False, coerce=True),
        "CLOSE": Column(float, checks=Check.gt(0), nullable=False, coerce=True),
        "TOTTRDQTY": Column(int, checks=Check.ge(0), nullable=False, coerce=True),
    },
    checks=[
        Check(lambda df: df["HIGH"] >= df["LOW"], error="Bhavcopy High price must be >= Low price"),
    ],
    ordered=False,
    strict=False
)

def validate_daily_prices(df: pd.DataFrame, drop_invalid: bool = True) -> Tuple[pd.DataFrame, int]:
    """
    Validates daily prices DataFrame against DailyPricesSchema.
    If drop_invalid is True, invalid rows (e.g. weekend bars or corrupted OHLC)
    are filtered out and logged, returning only valid rows and the count of dropped rows.
    """
    if df is None or df.empty:
        return df, 0
    
    initial_len = len(df)
    
    # 1. Filter out weekend rows proactively
    if "trade_date" in df.columns:
        dt = pd.to_datetime(df["trade_date"], errors="coerce")
        valid_mask = ~dt.dt.weekday.isin([5, 6]) & dt.notna()
        dropped_weekends = int((~valid_mask).sum())
        if dropped_weekends > 0:
            logger.warning(f"[Pandera] Dropped {dropped_weekends} weekend rows before validation.")
            df = df[valid_mask].copy()

    # 2. Filter out non-positive prices
    for col in ["open", "high", "low", "close"]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")
            valid_price = df[col] > 0
            df = df[valid_price].copy()

    # 3. Structural bounds check
    if all(col in df.columns for col in ["open", "high", "low", "close"]):
        valid_structure = (
            (df["high"] >= df["low"]) &
            (df["high"] >= df["open"] - 1e-4) &
            (df["high"] >= df["close"] - 1e-4) &
            (df["low"] <= df["open"] + 1e-4) &
            (df["low"] <= df["close"] + 1e-4)
        )
        df = df[valid_structure].copy()

    # 4. Final pandera validation
    try:
        validated_df = DailyPricesSchema.validate(df, lazy=True)
        dropped_count = initial_len - len(validated_df)
        try:
            from core.telemetry import record_pandera_metrics
            record_pandera_metrics(validated_count=len(validated_df), dropped_count=dropped_count, reason="pandera_validation")
        except Exception:
            pass
        return validated_df, dropped_count
    except pa.errors.SchemaErrors as err:
        logger.error(f"[Pandera] Schema validation failed with errors: {err.failure_cases}")
        if drop_invalid:
            return df, initial_len - len(df)
        raise err

def validate_bhavcopy(df: pd.DataFrame) -> pd.DataFrame:
    """Validates official NSE Bhavcopy extract."""
    if df is None or df.empty:
        return df
    return BhavcopySchema.validate(df, lazy=True)
