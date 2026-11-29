"""
data_platform/lakehouse.py — Phase 1: V-Lakehouse (Zstd Parquet Medallion Engine)
=================================================================================
Migrates the 12.1M-row analytical tables out of row-oriented SQLite (2.55 GB) into
Zstd-compressed, sorted Apache Parquet files on the Samsung PM981a NVMe SSD (~300 MB).
100% offline-deterministic (chunked SQLite -> PyArrow -> Zstd Parquet with Row-Group
Min/Max Zone-Maps for instant DuckDB AVX-512 predicate pushdown).
"""

import json
import os
import sqlite3
import time
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple

import pyarrow as pa
import pyarrow.parquet as pq

ROOT_DIR = Path(__file__).resolve().parent.parent
LAKE_ROOT = ROOT_DIR / "data_lake"
BRONZE_DIR = LAKE_ROOT / "bronze"
SILVER_DIR = LAKE_ROOT / "silver"
GOLD_DIR = LAKE_ROOT / "gold"
QUARANTINE_DIR = LAKE_ROOT / "quarantine"
DEFAULT_DB = str(ROOT_DIR / "market_data_v2.db")

# Analytical tables to migrate to Silver Parquet (with optimal sort columns for zone-map pruning)
ANALYTICAL_TABLES: List[Tuple[str, str]] = [
    ("instruments", "symbol"),
    ("daily_prices", "symbol, trade_date"),
    ("intraday_prices", "symbol, candle_time"),
    ("option_chain_data", "trade_date, symbol, strike"),
    ("pcr_summary", "symbol, trade_date"),
    ("volume_anomalies", "symbol, trade_date"),
    ("bulk_block_deals", "symbol, deal_date"),
    ("daily_bulk_summary", "symbol, deal_date"),
    ("news_sentiment", "symbol, published_at"),
    ("global_credit_macro", "series_id, trade_date"),
    ("global_macro_daily", "symbol, trade_date"),
    ("participant_oi", "client_type, trade_date"),
    ("nse_insider_pit", "symbol, trade_date"),
    ("nse_corp_announcements", "symbol, ann_date"),
    ("company_financials_10y", "symbol, fiscal_period"),
    ("company_shareholding_quarterly", "symbol, fiscal_period"),
    ("corporate_actions", "symbol, ex_date"),
    ("fii_dii_daily", "trade_date"),
    ("nsdl_sector_fpi", "fortnight_end, sector"),
    ("rag_extractions", "symbol, fiscal_period"),
    ("earnings_calendar", "symbol, event_date"),
    ("fno_ban_list", "trade_date, symbol"),
]


def ensure_lakehouse_dirs() -> None:
    for d in (BRONZE_DIR, SILVER_DIR, GOLD_DIR, QUARANTINE_DIR):
        d.mkdir(parents=True, exist_ok=True)


def _export_table_to_parquet(
    conn: sqlite3.Connection,
    table: str,
    order_by: str,
    out_path: Path,
    chunk_size: int = 250_000,
) -> Dict[str, Any]:
    """Streams a SQLite table in bounded-RAM chunks into a Zstd-compressed Parquet file."""
    t0 = time.perf_counter()
    # Check table existence
    exists = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)
    ).fetchone()
    if not exists:
        return {"table": table, "status": "missing", "rows": 0, "mb": 0.0, "ms": 0.0}

    # Inspect schema columns
    col_info = conn.execute(f'PRAGMA table_info("{table}")').fetchall()
    col_names = [c[1] for c in col_info]
    col_types = [str(c[2] or "").upper() for c in col_info]

    # Build deterministic Arrow schema so mixed NULL chunks never mismatch types
    fields = []
    for cname, ctype in zip(col_names, col_types):
        if "INT" in ctype:
            at = pa.int64()
        elif any(k in ctype for k in ("REAL", "FLOA", "DOUB", "NUM")):
            at = pa.float64()
        else:
            at = pa.string()
        fields.append(pa.field(cname, at))
    arrow_schema = pa.schema(fields)

    # Validate order_by columns exist
    order_cols = [c.strip() for c in order_by.split(",") if c.strip() in col_names]
    order_sql = f" ORDER BY {', '.join(order_cols)}" if order_cols else ""

    cur = conn.execute(f'SELECT {", ".join(col_names)} FROM "{table}"{order_sql}')

    tmp_path = out_path.with_suffix(".parquet.tmp")
    writer = None
    total_rows = 0
    try:
        while True:
            batch = cur.fetchmany(chunk_size)
            if not batch:
                break
            cols_transposed = list(zip(*batch))
            arrays = []
            for idx, f in enumerate(fields):
                raw_col = cols_transposed[idx]
                if pa.types.is_integer(f.type):
                    clean = []
                    for v in raw_col:
                        if v is None or v == "":
                            clean.append(None)
                        else:
                            try:
                                clean.append(int(float(v)))
                            except Exception:
                                clean.append(None)
                    arrays.append(pa.array(clean, type=pa.int64()))
                elif pa.types.is_floating(f.type):
                    clean = []
                    for v in raw_col:
                        if v is None or v == "":
                            clean.append(None)
                        else:
                            try:
                                clean.append(float(v))
                            except Exception:
                                clean.append(None)
                    arrays.append(pa.array(clean, type=pa.float64()))
                else:
                    arrays.append(pa.array([None if v is None else str(v) for v in raw_col], type=pa.string()))
            tbl = pa.Table.from_arrays(arrays, schema=arrow_schema)
            if writer is None:
                writer = pq.ParquetWriter(
                    str(tmp_path),
                    arrow_schema,
                    compression="zstd",
                    compression_level=3,
                    use_dictionary=True,
                    write_statistics=True,
                )
            writer.write_table(tbl, row_group_size=128_000)
            total_rows += len(batch)

        if writer is None:
            # Write empty valid parquet with schema
            empty_tbl = pa.Table.from_arrays([pa.array([], type=f.type) for f in fields], schema=arrow_schema)
            pq.write_table(empty_tbl, str(tmp_path), compression="zstd")
        else:
            writer.close()
            writer = None

        if out_path.exists():
            out_path.unlink()
        tmp_path.replace(out_path)
    finally:
        if writer is not None:
            writer.close()
        if tmp_path.exists():
            try:
                tmp_path.unlink()
            except Exception:
                pass

    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 1)
    size_mb = round(out_path.stat().st_size / (1024 * 1024), 2) if out_path.exists() else 0.0
    return {
        "table": table,
        "status": "ok",
        "rows": total_rows,
        "mb": size_mb,
        "ms": elapsed_ms,
    }


def migrate_sqlite_to_lakehouse(
    db_path: str = DEFAULT_DB,
    tables: Optional[List[str]] = None,
    verbose: bool = True,
) -> Dict[str, Any]:
    """Builds or refreshes the entire Silver Zstd Parquet Lakehouse from SQLite."""
    ensure_lakehouse_dirs()
    t_all = time.perf_counter()
    sqlite_mb = round(os.path.getsize(db_path) / (1024 * 1024), 2) if os.path.exists(db_path) else 0.0

    conn = sqlite3.connect(db_path)
    results = []
    try:
        target_specs = [
            (t, ob) for (t, ob) in ANALYTICAL_TABLES
            if tables is None or t in tables
        ]
        for tbl, ob in target_specs:
            out_file = SILVER_DIR / f"{tbl}.parquet"
            res = _export_table_to_parquet(conn, tbl, ob, out_file)
            results.append(res)
            if verbose and res["status"] == "ok":
                print(
                    f"  [LAKEHOUSE] {tbl:30s} -> {res['rows']:>10,d} rows | {res['mb']:>6.2f} MB Zstd | {res['ms']:>7.1f} ms",
                    flush=True,
                )
    finally:
        conn.close()

    total_parquet_mb = round(sum(r["mb"] for r in results), 2)
    total_rows = sum(r["rows"] for r in results)
    total_sec = round(time.perf_counter() - t_all, 2)
    compression_ratio = round(sqlite_mb / max(total_parquet_mb, 0.01), 2) if sqlite_mb > 0 else 1.0

    manifest = {
        "updated_at": datetime.now().isoformat(timespec="seconds"),
        "source_sqlite_mb": sqlite_mb,
        "silver_parquet_mb": total_parquet_mb,
        "compression_ratio_x": compression_ratio,
        "total_rows": total_rows,
        "elapsed_sec": total_sec,
        "tables": results,
    }
    with open(LAKE_ROOT / "manifest.json", "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)
    return manifest


if __name__ == "__main__":
    m = migrate_sqlite_to_lakehouse(verbose=True)
    print(
        f"\nV-LAKEHOUSE READY: {m['total_rows']:,} rows | "
        f"SQLite {m['source_sqlite_mb']} MB -> Parquet {m['silver_parquet_mb']} MB "
        f"({m['compression_ratio_x']}x smaller) in {m['elapsed_sec']}s"
    )
