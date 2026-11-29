"""
core/v2_meta_labeler.py — Weapon #1: True Walk-Forward ML Meta-Labeling Engine
===============================================================================
Implements Marcos López de Prado's Meta-Labeling separation:
  - Primary Model (V2UnifiedBrain 3 Desks): Proposes Side (BUY) + Entry/Stop/Target
  - Secondary ML Meta-Model (This module): Trained strictly on our own system's
    historical trades with purged chronological folds (5-day embargo) to predict
    P(True Positive | Volatility, Liquidity, Delivery, FII OI, Global Lead-Lag, SIP).

Outputs calibrated probability `ml_meta_prob` used to:
  1. Veto high-false-positive setups (`ml_meta_prob < 0.42`)
  2. Dynamically scale position risk (Half-Kelly bet sizing)
"""

import json
import os
import pickle
from datetime import datetime
from typing import Dict, Any, List, Optional, Tuple
import numpy as np


MODEL_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "models")
MODEL_PATH = os.path.join(MODEL_DIR, "v2_meta_labeler.pkl")
METRICS_PATH = os.path.join(MODEL_DIR, "v2_meta_labeler_metrics.json")

META_FEATURE_NAMES = [
    "desk_id",           # 0=swing, 1=short, 2=long
    "rsi14",             # 14-day RSI at signal
    "kaufman_er",        # 20-day Kaufman Efficiency Ratio (trend cleanliness)
    "atr_pct",           # 14-day ATR % of price
    "dist_20dma_pct",    # % distance from 20-DMA
    "dist_200dma_pct",   # % distance from 200-DMA
    "sector_rs_20d",     # 20-day sector relative strength vs NIFTY 50
    "deliv_pct_20d",     # 20-day average NSE delivery custody %
    "fii_oi_long_pct",   # T-1 FII Index Futures Long %
    "vix_level",         # India VIX level
    "bulk_30d_net_cr",   # 30-day net institutional bulk/block deals (₹ Cr)
    "rr_ratio",          # Structural Reward-to-Risk ratio
    "global_lead_lag",   # T-1 Global Cross-Asset Lead-Lag score [-1..+1]
    "is_sip_wave",       # 1.0 if 1st-10th monthly SIP liquidity wave, else 0.0
]


def extract_feature_vector(feat: Dict[str, Any]) -> np.ndarray:
    return np.array([float(feat.get(k, 0.0) or 0.0) for k in META_FEATURE_NAMES], dtype=float)


def train_meta_labeler_from_trades(trades: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Trains the Secondary ML Meta-Labeler on historical Primary Signal trades using
    Purged Expanding Walk-Forward Validation (zero future leakage).
    """
    from sklearn.ensemble import GradientBoostingClassifier
    from sklearn.metrics import roc_auc_score, brier_score_loss, precision_score

    valid = [t for t in trades if isinstance(t.get("meta_features"), dict) and t.get("entry_date")]
    valid.sort(key=lambda t: str(t["entry_date"]))

    if len(valid) < 40:
        return {"ok": False, "error": f"Insufficient historical trades with features ({len(valid)} < 40)"}

    X = np.vstack([extract_feature_vector(t["meta_features"]) for t in valid])
    y = np.array([1 if float(t.get("pnl", 0.0) or 0.0) > 0.0 else 0 for t in valid], dtype=int)
    dates = [str(t["entry_date"]) for t in valid]

    # Purged 4-fold expanding walk-forward validation (5-trade / ~5-day embargo gap)
    n = len(valid)
    embargo = max(5, int(n * 0.02))
    oof_probs = np.full(n, np.nan)
    fold_aucs = []
    n_folds = 4
    min_train = int(n * 0.35)
    step = max(10, (n - min_train) // n_folds)

    for f in range(n_folds):
        tr_end = min_train + f * step
        te_start = tr_end + embargo
        te_end = min(n, tr_end + step + embargo) if f < n_folds - 1 else n
        if te_start >= n or (te_end - te_start) < 8:
            continue
        X_tr, y_tr = X[:tr_end], y[:tr_end]
        X_te, y_te = X[te_start:te_end], y[te_start:te_end]
        if len(np.unique(y_tr)) < 2 or len(np.unique(y_te)) < 2:
            continue

        clf = GradientBoostingClassifier(
            n_estimators=70,
            learning_rate=0.045,
            max_depth=3,
            min_samples_leaf=max(8, int(len(y_tr) * 0.04)),
            subsample=0.8,
            random_state=42 + f,
        )
        clf.fit(X_tr, y_tr)
        probs = clf.predict_proba(X_te)[:, 1]
        oof_probs[te_start:te_end] = probs
        try:
            fold_aucs.append(float(roc_auc_score(y_te, probs)))
        except Exception:
            pass

    mask = ~np.isnan(oof_probs)
    oof_auc = float(roc_auc_score(y[mask], oof_probs[mask])) if mask.sum() >= 10 and len(np.unique(y[mask])) > 1 else 0.5
    oof_brier = float(brier_score_loss(y[mask], oof_probs[mask])) if mask.sum() >= 10 else 0.25
    base_wr = float(np.mean(y[mask])) * 100.0 if mask.sum() >= 10 else float(np.mean(y)) * 100.0
    filt_mask = mask & (oof_probs >= 0.52)
    filtered_wr = float(np.mean(y[filt_mask])) * 100.0 if filt_mask.sum() >= 5 else base_wr
    vetoed_pct = round(float(np.mean(oof_probs[mask] < 0.45)) * 100.0, 1) if mask.sum() >= 10 else 0.0

    # Fit final production model on full chronological dataset
    final_clf = GradientBoostingClassifier(
        n_estimators=85,
        learning_rate=0.045,
        max_depth=3,
        min_samples_leaf=max(10, int(n * 0.03)),
        subsample=0.8,
        random_state=42,
    )
    final_clf.fit(X, y)

    importances = {
        META_FEATURE_NAMES[i]: round(float(final_clf.feature_importances_[i]), 4)
        for i in range(len(META_FEATURE_NAMES))
    }
    top_features = sorted(importances.items(), key=lambda kv: kv[1], reverse=True)[:5]

    os.makedirs(MODEL_DIR, exist_ok=True)
    with open(MODEL_PATH, "wb") as f_out:
        pickle.dump({"model": final_clf, "features": META_FEATURE_NAMES}, f_out)

    metrics = {
        "ok": True,
        "trained_at": datetime.now().isoformat(timespec="seconds"),
        "samples": int(n),
        "date_range": [dates[0], dates[-1]],
        "base_win_rate_pct": round(base_wr, 2),
        "meta_filtered_win_rate_pct": round(filtered_wr, 2),
        "oos_roc_auc": round(oof_auc, 3),
        "oos_brier_score": round(oof_brier, 4),
        "false_positive_veto_rate_pct": vetoed_pct,
        "top_features": top_features,
    }
    with open(METRICS_PATH, "w", encoding="utf-8") as f_m:
        json.dump(metrics, f_m, indent=2)
    return metrics


MIN_OOS_AUC_SAFETY_FLOOR = 0.54


def train_meta_labeler_strict_oos(
    train_trades: List[Dict[str, Any]],
    test_trades: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """
    Upgrade #2: Strict Temporal Out-of-Sample ML Meta-Labeler Trainer.
    Trains on `train_trades` (e.g., 2020-2024) and evaluates strictly unseen
    `test_trades` (e.g., 2024H2-2026) with an automatic OOS-AUC >= 0.54 safety gate.
    """
    from sklearn.ensemble import GradientBoostingClassifier, VotingClassifier
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import Pipeline
    from sklearn.preprocessing import StandardScaler
    from sklearn.metrics import roc_auc_score, brier_score_loss

    tr_valid = [t for t in train_trades if isinstance(t.get("meta_features"), dict)]
    te_valid = [t for t in test_trades if isinstance(t.get("meta_features"), dict)]
    if len(tr_valid) < 80 or len(te_valid) < 30:
        return {"ok": False, "error": f"Insufficient strict OOS samples (train={len(tr_valid)}, test={len(te_valid)})"}

    X_tr = np.vstack([extract_feature_vector(t["meta_features"]) for t in tr_valid])
    y_tr = np.array([1 if float(t.get("pnl", 0.0) or 0.0) > 0.0 else 0 for t in tr_valid], dtype=int)
    X_te = np.vstack([extract_feature_vector(t["meta_features"]) for t in te_valid])
    y_te = np.array([1 if float(t.get("pnl", 0.0) or 0.0) > 0.0 else 0 for t in te_valid], dtype=int)

    lr_pipe = Pipeline([
        ("scaler", StandardScaler()),
        ("lr", LogisticRegression(C=0.12, max_iter=500, random_state=42)),
    ])
    gb_clf = GradientBoostingClassifier(
        n_estimators=50,
        learning_rate=0.04,
        max_depth=2,
        min_samples_leaf=max(20, int(len(y_tr) * 0.03)),
        subsample=0.75,
        random_state=42,
    )
    ens = VotingClassifier(
        estimators=[("lr", lr_pipe), ("gb", gb_clf)],
        voting="soft",
        weights=[0.55, 0.45],
    )
    ens.fit(X_tr, y_tr)

    oos_probs = ens.predict_proba(X_te)[:, 1]
    oos_auc = float(roc_auc_score(y_te, oos_probs)) if len(np.unique(y_te)) > 1 else 0.5
    oos_brier = float(brier_score_loss(y_te, oos_probs))
    base_wr = float(np.mean(y_te)) * 100.0
    keep_mask = oos_probs >= 0.48
    filtered_wr = float(np.mean(y_te[keep_mask])) * 100.0 if keep_mask.sum() >= 10 else base_wr
    vetoed_pct = round(float(np.mean(oos_probs < 0.42)) * 100.0, 1)
    authorized = oos_auc >= MIN_OOS_AUC_SAFETY_FLOOR

    os.makedirs(MODEL_DIR, exist_ok=True)
    with open(MODEL_PATH, "wb") as f_out:
        pickle.dump({"model": ens, "features": META_FEATURE_NAMES, "oos_auc": round(oos_auc, 3), "authorized": authorized}, f_out)

    metrics = {
        "ok": True,
        "mode": "STRICT_TEMPORAL_OOS",
        "trained_at": datetime.now().isoformat(timespec="seconds"),
        "train_samples": int(len(tr_valid)),
        "oos_test_samples": int(len(te_valid)),
        "oos_roc_auc": round(oos_auc, 3),
        "oos_brier_score": round(oos_brier, 4),
        "safety_floor_auc": MIN_OOS_AUC_SAFETY_FLOOR,
        "ml_veto_authorized": authorized,
        "oos_base_win_rate_pct": round(base_wr, 2),
        "oos_meta_filtered_win_rate_pct": round(filtered_wr, 2),
        "oos_veto_rate_pct": vetoed_pct,
    }
    with open(METRICS_PATH, "w", encoding="utf-8") as f_m:
        json.dump(metrics, f_m, indent=2)
    return metrics


class V2MetaLabeler:
    """Fast singleton wrapper for live & backtest ML Meta-Labeling inference."""

    _instance = None

    def __init__(self):
        self.model = None
        self.authorized = False
        self.metrics: Dict[str, Any] = {}
        self.reload()

    @classmethod
    def get(cls) -> "V2MetaLabeler":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def reload(self) -> None:
        self.model = None
        self.authorized = False
        if os.path.exists(MODEL_PATH):
            try:
                with open(MODEL_PATH, "rb") as f_in:
                    blob = pickle.load(f_in)
                    self.model = blob.get("model")
                    self.authorized = bool(blob.get("authorized", False))
            except Exception:
                self.model = None
                self.authorized = False
        if os.path.exists(METRICS_PATH):
            try:
                with open(METRICS_PATH, "r", encoding="utf-8") as f_m:
                    self.metrics = json.load(f_m)
                    if not self.authorized and float(self.metrics.get("oos_roc_auc", 0.0)) >= MIN_OOS_AUC_SAFETY_FLOOR:
                        self.authorized = True
            except Exception:
                self.metrics = {}

    def is_ready(self) -> bool:
        """Auto-safety gate: only authorizes live ML vetoing when strict OOS AUC >= 0.54."""
        return (self.model is not None) and self.authorized

    def predict_success_prob(self, feat: Dict[str, Any]) -> Optional[float]:
        if self.model is None:
            return None
        try:
            x = extract_feature_vector(feat).reshape(1, -1)
            p = float(self.model.predict_proba(x)[0, 1])
            return round(max(0.05, min(0.95, p)), 4)
        except Exception:
            return None
