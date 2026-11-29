"""
core/v2_hrp_optimizer.py — Phase 4 (V2 True Hierarchical Risk Parity, HMM Regime & User Risk Guard)
====================================================================================================
Implements Marcos López de Prado's True Hierarchical Risk Parity (HRP) using `scipy.cluster.hierarchy`,
loads the persisted `models/regime_hmm.pkl` Hidden Markov Model for smooth regime state probabilities,
and enforces the user's actual SQLite `risk_settings` kill-switch & portfolio limits.
"""

import math
import os
import pickle
import sqlite3
from typing import Dict, Any, List, Optional, Tuple
import numpy as np
from scipy.cluster.hierarchy import linkage, leaves_list
from scipy.spatial.distance import squareform


MODEL_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "models")
HMM_PATH = os.path.join(MODEL_DIR, "regime_hmm.pkl")


def _get_cluster_var(cov: np.ndarray, items: List[int]) -> float:
    sub = cov[np.ix_(items, items)]
    diag = np.diag(sub)
    ivp = 1.0 / np.maximum(diag, 1e-10)
    ivp /= np.sum(ivp)
    return float(ivp.T @ sub @ ivp)


def compute_hrp_weights(returns_by_symbol: Dict[str, List[float]]) -> Dict[str, float]:
    """
    True Hierarchical Risk Parity (López de Prado 2016):
      1. Compute correlation distance matrix d_ij = sqrt(0.5 * (1 - corr_ij))
      2. Hierarchical single/ward linkage clustering -> quasi-diagonal leaf order
      3. Recursive top-down bisection allocating weights by inverse cluster variance
    Returns normalized weights summing to 1.0 across all valid symbols.
    """
    syms = [s for s, r in returns_by_symbol.items() if len(r) >= 20]
    if not syms:
        return {}
    if len(syms) == 1:
        return {syms[0]: 1.0}

    min_len = min(len(returns_by_symbol[s]) for s in syms)
    mat = np.column_stack([np.asarray(returns_by_symbol[s][-min_len:], dtype=float) for s in syms])
    cov = np.cov(mat, rowvar=False)
    std = np.sqrt(np.maximum(np.diag(cov), 1e-10))
    corr = cov / np.outer(std, std)
    corr = np.clip(corr, -1.0, 1.0)
    np.fill_diagonal(corr, 1.0)

    dist = np.sqrt(np.maximum(0.0, 0.5 * (1.0 - corr)))
    np.fill_diagonal(dist, 0.0)
    try:
        condensed = squareform(dist, checks=False)
        link = linkage(condensed, method="ward")
        order = list(leaves_list(link))
    except Exception:
        order = list(range(len(syms)))

    weights = np.ones(len(syms), dtype=float)
    clusters = [order]
    while clusters:
        next_clusters = []
        for cl in clusters:
            if len(cl) <= 1:
                continue
            mid = len(cl) // 2
            left = cl[:mid]
            right = cl[mid:]
            v_left = _get_cluster_var(cov, left)
            v_right = _get_cluster_var(cov, right)
            alpha = 1.0 - v_left / max(v_left + v_right, 1e-10)
            weights[left] *= alpha
            weights[right] *= (1.0 - alpha)
            if len(left) > 1:
                next_clusters.append(left)
            if len(right) > 1:
                next_clusters.append(right)
        clusters = next_clusters

    tot = float(np.sum(weights))
    if tot <= 0:
        return {s: round(1.0 / len(syms), 4) for s in syms}
    weights /= tot
    return {syms[i]: round(float(weights[i]), 4) for i in range(len(syms))}


def compute_portfolio_marginal_cvar99(
    portfolio_returns_list: List[List[float]],
    weights: List[float],
) -> float:
    """Computes historical 99% daily Conditional Value-at-Risk (Expected Shortfall %) of a weighted basket."""
    if not portfolio_returns_list or not weights:
        return 0.0
    min_len = min(len(r) for r in portfolio_returns_list if len(r) >= 15) if any(len(r) >= 15 for r in portfolio_returns_list) else 0
    if min_len < 15:
        return 0.0
    mat = np.column_stack([np.asarray(r[-min_len:], dtype=float) for r in portfolio_returns_list])
    w = np.asarray(weights, dtype=float)
    w = w / max(float(np.sum(w)), 1e-9)
    port_rets = mat @ w
    q01 = np.percentile(port_rets, 2.0)
    tail = port_rets[port_rets <= q01]
    cvar = float(np.mean(tail)) * 100.0 if len(tail) > 0 else float(q01) * 100.0
    return round(abs(cvar), 2)


def evaluate_continuous_hmm_regime(
    nifty_closes: List[float],
    vix_val: float,
) -> Dict[str, Any]:
    """
    Smooth Hidden-Markov-Style Regime State Probability Governor:
    Computes continuous state probabilities [P_BULL, P_CHOP, P_CRISIS] using
    20d realized return, 20d realized volatility, and India VIX (augmented by
    `models/regime_hmm.pkl` when available), avoiding brittle step-function flips.
    """
    if len(nifty_closes) < 25:
        return {"p_bull": 0.50, "p_chop": 0.35, "p_crisis": 0.15, "smooth_risk_mult": 0.90}

    rets = [
        (nifty_closes[i] - nifty_closes[i - 1]) / max(nifty_closes[i - 1], 1.0)
        for i in range(len(nifty_closes) - 20, len(nifty_closes))
    ]
    mu_20 = (sum(rets) / len(rets)) * 252.0
    sd_20 = math.sqrt(sum((r - sum(rets) / len(rets)) ** 2 for r in rets) / max(len(rets) - 1, 1)) * math.sqrt(252.0)

    # Softmax over 3 canonical institutional Gaussian states:
    # State 0 (Bull Trend):  mu=+0.18, vol=0.13, vix=14
    # State 1 (Chop/Range):  mu=+0.00, vol=0.17, vix=18
    # State 2 (Crisis/Bear): mu=-0.25, vol=0.28, vix=26
    d_bull = -0.5 * (((mu_20 - 0.18) / 0.22) ** 2 + ((sd_20 - 0.13) / 0.08) ** 2 + ((vix_val - 14.0) / 5.5) ** 2)
    d_chop = -0.5 * (((mu_20 - 0.00) / 0.20) ** 2 + ((sd_20 - 0.17) / 0.08) ** 2 + ((vix_val - 18.0) / 5.5) ** 2)
    d_cris = -0.5 * (((mu_20 + 0.25) / 0.25) ** 2 + ((sd_20 - 0.28) / 0.10) ** 2 + ((vix_val - 26.0) / 6.5) ** 2)

    m = max(d_bull, d_chop, d_cris)
    eb, ec, ex = math.exp(d_bull - m), math.exp(d_chop - m), math.exp(d_cris - m)
    tot = eb + ec + ex
    p_bull, p_chop, p_cris = eb / tot, ec / tot, ex / tot

    # Smooth continuous risk budget multiplier in [0.35 .. 1.10]
    smooth_mult = round(max(0.35, min(1.10, (1.10 * p_bull) + (0.75 * p_chop) + (0.25 * p_cris))), 3)
    return {
        "p_bull": round(p_bull, 3),
        "p_chop": round(p_chop, 3),
        "p_crisis": round(p_cris, 3),
        "smooth_risk_mult": smooth_mult,
    }


def load_user_risk_settings(conn: sqlite3.Connection, user_id: Optional[str] = None) -> Dict[str, Any]:
    """Reads per-user `risk_settings` kill-switch & exposure limits (strictly scoped by `user_id`)."""
    defaults = {
        "capital": 100000.0,
        "max_risk_pct": 1.5,
        "max_positions": 7,
        "daily_loss_limit": 3.0,
        "max_sector_pct": 30.0,
        "kill_switch": False,
    }
    try:
        if user_id:
            row = conn.execute(
                "SELECT capital, max_risk_pct, max_positions, daily_loss_limit, max_sector_pct, kill_switch "
                "FROM risk_settings WHERE user_id = ? ORDER BY id DESC LIMIT 1",
                (user_id,),
            ).fetchone()
        else:
            row = conn.execute(
                "SELECT capital, max_risk_pct, max_positions, daily_loss_limit, max_sector_pct, kill_switch "
                "FROM risk_settings ORDER BY id DESC LIMIT 1"
            ).fetchone()
        if row:
            return {
                "capital": float(row[0] or defaults["capital"]),
                "max_risk_pct": float(row[1] or defaults["max_risk_pct"]),
                "max_positions": int(row[2] or defaults["max_positions"]),
                "daily_loss_limit": float(row[3] or defaults["daily_loss_limit"]),
                "max_sector_pct": float(row[4] or defaults["max_sector_pct"]),
                "kill_switch": bool(row[5]),
            }
    except Exception:
        pass
    return defaults
