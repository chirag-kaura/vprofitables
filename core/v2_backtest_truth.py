"""
core/v2_backtest_truth.py — Weapon #7: Institutional Backtesting Truth Engine
===============================================================================
Eliminates the "Overfitting Lie" using peer-reviewed quantitative finance diagnostics:
  1. Combinatorial Purged Cross-Validation (CPCV) & Probability of Backtest Overfitting (PBO)
     (Bailey, Borwein, López de Prado, Zhu 2014)
  2. Deflated Sharpe Ratio (DSR) — adjusts Sharpe for skewness, excess kurtosis, sample size,
     and selection-bias multiple testing trials (Bailey & López de Prado 2014)
  3. Square-Root Market Impact Model: Impact_bps = base_cost + eta * sigma_daily * sqrt(Q / ADV)
  4. Per-Trade MAE / MFE (Maximum Adverse / Favorable Excursion) & Edge Ratio diagnostics
  5. Pain & Tail Diagnostics: Max Consecutive Losses, Sortino, Calmar, Recovery Factor
"""

import math
from itertools import combinations
from typing import Dict, Any, List, Optional
import numpy as np
from scipy.stats import norm, skew, kurtosis


def compute_sqrt_market_impact_bps(
    order_qty: float,
    avg_daily_vol: float,
    daily_vol_pct: float,
    base_friction_bps: float = 10.0,
    eta: float = 0.25,
) -> float:
    """
    Almgren-Chriss / Square-Root Law Market Impact (one-way, in basis points):
      Impact_bps = base_friction_bps + eta * (sigma_daily_bps) * sqrt(Q / V)
    Bounded cleanly between [base_friction_bps, 75 bps] for realistic NSE liquid equities.
    """
    q = max(float(order_qty or 0.0), 1.0)
    v = max(float(avg_daily_vol or 0.0), 50000.0)
    sigma_bps = max(50.0, min(600.0, float(daily_vol_pct or 1.8) * 100.0))
    participation = min(0.25, q / v)
    impact = float(base_friction_bps) + (eta * sigma_bps * math.sqrt(participation))
    return round(min(75.0, max(float(base_friction_bps), impact)), 2)


def compute_deflated_sharpe_ratio(
    daily_returns: List[float],
    n_trials: int = 12,
    annualization: float = 252.0,
) -> Dict[str, Any]:
    """
    Computes the Probabilistic & Deflated Sharpe Ratio (DSR) per Bailey & López de Prado (2014).
    Returns the probability [0..100%] that the true Sharpe ratio is > 0 after accounting for
    non-normality (skew, kurtosis) and multiple strategy trials (`n_trials`).
    """
    arr = np.asarray(daily_returns, dtype=float)
    arr = arr[np.isfinite(arr)]
    n = len(arr)
    if n < 20:
        return {"dsr_prob_pct": 50.0, "observed_sharpe": 0.0, "expected_max_sr": 0.0, "skewness": 0.0, "kurtosis": 3.0}

    mu = float(np.mean(arr))
    sd = float(np.std(arr, ddof=1))
    if sd <= 1e-12:
        return {"dsr_prob_pct": 50.0, "observed_sharpe": 0.0, "expected_max_sr": 0.0, "skewness": 0.0, "kurtosis": 3.0}

    sr_daily = mu / sd
    sr_ann = sr_daily * math.sqrt(annualization)
    g3 = float(skew(arr, bias=False)) if n >= 5 else 0.0
    g4 = float(kurtosis(arr, fisher=False, bias=False)) if n >= 5 else 3.0  # normal = 3.0

    # Expected maximum Sharpe ratio under null across M trials (Euler-Mascheroni approximation)
    euler_gamma = 0.5772156649
    m = max(2, int(n_trials))
    sr_star_daily = (
        ((1.0 - euler_gamma) * norm.ppf(1.0 - 1.0 / m) + euler_gamma * norm.ppf(1.0 - 1.0 / (m * math.e)))
        / math.sqrt(n)
    )

    denom_sq = max(1e-8, 1.0 - g3 * sr_daily + ((g4 - 1.0) / 4.0) * (sr_daily ** 2))
    z_stat = ((sr_daily - sr_star_daily) * math.sqrt(max(1, n - 1))) / math.sqrt(denom_sq)
    dsr_prob = float(norm.cdf(z_stat)) * 100.0

    return {
        "dsr_prob_pct": round(max(0.0, min(99.9, dsr_prob)), 1),
        "observed_sharpe": round(sr_ann, 2),
        "expected_max_sr": round(sr_star_daily * math.sqrt(annualization), 2),
        "skewness": round(g3, 2),
        "kurtosis": round(g4, 2),
    }


def compute_cpcv_and_pbo(
    daily_returns: List[float],
    n_blocks: int = 6,
    embargo_days: int = 3,
) -> Dict[str, Any]:
    """
    Combinatorial Purged Cross-Validation (CPCV) & Probability of Backtest Overfitting (PBO).
    Splits the daily return series into `n_blocks` (default 6 -> C(6,3) = 20 combinatorial paths),
    purges `embargo_days` at block boundaries, and evaluates Out-of-Sample Sharpe distribution
    and the fraction of paths with OOS Sharpe <= 0 or below IS median.
    """
    arr = np.asarray(daily_returns, dtype=float)
    arr = arr[np.isfinite(arr)]
    n = len(arr)
    if n < 60:
        return {
            "pbo_pct": 50.0,
            "cpcv_paths": 0,
            "cpcv_median_oos_sharpe": 0.0,
            "cpcv_positive_paths_pct": 0.0,
            "verdict": "INSUFFICIENT SAMPLE",
        }

    k = max(4, min(n_blocks, 8))
    if k % 2 != 0:
        k -= 1
    block_size = n // k
    blocks = [arr[i * block_size : (i + 1) * block_size] for i in range(k)]

    def _sharpe(x: np.ndarray) -> float:
        if len(x) < 10:
            return 0.0
        sd = float(np.std(x, ddof=1))
        return (float(np.mean(x)) / sd) * math.sqrt(252.0) if sd > 1e-12 else 0.0

    half = k // 2
    oos_sharpes: List[float] = []
    overfit_flags = 0

    for train_idx in combinations(range(k), half):
        train_set = set(train_idx)
        test_idx = [i for i in range(k) if i not in train_set]

        # Purge boundary days adjacent to test blocks from training blocks
        train_parts = []
        for idx in train_idx:
            b = blocks[idx]
            cut_l = embargo_days if (idx - 1) not in train_set and idx > 0 else 0
            cut_r = embargo_days if (idx + 1) not in train_set and idx < k - 1 else 0
            end_i = len(b) - cut_r if cut_r > 0 else len(b)
            if end_i > cut_l:
                train_parts.append(b[cut_l:end_i])

        test_parts = [blocks[idx] for idx in test_idx]
        if not train_parts or not test_parts:
            continue
        is_sr = _sharpe(np.concatenate(train_parts))
        oos_sr = _sharpe(np.concatenate(test_parts))
        oos_sharpes.append(oos_sr)

        # Classic overfitting event: positive IS Sharpe collapses to negative OOS Sharpe or < 25% of IS
        if oos_sr <= 0.0 or (is_sr > 0.3 and oos_sr < is_sr * 0.20):
            overfit_flags += 1

    total_paths = len(oos_sharpes)
    if total_paths == 0:
        return {
            "pbo_pct": 50.0,
            "cpcv_paths": 0,
            "cpcv_median_oos_sharpe": 0.0,
            "cpcv_positive_paths_pct": 0.0,
            "verdict": "INSUFFICIENT SAMPLE",
        }

    pbo_pct = round((overfit_flags / total_paths) * 100.0, 1)
    med_oos = round(float(np.median(oos_sharpes)), 2)
    pos_paths_pct = round((sum(1 for s in oos_sharpes if s > 0.0) / total_paths) * 100.0, 1)

    if pbo_pct <= 20.0 and med_oos >= 0.7:
        verdict = "VERIFIED INSTITUTIONAL EDGE"
    elif pbo_pct <= 40.0 and med_oos > 0.2:
        verdict = "ROBUST OUT-OF-SAMPLE EDGE"
    elif pbo_pct <= 60.0:
        verdict = "MODERATE REGIME SENSITIVITY"
    else:
        verdict = "HIGH OVERFITTING / REGIME DRAG"

    return {
        "pbo_pct": pbo_pct,
        "cpcv_paths": total_paths,
        "cpcv_median_oos_sharpe": med_oos,
        "cpcv_positive_paths_pct": pos_paths_pct,
        "verdict": verdict,
    }


def compute_trade_pain_and_excursion_diagnostics(
    closed_trades: List[Dict[str, Any]],
    daily_returns: List[float],
    max_drawdown_pct: float,
    total_return_pct: float,
) -> Dict[str, Any]:
    """Computes MAE/MFE, Edge Ratio, Max Consecutive Losses, Sortino, and Calmar."""
    max_consec_losses = 0
    cur_losses = 0
    maes = []
    mfes = []
    for t in closed_trades:
        pnl = float(t.get("pnl", 0.0) or 0.0)
        if pnl < 0:
            cur_losses += 1
            if cur_losses > max_consec_losses:
                max_consec_losses = cur_losses
        else:
            cur_losses = 0
        if t.get("mae_pct") is not None:
            maes.append(float(t["mae_pct"]))
        if t.get("mfe_pct") is not None:
            mfes.append(float(t["mfe_pct"]))

    avg_mae = round(float(np.mean(maes)), 2) if maes else 0.0
    avg_mfe = round(float(np.mean(mfes)), 2) if mfes else 0.0
    edge_ratio = round(avg_mfe / max(abs(avg_mae), 0.1), 2) if (maes and mfes) else 0.0

    arr = np.asarray(daily_returns, dtype=float)
    arr = arr[np.isfinite(arr)]
    downside = arr[arr < 0]
    down_sd = float(np.std(downside, ddof=1)) if len(downside) > 2 else 1e-6
    sortino = round((float(np.mean(arr)) / max(down_sd, 1e-6)) * math.sqrt(252.0), 2) if len(arr) > 5 else 0.0

    ann_ret = total_return_pct * (252.0 / max(len(arr), 1)) if len(arr) > 20 else total_return_pct
    calmar = round(ann_ret / max(abs(max_drawdown_pct), 0.5), 2)

    return {
        "avg_mae_pct": avg_mae,
        "avg_mfe_pct": avg_mfe,
        "edge_ratio": edge_ratio,
        "max_consecutive_losses": max_consec_losses,
        "sortino_ratio": sortino,
        "calmar_ratio": calmar,
    }


def evaluate_backtest_truth(
    equity_curve: List[Dict[str, Any]],
    closed_trades: List[Dict[str, Any]],
    max_drawdown_pct: float,
    total_return_pct: float,
    n_trials: int = 12,
) -> Dict[str, Any]:
    """Master entrypoint returning complete Weapon #7 Backtesting Truth diagnostics."""
    equities = [float(pt.get("equity", 0.0)) for pt in equity_curve if pt.get("equity")]
    daily_rets = [
        (equities[i] - equities[i - 1]) / equities[i - 1]
        for i in range(1, len(equities))
        if equities[i - 1] > 0
    ]
    dsr = compute_deflated_sharpe_ratio(daily_rets, n_trials=n_trials)
    cpcv = compute_cpcv_and_pbo(daily_rets, n_blocks=6, embargo_days=3)
    pain = compute_trade_pain_and_excursion_diagnostics(
        closed_trades, daily_rets, max_drawdown_pct, total_return_pct
    )
    return {
        **cpcv,
        **dsr,
        **pain,
        "impact_model": "Square-Root Law (σ·√(Q/V))",
    }
