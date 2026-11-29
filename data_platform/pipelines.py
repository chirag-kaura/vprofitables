"""
data_platform/pipelines.py — Phase 5: Declarative Medallion DAG Pipeline Engine
===============================================================================
Software-defined asset DAG with retry backoff, Pandera contract gating, lineage audit,
and cache warming:
  Step 1: silver_parquet_refresh  (Delta sync of fast-changing analytical tables)
  Step 2: pandera_data_contracts  (Validate schemas & quarantine corrupt rows)
  Step 3: gold_v_tensor_rebuild   (Rebuild 36MB float32 Numba AVX-512 Cube)
  Step 4: valkey_cache_warm       (Pre-warm <2ms V2.6 Brain & Market Context keys)
"""

import json
import time
from datetime import datetime
from typing import Any, Callable, Dict, List

from data_platform.lakehouse import LAKE_ROOT, migrate_sqlite_to_lakehouse
from data_platform.contracts import run_all_data_contracts
from data_platform.v_tensor import build_v_tensor_gold


def _run_task_with_retry(name: str, fn: Callable[[], Any], max_retries: int = 2) -> Dict[str, Any]:
    last_err = None
    for attempt in range(1, max_retries + 1):
        t0 = time.perf_counter()
        try:
            res = fn()
            return {
                "task": name,
                "status": "SUCCESS",
                "attempt": attempt,
                "ms": round((time.perf_counter() - t0) * 1000.0, 1),
                "summary": res if isinstance(res, (dict, int, float, str)) else "ok",
            }
        except Exception as e:
            last_err = str(e)
            if attempt < max_retries:
                time.sleep(0.5 * attempt)
    return {"task": name, "status": "FAILED", "error": last_err, "ms": 0.0}


def run_medallion_refresh_dag(
    refresh_tables: List[str] | None = None,
    warm_cache: bool = True,
) -> Dict[str, Any]:
    """Executes the full Bronze -> Silver -> Pandera -> Gold V-Tensor -> Valkey Warm DAG."""
    t_all = time.perf_counter()
    if refresh_tables is None:
        # Fast delta tables (< 2s total; full 12.1M historical sync runs on demand)
        refresh_tables = [
            "instruments",
            "global_credit_macro",
            "nse_insider_pit",
            "nse_corp_announcements",
            "fii_dii_daily",
            "nsdl_sector_fpi",
            "rag_extractions",
            "fno_ban_list",
        ]

    steps = []
    # 1. Silver Parquet Delta Sync
    steps.append(
        _run_task_with_retry(
            "silver_parquet_delta_sync",
            lambda: migrate_sqlite_to_lakehouse(tables=refresh_tables, verbose=False),
        )
    )

    # 2. Pandera Data Quality Contracts Gate
    steps.append(_run_task_with_retry("pandera_data_contracts", run_all_data_contracts))

    # 3. Gold V-Tensor AVX-512 Cube Rebuild
    steps.append(
        _run_task_with_retry(
            "gold_v_tensor_rebuild",
            lambda: {
                k: v
                for k, v in build_v_tensor_gold(verbose=False).items()
                if k in ("shape", "cube_mb", "file_mb", "numba_feature_build_ms", "total_build_ms")
            },
        )
    )

    # 4. Warm L2 Valkey/Redis Serving Cache
    if warm_cache:
        def _warm():
            from api_v2.cache import VHyperCache
            from core.v2_unified_brain import V2UnifiedBrain
            from core.v2_wealth_advisor import build_portfolio_wealth_audit
            from core.v2_bear_pod import build_live_bear_pod_playbook
            from core.v2_tail_hedge import evaluate_tail_hedge_shield
            c = VHyperCache.get()
            b = V2UnifiedBrain()
            opps = b.scan_live_opportunities(limit=18, inv_type="all", risk_pref="balanced", limit_per_desk=6)
            c.set_json("brain_opps_18_6_all_balanced_", opps, ttl_seconds=600)
            c.set_json("portfolio_health_balanced_0_0", build_portfolio_wealth_audit(risk_profile="balanced"), ttl_seconds=300)
            c.set_json("tail_hedge", evaluate_tail_hedge_shield(), ttl_seconds=300)
            c.set_json("bear_pod_100000_1.0", build_live_bear_pod_playbook(), ttl_seconds=300)
            return {"warmed_keys": 4, "opps_count": opps.get("count", 0), "cache_mode": c.stats()["mode"]}

        steps.append(_run_task_with_retry("valkey_cache_warm", _warm))

    lineage = {
        "run_id": f"dag-{datetime.now().strftime('%Y%m%d-%H%M%S')}",
        "completed_at": datetime.now().isoformat(timespec="seconds"),
        "total_ms": round((time.perf_counter() - t_all) * 1000.0, 1),
        "all_passed": all(s["status"] == "SUCCESS" for s in steps),
        "steps": steps,
    }
    (LAKE_ROOT / "lineage.json").write_text(json.dumps(lineage, indent=2), encoding="utf-8")
    return lineage
