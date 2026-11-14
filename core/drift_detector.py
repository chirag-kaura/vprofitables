"""
core/drift_detector.py — Statistical Feature Data Drift Monitor (Evidently-style)
System Design:
  1. Computes Population Stability Index (PSI) and Z-score shifts on live features vs training baseline.
  2. Evaluates drift thresholds:
       - PSI < 0.10 : GREEN (Stable)
       - 0.10 <= PSI < 0.25 : YELLOW (Moderate Drift / Warning)
       - PSI >= 0.25 : RED (Critical Drift / Reduce Model Confidence)
  3. Writes audit reports to data/drift_report.json and structured logs to logs/app.log.
"""

import os
import json
import numpy as np
from datetime import datetime, timezone, timedelta
from typing import Dict, List, Any, Tuple
from core.logger import get_logger

logger = get_logger("drift_detector")
_IST = timezone(timedelta(hours=5, minutes=30))

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
META_PATH = os.path.join(BASE_DIR, "models", "gated_meta_config.json")
REPORT_PATH = os.path.join(BASE_DIR, "data", "drift_report.json")


def calculate_psi(baseline: np.ndarray, target: np.ndarray, num_bins: int = 10) -> float:
    """
    Computes the Population Stability Index (PSI) between baseline and target distributions.
    """
    if len(baseline) == 0 or len(target) == 0:
        return 0.0

    # Ensure valid variance
    if np.all(baseline == baseline[0]):
        return 0.0

    # Compute quantile bin edges from baseline, expanding outer boundaries to infinity
    quantiles = np.linspace(0, 100, num_bins + 1)
    bin_edges = np.percentile(baseline, quantiles)
    bin_edges = np.unique(bin_edges)  # remove duplicate edges
    if len(bin_edges) < 2:
        return 0.0

    bin_edges[0] = -np.inf
    bin_edges[-1] = np.inf

    # Calculate frequency counts with epsilon smoothing (to avoid division by zero)
    eps = 1e-4
    b_counts, _ = np.histogram(baseline, bins=bin_edges)
    t_counts, _ = np.histogram(target, bins=bin_edges)

    b_pct = (b_counts + eps) / (len(baseline) + eps * len(b_counts))
    t_pct = (t_counts + eps) / (len(target) + eps * len(t_counts))

    # PSI = sum((Target_pct - Base_pct) * ln(Target_pct / Base_pct))
    psi_val = np.sum((t_pct - b_pct) * np.log(t_pct / b_pct))
    return max(0.0, float(psi_val))


class DriftDetector:
    def __init__(self, meta_path: str = META_PATH):
        self.meta_path = meta_path
        self.meta = self._load_meta()

    def _load_meta(self) -> Dict[str, Any]:
        if not os.path.exists(self.meta_path):
            logger.warning(f"Meta config not found at {self.meta_path}")
            return {}
        try:
            with open(self.meta_path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            logger.error(f"Error loading meta config: {e}")
            return {}

    def analyze_feature_drift(self, live_feature_dict: Dict[str, List[float]]) -> Dict[str, Any]:
        """
        Compares live feature samples against the model training baseline.
        live_feature_dict: e.g. {"atr_norm": [0.85, 0.90, ...], "pcr_level": [1.1, 1.2, ...]}
        """
        p1_feats = self.meta.get("pillar_1_features", [])
        flow_feats = self.meta.get("flow_features", [])
        all_features = p1_feats + flow_feats
        scaler_means = self.meta.get("scaler_mean", [])
        scaler_scales = self.meta.get("scaler_scale", [])

        feature_reports = {}
        max_psi = 0.0
        critical_drift_features = []
        moderate_drift_features = []

        for idx, feat_name in enumerate(all_features):
            if feat_name not in live_feature_dict:
                continue

            live_vals = np.array(live_feature_dict[feat_name], dtype=float)
            if len(live_vals) < 5:
                continue

            # Synthesize baseline normal distribution from training mean and std scale
            b_mean = scaler_means[idx] if idx < len(scaler_means) else float(np.mean(live_vals))
            b_std = scaler_scales[idx] if idx < len(scaler_scales) else float(np.std(live_vals)) or 1.0

            # Generate synthetic baseline from verified training distribution
            np.random.seed(42)
            baseline_sample = np.random.normal(b_mean, b_std, size=1000)

            psi = calculate_psi(baseline_sample, live_vals)
            live_mean = float(np.mean(live_vals))
            z_shift = abs(live_mean - b_mean) / (b_std if b_std > 0 else 1.0)

            status = "STABLE"
            if psi >= 0.25:
                status = "CRITICAL_DRIFT"
                critical_drift_features.append(feat_name)
            elif psi >= 0.10:
                status = "MODERATE_DRIFT"
                moderate_drift_features.append(feat_name)

            if psi > max_psi:
                max_psi = psi

            feature_reports[feat_name] = {
                "psi": round(psi, 4),
                "status": status,
                "baseline_mean": round(b_mean, 4),
                "live_mean": round(live_mean, 4),
                "z_score_shift": round(z_shift, 2)
            }

        overall_status = "STABLE"
        if critical_drift_features:
            overall_status = "CRITICAL_DRIFT"
        elif moderate_drift_features:
            overall_status = "MODERATE_DRIFT"

        report = {
            "timestamp": datetime.now(_IST).isoformat(),
            "overall_status": overall_status,
            "max_psi": round(max_psi, 4),
            "critical_features": critical_drift_features,
            "moderate_features": moderate_drift_features,
            "features": feature_reports
        }

        # Save to disk
        try:
            os.makedirs(os.path.dirname(REPORT_PATH), exist_ok=True)
            with open(REPORT_PATH, "w", encoding="utf-8") as f:
                json.dump(report, f, indent=2)
        except Exception as e:
            logger.error(f"Failed to write drift report: {e}")

        # Log warning if drift detected
        if overall_status == "CRITICAL_DRIFT":
            logger.warning(
                f"CRITICAL DATA DRIFT DETECTED on features: {critical_drift_features} (Max PSI: {max_psi:.3f})",
                extra={"component": "drift_detector", "status": "CRITICAL", "max_psi": max_psi}
            )
        elif overall_status == "MODERATE_DRIFT":
            logger.info(
                f"Moderate data drift observed on: {moderate_drift_features} (Max PSI: {max_psi:.3f})",
                extra={"component": "drift_detector", "status": "MODERATE", "max_psi": max_psi}
            )

        return report
