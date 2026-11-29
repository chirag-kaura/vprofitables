"""
update_all.py — Vprofitables V2-Hyper Automated 9:00 PM IST Nightly Orchestrator
================================================================================
Runs daily at 21:00 IST via Windows Task Scheduler (`GANN-ASTRO-Daily-Update`),
with missed-schedule catch-up, process lock protection, parallel I/O stages,
V2.6 Zero-Rupee Institutional Alpha feeds, Zstd Silver Parquet V-Lakehouse sync,
Pandera Data Quality Contracts, Gold V-Tensor AVX-512 rebuild, and live V-Hyper
cache warming.

Usage:
  python -X utf8 update_all.py              # Full 9:00 PM nightly production run
  python -X utf8 update_all.py --preopen    # 08:45 IST Pre-Open (News + US Overnight Macro + Flows + RAG + Lakehouse + V-Tensor)
  python -X utf8 update_all.py --postclose  # 15:45 IST Post-Close (Prices + Deals + Flows + Alpha + Lakehouse + V-Tensor)
  python -X utf8 update_all.py --fast       # Fast V2.6 Alpha + Flows + Lakehouse + Contracts + V-Tensor (<45s)
"""

import json
import os
import subprocess
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, datetime
from pathlib import Path
from typing import Any, Callable, Dict, List, Tuple

BASE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE_DIR))

LOGS_DIR = BASE_DIR / "logs"
LOGS_DIR.mkdir(parents=True, exist_ok=True)
LOCK_FILE = LOGS_DIR / "nightly_9pm.lock"
LATEST_LOG = LOGS_DIR / "nightly_9pm_latest.log"
REPORT_JSON = LOGS_DIR / "nightly_9pm_report.json"
DB_PATH = str(BASE_DIR / "market_data_v2.db")


class _TeeLogger:
    def __init__(self, log_path: Path):
        self._fp = open(log_path, "w", encoding="utf-8", buffering=1)

    def log(self, msg: str) -> None:
        ts = datetime.now().strftime("%H:%M:%S")
        line = f"[{ts}] {msg}"
        print(line, flush=True)
        try:
            self._fp.write(line + "\n")
        except Exception:
            pass

    def close(self) -> None:
        try:
            self._fp.close()
        except Exception:
            pass


def _is_weekend() -> bool:
    return date.today().weekday() >= 5  # Sat=5, Sun=6


def _run_subproc(
    name: str,
    cmd: List[str],
    timeout_sec: int,
    env: Dict[str, str],
) -> Dict[str, Any]:
    t0 = time.perf_counter()
    script_path = BASE_DIR / cmd[0]
    if not script_path.exists():
        return {"step": name, "status": "SKIPPED_MISSING", "sec": 0.0}
    try:
        r = subprocess.run(
            [sys.executable, "-X", "utf8", *cmd],
            cwd=str(BASE_DIR),
            env=env,
            timeout=timeout_sec,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        sec = round(time.perf_counter() - t0, 2)
        tail = (r.stdout or "").strip().splitlines()[-2:]
        return {
            "step": name,
            "status": "OK" if r.returncode == 0 else f"WARN_RC_{r.returncode}",
            "sec": sec,
            "tail": " | ".join(tail)[:220],
        }
    except subprocess.TimeoutExpired:
        return {"step": name, "status": "TIMEOUT", "sec": round(time.perf_counter() - t0, 2)}
    except Exception as e:
        return {"step": name, "status": "ERROR", "sec": round(time.perf_counter() - t0, 2), "error": str(e)[:180]}


def _run_py_fn(name: str, fn: Callable[[], Any]) -> Dict[str, Any]:
    t0 = time.perf_counter()
    try:
        res = fn()
        sec = round(time.perf_counter() - t0, 2)
        return {"step": name, "status": "OK", "sec": sec, "detail": res if isinstance(res, (dict, int, float, str)) else "ok"}
    except Exception as e:
        return {"step": name, "status": "ERROR", "sec": round(time.perf_counter() - t0, 2), "error": str(e)[:180]}


def _acquire_lock() -> bool:
    if LOCK_FILE.exists():
        age_sec = time.time() - LOCK_FILE.stat().st_mtime
        if age_sec < 3600:  # < 1 hour active lock
            return False
    LOCK_FILE.write_text(f"pid={os.getpid()} started={datetime.now().isoformat()}", encoding="utf-8")
    return True


def _release_lock() -> None:
    try:
        if LOCK_FILE.exists():
            LOCK_FILE.unlink()
    except Exception:
        pass


def main() -> int:
    args_lower = {a.lower() for a in sys.argv[1:]}
    fast_mode = bool(args_lower & {"--fast", "/fast"})
    preopen_mode = bool(args_lower & {"--preopen", "/preopen"})
    postclose_mode = bool(args_lower & {"--postclose", "/postclose"})
    run_mode = "FAST" if fast_mode else ("PREOPEN_0845" if preopen_mode else ("POSTCLOSE_1545" if postclose_mode else "NIGHTLY_2100"))
    gateway_base = os.environ.get("V2_GATEWAY_URL", "http://127.0.0.1:5050").rstrip("/")

    logger = _TeeLogger(LATEST_LOG)
    t_all = time.perf_counter()

    if not _acquire_lock():
        logger.log(f"[SKIP] Another Vprofitables update ({run_mode}) is already running (lock active < 1h).")
        logger.close()
        return 0

    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONPATH"] = str(BASE_DIR)

    all_results: List[Dict[str, Any]] = []
    weekend = _is_weekend()

    try:
        logger.log("=" * 72)
        logger.log(f"VPROFITABLES V2-HYPER ORCHESTRATOR | mode={run_mode} | weekend={weekend}")
        logger.log("=" * 72)

        # ── STAGE 1: PARALLEL MARKET & EXCHANGE DATA INGESTION ───────────────
        if run_mode == "NIGHTLY_2100":
            logger.log("[STAGE 1/5] Parallel Exchange & Price Ingestion (4 workers)...")
            stage1_jobs: List[Tuple[str, List[str], int]] = [
                ("daily_prices_topup", ["download_history.py", "--topup"], 300),
                ("intraday_candles_inc", ["download_intraday.py", "--all", "--incremental"], 360),
                ("nse_equity_bhavcopy", ["download_equity_bhavcopy.py", "--incremental"], 240),
                ("nse_option_chain_bhav", ["download_bhavcopy.py", "--incremental"], 300),
                ("nse_participant_oi", ["download_participant_oi.py", "--days", "15"], 180),
            ]
            with ThreadPoolExecutor(max_workers=4) as pool:
                futs = {pool.submit(_run_subproc, nm, cmd, to, env): nm for nm, cmd, to in stage1_jobs}
                for fut in as_completed(futs):
                    res = fut.result()
                    all_results.append(res)
                    logger.log(f"  -> {res['step']:26s} : {res['status']:12s} ({res['sec']}s)")
        elif run_mode == "POSTCLOSE_1545":
            logger.log("[STAGE 1/5] Post-Close Daily Price Top-Up (15:45 IST)...")
            res = _run_subproc("daily_prices_topup", ["download_history.py", "--topup"], 300, env)
            all_results.append(res)
            logger.log(f"  -> {res['step']:26s} : {res['status']:12s} ({res['sec']}s)")
        else:
            logger.log(f"[STAGE 1/5] Skipped heavy Bhavcopy downloads (mode={run_mode})")

        # ── STAGE 2: PARALLEL V2.6 OFFICIAL FLOWS, INSIDERS, CREDIT & NEWS ───
        logger.log("[STAGE 2/5] Parallel V2.6 Official Flows, Free Alpha & Smart Deals...")
        from core.institutional_flows_fetcher import sync_all_official_flows
        from core.v2_free_alpha_feeds import sync_all_v2_free_alpha
        from core.v2_concall_rag import sync_filings_guidance_intelligence

        stage2_tasks: List[Tuple[str, Callable[[], Dict[str, Any]]]] = [
            ("v2_official_nse_nsdl_flows", lambda: _run_py_fn("v2_official_nse_nsdl_flows", lambda: sync_all_official_flows(DB_PATH))),
            ("v2_free_alpha_pit_credit", lambda: _run_py_fn("v2_free_alpha_pit_credit", lambda: sync_all_v2_free_alpha(DB_PATH))),
            ("v2_filings_guidance_rag", lambda: _run_py_fn("v2_filings_guidance_rag", lambda: sync_filings_guidance_intelligence(DB_PATH))),
        ]
        if run_mode == "NIGHTLY_2100":
            stage2_tasks.extend([
                ("bulk_block_deals", lambda: _run_subproc("bulk_block_deals", ["scrape_deals.py", "--days", "15"], 240, env)),
                ("volume_anomalies", lambda: _run_subproc("volume_anomalies", ["core/fetch_institutional.py", "--volume-only"], 240, env)),
                ("news_sentiment_wire", lambda: _run_subproc("news_sentiment_wire", ["bulk_news_fetch.py"], 360, env)),
            ])
        elif run_mode == "PREOPEN_0845":
            stage2_tasks.append(
                ("news_sentiment_wire", lambda: _run_subproc("news_sentiment_wire", ["bulk_news_fetch.py"], 300, env)),
            )
        elif run_mode == "POSTCLOSE_1545":
            stage2_tasks.append(
                ("bulk_block_deals", lambda: _run_subproc("bulk_block_deals", ["scrape_deals.py", "--days", "15"], 240, env)),
            )
        with ThreadPoolExecutor(max_workers=4) as pool:
            futs = [pool.submit(fn) for _, fn in stage2_tasks]
            for fut in as_completed(futs):
                res = fut.result()
                all_results.append(res)
                logger.log(f"  -> {res['step']:26s} : {res['status']:12s} ({res['sec']}s)")

        # ── STAGE 3: NLP SCORING, SCREENER FUNDAMENTALS & TRACKER DESK ───────
        if run_mode == "NIGHTLY_2100":
            logger.log("[STAGE 3/5] FinBERT Scoring, Screener Fundamentals & Daily Tracker Desk...")
            for nm, cmd, to in (
                ("finbert_news_scoring", ["core/finbert_batch.py"], 240),
                ("screener_fundamentals", ["core/screener_sync.py", "--incremental"], 360),
                ("daily_tracker_desk", ["run_daily_tracker_desk.py"], 240),
            ):
                res = _run_subproc(nm, cmd, to, env)
                all_results.append(res)
                logger.log(f"  -> {res['step']:26s} : {res['status']:12s} ({res['sec']}s)")
        else:
            logger.log(f"[STAGE 3/5] Skipped heavy FinBERT/Screener (mode={run_mode})")

        # ── STAGE 4: V-HYPER MEDALLION LAKEHOUSE + PANDERA + GOLD V-TENSOR ───
        logger.log("[STAGE 4/5] V-Hyper Lakehouse Sync -> Pandera Data Contracts -> Gold V-Tensor...")
        from data_platform.lakehouse import migrate_sqlite_to_lakehouse
        from data_platform.contracts import run_all_data_contracts
        from data_platform.v_tensor import build_v_tensor_gold

        if run_mode == "NIGHTLY_2100":
            lake_tables = None
        elif run_mode == "POSTCLOSE_1545":
            lake_tables = [
                "daily_prices", "instruments", "global_credit_macro", "nse_insider_pit",
                "nse_corp_announcements", "fii_dii_daily", "nsdl_sector_fpi", "rag_extractions", "fno_ban_list",
            ]
        else:
            lake_tables = [
                "instruments", "global_credit_macro", "nse_insider_pit", "nse_corp_announcements",
                "fii_dii_daily", "nsdl_sector_fpi", "rag_extractions", "fno_ban_list",
            ]
        r_lake = _run_py_fn("v_lakehouse_parquet_sync", lambda: migrate_sqlite_to_lakehouse(DB_PATH, tables=lake_tables, verbose=False))
        all_results.append(r_lake)
        logger.log(f"  -> {r_lake['step']:26s} : {r_lake['status']:12s} ({r_lake['sec']}s)")

        r_pan = _run_py_fn("pandera_data_contracts", run_all_data_contracts)
        all_results.append(r_pan)
        q_pct = (r_pan.get("detail") or {}).get("quality_score_pct", "?") if isinstance(r_pan.get("detail"), dict) else "?"
        logger.log(f"  -> {r_pan['step']:26s} : {r_pan['status']:12s} ({r_pan['sec']}s | Quality={q_pct}%)")

        r_vt = _run_py_fn(
            "gold_v_tensor_rebuild",
            lambda: {k: v for k, v in build_v_tensor_gold(verbose=False).items() if k in ("shape", "cube_mb", "total_build_ms")},
        )
        all_results.append(r_vt)
        logger.log(f"  -> {r_vt['step']:26s} : {r_vt['status']:12s} ({r_vt['sec']}s)")

        from deploy.render.build_cloud_snapshots import build_cloud_snapshots
        r_cs = _run_py_fn("gold_cloud_snapshots", lambda: build_cloud_snapshots(verbose=False))
        all_results.append(r_cs)
        logger.log(f"  -> {r_cs['step']:26s} : {r_cs['status']:12s} ({r_cs['sec']}s)")

        # ── STAGE 5: LIVE V-HYPER GATEWAY CACHE WARM & V-PULSE BROADCAST ─────
        logger.log(f"[STAGE 5/5] Warming Live V-Hyper Gateway ({gateway_base}) & Broadcasting V-Pulse Event...")
        def _notify_gateway():
            try:
                urllib.request.urlopen(f"{gateway_base}/api/v2/brain/opportunities?refresh=1", timeout=45).read()
                req = urllib.request.Request(
                    f"{gateway_base}/api/v2/pulse/publish",
                    data=json.dumps({
                        "subject": f"system.{run_mode.lower()}_complete",
                        "data": {"mode": run_mode, "completed_at": datetime.now().isoformat(timespec="seconds"), "quality_pct": q_pct},
                    }).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                urllib.request.urlopen(req, timeout=5).read()
                return "gateway_warmed_and_broadcast"
            except Exception:
                return "gateway_offline_skipped"

        r_gw = _run_py_fn("live_gateway_warm_pulse", _notify_gateway)
        all_results.append(r_gw)
        logger.log(f"  -> {r_gw['step']:26s} : {r_gw['status']:12s} ({r_gw['sec']}s | {r_gw.get('detail', '')})")

        # Dispatch V2 Institutional Email Briefs (Daily Post-Market Brief #1 + Sunday Wealth Review #6)
        if run_mode in ("POSTCLOSE_1545", "NIGHTLY_2100"):
            from core.v2_email_engine import dispatch_scheduled_v2_briefs
            r_em = _run_py_fn("v2_institutional_emails", lambda: dispatch_scheduled_v2_briefs(run_mode=run_mode))
            all_results.append(r_em)
            logger.log(f"  -> {r_em['step']:26s} : {r_em['status']:12s} ({r_em['sec']}s)")

        # Optional Hybrid Cloud Sync: if HF_TOKEN & HF_DATASET_REPO are configured (Path C),
        # push updated Silver Parquet & Gold V-Tensor to your Private HuggingFace Dataset and hot-reload Space.
        if os.environ.get("HF_TOKEN") and os.environ.get("HF_DATASET_REPO") and not os.environ.get("GITHUB_ACTIONS"):
            def _hf_hybrid_push():
                from deploy.hf_space.sync_hf_lakehouse import push_to_hf, notify_hf_space
                p = push_to_hf(include_sqlite=(run_mode == "NIGHTLY_2100"))
                n = notify_hf_space() if os.environ.get("HF_SPACE_URL") else {"skipped": True}
                return {"push": p, "notify": n}

            r_hf = _run_py_fn("hf_cloud_lakehouse_push", _hf_hybrid_push)
            all_results.append(r_hf)
            logger.log(f"  -> {r_hf['step']:26s} : {r_hf['status']:12s} ({r_hf['sec']}s)")

        total_sec = round(time.perf_counter() - t_all, 1)
        ok_cnt = sum(1 for r in all_results if r["status"] == "OK")
        report = {
            "completed_at": datetime.now().isoformat(timespec="seconds"),
            "mode": run_mode,
            "total_seconds": total_sec,
            "steps_ok": ok_cnt,
            "steps_total": len(all_results),
            "steps": all_results,
        }
        REPORT_JSON.write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")

        logger.log("=" * 72)
        logger.log(f"ORCHESTRATOR ({run_mode}) COMPLETE: {ok_cnt}/{len(all_results)} OK in {total_sec}s")
        logger.log(f"Report saved to: {REPORT_JSON}")
        logger.log("=" * 72)
        return 0
    finally:
        _release_lock()
        logger.close()


if __name__ == "__main__":
    raise SystemExit(main())
