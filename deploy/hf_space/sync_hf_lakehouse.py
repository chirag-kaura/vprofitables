"""
deploy/hf_space/sync_hf_lakehouse.py — Zero-Card Private HuggingFace Dataset Lakehouse Sync
===========================================================================================
Syncs Vprofitables V2-Hyper data (`data_lake/` Silver Parquet + Gold V-Tensor, and optionally
`market_data_v2.db`) with a Private HuggingFace Dataset (50+ GB free, zero credit/debit card).

Environment variables (can be set in `.env`, GitHub Secrets, or HuggingFace Space Secrets):
  HF_TOKEN         : HuggingFace Write Access Token (`hf_...`)
  HF_DATASET_REPO  : Private Dataset ID, e.g. `yourname/vprofitables-lakehouse`
  HF_SPACE_URL     : Optional live Space URL, e.g. `https://yourname-vprofitables.hf.space`
  HF_SYNC_SECRET   : Optional shared secret checked by POST /api/v2/platform/hf/reload

CLI Usage:
  python -X utf8 deploy/hf_space/sync_hf_lakehouse.py --push --include-sqlite
  python -X utf8 deploy/hf_space/sync_hf_lakehouse.py --push --notify-space
  python -X utf8 deploy/hf_space/sync_hf_lakehouse.py --pull --include-sqlite
  python -X utf8 deploy/hf_space/sync_hf_lakehouse.py --notify-space
"""

import argparse
import os
import sys
import time
import urllib.request
from pathlib import Path
from typing import Any, Dict, Optional

BASE_DIR = Path(__file__).resolve().parents[2]


def _load_dotenv_if_present() -> None:
    env_file = BASE_DIR / ".env"
    if not env_file.exists():
        return
    try:
        for raw in env_file.read_text(encoding="utf-8").splitlines():
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))
    except Exception:
        pass


def _get_hf_cfg() -> tuple[str, str, str, str]:
    _load_dotenv_if_present()
    token = os.environ.get("HF_TOKEN", "").strip()
    repo_id = os.environ.get("HF_DATASET_REPO", "").strip()
    space_url = (os.environ.get("CLOUD_APP_URL") or os.environ.get("HF_SPACE_URL") or "").strip().rstrip("/")
    sync_secret = os.environ.get("HF_SYNC_SECRET", "").strip()
    return token, repo_id, space_url, sync_secret


def pull_from_hf(include_sqlite: bool = True) -> Dict[str, Any]:
    token, repo_id, _, _ = _get_hf_cfg()
    if not repo_id:
        return {"ok": False, "skipped": True, "reason": "HF_DATASET_REPO not set"}

    t0 = time.perf_counter()
    from huggingface_hub import snapshot_download

    allow_patterns = ["data_lake/**"]
    if include_sqlite:
        allow_patterns.append("market_data_v2.db")

    (BASE_DIR / "data_lake").mkdir(parents=True, exist_ok=True)
    local_path = snapshot_download(
        repo_id=repo_id,
        repo_type="dataset",
        token=token or None,
        local_dir=str(BASE_DIR),
        allow_patterns=allow_patterns,
    )
    elapsed = round(time.perf_counter() - t0, 2)
    pq_count = len(list((BASE_DIR / "data_lake" / "silver").glob("*.parquet"))) if (BASE_DIR / "data_lake" / "silver").exists() else 0
    has_db = (BASE_DIR / "market_data_v2.db").exists()
    return {
        "ok": True,
        "repo_id": repo_id,
        "local_dir": local_path,
        "silver_parquet_files": pq_count,
        "sqlite_present": has_db,
        "elapsed_sec": elapsed,
    }


def push_to_hf(include_sqlite: bool = False, commit_message: Optional[str] = None) -> Dict[str, Any]:
    token, repo_id, _, _ = _get_hf_cfg()
    if not token or not repo_id:
        return {"ok": False, "skipped": True, "reason": "HF_TOKEN or HF_DATASET_REPO not set"}

    t0 = time.perf_counter()
    from huggingface_hub import HfApi

    api = HfApi(token=token)
    api.create_repo(repo_id=repo_id, repo_type="dataset", private=True, exist_ok=True)

    msg = commit_message or f"Vprofitables V2-Hyper Lakehouse Sync ({time.strftime('%Y-%m-%d %H:%M IST')})"
    uploaded = []

    lake_dir = BASE_DIR / "data_lake"
    if lake_dir.exists():
        api.upload_folder(
            folder_path=str(lake_dir),
            path_in_repo="data_lake",
            repo_id=repo_id,
            repo_type="dataset",
            commit_message=msg,
        )
        uploaded.append("data_lake/")

    db_path = BASE_DIR / "market_data_v2.db"
    if include_sqlite and db_path.exists():
        api.upload_file(
            path_or_fileobj=str(db_path),
            path_in_repo="market_data_v2.db",
            repo_id=repo_id,
            repo_type="dataset",
            commit_message=f"{msg} [SQLite]",
        )
        uploaded.append("market_data_v2.db")

    return {
        "ok": True,
        "repo_id": repo_id,
        "uploaded": uploaded,
        "elapsed_sec": round(time.perf_counter() - t0, 2),
    }


def notify_hf_space() -> Dict[str, Any]:
    token, _, space_url, sync_secret = _get_hf_cfg()
    if not space_url:
        return {"ok": False, "skipped": True, "reason": "HF_SPACE_URL not set"}

    headers = {"Content-Type": "application/json", "User-Agent": "Vprofitables-V2-Hyper-Sync"}
    if token:
        # Required when HuggingFace Space is Private
        headers["Authorization"] = f"Bearer {token}"
    if sync_secret:
        headers["X-Sync-Secret"] = sync_secret

    t0 = time.perf_counter()
    # 1. Wake / keep-alive health check
    try:
        req_h = urllib.request.Request(f"{space_url}/api/v2/platform/health", headers=headers, method="GET")
        urllib.request.urlopen(req_h, timeout=60).read()
    except Exception:
        pass

    # 2. Trigger zero-downtime DuckDB + V-Tensor hot-reload inside the live Space
    try:
        req_r = urllib.request.Request(f"{space_url}/api/v2/platform/hf/reload", data=b"{}", headers=headers, method="POST")
        with urllib.request.urlopen(req_r, timeout=120) as resp:
            body = resp.read().decode("utf-8", errors="replace")[:300]
            return {"ok": True, "status": resp.status, "elapsed_sec": round(time.perf_counter() - t0, 2), "body": body}
    except Exception as e:
        return {"ok": False, "error": str(e), "elapsed_sec": round(time.perf_counter() - t0, 2)}


def main() -> int:
    ap = argparse.ArgumentParser(description="Sync Vprofitables V2-Hyper Lakehouse with Private HuggingFace Dataset")
    ap.add_argument("--pull", action="store_true", help="Download data_lake/ (and optional SQLite) from HF Dataset")
    ap.add_argument("--push", action="store_true", help="Upload data_lake/ (and optional SQLite) to HF Dataset")
    ap.add_argument("--include-sqlite", action="store_true", help="Include market_data_v2.db in pull/push")
    ap.add_argument("--notify-space", action="store_true", help="Ping live HF Space to hot-reload & stay awake")
    args = ap.parse_args()

    if not (args.pull or args.push or args.notify_space):
        ap.print_help()
        return 1

    if args.pull:
        print("[HF-SYNC] Pulling Lakehouse from Private HuggingFace Dataset...", flush=True)
        res = pull_from_hf(include_sqlite=args.include_sqlite)
        print(f"[HF-SYNC] PULL result: {res}", flush=True)
        if not res.get("ok") and not res.get("skipped"):
            return 2

    if args.push:
        print("[HF-SYNC] Pushing Lakehouse to Private HuggingFace Dataset...", flush=True)
        res = push_to_hf(include_sqlite=args.include_sqlite)
        print(f"[HF-SYNC] PUSH result: {res}", flush=True)
        if not res.get("ok") and not res.get("skipped"):
            return 3

    if args.notify_space:
        print("[HF-SYNC] Triggering zero-downtime hot-reload on live HuggingFace Space...", flush=True)
        res = notify_hf_space()
        print(f"[HF-SYNC] SPACE NOTIFY result: {res}", flush=True)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
