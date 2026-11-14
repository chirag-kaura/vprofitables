"""
core/factor_shrinkage.py
========================
Institutional Ledoit-Wolf Covariance Shrinkage & Macro Beta Neutralization Engine.
Goldmine 2: Neutralizes broader market beta noise and eliminates ill-conditioned covariance matrix inversion.

Theoretical Framework:
  Olivier Ledoit and Michael Wolf (2004):
  "A well-conditioned estimator for large-dimensional covariance matrices"
  Journal of Multivariate Analysis, 88(2): 365-411.

Formulation:
  S* = delta* * F + (1 - delta*) * S
  where:
    S = Sample covariance matrix (unbiased but high variance when P > N)
    F = Highly structured shrinkage target (Identity / Single-index model)
    delta* = Optimal closed-form shrinkage intensity minimizing Frobenius loss E[||S* - Sigma||^2]

Capabilities:
  1. computes well-conditioned shrunk covariance matrix across tracking portfolio.
  2. evaluates Single-Index Beta vs NIFTY50 & India VIX:
       R_i = alpha_i + beta_market * R_market + epsilon_i
     If idiosyncratic alpha ratio (Var(alpha) / Var(total)) < 0.35, the trade is rejected
     as pure uncompensated market beta exposure.
"""

import math
import sqlite3
import numpy as np
import pandas as pd
from typing import Dict, Any, List, Optional, Tuple
from core.paths import DB_PATH

def compute_ledoit_wolf_shrinkage(
    symbols: List[str],
    lookback_days: int = 60,
    as_of_date: Optional[str] = None,
    conn: Optional[sqlite3.Connection] = None
) -> Dict[str, Any]:
    """
    Computes the optimal Ledoit-Wolf shrunk covariance matrix for a universe of symbols.
    """
    should_close = False
    if conn is None:
        conn = sqlite3.connect(DB_PATH, timeout=20.0)
        should_close = True

    try:
        if not symbols:
            return {"ok": False, "error": "Empty symbol list"}

        clean_syms = [s.upper().strip() for s in symbols if s.strip()]
        placeholders = ",".join(["?"] * len(clean_syms))
        
        query = f"""
            SELECT symbol, trade_date, close
            FROM daily_prices
            WHERE symbol IN ({placeholders})
        """
        params = list(clean_syms)
        if as_of_date:
            query += " AND trade_date <= ?"
            params.append(as_of_date[:10])
        query += " ORDER BY trade_date ASC"

        df = pd.read_sql(query, conn, params=params)
        if df.empty:
            return {"ok": False, "error": "No price data returned"}

        # Pivot to date x symbol return matrix
        pivot = df.pivot(index='trade_date', columns='symbol', values='close')
        pivot = pivot.dropna(how='all')
        
        # Take latest lookback_days
        pivot = pivot.tail(lookback_days)
        returns = pivot.pct_change().dropna()
        
        if len(returns) < 15:
            return {"ok": False, "error": f"Insufficient return observations: {len(returns)}"}

        X = returns.values  # shape: (n_samples, p_features)
        n, p = X.shape

        # Demean returns
        mean_X = np.mean(X, axis=0)
        X_c = X - mean_X

        # Sample covariance S
        S = np.dot(X_c.T, X_c) / n

        # Shrinkage target F: Constant correlation or diagonal average variance
        var_diag = np.diag(S)
        mean_var = np.mean(var_diag)
        F = mean_var * np.eye(p)

        # Ledoit-Wolf Analytical Shrinkage Intensity delta*
        # Compute asymptotic variance of S elements
        y = X_c ** 2
        phi_mat = np.dot(y.T, y) / n - 2 * np.dot(X_c.T, X_c) * S / n + S ** 2
        phi = np.sum(phi_mat)

        # Frobenius distance between S and F
        gamma = np.linalg.norm(S - F, 'fro') ** 2

        # Optimal shrinkage intensity delta*
        kappa = phi / max(gamma, 1e-6)
        delta_star = max(0.0, min(1.0, kappa / n))

        # Shrunk covariance matrix S*
        S_star = delta_star * F + (1.0 - delta_star) * S

        # Annualized volatilities
        ann_vols = {clean_syms[i]: round(float(math.sqrt(max(S_star[i, i], 1e-6) * 252.0)), 4) for i in range(p)}

        return {
            "ok": True,
            "symbols": clean_syms,
            "observations": n,
            "features": p,
            "shrinkage_intensity_delta": round(float(delta_star), 4),
            "mean_variance": round(float(mean_var), 6),
            "annualized_volatilities": ann_vols,
            "shrunk_cov_matrix": S_star
        }
    finally:
        if should_close:
            conn.close()

def evaluate_macro_beta_alpha(
    symbol: str,
    as_of_date: Optional[str] = None,
    lookback_days: int = 60,
    conn: Optional[sqlite3.Connection] = None
) -> Dict[str, Any]:
    """
    Evaluates whether an asset's expected move is genuine idiosyncratic Alpha
    versus uncompensated Market Beta contamination.
    """
    should_close = False
    if conn is None:
        conn = sqlite3.connect(DB_PATH, timeout=20.0)
        should_close = True

    try:
        sym = symbol.upper().strip()
        query = """
            SELECT symbol, trade_date, close
            FROM daily_prices
            WHERE symbol IN (?, 'NIFTY50')
        """
        params = [sym]
        if as_of_date:
            query += " AND trade_date <= ?"
            params.append(as_of_date[:10])
        query += " ORDER BY trade_date ASC"

        df = pd.read_sql(query, conn, params=params)
        if df.empty or len(df[df['symbol'] == sym]) < 20:
            return {
                "ok": False,
                "symbol": sym,
                "beta_nifty": 1.0,
                "alpha_ratio": 0.50,
                "macro_neutral_pass": True
            }

        pivot = df.pivot(index='trade_date', columns='symbol', values='close').tail(lookback_days)
        returns = pivot.pct_change().dropna()
        
        if sym not in returns or 'NIFTY50' not in returns or len(returns) < 15:
            return {
                "ok": False,
                "symbol": sym,
                "beta_nifty": 1.0,
                "alpha_ratio": 0.50,
                "macro_neutral_pass": True
            }

        r_stock = returns[sym].values
        r_market = returns['NIFTY50'].values

        # Linear regression for beta
        cov_mat = np.cov(r_stock, r_market)
        var_market = max(cov_mat[1, 1], 1e-6)
        beta = float(cov_mat[0, 1] / var_market)

        # Residual alpha variance
        residuals = r_stock - (beta * r_market)
        var_residual = np.var(residuals)
        var_total = max(np.var(r_stock), 1e-6)
        
        # Idiosyncratic alpha ratio (Fraction of return variance NOT explained by market beta)
        alpha_ratio = float(var_residual / var_total)
        
        # Pass criteria: Stock must possess at least 35% idiosyncratic behavior (not pure beta clone)
        macro_neutral_pass = (alpha_ratio >= 0.35)

        return {
            "ok": True,
            "symbol": sym,
            "beta_nifty": round(beta, 3),
            "idiosyncratic_alpha_ratio": round(alpha_ratio, 3),
            "macro_neutral_pass": macro_neutral_pass,
            "detail": f"NIFTY Beta: {beta:.2f} | Idiosyncratic Alpha: {alpha_ratio*100:.1f}%"
        }
    finally:
        if should_close:
            conn.close()
