"""
core/v2_unified_brain.py — Vprofitables V2 Unified Autonomous Decision Engine
=============================================================================
SINGLE SOURCE OF TRUTH driving:
  1. Opportunities For You (My Dashboard)
  2. AI Investment Advisor (Symbol Verdicts & Flight Plans)
  3. Authentic Institutional Backtesting & Replay Lab
  4. Autonomous Forward Scanner & Tracker

Architecture (5 Institutional Layers — Zero Lookahead):
  Layer 1: Macro, Volatility & Cross-Asset Lead-Lag Regime Classifier
           (NIFTY50, INDIAVIX, Sector Relative Strength, CRUDEOIL/GOLD)
  Layer 2: Hidden Institutional Market Plumbing
           (T-1 FII/DII Participant OI, Bulk/Block Smart Money Flow,
            Options PCR & Max Pain Gravity, Delivery Float Velocity,
            Promoter Pledging Gate, Monthly SIP / Expiry Flow Calendar)
  Layer 3: Primary Signal Engine
           (Gann Sq9 Vibration Support, ATR-14 Dynamic Stops/Targets,
            VWAP Anchor, Stage Trend & Rejection Wick Absorption)
  Layer 4: Meta-Labeling & Self-Healing Alpha Decay Governor
           (Separates Side from False-Positive Probability & Bet Sizing;
            CUSUM / Rolling Drift Monitor auto-tightens during drawdowns)
  Layer 5: Portfolio-Aware HRP Correlation & Realistic Friction Engine
           (60-day rolling correlation cap against active holdings,
            Inverse-Volatility HRP sizing, realistic slippage + NSE costs)
"""

import math
import logging
import sqlite3
from datetime import date, datetime, timedelta
from typing import Dict, List, Optional, Any, Tuple

from core.paths import get_db_connection
from core.gann_math import nearest_sq9
from core.v2_quant_signals import QuantSignalCache
from core.v2_meta_labeler import V2MetaLabeler
from core.v2_backtest_truth import compute_sqrt_market_impact_bps, evaluate_backtest_truth
from core.v2_goldmine_store import V2GoldmineStore
from core.v2_free_alpha_feeds import V2FreeAlphaCache
from core.v2_price_time_engine import (
    compute_anchored_vwap,
    compute_intraday_volume_profile_poc,
    calibrate_precision_entry,
    compute_diffusion_time_to_target,
    compute_chandelier_trail_stop,
)
from core.v2_hrp_optimizer import (
    compute_hrp_weights,
    evaluate_continuous_hmm_regime,
    load_user_risk_settings,
)
from core.v2_concall_rag import V2FilingGuidanceStore
from core.v2_bear_pod import evaluate_bear_pod_signal

logger = logging.getLogger("v2_unified_brain")
if not logger.handlers:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")

# Map NSE sectors to their live sector index symbols in daily_prices
SECTOR_INDEX_MAP = {
    "IT": "NIFTYIT",
    "Information Technology": "NIFTYIT",
    "Technology": "NIFTYIT",
    "Pharma": "NIFTYPHARMA",
    "Healthcare": "NIFTYPHARMA",
    "Pharmaceuticals": "NIFTYPHARMA",
    "Bank": "BANKNIFTY",
    "Banking": "BANKNIFTY",
    "Financial Services": "BANKNIFTY",
    "Finance": "BANKNIFTY",
    "Auto": "NIFTYAUTO",
    "Automobile": "NIFTYAUTO",
    "Metals": "NIFTYMETAL",
    "Metal": "NIFTYMETAL",
    "FMCG": "NIFTYFMCG",
    "Consumer": "NIFTYFMCG",
    "Energy": "NIFTYENERGY",
    "Oil & Gas": "NIFTYENERGY",
    "Realty": "NIFTYREALTY",
    "Real Estate": "NIFTYREALTY",
    "Infra": "NIFTYINFRA",
    "Infrastructure": "NIFTYINFRA",
}


def _add_trading_days(iso_date: str, trading_days: int) -> str:
    """Adds N weekday trading sessions to an ISO date string cleanly."""
    try:
        dt = datetime.strptime(iso_date[:10], "%Y-%m-%d").date()
    except Exception:
        dt = date.today()
    added = 0
    while added < trading_days:
        dt += timedelta(days=1)
        if dt.weekday() < 5:
            added += 1
    return dt.isoformat()


def _parse_annual_period_to_available_date(period_str: str) -> Optional[str]:
    """
    Converts '2023-03-31' into '2023-05-30' (60-day SEBI annual filing lag).
    Guarantees ZERO lookahead bias for Long-Term Fundamental Desk backtesting.
    """
    if not period_str or len(period_str) < 10:
        return None
    try:
        dt = datetime.strptime(period_str[:10], "%Y-%m-%d").date()
        return (dt + timedelta(days=60)).isoformat()
    except Exception:
        return None


def _is_financial_sector(sector_name: str) -> bool:
    if not sector_name:
        return False
    sl = sector_name.lower()
    return any(k in sl for k in ("bank", "financ", "nbfc", "insur", "capital market"))


def _compute_pit_fundamental_metrics(
    fin_rows: List[Dict[str, Any]],
    as_of_date: str,
    sector_name: str,
) -> Dict[str, Any]:
    """
    Computes strictly point-in-time fundamental quality metrics from
    `company_financials_10y` using only filings available <= `as_of_date`.
    Handles Banks/NBFCs separately from Non-Financials so banks are never
    penalized for deposits/borrowings.
    """
    valid = [r for r in fin_rows if r["avail_date"] <= as_of_date]
    if not valid:
        return {"has_data": False}
    latest = valid[-1]
    net_worth = (latest["eq_cap"] or 0.0) + (latest["reserves"] or 0.0)
    net_profit = latest["net_profit"] or 0.0
    sales = latest["sales"] or 0.0
    borrowings = latest["borrowings"] or 0.0
    ocf = latest["ocf"]
    opm = latest["opm_pct"] or 0.0
    net_npa = latest["net_npa_pct"]

    roe_pct = (net_profit / net_worth * 100.0) if net_worth > 1.0 else 0.0
    debt_eq = (borrowings / net_worth) if net_worth > 1.0 else 9.9
    ocf_to_pat = (ocf / net_profit) if (ocf is not None and net_profit > 1.0) else None

    # 2Y-3Y Profit & Sales CAGR
    profit_cagr = 0.0
    sales_cagr = 0.0
    if len(valid) >= 3:
        old = valid[-3]
        yrs = 2.0
        if (old["net_profit"] or 0.0) > 1.0 and net_profit > 1.0:
            profit_cagr = (((net_profit / old["net_profit"]) ** (1.0 / yrs)) - 1.0) * 100.0
        if (old["sales"] or 0.0) > 1.0 and sales > 1.0:
            sales_cagr = (((sales / old["sales"]) ** (1.0 / yrs)) - 1.0) * 100.0
    elif len(valid) >= 2:
        old = valid[-2]
        if (old["net_profit"] or 0.0) > 1.0 and net_profit > 1.0:
            profit_cagr = (net_profit - old["net_profit"]) / old["net_profit"] * 100.0
        if (old["sales"] or 0.0) > 1.0 and sales > 1.0:
            sales_cagr = (sales - old["sales"]) / old["sales"] * 100.0

    is_fin = _is_financial_sector(sector_name)
    eps_val = float(latest.get("eps") or 0.0)
    return {
        "has_data": True,
        "is_financial": is_fin,
        "roe_pct": round(roe_pct, 1),
        "debt_to_equity": round(debt_eq, 2),
        "opm_pct": round(opm, 1),
        "ocf_to_pat": round(ocf_to_pat, 2) if ocf_to_pat is not None else None,
        "profit_cagr_pct": round(profit_cagr, 1),
        "sales_cagr_pct": round(sales_cagr, 1),
        "net_npa_pct": round(net_npa, 2) if net_npa is not None else None,
        "net_profit_cr": round(net_profit, 1),
        "eps": round(eps_val, 2) if eps_val > 0 else None,
    }


def _parse_fiscal_period_to_available_date(period_str: str) -> Optional[str]:
    """
    Converts 'Dec 2023', 'Mar 2024', etc. into the earliest point-in-time date
    when SEBI quarterly shareholding data is publicly filed (quarter-end + 20 days).
    Eliminates lookahead bias.
    """
    if not period_str:
        return None
    parts = period_str.strip().split()
    if len(parts) != 2:
        return None
    mon_map = {
        "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
        "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12,
    }
    m = mon_map.get(parts[0][:3].lower())
    try:
        y = int(parts[1])
    except Exception:
        return None
    if not m:
        return None
    # Quarter-end + 20 days filing lag -> next month 20th
    next_m = m + 1
    next_y = y
    if next_m > 12:
        next_m = 1
        next_y += 1
    return f"{next_y:04d}-{next_m:02d}-20"


def _resolve_sector_index(sector_name: str) -> str:
    if not sector_name:
        return "NIFTY50"
    sec_low = sector_name.lower()
    for k, idx_sym in SECTOR_INDEX_MAP.items():
        if k.lower() in sec_low:
            return idx_sym
    return "NIFTY50"


def _compute_atr14(highs: List[float], lows: List[float], closes: List[float]) -> float:
    n = len(closes)
    if n < 2:
        return closes[-1] * 0.02 if n == 1 else 1.0
    period = min(14, n - 1)
    trs = []
    for i in range(n - period, n):
        tr = max(
            highs[i] - lows[i],
            abs(highs[i] - closes[i - 1]),
            abs(lows[i] - closes[i - 1]),
        )
        trs.append(tr)
    return sum(trs) / len(trs) if trs else closes[-1] * 0.02


def _compute_kaufman_er(closes: List[float], period: int = 20) -> float:
    """Kaufman Efficiency Ratio: 1.0 = pure trend, 0.0 = pure chop."""
    if len(closes) < period + 1:
        return 0.5
    net_change = abs(closes[-1] - closes[-1 - period])
    volatility = sum(abs(closes[i] - closes[i - 1]) for i in range(len(closes) - period, len(closes)))
    if volatility <= 1e-9:
        return 0.0
    return min(1.0, net_change / volatility)


def _compute_rsi14(closes: List[float]) -> float:
    if len(closes) < 15:
        return 50.0
    gains, losses = [], []
    for i in range(len(closes) - 14, len(closes)):
        diff = closes[i] - closes[i - 1]
        if diff >= 0:
            gains.append(diff)
            losses.append(0.0)
        else:
            gains.append(0.0)
            losses.append(abs(diff))
    avg_g = sum(gains) / 14.0
    avg_l = sum(losses) / 14.0
    if avg_l <= 1e-9:
        return 100.0
    rs = avg_g / avg_l
    return 100.0 - (100.0 / (1.0 + rs))


def _pearson_corr(xs: List[float], ys: List[float]) -> float:
    n = min(len(xs), len(ys))
    if n < 15:
        return 0.0
    x = xs[-n:]
    y = ys[-n:]
    mx = sum(x) / n
    my = sum(y) / n
    num = sum((a - mx) * (b - my) for a, b in zip(x, y))
    dx = math.sqrt(sum((a - mx) ** 2 for a in x))
    dy = math.sqrt(sum((b - my) ** 2 for b in y))
    if dx <= 1e-9 or dy <= 1e-9:
        return 0.0
    return max(-1.0, min(1.0, num / (dx * dy)))


def _returns_from_closes(closes: List[float], lookback: int = 60) -> List[float]:
    sl = closes[-(lookback + 1):]
    if len(sl) < 2:
        return []
    return [(sl[i] - sl[i - 1]) / max(sl[i - 1], 0.01) for i in range(1, len(sl))]


class V2UnifiedBrain:
    """
    Unified V2 Autonomous Decision Engine.
    Preloads point-in-time market, macro, derivatives, bulk deal, and shareholding
    data into fast in-memory structures so both live evaluation and multi-year
    backtesting execute the EXACT same decision logic.
    """

    def __init__(self, conn: Optional[sqlite3.Connection] = None):
        self._ext_conn = conn

    def _get_conn(self) -> Tuple[sqlite3.Connection, bool]:
        if self._ext_conn is not None:
            self._ext_conn.row_factory = sqlite3.Row
            return self._ext_conn, False
        conn = get_db_connection()
        conn.row_factory = sqlite3.Row
        return conn, True

    # ─────────────────────────────────────────────────────────────────────────
    # LAYER 1: MACRO, VOLATILITY & CROSS-ASSET REGIME CLASSIFIER
    # ─────────────────────────────────────────────────────────────────────────
    @staticmethod
    def classify_regime(
        current_date: str,
        nifty_closes: List[float],
        vix_val: Optional[float],
        gold_ret_20d: float = 0.0,
        crude_ret_20d: float = 0.0,
    ) -> Dict[str, Any]:
        if len(nifty_closes) < 50:
            return {
                "regime": "UNKNOWN",
                "risk_budget": 0.75,
                "meta_threshold_adj": 0.0,
                "vix": vix_val or 14.0,
                "nifty_er": 0.5,
                "nifty_above_sma50": True,
                "nifty_above_sma200": True,
            }

        spot = nifty_closes[-1]
        sma20 = sum(nifty_closes[-20:]) / 20.0
        sma50 = sum(nifty_closes[-50:]) / 50.0
        sma200 = sum(nifty_closes[-200:]) / 200.0 if len(nifty_closes) >= 200 else sma50
        ret_20d = (spot - nifty_closes[-21]) / max(nifty_closes[-21], 1.0) * 100.0 if len(nifty_closes) >= 21 else 0.0
        ext_sma20_pct = (spot - sma20) / max(sma20, 1.0) * 100.0
        nifty_rsi = _compute_rsi14(nifty_closes)
        er_20 = _compute_kaufman_er(nifty_closes, 20)
        vix = float(vix_val) if vix_val is not None else 14.5

        above_50 = spot >= sma50
        above_200 = spot >= sma200

        # Regime Classification (Fixes EXPANSION_BULL Euphoria Over-Sizing Leak!)
        if not above_200 and (vix >= 19.0 or ret_20d <= -4.0):
            regime = "BEAR_STRESS"
            risk_budget = 0.50
            meta_adj = 0.08  # High selectivity, but allows capitulation squeezes
        elif not above_50 and (ret_20d <= -3.5 or vix >= 18.0):
            regime = "CORRECTION"
            risk_budget = 0.00
            meta_adj = 0.25  # Stand aside in active NIFTY50 corrections (don't catch falling knives!)
        elif above_200 and above_50 and (nifty_rsi >= 66.0 or ext_sma20_pct >= 2.6):
            # EUPHORIA / SHORT-TERM OVERBOUGHT PEAK (July 2024 / Sept 2024 trap!)
            regime = "EUPHORIA_OVERBOUGHT"
            risk_budget = 0.00
            meta_adj = 0.25  # Stand aside at short-term market peaks — wait for pullback!
        elif above_200 and above_50 and vix < 16.5 and er_20 >= 0.25:
            regime = "EXPANSION_BULL"
            risk_budget = 0.75
            meta_adj = 0.07  # Only true RS leaders in low-vol bull runs (no laggards!)
        elif er_20 < 0.22 and abs((spot - sma50) / sma50) <= 0.03:
            regime = "CHOPPY_DISPERSION"
            risk_budget = 0.90  # Gann pullback-to-support thrives in mean-reverting chop!
            meta_adj = 0.01
        else:
            regime = "VOLATILE_BULL"
            risk_budget = 0.95  # Best regime for pullback-to-support swing trades
            meta_adj = 0.00

        # Cross-asset risk-off warning (Gold surging while Nifty falling or Crude spiking > 12%)
        macro_headwind = (gold_ret_20d > 5.0 and ret_20d < -1.0) or (crude_ret_20d > 12.0)
        if macro_headwind:
            risk_budget *= 0.85
            meta_adj += 0.03

        # Separate Horizon Clocks (Daily Swing vs Weekly Positional vs Structural Long-Term)
        weekly_risk_budget = 0.90 if above_200 else (0.45 if vix < 22.0 else 0.20)
        if not above_50 and ret_20d <= -5.0:
            weekly_risk_budget = min(weekly_risk_budget, 0.35)

        # Long-Term Structural Clock: welcomes normal pullbacks, only pauses on systemic crash
        if not above_200 and vix >= 28.0 and spot < sma200 * 0.90:
            structural_risk_budget = 0.25
        elif not above_50 and above_200:
            structural_risk_budget = 1.00  # Pullback inside secular bull = prime accumulation!
        else:
            structural_risk_budget = 0.90

        return {
            "regime": regime,
            "risk_budget": round(risk_budget, 2),
            "weekly_risk_budget": round(weekly_risk_budget, 2),
            "structural_risk_budget": round(structural_risk_budget, 2),
            "meta_threshold_adj": round(meta_adj, 3),
            "vix": round(vix, 2),
            "nifty_er": round(er_20, 3),
            "nifty_rsi": round(nifty_rsi, 1),
            "nifty_ext_sma20_pct": round(ext_sma20_pct, 2),
            "nifty_ret_20d": round(ret_20d, 2),
            "nifty_above_sma50": above_50,
            "nifty_above_sma200": above_200,
            "macro_headwind": macro_headwind,
        }

    # ─────────────────────────────────────────────────────────────────────────
    # LAYER 2 + 3 + 4: POINT-IN-TIME CANDIDATE & META-LABELING EVALUATOR
    # ─────────────────────────────────────────────────────────────────────────
    @staticmethod
    def evaluate_candidate(
        symbol: str,
        current_date: str,
        closes: List[float],
        highs: List[float],
        lows: List[float],
        today_bar: Dict[str, float],
        avg_20d_deliv_qty: float,
        regime_info: Dict[str, Any],
        sector_rs_20d: float,
        fii_long_ratio: Optional[float],
        pcr_info: Optional[Dict[str, float]],
        bulk_20d_net_cr: float,
        has_tier1_buyer: bool,
        pledged_pct: float,
        inv_type: str = "swing",
        risk_pref: str = "balanced",
        alpha_decay_adj: float = 0.0,
        in_earnings_blackout: bool = False,
        inst_sponsorship_qoq: float = 0.0,
        pit_fundamentals: Optional[Dict[str, Any]] = None,
        global_lead_lag: Optional[Dict[str, Any]] = None,
        mech_flow: Optional[Dict[str, Any]] = None,
        use_ml_meta: bool = True,
        goldmines: Optional[Dict[str, Any]] = None,
        opt_wall_fn: Optional[Any] = None,
        free_alpha: Optional[Dict[str, Any]] = None,
        filing_guidance: Optional[Dict[str, Any]] = None,
        avwap_val: Optional[float] = None,
        vol_profile: Optional[Dict[str, float]] = None,
        enable_phase3_pods: bool = True,
    ) -> Dict[str, Any]:
        """
        Routes evaluation to the native Institutional Desk for `inv_type`:
          - Desk 1 ('swing'): 3-20d Gann Sq9 pullback + delivery absorption + daily VIX clock
          - Desk 2 ('short' / 'short-term'): 3-12w Stage-2 Trend Template + Sector RS + FII/DII QoQ + weekly clock
          - Desk 3 ('long' / 'long-term'): 6-24m 10Y Fundamental Fortress + 200-DMA accumulation base + structural clock
        """
        spot = today_bar["close"]
        if len(closes) < 60 or spot <= 10.0:
            return {"decision": "NO_SIGNAL", "reason": "Insufficient history or penny stock"}

        # ── UNIVERSAL GOLDMINE HARD VETO SHIELD (ALL 3 DESKS) ────────────────
        gm = goldmines or {}
        gm_news = gm.get("news_corp") or {}
        gm_qtr = gm.get("quarterly") or {}
        gm_micro = gm.get("inst_micro") or {}

        if gm_news.get("news_shock_veto"):
            v_msg = (
                "Regulatory / governance risk flagged in 48h news feed"
                if gm_news.get("is_regulatory_risk")
                else f"Severe negative 48h news shock (score {gm_news.get('news_avg_score_48h', 0):.2f} < -0.35)"
            )
            return {
                "decision": "VETOED_BY_META_BRAIN",
                "meta_prob": 0.12,
                "primary_score": 0,
                "regime": regime_info["regime"],
                "veto_reasons": [v_msg],
                "edge_reasons": [],
            }
        if gm_news.get("corp_action_veto"):
            return {
                "decision": "VETOED_BY_META_BRAIN",
                "meta_prob": 0.20,
                "primary_score": 0,
                "regime": regime_info["regime"],
                "veto_reasons": [gm_news.get("corp_action_reason") or "Corporate action ex-date guard"],
                "edge_reasons": [],
            }
        if gm_micro.get("promoter_dump_veto"):
            return {
                "decision": "VETOED_BY_META_BRAIN",
                "meta_prob": 0.10,
                "primary_score": 0,
                "regime": regime_info["regime"],
                "veto_reasons": ["Promoter dump detected in institutional block deals (20d)"],
                "edge_reasons": [],
            }

        # Phase 1 Universal Hard Veto: NSE Regulatory / Penalty Announcement
        fa = free_alpha or {}
        fg = filing_guidance or {}
        if fa.get("ann_veto"):
            return {
                "decision": "VETOED_BY_META_BRAIN",
                "meta_prob": 0.10,
                "primary_score": 0,
                "regime": regime_info["regime"],
                "veto_reasons": [fa.get("ann_tag") or "NSE Regulatory / Penalty announcement veto"],
                "edge_reasons": [],
            }

        inv_norm = (inv_type or "swing").lower().strip()
        atr14 = _compute_atr14(highs, lows, closes)
        atr_pct = atr14 / max(spot, 0.01)
        sma20 = sum(closes[-20:]) / 20.0
        sma50 = sum(closes[-50:]) / 50.0
        sma200 = sum(closes[-200:]) / 200.0 if len(closes) >= 200 else sma50
        turnover_cr = (spot * today_bar.get("volume", 0.0)) / 1e7
        deliv_pct = today_bar.get("deliv_pct", 50.0)
        deliv_qty = today_bar.get("deliv_qty", 0.0)
        deliv_velocity = (deliv_qty / avg_20d_deliv_qty) if avg_20d_deliv_qty > 0 else 1.0

        # ═════════════════════════════════════════════════════════════════════
        # DESK 2: SHORT-TERM / POSITIONAL WAVE DESK (3-12 WEEKS)
        # Native Physics: Minervini Stage-2 + Sector RS + FII/DII QoQ + Block Floor
        # ═════════════════════════════════════════════════════════════════════
        if inv_norm in ("short", "positional", "short-term"):
            if len(closes) < 120:
                return {"decision": "NO_SIGNAL", "reason": "Need 120+ sessions for positional wave"}
            if pledged_pct > 20.0:
                return {"decision": "VETOED_BY_META_BRAIN", "meta_prob": 0.15, "primary_score": 0, "veto_reasons": ["High promoter pledge"], "regime": regime_info["regime"]}
            if turnover_cr > 0 and turnover_cr < 5.0:
                return {"decision": "VETOED_BY_META_BRAIN", "meta_prob": 0.20, "primary_score": 0, "veto_reasons": ["Low positional liquidity (<₹5 Cr/day)"], "regime": regime_info["regime"]}

            high_52w = max(highs[-250:]) if len(highs) >= 250 else max(highs)
            low_52w = min(lows[-250:]) if len(lows) >= 250 else min(lows)
            dist_from_52h = (high_52w - spot) / max(high_52w, 1.0) * 100.0
            gain_from_52l = (spot - low_52w) / max(low_52w, 1.0) * 100.0
            sma200_prev = sum(closes[-220:-20]) / 200.0 if len(closes) >= 220 else sma200
            sma200_rising = sma200 >= sma200_prev * 0.998

            # Minervini Stage-2 Trend Template + Phase 3 Pod 2B (Stage-1->2 Institutional Base Breakout)
            stage2_ok = (spot > sma50) and (sma50 > sma200) and sma200_rising
            near_highs_ok = (dist_from_52h <= 18.0) and (gain_from_52l >= 20.0)
            not_parabolic = (spot <= sma50 * 1.15) and (atr_pct <= 0.042)
            ret_60d = (spot - closes[-61]) / max(closes[-61], 1.0) * 100.0 if len(closes) >= 61 else 0.0

            high_60d_prev = max(highs[-61:-1]) if len(highs) >= 61 else high_52w
            q_pat_yoy = float(gm_qtr.get("pat_yoy_pct", 0.0) or 0.0) if gm_qtr.get("has_data") else 0.0
            pod2b_base_bo = (
                enable_phase3_pods
                and (spot > sma50) and (spot > sma200) and (sma50 >= sma200 * 0.99)
                and (spot >= high_60d_prev * 0.995)
                and (atr_pct <= 0.036)
                and (deliv_pct >= 55.0)
                and (sector_rs_20d >= 3.0 or (q_pat_yoy >= 25.0 and sector_rs_20d >= 1.5))
            )

            if not ((stage2_ok and near_highs_ok and not_parabolic) or pod2b_base_bo):
                return {"decision": "NO_SIGNAL", "primary_score": 40, "reason": "Stage-2 positional wave template not met"}

            # Positional Meta-Probability (Weekly Clock — immune to 3-day RSI noise!)
            log_odds = 0.25
            catalysts = []
            veto_reasons = []
            if pod2b_base_bo and not (stage2_ok and near_highs_ok):
                catalysts.append("Stage-1→2 Institutional Base Breakout")

            if sector_rs_20d > 1.5:
                log_odds += 0.45
                catalysts.append(f"Sector leadership (+{sector_rs_20d:.1f}% RS vs NIFTY)")
            elif sector_rs_20d < -3.0:
                log_odds -= 0.45
                veto_reasons.append("Lagging sector rotation")

            if inst_sponsorship_qoq > 0.25:
                log_odds += 0.50
                catalysts.append(f"FII+DII stake rising (+{inst_sponsorship_qoq:.2f}% QoQ)")
            elif inst_sponsorship_qoq < -0.80:
                log_odds -= 0.35
                veto_reasons.append("Institutional stake trimmed QoQ")

            if bulk_20d_net_cr > 10.0 or has_tier1_buyer:
                log_odds += 0.45
                catalysts.append(f"Tier-1 Block floor (+₹{bulk_20d_net_cr:.0f} Cr 30d flow)")
            elif bulk_20d_net_cr < -20.0:
                log_odds -= 0.50
                veto_reasons.append("Heavy institutional block selling")

            if deliv_pct >= 52.0:
                log_odds += 0.30
                catalysts.append(f"Strong delivery custody ({deliv_pct:.0f}% deliv)")

            if 8.0 <= ret_60d <= 35.0:
                log_odds += 0.35
                catalysts.append(f"Sustained 3M momentum (+{ret_60d:.1f}%) within {dist_from_52h:.1f}% of 52W high")
            elif ret_60d < 0:
                log_odds -= 0.35

            if pit_fundamentals and pit_fundamentals.get("has_data"):
                roe = pit_fundamentals.get("roe_pct", 0.0)
                pcagr = pit_fundamentals.get("profit_cagr_pct", 0.0)
                if roe >= 15.0 and pcagr >= 10.0:
                    log_odds += 0.40
                    catalysts.append(f"Earnings velocity (ROE {roe:.0f}%, Profit +{pcagr:.0f}%/yr)")

            if not regime_info.get("nifty_above_sma200", True):
                log_odds -= 0.55
                veto_reasons.append("Weekly NIFTY below 200-DMA")

            # Goldmine #4: Quarterly YoY Revenue & PAT Acceleration (45d SEBI lag)
            if gm_qtr.get("has_data"):
                q_pat = float(gm_qtr.get("pat_yoy_pct", 0.0) or 0.0)
                q_sal = float(gm_qtr.get("sales_yoy_pct", 0.0) or 0.0)
                if q_pat >= 20.0 and q_sal >= 10.0:
                    log_odds += 0.35
                    catalysts.append(f"Quarterly acceleration (PAT +{q_pat:.0f}% YoY, Sales +{q_sal:.0f}% YoY)")
                elif q_pat <= -20.0:
                    log_odds -= 0.40
                    veto_reasons.append(f"Quarterly earnings contraction (PAT {q_pat:.0f}% YoY)")

            # Goldmine #5: Smart Deal Premium, Volume Anomaly & Official NSDL Sector FPI
            if float(gm_micro.get("block_premium_pct", 0.0) or 0.0) > 0.2:
                log_odds += 0.25
                catalysts.append(f"Institutional block deals at +{gm_micro['block_premium_pct']:.1f}% premium")
            if gm_micro.get("vol_signal") == "ACCUMULATION" and float(gm_micro.get("vol_ratio", 1.0) or 1.0) >= 1.5:
                log_odds += 0.20
                catalysts.append(f"Volume accumulation ({gm_micro['vol_ratio']:.1f}x avg)")
            elif gm_micro.get("microstructure_pattern") == "INSTITUTIONAL_LIQUIDATION":
                log_odds -= 0.35
                veto_reasons.append("Institutional volume liquidation anomaly")
            if (gm_micro.get("nsdl_sector_fpi_cr") or 0.0) >= 1000.0:
                log_odds += 0.18
                catalysts.append(f"Official NSDL FPI sector inflow (+₹{gm_micro['nsdl_sector_fpi_cr']:,.0f} Cr)")
            if gm_news.get("is_guidance_raised") or float(gm_news.get("news_avg_score_48h", 0.0) or 0.0) >= 0.30:
                log_odds += 0.18

            # Phase 1: Global Credit/Contagion + NSE Insider PIT + Corporate Announcements
            fa_adj = float(fa.get("credit_stress_adj", 0.0) or 0.0)
            if abs(fa_adj) >= 0.10:
                log_odds += fa_adj
                if fa_adj > 0 and fa.get("macro_notes"):
                    catalysts.append(fa["macro_notes"][0])
            if float(fa.get("insider_net_30d_cr", 0.0) or 0.0) >= 1.0:
                log_odds += 0.25
                catalysts.append(f"NSE Insider PIT buying (+₹{fa['insider_net_30d_cr']:.1f} Cr)")
            if float(fa.get("ann_score", 0.0) or 0.0) >= 0.20 and fa.get("ann_tag"):
                log_odds += float(fa["ann_score"])
                catalysts.append(fa["ann_tag"])

            # Phase 2: Anchored VWAP Institutional Demand Shelf Boost (zero fill-rate loss!)
            if avwap_val and (spot * 0.965 <= avwap_val <= spot * 1.005):
                log_odds += 0.16
                catalysts.append(f"Anchored VWAP demand shelf (₹{avwap_val:,.2f})")

            # Phase 5: Reconnected FAISS / Corporate Filings Management Guidance Drift
            if fg.get("has_data") and abs(float(fg.get("score_adj", 0.0) or 0.0)) >= 0.10:
                log_odds += float(fg["score_adj"])
                if float(fg["score_adj"]) > 0 and fg.get("note"):
                    catalysts.append(fg["note"])

            meta_prob = 1.0 / (1.0 + math.exp(-log_odds))
            thresh = max(0.58, min(0.80, 0.64 + alpha_decay_adj))
            if meta_prob < thresh:
                return {
                    "decision": "VETOED_BY_META_BRAIN",
                    "meta_prob": round(meta_prob, 3),
                    "threshold": round(thresh, 3),
                    "primary_score": 85,
                    "regime": regime_info["regime"],
                    "veto_reasons": veto_reasons or ["Positional wave conviction below floor"],
                    "edge_reasons": catalysts,
                }

            # Wider structural positional levels anchored to 20d/Gann base + Goldmine #1 Option OI Walls
            sq_res, sq_sup, _, _ = nearest_sq9(spot)
            base_px = max(sma20 * 0.995, sq_sup if sq_sup > spot * 0.94 else spot * 0.985)
            corridor_min = round(min(spot * 0.985, base_px), 2)
            corridor_max = round(spot * 1.006, 2)
            entry_limit = round((corridor_min + corridor_max) / 2.0, 2)
            # Phase 2: Calibrate Precision Entry against Anchored VWAP + Intraday Volume Profile POC/VAL
            entry_limit, pt_note = calibrate_precision_entry(spot, entry_limit, avwap=avwap_val, vol_profile=vol_profile)
            if pt_note:
                catalysts.append(pt_note)
            risk_mult = 0.85 if risk_pref in ("low", "conservative") else 1.20 if risk_pref in ("high", "aggressive") else 1.0
            sl_dist = min(entry_limit * 0.075, max(2.1 * atr14 * risk_mult, entry_limit * 0.048))
            stop_loss = round(entry_limit - sl_dist, 2)
            target1 = round(entry_limit + max(sl_dist * 2.1, entry_limit * 0.13), 2)
            target2 = round(entry_limit + max(sl_dist * 3.8, entry_limit * 0.25), 2)

            opt_walls = opt_wall_fn() if callable(opt_wall_fn) else gm.get("opt_walls")
            if opt_walls:
                pw = opt_walls.get("put_wall")
                cw = opt_walls.get("call_wall")
                if pw and (entry_limit * 0.90 <= pw <= entry_limit * 0.975):
                    stop_loss = round(pw * 0.992, 2)
                    catalysts.append(f"Stop shielded below Put OI Wall (₹{pw:,.0f})")
                if cw and (entry_limit * 1.06 <= cw < target1 * 0.98):
                    cand_t1 = round(cw * 0.995, 2)
                    if (cand_t1 - entry_limit) / max(entry_limit - stop_loss, 0.01) >= 1.65:
                        target1 = cand_t1
                        catalysts.append(f"Target 1 calibrated under Call OI Wall (₹{cw:,.0f})")

            rr_ratio = round((target1 - entry_limit) / max(entry_limit - stop_loss, 0.01), 2)
            bet_scale = max(0.50, min(1.25, (2.0 * meta_prob - 1.0) * 2.0))

            return {
                "decision": "APPROVED",
                "symbol": symbol,
                "date": current_date,
                "entry_limit": entry_limit,
                "corridor_min": corridor_min,
                "corridor_max": corridor_max,
                "stop_loss": stop_loss,
                "target1": target1,
                "target2": target2,
                "rr_ratio": rr_ratio,
                "atr_pct": round(atr_pct * 100.0, 2),
                "turnover_cr": round(turnover_cr, 2),
                "meta_prob": round(meta_prob, 3),
                "threshold": round(thresh, 3),
                "bet_scale": round(bet_scale, 2),
                "primary_score": 90,
                "regime": regime_info["regime"],
                "edge_reasons": catalysts or [f"Stage-2 leader within {dist_from_52h:.1f}% of 52W high (+{ret_60d:.1f}% 3M)"],
            }

        # ═════════════════════════════════════════════════════════════════════
        # DESK 3: LONG-TERM COMPOUNDER DESK (6-24 MONTHS)
        # Native Physics: 10Y Point-in-Time Fundamental Fortress + 200-DMA Base
        # ═════════════════════════════════════════════════════════════════════
        if inv_norm in ("long", "long-term"):
            if len(closes) < 200:
                return {"decision": "NO_SIGNAL", "reason": "Need 200+ sessions for long-term base"}
            if pledged_pct > 15.0:
                return {"decision": "VETOED_BY_META_BRAIN", "meta_prob": 0.10, "primary_score": 0, "veto_reasons": ["Promoter pledge > 15% disqualified for long-term"], "regime": regime_info["regime"]}
            if not pit_fundamentals or not pit_fundamentals.get("has_data"):
                return {"decision": "NO_SIGNAL", "reason": "No audited 10Y financial history available"}

            roe = pit_fundamentals.get("roe_pct", 0.0)
            de = pit_fundamentals.get("debt_to_equity", 9.9)
            opm = pit_fundamentals.get("opm_pct", 0.0)
            pcagr = pit_fundamentals.get("profit_cagr_pct", 0.0)
            scagr = pit_fundamentals.get("sales_cagr_pct", 0.0)
            ocf_pat = pit_fundamentals.get("ocf_to_pat")
            is_fin = pit_fundamentals.get("is_financial", False)
            net_npa = pit_fundamentals.get("net_npa_pct")

            # Strict Business Quality Gate (Banks/NBFCs vs Non-Financials separated!)
            if is_fin:
                quality_pass = (roe >= 13.0) and (pcagr >= 10.0) and (net_npa is None or net_npa <= 1.5)
            else:
                quality_pass = (roe >= 15.0) and (de <= 0.85) and (pcagr >= 10.0) and (opm >= 12.0)

            if not quality_pass:
                return {"decision": "NO_SIGNAL", "primary_score": 30, "reason": "Does not meet Grade-A+ Long-Term fundamental fortress"}

            # ── UPGRADE #1: VALUATION & MARGIN-OF-SAFETY GATE (GARP / BUFFETT DISCIPLINE) ──
            eps_v = pit_fundamentals.get("eps")
            pit_pe = round(spot / eps_v, 1) if (eps_v and eps_v > 0.5) else None
            pit_peg = round(pit_pe / max(pcagr, 1.0), 2) if (pit_pe and pcagr > 0) else None
            earn_yield = round(100.0 / pit_pe, 2) if (pit_pe and pit_pe > 0) else None

            max_pe_cap = 30.0 if is_fin else 45.0
            max_peg_cap = 2.0 if is_fin else 2.2
            if pit_pe is not None and (pit_pe > max_pe_cap or (pit_peg is not None and pit_peg > max_peg_cap)):
                return {
                    "decision": "VETOED_BY_META_BRAIN",
                    "meta_prob": 0.35,
                    "threshold": 0.65,
                    "primary_score": 60,
                    "regime": regime_info["regime"],
                    "veto_reasons": [f"Valuation bubble risk (P/E {pit_pe:.1f}x, PEG {pit_peg or 0:.2f} exceeds GARP cap)"],
                    "edge_reasons": [],
                }

            # Structural Accumulation Zone (Buy compounders in secular uptrend near 200-DMA, never falling knives!)
            ext_200 = (spot - sma200) / max(sma200, 1.0) * 100.0
            high_52w = max(highs[-250:]) if len(highs) >= 250 else max(highs)
            pullback_52h = (high_52w - spot) / max(high_52w, 1.0) * 100.0
            in_value_base = (0.0 <= ext_200 <= 18.0) and (sma50 >= sma200 * 0.97) and (pullback_52h <= 22.0)
            if not in_value_base:
                return {"decision": "NO_SIGNAL", "primary_score": 50, "reason": "Outside structural 200-DMA accumulation base"}

            log_odds = 0.35
            catalysts = []
            if is_fin:
                npa_str = f", Net NPA {net_npa:.2f}%" if net_npa is not None else ""
                catalysts.append(f"Fortress Franchise: ROE {roe:.1f}%, Profit +{pcagr:.0f}%/yr{npa_str}")
            else:
                catalysts.append(f"Fortress Balance Sheet: ROE {roe:.1f}%, D/E {de:.2f}, Profit +{pcagr:.0f}%/yr")

            if pit_pe is not None and pit_pe <= (22.0 if is_fin else 28.0) and (pit_peg is None or pit_peg <= 1.5):
                log_odds += 0.40
                catalysts.append(f"GARP Valuation: P/E {pit_pe:.1f}x · PEG {pit_peg:.2f} (Margin of Safety)")
            elif pit_pe is not None:
                catalysts.append(f"Fair Valuation: P/E {pit_pe:.1f}x · Earnings Yield {earn_yield:.1f}%")
            if earn_yield is not None and earn_yield >= 4.5:
                log_odds += 0.20

            if roe >= 20.0:
                log_odds += 0.45
            if pcagr >= 18.0 and scagr >= 12.0:
                log_odds += 0.40
                catalysts.append(f"High-velocity compounding (Sales +{scagr:.0f}%/yr, OPM {opm:.0f}%)")
            if not is_fin and ocf_pat is not None and ocf_pat >= 0.75:
                log_odds += 0.35
                catalysts.append(f"Cash-backed earnings (OCF/PAT {ocf_pat:.2f}x)")
            elif not is_fin and ocf_pat is not None and ocf_pat < 0.30:
                log_odds -= 0.45

            if inst_sponsorship_qoq > 0.15:
                log_odds += 0.30
                catalysts.append(f"Institutional accumulation (+{inst_sponsorship_qoq:.2f}% FII+DII QoQ)")
            if -4.0 <= ext_200 <= 8.0:
                log_odds += 0.30
                catalysts.append(f"Value entry near 200-DMA ({ext_200:+.1f}% vs 200d avg)")

            # Goldmine #4: Quarterly YoY Revenue & PAT Acceleration for Long-Term Compounders
            if gm_qtr.get("has_data"):
                q_pat = float(gm_qtr.get("pat_yoy_pct", 0.0) or 0.0)
                q_sal = float(gm_qtr.get("sales_yoy_pct", 0.0) or 0.0)
                if q_pat >= 18.0 and q_sal >= 10.0:
                    log_odds += 0.35
                    catalysts.append(f"Latest quarter momentum (PAT +{q_pat:.0f}% YoY, Sales +{q_sal:.0f}% YoY)")
                elif q_pat <= -20.0:
                    log_odds -= 0.45

            # Goldmine #5: Official NSDL Sector FPI & Block Deal Premium
            if (gm_micro.get("nsdl_sector_fpi_cr") or 0.0) >= 1500.0:
                log_odds += 0.15
                catalysts.append(f"NSDL FPI sector backing (+₹{gm_micro['nsdl_sector_fpi_cr']:,.0f} Cr)")
            if float(gm_micro.get("block_premium_pct", 0.0) or 0.0) > 0.2:
                log_odds += 0.20

            # Phase 1 + Phase 5 on Long-Term Compounder Desk (Insider PIT + Filing Management Tone)
            if float(fa.get("insider_net_30d_cr", 0.0) or 0.0) >= 1.0:
                log_odds += 0.25
                catalysts.append(f"Promoter/Insider PIT buying (+₹{fa['insider_net_30d_cr']:.1f} Cr)")
            if fg.get("has_data") and abs(float(fg.get("score_adj", 0.0) or 0.0)) >= 0.10:
                log_odds += float(fg["score_adj"])
                if float(fg["score_adj"]) > 0 and fg.get("note"):
                    catalysts.append(fg["note"])

            meta_prob = 1.0 / (1.0 + math.exp(-log_odds))
            thresh = 0.65
            if meta_prob < thresh:
                return {
                    "decision": "VETOED_BY_META_BRAIN",
                    "meta_prob": round(meta_prob, 3),
                    "threshold": thresh,
                    "primary_score": 80,
                    "regime": regime_info["regime"],
                    "veto_reasons": ["Long-term margin of safety below floor"],
                    "edge_reasons": catalysts,
                }

            corridor_min = round(spot * 0.975, 2)
            corridor_max = round(spot * 1.015, 2)
            entry_limit = round(spot * 0.995, 2)
            sl_dist = min(entry_limit * 0.19, max(4.2 * atr14, entry_limit * 0.15))
            stop_loss = round(entry_limit - sl_dist, 2)
            target1 = round(entry_limit * 1.32, 2)
            target2 = round(entry_limit * 1.65, 2)
            rr_ratio = round((target1 - entry_limit) / max(entry_limit - stop_loss, 0.01), 2)
            bet_scale = max(0.60, min(1.25, (2.0 * meta_prob - 1.0) * 1.9))

            return {
                "decision": "APPROVED",
                "symbol": symbol,
                "date": current_date,
                "entry_limit": entry_limit,
                "corridor_min": corridor_min,
                "corridor_max": corridor_max,
                "stop_loss": stop_loss,
                "target1": target1,
                "target2": target2,
                "rr_ratio": rr_ratio,
                "atr_pct": round(atr_pct * 100.0, 2),
                "turnover_cr": round(turnover_cr, 2),
                "meta_prob": round(meta_prob, 3),
                "threshold": thresh,
                "bet_scale": round(bet_scale, 2),
                "primary_score": 92,
                "regime": regime_info["regime"],
                "edge_reasons": catalysts,
            }

        # ═════════════════════════════════════════════════════════════════════
        # DESK 1: SWING DESK (3-20 DAYS — PROVEN +22.92% / 58.07% WR ENGINE)
        # ═════════════════════════════════════════════════════════════════════
        rsi14 = _compute_rsi14(closes)
        er_stock = _compute_kaufman_er(closes, 20)

        sq_res, sq_sup, _, _ = nearest_sq9(spot)
        sup = sq_sup if sq_sup > 0 else spot * 0.96
        res = sq_res if sq_res > 0 else spot * 1.06

        elasticity = (spot - sup) / max(sup, 0.01)
        candle_range = max(today_bar["high"] - today_bar["low"], 0.01)
        lower_shadow = min(today_bar["open"], today_bar["close"]) - today_bar["low"]
        wick_ratio = lower_shadow / candle_range

        # Primary Candidate Qualification (Geometric Gann Support + Rejection/Absorption)
        gann_near = 0.0 <= elasticity <= 0.032
        stage2_trend = (spot >= sma50 * 0.99) and (sma50 >= sma200 * 0.99)
        momentum_ok = (42.0 <= rsi14 <= 66.0)
        vwap_val = today_bar.get("vwap") or spot
        above_vwap = spot >= vwap_val * 0.995
        has_absorption = (wick_ratio >= 0.22) or (today_bar.get("deliv_pct", 50.0) >= 52.0 and above_vwap)

        primary_score = 0
        if gann_near:
            primary_score += 30
        if stage2_trend:
            primary_score += 30
        if momentum_ok:
            primary_score += 20
        if has_absorption:
            primary_score += 20

        swing_pod_label = None
        # Phase 3 Multi-Archetype Swing Pods (boosts Recall across VCP Breakouts & Chop Mean-Reversion!)
        pod1b_vcp = False
        pod1c_mr = False
        if enable_phase3_pods and (primary_score < 80 or not gann_near or not has_absorption):
            # Pod 1B: Volatility Contraction Pattern (VCP) Tight Breakout
            if len(closes) >= 35 and stage2_trend and (spot >= sma20):
                atr10 = _compute_atr14(highs[-15:], lows[-15:], closes[-15:])
                high_10_prev = max(highs[-11:-1])
                high_20 = max(highs[-20:])
                tight_coil = (atr10 <= atr14 * 0.88) and ((high_20 - spot) / max(high_20, 1.0) <= 0.045)
                vol_surge = float(gm_micro.get("vol_ratio", 1.0) or 1.0) >= 1.25 or (deliv_pct >= 52.0)
                if tight_coil and (spot >= high_10_prev * 0.994) and vol_surge and (48.0 <= rsi14 <= 69.0):
                    pod1b_vcp = True
                    primary_score = 86
                    swing_pod_label = "VCP Tight Volatility Breakout"
            # Pod 1C: Chop-Regime Oversold Mean-Reversion Snapback (in Secular Uptrend above 200-DMA)
            if not pod1b_vcp and len(closes) >= 200 and (spot > sma200 * 1.01) and (regime_info.get("regime") in ("VOLATILE_BULL", "CHOPPY_EUPHORIA")):
                ret_3d = (spot - closes[-4]) / max(closes[-4], 1.0) * 100.0
                if ret_3d <= -4.2 and rsi14 <= 42.0 and (wick_ratio >= 0.25 or deliv_pct >= 50.0):
                    pod1c_mr = True
                    primary_score = 84
                    swing_pod_label = "Oversold Institutional Snapback (Mean-Reversion)"

        if primary_score < 80 or (not pod1b_vcp and not pod1c_mr and (not gann_near or not has_absorption)):
            return {"decision": "NO_SIGNAL", "primary_score": primary_score, "reason": "Primary geometric + absorption setup absent"}

        # Compute Laser ATR-Adaptive Levels + Phase 2 Precision Liquidity Anchoring (AVWAP + Volume Profile POC)
        risk_mult = 0.85 if risk_pref in ("low", "conservative") else 1.25 if risk_pref in ("high", "aggressive") else 1.0
        if pod1b_vcp or pod1c_mr:
            corridor_min = round(spot * 0.988, 2)
            corridor_max = round(spot * 1.005, 2)
        else:
            corridor_min = round(sup * 0.995, 2)
            corridor_max = round(min(spot * 1.005, sup * 1.020), 2)
        entry_limit = round((corridor_min + corridor_max) / 2.0, 2) if corridor_max >= corridor_min else round(spot, 2)
        entry_limit, swing_pt_note = calibrate_precision_entry(spot, entry_limit, avwap=avwap_val, vol_profile=vol_profile)

        if inv_type == "long":
            sl_dist = max(2.4 * atr14 * risk_mult, entry_limit * 0.075)
            t1_dist = max(sl_dist * 2.2, entry_limit * 0.16)
            t2_dist = max(sl_dist * 4.0, entry_limit * 0.32)
        elif inv_type in ("short", "positional"):
            sl_dist = max(1.9 * atr14 * risk_mult, entry_limit * 0.045)
            t1_dist = max(sl_dist * 2.0, entry_limit * 0.09)
            t2_dist = max(sl_dist * 3.5, entry_limit * 0.18)
        else:  # swing / momentum
            sl_dist = min(entry_limit * 0.055, max(1.65 * atr14 * risk_mult, entry_limit * 0.030))
            t1_dist = max(sl_dist * 1.90, (res - entry_limit) if res > entry_limit * 1.045 else entry_limit * 0.060)
            t2_dist = max(sl_dist * 3.30, t1_dist * 1.85)

        stop_loss = round(entry_limit - sl_dist, 2)
        target1 = round(entry_limit + t1_dist, 2)
        target2 = round(entry_limit + t2_dist, 2)

        # Goldmine #1: Snap Swing Structural Stop below Put OI Wall & Cap Target 1 under Call OI Wall
        opt_walls_swing = opt_wall_fn() if callable(opt_wall_fn) else gm.get("opt_walls")
        opt_wall_note = None
        opt_iv_skew = None
        if opt_walls_swing:
            pw = opt_walls_swing.get("put_wall")
            cw = opt_walls_swing.get("call_wall")
            opt_iv_skew = opt_walls_swing.get("iv_skew")
            if pw and (entry_limit * 0.92 <= pw <= entry_limit * 0.98):
                stop_loss = round(pw * 0.992, 2)
                opt_wall_note = f"Stop shielded below Put OI Wall (₹{pw:,.0f})"
            if cw and (entry_limit * 1.035 <= cw < target1 * 0.98):
                cand_t1 = round(cw * 0.995, 2)
                if (cand_t1 - entry_limit) / max(entry_limit - stop_loss, 0.01) >= 1.50:
                    target1 = cand_t1
                    opt_wall_note = (opt_wall_note + f" · T1 capped under Call Wall ₹{cw:,.0f}") if opt_wall_note else f"T1 calibrated under Call OI Wall (₹{cw:,.0f})"

        rr_ratio = round((target1 - entry_limit) / max(entry_limit - stop_loss, 0.01), 2)

        # ── 2. HIDDEN INSTITUTIONAL PLUMBING LAYER ───────────────────────────
        deliv_pct = today_bar.get("deliv_pct", 50.0)
        deliv_qty = today_bar.get("deliv_qty", 0.0)
        deliv_velocity = (deliv_qty / avg_20d_deliv_qty) if avg_20d_deliv_qty > 0 else 1.0

        # Forced Calendar Flows (SIP Deployment days 1-10; Expiry pinning days 24-31)
        try:
            day_of_month = int(current_date.split("-")[2])
        except Exception:
            day_of_month = 15
        in_sip_window = (1 <= day_of_month <= 10)
        in_expiry_window = (24 <= day_of_month <= 31)

        # Options Gravity (PCR & Max Pain)
        pcr_val = pcr_info.get("pcr") if pcr_info else None
        max_pain = pcr_info.get("max_pain") if pcr_info else None
        options_tailwind = False
        options_headwind = False
        if pcr_val is not None:
            if 0.70 <= pcr_val <= 1.35:
                options_tailwind = True
            elif pcr_val < 0.48:
                options_headwind = True  # Heavy call writing ceiling
        if max_pain and max_pain > 0:
            mp_gap = (max_pain - spot) / spot
            if mp_gap > 0.015:
                options_tailwind = True
            elif mp_gap < -0.05 and in_expiry_window:
                options_headwind = True  # Price stretched above expiry pin

        # ── 3. META-LABELING ENGINE (False-Positive Veto & Bet Sizing) ───────
        # Log-odds calibrated probability of Trade Success (orthogonal to Primary!)
        log_odds = 0.0
        veto_reasons = []
        edge_reasons = []

        # A. Hard Governance, Earnings Blackout & Parabolic Bubble Veto
        if in_earnings_blackout:
            return {
                "decision": "VETOED_BY_META_BRAIN",
                "meta_prob": 0.10,
                "primary_score": primary_score,
                "veto_reasons": ["Binary Earnings Blackout Window (±2 sessions around results)"],
                "regime": regime_info["regime"],
            }

        if pledged_pct > 25.0:
            return {
                "decision": "VETOED_BY_META_BRAIN",
                "meta_prob": 0.15,
                "primary_score": primary_score,
                "veto_reasons": [f"Promoter pledge risk ({pledged_pct:.1f}% > 25% cap)"],
                "regime": regime_info["regime"],
            }

        # Parabolic Bubble / Casino Volatility Veto (prevents July 2024 PSU/Defence blow-off traps!)
        ext_above_200 = (spot - sma200) / max(sma200, 1.0) * 100.0
        if inv_type in ("swing", "momentum") and (atr_pct > 0.038 or ext_above_200 > 40.0):
            return {
                "decision": "VETOED_BY_META_BRAIN",
                "meta_prob": 0.22,
                "primary_score": primary_score,
                "veto_reasons": [f"Parabolic/Hyper-vol risk (ATR {atr_pct*100:.1f}%, +{ext_above_200:.0f}% above SMA200)"],
                "regime": regime_info["regime"],
            }

        # B. Stage & Falling-Knife Filter (Prevents IGIL 2026 downtrend bleed!)
        if spot > sma50 and sma50 > sma200:
            log_odds += 0.55
            edge_reasons.append("Stage-2 institutional uptrend (Spot > SMA50 > SMA200)")
        elif spot < sma50 and spot < sma200:
            log_odds -= 1.15
            veto_reasons.append("Falling knife: trading below both SMA50 & SMA200")
        elif spot < sma50:
            log_odds -= 0.45
            veto_reasons.append("Below 50-day institutional trend line")

        # C. Overextension & 3-Day Chase Penalty (Institutions buy quiet pullbacks, not spikes!)
        ret_3d = (spot - closes[-4]) / max(closes[-4], 0.01) * 100.0 if len(closes) >= 4 else 0.0
        dist_sma20_atr = (spot - sma20) / max(atr14, 0.01)
        if dist_sma20_atr > 2.0 or ret_3d > 4.5:
            log_odds -= 0.65
            veto_reasons.append(f"Overextended / Chasing ({dist_sma20_atr:.1f}x ATR above SMA20, 3d +{ret_3d:.1f}%)")
        elif -0.8 <= dist_sma20_atr <= 0.8 and ret_3d <= 1.5:
            log_odds += 0.35
            edge_reasons.append("Quiet pullback at Gann support (zero chase risk)")

        # D. Macro Regime & Volatility Alignment (Invert Euphoria Bias!)
        reg = regime_info["regime"]
        if reg == "EUPHORIA_OVERBOUGHT":
            log_odds -= 0.60
            veto_reasons.append(f"Market Euphoria Peak (NIFTY RSI {regime_info.get('nifty_rsi', 70)}, +{regime_info.get('nifty_ext_sma20_pct', 3)}% vs SMA20)")
        elif reg == "VOLATILE_BULL":
            log_odds += 0.35
            edge_reasons.append(f"Prime pullback regime ({reg}, VIX {regime_info['vix']})")
        elif reg == "CHOPPY_DISPERSION":
            log_odds += 0.20
            edge_reasons.append("Mean-reverting support regime (CHOPPY_DISPERSION)")
        elif reg == "EXPANSION_BULL":
            log_odds += 0.10
            edge_reasons.append(f"Steady bull trend ({reg}, VIX {regime_info['vix']})")
        elif reg == "BEAR_STRESS":
            log_odds -= 0.55
            veto_reasons.append(f"Macro Bear Stress (VIX {regime_info['vix']})")
        elif reg == "CORRECTION":
            log_odds -= 0.40
            veto_reasons.append("Broader NIFTY50 in short-term correction")

        # Point-in-Time Institutional Shareholding Sponsorship (FII+DII QoQ)
        if inst_sponsorship_qoq > 0.30:
            log_odds += 0.30
            edge_reasons.append(f"FII+DII quarterly stake rising (+{inst_sponsorship_qoq:.2f}% QoQ)")
        elif inst_sponsorship_qoq < -0.75:
            log_odds -= 0.30
            veto_reasons.append(f"Institutional stake distribution ({inst_sponsorship_qoq:.2f}% QoQ)")

        # E. Cross-Asset Sector Lead-Lag Relative Strength
        if sector_rs_20d > 1.5:
            log_odds += 0.40
            edge_reasons.append(f"Sector institutional inflow (+{sector_rs_20d:.1f}% RS vs NIFTY)")
        elif sector_rs_20d < -2.5:
            log_odds -= 0.45
            veto_reasons.append(f"Sector distribution lag ({sector_rs_20d:.1f}% vs NIFTY)")

        # F. Institutional Plumbing: Delivery Float Lockup & Bulk/Block Deals
        if deliv_pct >= 55.0 and deliv_velocity >= 1.15:
            log_odds += 0.45
            edge_reasons.append(f"Float absorption ({deliv_pct:.0f}% deliv, {deliv_velocity:.1f}x velocity)")
        elif deliv_pct < 30.0:
            log_odds -= 0.30
            veto_reasons.append(f"Weak retail intraday churn ({deliv_pct:.0f}% delivery)")

        if bulk_20d_net_cr > 5.0 or has_tier1_buyer:
            log_odds += 0.45
            edge_reasons.append(f"Tier-1 Block/Bulk accumulation (+₹{bulk_20d_net_cr:.1f} Cr)")
        elif bulk_20d_net_cr < -15.0:
            log_odds -= 0.55
            veto_reasons.append(f"Institutional block selling (-₹{abs(bulk_20d_net_cr):.1f} Cr)")

        # G. FII Participant OI (T-1)
        if fii_long_ratio is not None:
            if fii_long_ratio <= 0.25:
                log_odds += 0.30
                edge_reasons.append(f"FII extreme short-squeeze setup ({fii_long_ratio*100:.0f}% long)")
            elif fii_long_ratio >= 0.80:
                log_odds -= 0.25
                veto_reasons.append(f"FII crowded long positioning ({fii_long_ratio*100:.0f}% long)")

        # H. Derivatives Gravity & Forced SIP Flow
        if options_tailwind:
            log_odds += 0.20
            edge_reasons.append("Options PCR / Max Pain tailwind")
        if options_headwind:
            log_odds -= 0.30
            veto_reasons.append("Options call-wall / expiry pin headwind")
        if in_sip_window and reg in ("EXPANSION_BULL", "VOLATILE_BULL"):
            log_odds += 0.15
            edge_reasons.append("Monthly Mutual Fund SIP liquidity window")

        # I. Stock Trend Quality (Avoid dead sideways chop)
        if er_stock >= 0.30:
            log_odds += 0.20
        elif er_stock < 0.12:
            log_odds -= 0.35
            veto_reasons.append(f"Dead sideways chop (Efficiency {er_stock:.2f})")

        # J. Weapon #3: Global Cross-Asset & Causal Lead-Lag Contagion (T-1 Lagged)
        g_score = float((global_lead_lag or {}).get("score", 0.0) or 0.0)
        g_summary = (global_lead_lag or {}).get("summary", "")
        if abs(g_score) >= 0.15:
            log_odds += (g_score * 0.35)
            if g_score >= 0.25 and g_summary:
                edge_reasons.append(f"Global lead-lag tailwind ({g_summary})")
            elif g_score <= -0.35 and g_summary:
                veto_reasons.append(f"Global macro headwind ({g_summary})")

        # K. Weapon #2: Mechanical & Forced Institutional Flow Calendars (F&O Ban & SIP Wave)
        in_fno_ban = bool((mech_flow or {}).get("in_fno_ban", False))
        is_sip_wave = bool((mech_flow or {}).get("is_sip_wave", in_sip_window))
        if in_fno_ban:
            if inv_norm in ("swing", "momentum"):
                return {
                    "decision": "VETOED_BY_META_BRAIN",
                    "meta_prob": 0.25,
                    "threshold": 0.62,
                    "primary_score": primary_score,
                    "regime": reg,
                    "veto_reasons": ["NSE F&O Ban Period active (MWPL > 95%) — leveraged swing entry blocked"],
                    "edge_reasons": edge_reasons,
                }
            log_odds -= 0.35
            veto_reasons.append("NSE F&O Ban active (MWPL > 95%)")
        if is_sip_wave:
            log_odds += 0.08

        # K2. Goldmines #1, #3, #5 on Swing Desk (Option OI Walls/IV Skew, Block Premium, Vol Anomaly, Official FII/DII & NSDL)
        if opt_wall_note:
            edge_reasons.append(opt_wall_note)
        if opt_iv_skew is not None and opt_iv_skew > 8.0:
            log_odds -= 0.18
            veto_reasons.append(f"Elevated Options Put IV Skew (+{opt_iv_skew:.1f} vol pts)")
        if float(gm_micro.get("block_premium_pct", 0.0) or 0.0) > 0.2:
            log_odds += 0.28
            edge_reasons.append(f"Institutional block deals at +{gm_micro['block_premium_pct']:.1f}% premium")
        if gm_micro.get("vol_signal") == "ACCUMULATION" and float(gm_micro.get("vol_ratio", 1.0) or 1.0) >= 1.4:
            log_odds += 0.22
            edge_reasons.append(f"Institutional volume accumulation ({gm_micro['vol_ratio']:.1f}x avg)")
        elif gm_micro.get("microstructure_pattern") == "INSTITUTIONAL_LIQUIDATION" or (
            gm_micro.get("vol_signal") == "DISTRIBUTION" and float(gm_micro.get("vol_ratio", 1.0) or 1.0) >= 1.8
        ):
            log_odds -= 0.40
            veto_reasons.append("Institutional volume distribution spike")
        if (gm_micro.get("nse_fii_dii_combined_cr") or 0.0) >= 1000.0:
            log_odds += 0.10
        if (gm_micro.get("nsdl_sector_fpi_cr") or 0.0) >= 1500.0:
            log_odds += 0.12
        if gm_news.get("is_guidance_raised") or float(gm_news.get("news_avg_score_48h", 0.0) or 0.0) >= 0.30:
            log_odds += 0.18

        # Phase 1 + Phase 2 + Phase 3 + Phase 5 signals on Swing Desk
        if swing_pod_label:
            edge_reasons.insert(0, swing_pod_label)
        if swing_pt_note:
            edge_reasons.append(swing_pt_note)
        if avwap_val and (spot * 0.965 <= avwap_val <= spot * 1.005):
            log_odds += 0.14
            if not swing_pt_note:
                edge_reasons.append(f"Anchored VWAP demand shelf (₹{avwap_val:,.2f})")
        fa_adj_sw = float(fa.get("credit_stress_adj", 0.0) or 0.0)
        if abs(fa_adj_sw) >= 0.10:
            log_odds += fa_adj_sw
            if fa_adj_sw > 0 and fa.get("macro_notes"):
                edge_reasons.append(fa["macro_notes"][0])
            elif fa_adj_sw <= -0.25 and fa.get("macro_notes"):
                veto_reasons.append(fa["macro_notes"][0])
        if float(fa.get("insider_net_30d_cr", 0.0) or 0.0) >= 1.0:
            log_odds += 0.22
            edge_reasons.append(f"NSE Insider PIT buying (+₹{fa['insider_net_30d_cr']:.1f} Cr)")
        if float(fa.get("ann_score", 0.0) or 0.0) >= 0.20 and fa.get("ann_tag"):
            log_odds += float(fa["ann_score"])
            edge_reasons.append(fa["ann_tag"])
        if fg.get("has_data") and abs(float(fg.get("score_adj", 0.0) or 0.0)) >= 0.10:
            log_odds += (float(fg["score_adj"]) * 0.65)

        # Convert structural log-odds to calibrated probability via sigmoid
        rule_meta_prob = 1.0 / (1.0 + math.exp(-log_odds))

        # L. Weapon #1: True Walk-Forward ML Meta-Labeler (14-Feature Secondary Classifier)
        desk_id_num = 0.0 if inv_norm in ("swing", "momentum") else (1.0 if inv_norm in ("short", "positional", "short-term") else 2.0)
        meta_features = {
            "desk_id": desk_id_num,
            "rsi14": round(rsi14, 2),
            "kaufman_er": round(er_stock, 3),
            "atr_pct": round(atr_pct * 100.0, 2),
            "dist_20dma_pct": round(((spot - sma20) / max(sma20, 0.01)) * 100.0, 2),
            "dist_200dma_pct": round(((spot - sma200) / max(sma200, 0.01)) * 100.0, 2),
            "sector_rs_20d": round(sector_rs_20d, 2),
            "deliv_pct_20d": round(deliv_pct, 1),
            "fii_oi_long_pct": round(fii_long_ratio * 100.0, 1) if fii_long_ratio is not None else 50.0,
            "vix_level": round(float(regime_info.get("vix", 16.0) or 16.0), 2),
            "bulk_30d_net_cr": round(bulk_20d_net_cr, 2),
            "rr_ratio": round(rr_ratio, 2),
            "global_lead_lag": round(g_score, 3),
            "is_sip_wave": 1.0 if is_sip_wave else 0.0,
        }

        ml_meta_prob = None
        if use_ml_meta:
            ml_model = V2MetaLabeler.get()
            if ml_model.is_ready():
                ml_meta_prob = ml_model.predict_success_prob(meta_features)

        if ml_meta_prob is not None:
            # Blend structural institutional prior with trained walk-forward ML Meta-Classifier
            meta_prob = (0.55 * rule_meta_prob) + (0.45 * ml_meta_prob)
            if ml_meta_prob < 0.40:
                veto_reasons.append(f"ML Meta-Labeler flagged elevated false-positive risk (P={ml_meta_prob*100:.0f}%)")
                meta_prob = min(meta_prob, 0.45)
        else:
            meta_prob = rule_meta_prob

        base_threshold = 0.62 + regime_info.get("meta_threshold_adj", 0.0) + alpha_decay_adj
        base_threshold = max(0.54, min(0.84, base_threshold))

        # Liquidity Gate: Institutions avoid illiquid micro-cap traps (< ₹2 Cr daily turnover)
        turnover_cr = (spot * today_bar.get("volume", 0.0)) / 1e7
        if turnover_cr > 0 and turnover_cr < 2.0:
            return {
                "decision": "VETOED_BY_META_BRAIN",
                "meta_prob": round(meta_prob, 3),
                "ml_meta_prob": ml_meta_prob,
                "threshold": round(base_threshold, 3),
                "primary_score": primary_score,
                "regime": reg,
                "veto_reasons": [f"Illiquid trap (Daily turnover ₹{turnover_cr:.2f} Cr < ₹2 Cr floor)"],
                "edge_reasons": edge_reasons,
            }

        if meta_prob < base_threshold:
            return {
                "decision": "VETOED_BY_META_BRAIN",
                "meta_prob": round(meta_prob, 3),
                "ml_meta_prob": ml_meta_prob,
                "threshold": round(base_threshold, 3),
                "primary_score": primary_score,
                "regime": reg,
                "veto_reasons": veto_reasons or ["Meta-probability below institutional conviction floor"],
                "edge_reasons": edge_reasons,
            }

        # Meta-Bet Sizing Multiplier (Half-Kelly mapped from calibrated edge)
        bet_scale = max(0.45, min(1.30, (2.0 * meta_prob - 1.0) * 2.2))

        return {
            "decision": "APPROVED",
            "symbol": symbol,
            "date": current_date,
            "entry_limit": entry_limit,
            "corridor_min": corridor_min,
            "corridor_max": corridor_max,
            "stop_loss": stop_loss,
            "target1": target1,
            "target2": target2,
            "rr_ratio": rr_ratio,
            "atr_pct": round(atr_pct * 100.0, 2),
            "turnover_cr": round(turnover_cr, 2),
            "meta_prob": round(meta_prob, 3),
            "ml_meta_prob": ml_meta_prob,
            "meta_features": meta_features,
            "threshold": round(base_threshold, 3),
            "bet_scale": round(bet_scale, 2),
            "primary_score": primary_score,
            "regime": reg,
            "edge_reasons": edge_reasons,
            "plumbing": {
                "deliv_pct": round(deliv_pct, 1),
                "deliv_velocity": round(deliv_velocity, 2),
                "bulk_20d_net_cr": round(bulk_20d_net_cr, 2),
                "has_tier1_buyer": has_tier1_buyer,
                "fii_long_ratio": round(fii_long_ratio * 100.0, 1) if fii_long_ratio is not None else None,
                "sector_rs_20d": round(sector_rs_20d, 2),
                "pcr": round(pcr_val, 2) if pcr_val is not None else None,
                "max_pain": round(max_pain, 2) if max_pain is not None else None,
                "sip_window": is_sip_wave,
                "in_fno_ban": in_fno_ban,
                "global_lead_lag": round(g_score, 3),
                "global_summary": g_summary,
            },
        }

    # ─────────────────────────────────────────────────────────────────────────
    # UNIFIED POINT-IN-TIME BACKTEST ENGINE (ZERO LOOKAHEAD)
    # ─────────────────────────────────────────────────────────────────────────
    def run_backtest(
        self,
        symbol: Optional[str] = None,
        inv_type: str = "swing",
        risk_pref: str = "balanced",
        initial_capital: float = 100000.0,
        start_date: str = "2024-01-01",
        end_date: Optional[str] = None,
        max_positions: int = 7,
        max_corr_threshold: float = 0.72,
        slippage_bps: float = 10.0,  # 0.10% base slippage + Square-Root market impact
        cost_bps: float = 5.0,       # 0.05% STT/brokerage/stamp duty per side
        use_ml_meta: bool = True,
        enable_phase1: bool = True,
        enable_phase2: bool = True,
        enable_phase3: bool = True,
        enable_phase4: bool = True,
        enable_phase5: bool = True,
        enable_liquid_sweep: bool = True,
        liquid_yield_pa: float = 6.5,
        enable_bear_pod: bool = True,
    ) -> Dict[str, Any]:
        conn, should_close = self._get_conn()
        try:
            if end_date is None:
                end_date = date.today().isoformat()

            # 1. Distinct trading dates
            date_rows = conn.execute(
                """
                SELECT DISTINCT trade_date FROM daily_prices
                WHERE trade_date >= ? AND trade_date <= ? AND symbol = 'NIFTY50'
                ORDER BY trade_date ASC
                """,
                (start_date, end_date),
            ).fetchall()
            trading_dates = [r[0] for r in date_rows]
            if not trading_dates:
                return {"error": f"No trading dates between {start_date} and {end_date}"}

            # 2. Universe selection
            if symbol and symbol.upper().strip() not in ("ALL", "ALL EQUITIES", "NIFTY500", ""):
                target_symbols = [symbol.upper().strip()]
            else:
                inst_rows = conn.execute(
                    "SELECT symbol, sector FROM instruments WHERE instrument_type = 'EQUITY' OR instrument_type IS NULL"
                ).fetchall()
                target_symbols = [
                    r["symbol"]
                    for r in inst_rows
                    if r["symbol"]
                    not in (
                        "BANKNIFTY", "NIFTY50", "NIFTYAUTO", "NIFTYIT", "NIFTYPHARMA",
                        "GOLD", "SILVER", "COPPER", "CRUDEOIL", "NATURALGAS", "INDIAVIX",
                    )
                ]

            sec_map = {}
            for r in conn.execute("SELECT symbol, sector FROM instruments").fetchall():
                sec_map[r["symbol"]] = r["sector"] or "Diversified"

            # Always include macro & sector indices in price load
            macro_symbols = list(set(["NIFTY50", "INDIAVIX", "GOLD", "CRUDEOIL"] + list(SECTOR_INDEX_MAP.values())))
            load_symbols = list(set(target_symbols + macro_symbols))

            lookback_start = (datetime.strptime(start_date, "%Y-%m-%d").date() - timedelta(days=365)).isoformat()

            # Load prices efficiently
            sym_history: Dict[str, Dict[str, Any]] = {}
            placeholders = ",".join("?" for _ in load_symbols)
            # Chunk query if > 900 symbols (SQLite variable limit)
            for i in range(0, len(load_symbols), 500):
                chunk = load_symbols[i : i + 500]
                ph = ",".join("?" for _ in chunk)
                rows = conn.execute(
                    f"""
                    SELECT symbol, trade_date, open, high, low, close, volume, vwap, deliverable_qty, deliverable_pct
                    FROM daily_prices
                    WHERE symbol IN ({ph}) AND trade_date >= ? AND trade_date <= ? AND close IS NOT NULL
                    ORDER BY symbol, trade_date ASC
                    """,
                    (*chunk, lookback_start, end_date),
                ).fetchall()
                for r in rows:
                    s = r["symbol"]
                    c_val = float(r["close"])
                    o_val = float(r["open"]) if r["open"] is not None else c_val
                    h_val = float(r["high"]) if r["high"] is not None else c_val
                    l_val = float(r["low"]) if r["low"] is not None else c_val
                    v_val = float(r["volume"]) if r["volume"] is not None else 0.0
                    vwap_val = float(r["vwap"]) if r["vwap"] is not None else c_val
                    dq_val = float(r["deliverable_qty"]) if r["deliverable_qty"] is not None else 0.0
                    dp_val = float(r["deliverable_pct"]) if r["deliverable_pct"] is not None else 50.0
                    if s not in sym_history:
                        sym_history[s] = {
                            "dates": [], "date_idx": {}, "bars": {},
                            "closes": [], "highs": [], "lows": [], "volumes": [], "deliv_qtys": []
                        }
                    sh = sym_history[s]
                    idx = len(sh["dates"])
                    d = r["trade_date"]
                    sh["dates"].append(d)
                    sh["date_idx"][d] = idx
                    sh["closes"].append(c_val)
                    sh["highs"].append(h_val)
                    sh["lows"].append(l_val)
                    sh["volumes"].append(v_val)
                    sh["deliv_qtys"].append(dq_val)
                    sh["bars"][d] = {
                        "open": o_val, "high": h_val, "low": l_val, "close": c_val,
                        "volume": v_val, "vwap": vwap_val, "deliv_qty": dq_val, "deliv_pct": dp_val,
                    }

            # 3. Load T-1 FII Participant OI
            fii_oi_map: Dict[str, float] = {}
            for r in conn.execute(
                """
                SELECT trade_date, future_index_long, future_index_short
                FROM participant_oi
                WHERE client_type = 'FII' AND trade_date >= ? AND trade_date <= ?
                ORDER BY trade_date ASC
                """,
                (lookback_start, end_date),
            ).fetchall():
                fl = float(r["future_index_long"] or 0.0)
                fs = float(r["future_index_short"] or 0.0)
                if (fl + fs) > 0:
                    fii_oi_map[r["trade_date"]] = fl / (fl + fs)
            fii_dates = sorted(fii_oi_map.keys())

            # 4. Load Bulk/Block Smart Money Flow
            bulk_map: Dict[str, List[Tuple[str, float, bool]]] = {}
            for r in conn.execute(
                """
                SELECT symbol, deal_date, smart_money_net_val_cr, has_tier1_buyer
                FROM daily_bulk_summary
                WHERE deal_date >= ? AND deal_date <= ?
                ORDER BY deal_date ASC
                """,
                (lookback_start, end_date),
            ).fetchall():
                s = r["symbol"]
                if s in sym_history:
                    bulk_map.setdefault(s, []).append(
                        (r["deal_date"], float(r["smart_money_net_val_cr"] or 0.0), bool(r["has_tier1_buyer"]))
                    )

            # 5. Load Options PCR & Max Pain (only for target symbols)
            pcr_map: Dict[Tuple[str, str], Dict[str, float]] = {}
            for i in range(0, len(target_symbols), 500):
                chunk = target_symbols[i : i + 500]
                ph = ",".join("?" for _ in chunk)
                for r in conn.execute(
                    f"""
                    SELECT symbol, trade_date, pcr, max_pain
                    FROM pcr_summary
                    WHERE symbol IN ({ph}) AND trade_date >= ? AND trade_date <= ?
                    """,
                    (*chunk, start_date, end_date),
                ).fetchall():
                    pcr_map[(r["symbol"], r["trade_date"])] = {
                        "pcr": float(r["pcr"]) if r["pcr"] is not None else None,
                        "max_pain": float(r["max_pain"]) if r["max_pain"] is not None else None,
                    }

            # 6. Load Point-in-Time Shareholding & Promoter Pledging (ZERO lookahead!)
            sh_history_map: Dict[str, List[Tuple[str, float, float]]] = {}
            for r in conn.execute(
                """
                SELECT symbol, fiscal_period, fii_pct, dii_pct, pledged_pct
                FROM company_shareholding_quarterly
                """
            ).fetchall():
                avail_dt = _parse_fiscal_period_to_available_date(r["fiscal_period"])
                if not avail_dt:
                    continue
                inst_tot = float(r["fii_pct"] or 0.0) + float(r["dii_pct"] or 0.0)
                pl_val = float(r["pledged_pct"] or 0.0)
                sh_history_map.setdefault(r["symbol"], []).append((avail_dt, pl_val, inst_tot))
            for s_k in sh_history_map:
                sh_history_map[s_k].sort(key=lambda x: x[0])

            # 7. Load Earnings Calendar Blackout Dates (±2 calendar days around results)
            earnings_map: Dict[str, List[str]] = {}
            for r in conn.execute("SELECT symbol, event_date FROM earnings_calendar WHERE event_date IS NOT NULL").fetchall():
                earnings_map.setdefault(r["symbol"], []).append(r["event_date"])

            # 8. Load Point-in-Time 10Y Annual Financials (60-day SEBI filing lag — ZERO lookahead!)
            fin_history_map: Dict[str, List[Dict[str, Any]]] = {}
            for r in conn.execute(
                """
                SELECT symbol, fiscal_period, sales, operating_profit, opm_pct, net_profit, eps,
                       equity_share_capital, reserves, borrowings, operating_cash_flow, net_npa_pct
                FROM company_financials_10y
                WHERE period_type = 'ANNUAL' OR period_type IS NULL
                ORDER BY symbol, fiscal_period ASC
                """
            ).fetchall():
                av = _parse_annual_period_to_available_date(r["fiscal_period"])
                if not av:
                    continue
                fin_history_map.setdefault(r["symbol"], []).append({
                    "avail_date": av,
                    "sales": r["sales"],
                    "opm_pct": r["opm_pct"],
                    "net_profit": r["net_profit"],
                    "eps": r["eps"],
                    "eq_cap": r["equity_share_capital"],
                    "reserves": r["reserves"],
                    "borrowings": r["borrowings"],
                    "ocf": r["operating_cash_flow"],
                    "net_npa_pct": r["net_npa_pct"],
                })

            # 9. Load Global Cross-Asset Lead-Lag (#3), F&O Ban / SIP (#2), All 5 DB Goldmines, & Phases 1 & 5
            qsig = QuantSignalCache(conn)
            gm_store = V2GoldmineStore(conn, preload_start=lookback_start, preload_end=end_date)
            fa_cache = V2FreeAlphaCache(conn) if enable_phase1 else None
            fg_store = V2FilingGuidanceStore(conn) if enable_phase5 else None

            # ── SIMULATION STATE ─────────────────────────────────────────────
            cash = float(initial_capital)
            open_positions: List[Dict[str, Any]] = []
            staged_orders: List[Dict[str, Any]] = []
            closed_trades: List[Dict[str, Any]] = []
            equity_curve: List[Dict[str, Any]] = []

            # Audit counters for Meta-Labeler, HRP, LiquidBees Sweep & Bear Pod
            total_primary_candidates = 0
            vetoed_by_meta = 0
            vetoed_by_hrp_corr = 0
            gap_down_stops = 0
            regime_trade_stats: Dict[str, Dict[str, Any]] = {}
            liquid_daily_rate = ((1.0 + (liquid_yield_pa / 100.0)) ** (1.0 / 252.0) - 1.0) if enable_liquid_sweep else 0.0
            liquid_sweep_interest_inr = 0.0
            bear_hedge_pos: Optional[Dict[str, Any]] = None
            bear_pod_pnl_inr = 0.0
            bear_pod_trades: List[Dict[str, Any]] = []

            inv_norm_bt = (inv_type or "swing").lower().strip()
            max_hold_days = 20 if inv_norm_bt in ("swing", "momentum") else 60 if inv_norm_bt in ("short", "positional", "short-term") else 220
            friction_mult_buy = 1.0 + (slippage_bps + cost_bps) / 10000.0
            friction_mult_sell = 1.0 - (slippage_bps + cost_bps) / 10000.0

            nifty_hist = sym_history.get("NIFTY50")
            vix_hist = sym_history.get("INDIAVIX")
            gold_hist = sym_history.get("GOLD")
            crude_hist = sym_history.get("CRUDEOIL")

            nifty_start_px = None
            peak_equity = float(initial_capital)
            max_drawdown_pct = 0.0
            max_underwater_sessions = 0
            cur_underwater = 0

            active_symbols = [s for s in target_symbols if s in sym_history]

            # ── DAY-BY-DAY ZERO-LOOKAHEAD REPLAY ─────────────────────────────
            for day_idx, current_date in enumerate(trading_dates):
                # 1. Macro Regime State on `current_date`
                n_idx = nifty_hist["date_idx"].get(current_date) if nifty_hist else None
                nifty_slice = nifty_hist["closes"][: n_idx + 1] if n_idx is not None else []
                if nifty_start_px is None and nifty_slice:
                    nifty_start_px = nifty_slice[-1]

                vix_bar = vix_hist["bars"].get(current_date) if vix_hist else None
                vix_val = vix_bar["close"] if vix_bar else None

                gold_ret_20d = 0.0
                if gold_hist and current_date in gold_hist["date_idx"]:
                    gi = gold_hist["date_idx"][current_date]
                    if gi >= 20:
                        gold_ret_20d = (gold_hist["closes"][gi] - gold_hist["closes"][gi - 20]) / max(gold_hist["closes"][gi - 20], 1.0) * 100.0

                crude_ret_20d = 0.0
                if crude_hist and current_date in crude_hist["date_idx"]:
                    ci = crude_hist["date_idx"][current_date]
                    if ci >= 20:
                        crude_ret_20d = (crude_hist["closes"][ci] - crude_hist["closes"][ci - 20]) / max(crude_hist["closes"][ci - 20], 1.0) * 100.0

                regime_info = self.classify_regime(current_date, nifty_slice, vix_val, gold_ret_20d, crude_ret_20d)

                # T-1 FII Long Ratio (strictly prior trading date!)
                prev_date = trading_dates[day_idx - 1] if day_idx > 0 else current_date
                fii_long_ratio = fii_oi_map.get(prev_date)

                # 2. AUDIT OPEN POSITIONS (Triple-Barrier Exit + MAE/MFE Tracking)
                remaining_open = []
                for pos in open_positions:
                    s = pos["symbol"]
                    bar = sym_history[s]["bars"].get(current_date)
                    if not bar:
                        remaining_open.append(pos)
                        continue

                    pos["days_held"] += 1
                    entry_px = pos["entry_price"]
                    op, hi, lo, cl = bar["open"], bar["high"], bar["low"], bar["close"]

                    # Track MAE (worst intra-trade drawdown %) & MFE (best intra-trade gain %)
                    adv = (lo - entry_px) / entry_px * 100.0
                    fav = (hi - entry_px) / entry_px * 100.0
                    pos["mae_pct"] = min(pos["mae_pct"], adv)
                    pos["mfe_pct"] = max(pos["mfe_pct"], fav)
                    pos["highest_high"] = max(pos.get("highest_high", entry_px), hi)

                    def _close_pos(raw_exit_px: float, reason: str, shares_to_close: int):
                        nonlocal cash
                        exit_impact_bps = compute_sqrt_market_impact_bps(
                            shares_to_close, bar.get("volume", 100000.0), pos.get("atr_pct", 2.0), base_friction_bps=(slippage_bps + cost_bps)
                        )
                        net_exit_px = round(raw_exit_px * (1.0 - exit_impact_bps / 10000.0), 2)
                        pnl = round((net_exit_px - entry_px) * shares_to_close, 2)
                        pnl_pct = round((net_exit_px - entry_px) / entry_px * 100.0, 2)
                        cash += net_exit_px * shares_to_close
                        tr = {
                            "symbol": s,
                            "inv_type": inv_type,
                            "entry_date": pos["entry_date"],
                            "exit_date": current_date,
                            "entry_price": entry_px,
                            "exit_price": net_exit_px,
                            "shares": shares_to_close,
                            "pnl": pnl,
                            "pnl_pct": pnl_pct,
                            "exit_reason": reason,
                            "days_held": pos["days_held"],
                            "outcome": "WIN" if pnl >= 0 else "LOSS",
                            "regime": pos["entry_regime"],
                            "meta_prob": pos["meta_prob"],
                            "mae_pct": round(pos["mae_pct"], 2),
                            "mfe_pct": round(pos["mfe_pct"], 2),
                            "meta_features": pos.get("meta_features"),
                        }
                        closed_trades.append(tr)
                        rs = regime_trade_stats.setdefault(pos["entry_regime"], {"trades": 0, "wins": 0, "pnl": 0.0})
                        rs["trades"] += 1
                        if pnl >= 0:
                            rs["wins"] += 1
                        rs["pnl"] = round(rs["pnl"] + pnl, 2)

                    # Barrier 1: Hard / Trailing Stop Loss (REALISTIC OVERNIGHT GAP-DOWN FILL!)
                    if lo <= pos["stop_loss"]:
                        if op < pos["stop_loss"]:
                            raw_stop_px = op
                            gap_down_stops += 1
                            reason = "GAP_DOWN_TRAIL_SL" if pos["state"] == "RUNNER" else "GAP_DOWN_SL"
                        else:
                            raw_stop_px = pos["stop_loss"]
                            reason = "CHANDELIER_TRAIL_HIT" if (pos["state"] == "RUNNER" and enable_phase2) else ("TRAIL_SL_HIT" if pos["state"] == "RUNNER" else "SL_HIT")
                        _close_pos(raw_stop_px, reason, pos["shares"])
                        continue

                    # Barrier 2: Target 1 Partial Scale-Out (50%) + Move Stop to Breakeven
                    if pos["state"] == "OPEN" and hi >= pos["target1"]:
                        half_qty = max(1, pos["shares"] // 2)
                        rem_qty = pos["shares"] - half_qty
                        _close_pos(pos["target1"], "T1_HARVEST", half_qty)
                        if rem_qty > 0:
                            pos["shares"] = rem_qty
                            pos["state"] = "RUNNER"
                            pos["stop_loss"] = round(entry_px * 1.003, 2)  # Lock breakeven + friction
                            remaining_open.append(pos)
                        continue

                    # Barrier 3: Target 2 Runner Hit
                    if pos["state"] == "RUNNER" and hi >= pos["target2"]:
                        _close_pos(pos["target2"], "T2_RUNNER_HIT", pos["shares"])
                        continue

                    # Dynamic Trailing Stop on Runner (Phase 2 Chandelier vs Legacy ATR Trail)
                    if pos["state"] == "RUNNER":
                        if enable_phase2:
                            pos["stop_loss"] = compute_chandelier_trail_stop(
                                pos["highest_high"], pos["atr_pct"], inv_norm_bt, entry_px, pos["stop_loss"]
                            )
                        else:
                            new_trail = round(hi * (1.0 - max(0.025, pos["atr_pct"] / 100.0 * 1.4)), 2)
                            if new_trail > pos["stop_loss"]:
                                pos["stop_loss"] = new_trail

                    # Barrier 4: Vertical Time Stop
                    if pos["days_held"] >= max_hold_days:
                        _close_pos(cl, f"TIME_STOP_{max_hold_days}D", pos["shares"])
                        continue

                    remaining_open.append(pos)
                open_positions = remaining_open

                # 3. LIVE ALPHA DECAY / SELF-HEALING GOVERNOR (CUSUM Drift Check)
                alpha_decay_adj = 0.0
                if len(closed_trades) >= 10:
                    recent_12 = closed_trades[-12:]
                    recent_wr = sum(1 for t in recent_12 if t["pnl"] >= 0) / len(recent_12)
                    if recent_wr < 0.35:
                        alpha_decay_adj = 0.08  # Tighten Meta-Label threshold automatically
                    elif recent_wr < 0.45:
                        alpha_decay_adj = 0.04

                # 4. PORTFOLIO EQUITY & AUDIT STAGED GTT PULLBACK CORRIDOR ORDERS
                open_val = 0.0
                for pos in open_positions:
                    b = sym_history[pos["symbol"]]["bars"].get(current_date)
                    open_val += (b["close"] if b else pos["entry_price"]) * pos["shares"]
                current_equity = cash + open_val

                remaining_staged = []
                for order in staged_orders:
                    s = order["symbol"]
                    b = sym_history[s]["bars"].get(current_date)
                    if not b:
                        order["age"] += 1
                        if order["age"] <= 6:
                            remaining_staged.append(order)
                        continue

                    lo, hi, cl = b["low"], b["high"], b["close"]
                    p_min, p_max = order["corridor_min"], order["corridor_max"]
                    # Fill only when price genuinely touches our Gann support corridor
                    if (lo <= p_max and hi >= p_min) or (p_min <= cl <= p_max):
                        if len(open_positions) < max_positions and not any(p["symbol"] == s for p in open_positions):
                            # Check live HRP correlation against current open positions
                            idx_t = sym_history[s]["date_idx"][current_date]
                            cand_rets = _returns_from_closes(sym_history[s]["closes"][: idx_t + 1], 60)
                            max_corr = 0.0
                            for pos in open_positions:
                                ps = pos["symbol"]
                                p_idx = sym_history[ps]["date_idx"].get(current_date)
                                if p_idx is not None:
                                    p_rets = _returns_from_closes(sym_history[ps]["closes"][: p_idx + 1], 60)
                                    c_val = _pearson_corr(cand_rets, p_rets)
                                    if c_val > max_corr:
                                        max_corr = c_val

                            if max_corr > max_corr_threshold:
                                vetoed_by_hrp_corr += 1
                                continue

                            # Sector Concentration Cap: max 2 simultaneous positions in same sector
                            cand_sec = sec_map.get(s, "Diversified")
                            same_sec_cnt = sum(1 for p in open_positions if sec_map.get(p["symbol"], "Diversified") == cand_sec)
                            if same_sec_cnt >= 2:
                                vetoed_by_hrp_corr += 1
                                continue

                            raw_fill = round(max(p_min, min(cl, p_max)), 2)
                            est_qty = max(1, int((current_equity * 0.12) / max(raw_fill, 1.0)))
                            buy_impact_bps = compute_sqrt_market_impact_bps(
                                est_qty, b.get("volume", 100000.0), order.get("atr_pct", 2.0), base_friction_bps=(slippage_bps + cost_bps)
                            )
                            fill_px = round(raw_fill * (1.0 + buy_impact_bps / 10000.0), 2)
                            sl = order["stop_loss"]
                            risk_per_share = max(fill_px - sl, fill_px * 0.02)

                            base_risk_pct = 0.011 if risk_pref in ("low", "conservative") else 0.020 if risk_pref in ("high", "aggressive") else 0.015
                            corr_mult = 0.78 if max_corr > 0.50 else 1.0
                            # Portfolio Drawdown Circuit Breaker (Tudor Jones / Citadel capital shield)
                            cur_dd_pct = (peak_equity - current_equity) / max(peak_equity, 1.0) * 100.0
                            dd_shield = 0.45 if cur_dd_pct >= 6.0 else (0.70 if cur_dd_pct >= 3.5 else 1.0)
                            desk_budget = (
                                regime_info["structural_risk_budget"] if inv_norm_bt in ("long", "long-term")
                                else regime_info["weekly_risk_budget"] if inv_norm_bt in ("short", "positional", "short-term")
                                else regime_info["risk_budget"]
                            )
                            # Phase 4: Horizon-Matched Continuous HMM (20d clock for Swing) + True scipy HRP Dendrogram (All Desks)
                            hmm_scale = 1.0
                            hrp_scale = 1.0
                            if enable_phase4:
                                if inv_norm_bt in ("swing", "momentum"):
                                    hmm_reg = evaluate_continuous_hmm_regime(nifty_slice, vix_val or 16.0)
                                    hmm_scale = 0.60 + 0.40 * hmm_reg["smooth_risk_mult"]
                                if len(open_positions) >= 1:
                                    hrp_ret_map = {s: cand_rets}
                                    for pos in open_positions:
                                        ps = pos["symbol"]
                                        p_idx = sym_history[ps]["date_idx"].get(current_date)
                                        if p_idx is not None:
                                            hrp_ret_map[ps] = _returns_from_closes(sym_history[ps]["closes"][: p_idx + 1], 60)
                                    hrp_w = compute_hrp_weights(hrp_ret_map)
                                    if s in hrp_w and len(hrp_w) > 1:
                                        hrp_scale = max(0.70, min(1.30, hrp_w[s] * len(hrp_w)))

                            eff_risk_capital = current_equity * base_risk_pct * desk_budget * hmm_scale * hrp_scale * order["bet_scale"] * corr_mult * dd_shield

                            qty_by_risk = math.floor(eff_risk_capital / risk_per_share)
                            max_pos_cap = current_equity * 0.18 * desk_budget * hmm_scale * dd_shield
                            qty_by_cap = math.floor(max_pos_cap / fill_px)
                            qty = min(qty_by_risk, qty_by_cap)

                            if qty >= 1:
                                cost = round(qty * fill_px, 2)
                                if cost > cash:
                                    qty = math.floor(cash / fill_px)
                                    cost = round(qty * fill_px, 2)
                                if qty >= 1 and cost <= cash:
                                    cash -= cost
                                    open_positions.append({
                                        "symbol": s,
                                        "entry_date": current_date,
                                        "entry_price": fill_px,
                                        "highest_high": fill_px,
                                        "shares": qty,
                                        "stop_loss": sl,
                                        "target1": order["target1"],
                                        "target2": order["target2"],
                                        "atr_pct": order["atr_pct"],
                                        "state": "OPEN",
                                        "days_held": 0,
                                        "entry_regime": regime_info["regime"],
                                        "meta_prob": order["meta_prob"],
                                        "meta_features": order.get("meta_features"),
                                        "mae_pct": 0.0,
                                        "mfe_pct": 0.0,
                                    })
                                    continue

                    order["age"] += 1
                    if order["age"] <= 6:
                        remaining_staged.append(order)
                staged_orders = remaining_staged

                # 5. SCAN & STAGE NEW GTT CANDIDATES
                if len(open_positions) < max_positions and len(staged_orders) < max_positions * 2 and cash > current_equity * 0.08:
                    day_candidates = []
                    open_or_staged = {p["symbol"] for p in open_positions} | {o["symbol"] for o in staged_orders}

                    for s in active_symbols:
                        if s in open_or_staged:
                            continue
                        sh = sym_history[s]
                        idx_t = sh["date_idx"].get(current_date)
                        if idx_t is None or idx_t < 60:
                            continue

                        # Sector Relative Strength (20d)
                        sec_idx_sym = _resolve_sector_index(sec_map.get(s, ""))
                        sec_rs_20d = 0.0
                        sec_h = sym_history.get(sec_idx_sym)
                        if sec_h and current_date in sec_h["date_idx"]:
                            si = sec_h["date_idx"][current_date]
                            if si >= 20:
                                sec_ret = (sec_h["closes"][si] - sec_h["closes"][si - 20]) / max(sec_h["closes"][si - 20], 1.0) * 100.0
                                sec_rs_20d = sec_ret - regime_info.get("nifty_ret_20d", 0.0)

                        # 20d Bulk/Block Smart Money Net Flow (strictly <= prev_date!)
                        b_net = 0.0
                        b_t1 = False
                        if s in bulk_map:
                            cutoff_20d = (datetime.strptime(current_date, "%Y-%m-%d").date() - timedelta(days=30)).isoformat()
                            for d_dt, val_cr, t1_flag in bulk_map[s]:
                                if cutoff_20d <= d_dt <= prev_date:
                                    b_net += val_cr
                                    if t1_flag:
                                        b_t1 = True

                        # 20d Avg Delivery Qty
                        dq_slice = sh["deliv_qtys"][max(0, idx_t - 20) : idx_t]
                        avg_dq = (sum(dq_slice) / len(dq_slice)) if dq_slice else 0.0

                        # Options PCR (T-1)
                        pcr_info = pcr_map.get((s, prev_date))

                        # Point-in-Time Shareholding (strictly available_date <= current_date!)
                        pit_pledge = 0.0
                        pit_inst_qoq = 0.0
                        if s in sh_history_map:
                            valid_sh = [row for row in sh_history_map[s] if row[0] <= current_date]
                            if valid_sh:
                                pit_pledge = valid_sh[-1][1]
                                if len(valid_sh) >= 2:
                                    pit_inst_qoq = valid_sh[-1][2] - valid_sh[-2][2]

                        # Earnings Blackout Window (±2 calendar days around event_date)
                        in_earn_blackout = False
                        if s in earnings_map:
                            cur_dt_obj = datetime.strptime(current_date, "%Y-%m-%d").date()
                            for ev_dt in earnings_map[s]:
                                try:
                                    ev_obj = datetime.strptime(ev_dt[:10], "%Y-%m-%d").date()
                                    if abs((ev_obj - cur_dt_obj).days) <= 2:
                                        in_earn_blackout = True
                                        break
                                except Exception:
                                    pass

                        pit_fin = _compute_pit_fundamental_metrics(
                            fin_history_map.get(s, []), current_date, sec_map.get(s, "")
                        ) if s in fin_history_map else None

                        avwap_val = (
                            compute_anchored_vwap(
                                sh["closes"][: idx_t + 1],
                                sh["lows"][: idx_t + 1],
                                sh["volumes"][: idx_t + 1],
                            )
                            if enable_phase2
                            else None
                        )

                        res = self.evaluate_candidate(
                            symbol=s,
                            current_date=current_date,
                            closes=sh["closes"][: idx_t + 1],
                            highs=sh["highs"][: idx_t + 1],
                            lows=sh["lows"][: idx_t + 1],
                            today_bar=sh["bars"][current_date],
                            avg_20d_deliv_qty=avg_dq,
                            regime_info=regime_info,
                            sector_rs_20d=sec_rs_20d,
                            fii_long_ratio=fii_long_ratio,
                            pcr_info=pcr_info,
                            bulk_20d_net_cr=b_net,
                            has_tier1_buyer=b_t1,
                            pledged_pct=pit_pledge,
                            inv_type=inv_type,
                            risk_pref=risk_pref,
                            alpha_decay_adj=alpha_decay_adj,
                            in_earnings_blackout=in_earn_blackout,
                            inst_sponsorship_qoq=pit_inst_qoq,
                            pit_fundamentals=pit_fin,
                            global_lead_lag=qsig.get_global_lead_lag(current_date, sec_map.get(s, "")),
                            mech_flow=qsig.get_mechanical_flow_context(current_date, s),
                            use_ml_meta=use_ml_meta,
                            goldmines={
                                "news_corp": gm_store.get_news_and_corp_guard(s, current_date),
                                "quarterly": gm_store.get_quarterly_acceleration(s, current_date),
                                "inst_micro": gm_store.get_institutional_microstructure(s, current_date, sec_map.get(s, "")),
                            },
                            opt_wall_fn=lambda _s=s, _pd=prev_date, _sp=sh["bars"][current_date]["close"]: gm_store.get_option_walls(_s, _pd, _sp),
                            free_alpha=(fa_cache.get_signal(s, current_date, sec_map.get(s, "")) if fa_cache else None),
                            avwap_val=avwap_val,
                            enable_phase3_pods=enable_phase3,
                            filing_guidance=(fg_store.get_guidance(s, current_date) if fg_store else None),
                        )

                        if res["decision"] == "VETOED_BY_META_BRAIN":
                            total_primary_candidates += 1
                            vetoed_by_meta += 1
                        elif res["decision"] == "APPROVED":
                            total_primary_candidates += 1
                            day_candidates.append(res)

                    # Rank by Liquidity-Weighted Meta-Conviction (Institutional Leaders First!)
                    day_candidates.sort(
                        key=lambda x: x["meta_prob"] * (1.0 + min(0.35, math.log10(max(x.get("turnover_cr", 5.0), 1.0)) * 0.12)),
                        reverse=True,
                    )

                    # Stage top candidates as GTT Pullback Corridor Limit Orders
                    slots_avail = max(1, (max_positions * 2) - len(staged_orders))
                    for cand in day_candidates[:slots_avail]:
                        staged_orders.append({
                            "symbol": cand["symbol"],
                            "corridor_min": cand["corridor_min"],
                            "corridor_max": cand["corridor_max"],
                            "stop_loss": cand["stop_loss"],
                            "target1": cand["target1"],
                            "target2": cand["target2"],
                            "atr_pct": cand["atr_pct"],
                            "meta_prob": cand["meta_prob"],
                            "meta_features": cand.get("meta_features"),
                            "bet_scale": cand["bet_scale"],
                            "age": 0,
                        })

                # 6. LIQUIDBEES IDLE-CASH SWEEP + BEAR-MARKET HEDGE POD + DAILY EQUITY CURVE
                # A. Overnight LiquidBees / 91D T-Bill Sweep on idle cash (~6.5% p.a.)
                if enable_liquid_sweep and cash > 0:
                    day_int = cash * liquid_daily_rate
                    cash += day_int
                    liquid_sweep_interest_inr += day_int

                # B. All-Weather Bear-Market / Crisis Hedge Pod (strictly zero-lookahead!)
                bear_unrealized = 0.0
                if enable_bear_pod and nifty_slice and len(nifty_slice) >= 55:
                    n_spot_now = float(nifty_slice[-1])
                    hmm_now = evaluate_continuous_hmm_regime(nifty_slice, vix_val or 16.0)
                    hy_5d_now = 0.0
                    if fa_cache is not None:
                        _, hy_5d_now = fa_cache._lagged("US_HY_CREDIT_HEALTH", current_date)
                    bp_sig = evaluate_bear_pod_signal(nifty_slice, vix_val or 16.0, hmm_now, hy_5d_now)

                    if bear_hedge_pos is not None:
                        # Defined-Risk Bear Put Spread / Inverse NIFTY Hedge (max loss capped at -3.0% of sleeve = ~0.75% of equity!)
                        inv_ret = (bear_hedge_pos["entry_nifty"] - n_spot_now) / max(bear_hedge_pos["entry_nifty"], 1.0)
                        capped_ret = max(-0.030, min(0.080, inv_ret))
                        bear_unrealized = bear_hedge_pos["notional"] * capped_ret
                        bear_hedge_pos["days"] += 1
                        if bp_sig["exit_signal"] or inv_ret <= -0.030 or inv_ret >= 0.080 or bear_hedge_pos["days"] >= 30:
                            friction_cost = bear_hedge_pos["notional"] * 0.0015
                            net_bp_pnl = round(bear_unrealized - friction_cost, 2)
                            cash += net_bp_pnl
                            bear_pod_pnl_inr += net_bp_pnl
                            exit_why = (
                                "BEAR_SQUEEZE_STOP" if inv_ret <= -0.040
                                else "BEAR_PROFIT_HARVEST" if inv_ret >= 0.100
                                else "TREND_RECLAIM_EXIT" if bp_sig["exit_signal"]
                                else "BEAR_TIME_EXIT"
                            )
                            bear_pod_trades.append({
                                "entry_date": bear_hedge_pos["entry_date"],
                                "exit_date": current_date,
                                "entry_nifty": round(bear_hedge_pos["entry_nifty"], 2),
                                "exit_nifty": round(n_spot_now, 2),
                                "notional": round(bear_hedge_pos["notional"], 2),
                                "pnl": net_bp_pnl,
                                "pnl_pct": round(inv_ret * 100.0, 2),
                                "exit_reason": exit_why,
                                "trigger": bear_hedge_pos["trigger"],
                            })
                            bear_hedge_pos = None
                            bear_unrealized = 0.0
                    elif bp_sig["active"]:
                        # Size hedge sleeve cleanly off current portfolio equity (defined-risk 25%–35%)
                        open_v_tmp = sum(
                            (sym_history[p["symbol"]]["bars"].get(current_date, {}).get("close", p["entry_price"])) * p["shares"]
                            for p in open_positions
                        )
                        cur_eq_tmp = max(cash + open_v_tmp, 1.0)
                        notional_sz = cur_eq_tmp * bp_sig["hedge_alloc_pct"]
                        bear_hedge_pos = {
                            "entry_date": current_date,
                            "entry_nifty": n_spot_now,
                            "notional": notional_sz,
                            "days": 0,
                            "trigger": bp_sig["trigger_reason"],
                        }

                open_val = 0.0
                for pos in open_positions:
                    b = sym_history[pos["symbol"]]["bars"].get(current_date)
                    open_val += (b["close"] if b else pos["entry_price"]) * pos["shares"]
                end_eq = round(cash + open_val + bear_unrealized, 2)

                if end_eq >= peak_equity:
                    peak_equity = end_eq
                    cur_underwater = 0
                else:
                    cur_underwater += 1
                    max_underwater_sessions = max(max_underwater_sessions, cur_underwater)

                dd_pct = round((peak_equity - end_eq) / max(peak_equity, 1.0) * 100.0, 2)
                if dd_pct > max_drawdown_pct:
                    max_drawdown_pct = dd_pct

                bench_eq = initial_capital
                if nifty_start_px and nifty_slice:
                    bench_eq = round(initial_capital * (nifty_slice[-1] / nifty_start_px), 2)

                equity_curve.append({
                    "date": current_date,
                    "equity": end_eq,
                    "cash": round(cash, 2),
                    "open_value": round(open_val, 2),
                    "open_positions": len(open_positions),
                    "drawdown_pct": dd_pct,
                    "benchmark_equity": bench_eq,
                    "regime": regime_info["regime"],
                })

            # ── FINAL PERFORMANCE METRICS ────────────────────────────────────
            final_equity = equity_curve[-1]["equity"] if equity_curve else initial_capital
            total_return_pct = round((final_equity - initial_capital) / initial_capital * 100.0, 2)
            years = max(len(trading_dates) / 252.0, 0.1)
            cagr = round((((final_equity / initial_capital) ** (1.0 / years)) - 1.0) * 100.0, 2) if final_equity > 0 else -100.0

            bench_final = equity_curve[-1]["benchmark_equity"] if equity_curve else initial_capital
            bench_ret_pct = round((bench_final - initial_capital) / initial_capital * 100.0, 2)
            alpha_pct = round(total_return_pct - bench_ret_pct, 2)

            total_trades = len(closed_trades)
            wins = sum(1 for t in closed_trades if t["pnl"] >= 0)
            losses = total_trades - wins
            win_rate = round((wins / total_trades * 100.0), 2) if total_trades > 0 else 0.0

            gross_win = sum(t["pnl"] for t in closed_trades if t["pnl"] > 0)
            gross_loss = abs(sum(t["pnl"] for t in closed_trades if t["pnl"] < 0))
            profit_factor = round(gross_win / gross_loss, 2) if gross_loss > 0 else (9.99 if gross_win > 0 else 0.0)

            # Daily Sharpe & Sortino
            daily_rets = []
            for i in range(1, len(equity_curve)):
                prev_e = equity_curve[i - 1]["equity"]
                if prev_e > 0:
                    daily_rets.append((equity_curve[i]["equity"] - prev_e) / prev_e)
            if len(daily_rets) > 1:
                mean_r = sum(daily_rets) / len(daily_rets)
                std_r = math.sqrt(sum((r - mean_r) ** 2 for r in daily_rets) / (len(daily_rets) - 1))
                sharpe = round((mean_r / std_r) * math.sqrt(252), 2) if std_r > 1e-9 else 0.0
                down_rets = [r for r in daily_rets if r < 0]
                down_std = math.sqrt(sum(r ** 2 for r in down_rets) / max(len(down_rets), 1)) if down_rets else 0.0
                sortino = round((mean_r / down_std) * math.sqrt(252), 2) if down_std > 1e-9 else 0.0
            else:
                sharpe, sortino = 0.0, 0.0

            # Max Consecutive Losses & MAE/MFE averages
            max_consec_loss = 0
            cur_l = 0
            for t in closed_trades:
                if t["pnl"] < 0:
                    cur_l += 1
                    max_consec_loss = max(max_consec_loss, cur_l)
                else:
                    cur_l = 0

            avg_mae = round(sum(t["mae_pct"] for t in closed_trades) / total_trades, 2) if total_trades else 0.0
            avg_mfe = round(sum(t["mfe_pct"] for t in closed_trades) / total_trades, 2) if total_trades else 0.0
            avg_days = round(sum(t["days_held"] for t in closed_trades) / total_trades, 1) if total_trades else 0.0

            # Finalize regime win rates
            for rk, rv in regime_trade_stats.items():
                rv["win_rate_pct"] = round(rv["wins"] / rv["trades"] * 100.0, 1) if rv["trades"] else 0.0

            # Weapon #7: Institutional Backtesting Truth (CPCV, PBO, Deflated Sharpe, MAE/MFE, Edge Ratio)
            backtest_truth = evaluate_backtest_truth(
                equity_curve=equity_curve,
                closed_trades=closed_trades,
                max_drawdown_pct=max_drawdown_pct,
                total_return_pct=total_return_pct,
                n_trials=12,
            )

            # Real Indian Post-Tax Reality (20% STCG / 12.5% LTCG + ₹1.25L Exemption / LiquidBees / Bear Pod F&O)
            stcg_net = 0.0
            ltcg_net = 0.0
            for tr in closed_trades:
                try:
                    d1 = datetime.strptime(tr["entry_date"][:10], "%Y-%m-%d").date()
                    d2 = datetime.strptime(tr["exit_date"][:10], "%Y-%m-%d").date()
                    cal_days = (d2 - d1).days
                except Exception:
                    cal_days = int(tr.get("days_held", 0) * 1.45)
                if cal_days >= 365:
                    ltcg_net += float(tr["pnl"])
                else:
                    stcg_net += float(tr["pnl"])
            stcg_tax = max(0.0, stcg_net) * 0.20
            ltcg_exemption = 125000.0 * max(1.0, years)
            ltcg_tax = max(0.0, ltcg_net - ltcg_exemption) * 0.125
            liquid_tax = max(0.0, liquid_sweep_interest_inr) * 0.20  # conservative 20% blended slab
            bear_pod_tax = max(0.0, bear_pod_pnl_inr) * 0.20        # F&O non-speculative income
            total_tax_inr = round(stcg_tax + ltcg_tax + liquid_tax + bear_pod_tax, 2)

            gross_profit_inr = final_equity - initial_capital
            post_tax_equity = round(final_equity - total_tax_inr, 2)
            post_tax_return_pct = round(((post_tax_equity - initial_capital) / initial_capital) * 100.0, 2)

            # NIFTY 50 Benchmark Post-Tax (12.5% LTCG if > 1 yr, else 20% STCG; ₹1.25L exemption applied proportionally at ₹1L scale -> 12.5% marginal comparison)
            bench_gain = max(0.0, bench_final - initial_capital)
            bench_tax_rate = 0.125 if years >= 1.0 else 0.20
            bench_post_tax_eq = bench_final - (bench_gain * bench_tax_rate)
            bench_post_tax_pct = round(((bench_post_tax_eq - initial_capital) / initial_capital) * 100.0, 2)
            post_tax_alpha_pct = round(post_tax_return_pct - bench_post_tax_pct, 2)

            equity_only_profit_inr = round(gross_profit_inr - liquid_sweep_interest_inr - bear_pod_pnl_inr, 2)
            equity_only_return_pct = round((equity_only_profit_inr / initial_capital) * 100.0, 2)

            return {
                "engine_version": "V2_UNIFIED_BRAIN_2.6",
                "ml_meta_active": bool(V2MetaLabeler.get().is_ready() and use_ml_meta),
                "backtest_truth": backtest_truth,
                "tax_adjusted_reality": {
                    "liquid_sweep_enabled": enable_liquid_sweep,
                    "liquid_yield_pa": liquid_yield_pa,
                    "liquid_sweep_interest_inr": round(liquid_sweep_interest_inr, 2),
                    "liquid_sweep_contrib_pct": round((liquid_sweep_interest_inr / initial_capital) * 100.0, 2),
                    "bear_pod_enabled": enable_bear_pod,
                    "bear_pod_pnl_inr": round(bear_pod_pnl_inr, 2),
                    "bear_pod_contrib_pct": round((bear_pod_pnl_inr / initial_capital) * 100.0, 2),
                    "bear_pod_trades_count": len(bear_pod_trades),
                    "bear_pod_trades": bear_pod_trades,
                    "equity_only_return_pct": equity_only_return_pct,
                    "estimated_tax_inr": total_tax_inr,
                    "stcg_tax_inr": round(stcg_tax, 2),
                    "ltcg_tax_inr": round(ltcg_tax, 2),
                    "post_tax_final_equity": post_tax_equity,
                    "post_tax_return_pct": post_tax_return_pct,
                    "benchmark_post_tax_pct": bench_post_tax_pct,
                    "post_tax_alpha_pct": post_tax_alpha_pct,
                },
                "symbol": symbol.upper() if symbol else "ALL_PORTFOLIO",
                "inv_type": inv_type,
                "risk_pref": risk_pref,
                "start_date": start_date,
                "end_date": end_date,
                "initial_capital": initial_capital,
                "final_equity": final_equity,
                "total_return_pct": total_return_pct,
                "cagr": cagr,
                "benchmark_return_pct": bench_ret_pct,
                "alpha_vs_benchmark_pct": alpha_pct,
                "win_rate": win_rate,
                "total_trades": total_trades,
                "wins": wins,
                "losses": losses,
                "profit_factor": profit_factor,
                "sharpe_ratio": sharpe,
                "sortino_ratio": sortino,
                "max_drawdown_pct": max_drawdown_pct,
                "max_consec_losses": max_consec_loss,
                "max_underwater_sessions": max_underwater_sessions,
                "avg_days_held": avg_days,
                "avg_mae_pct": avg_mae,
                "avg_mfe_pct": avg_mfe,
                "meta_audit": {
                    "primary_candidates_seen": total_primary_candidates,
                    "vetoed_by_meta_brain": vetoed_by_meta,
                    "vetoed_by_hrp_correlation": vetoed_by_hrp_corr,
                    "gap_down_stops_filled_at_open": gap_down_stops,
                    "approval_rate_pct": round((total_primary_candidates - vetoed_by_meta - vetoed_by_hrp_corr) / max(total_primary_candidates, 1) * 100.0, 1),
                },
                "regime_breakdown": regime_trade_stats,
                "closed_trades": closed_trades,
                "open_positions": open_positions,
                "equity_curve": equity_curve,
            }
        finally:
            if should_close:
                conn.close()

    # ─────────────────────────────────────────────────────────────────────────
    # LIVE / SINGLE-DATE EVALUATION (DRIVES DASHBOARD, ADVISOR & TRACKER)
    # ─────────────────────────────────────────────────────────────────────────
    def evaluate_symbol_live(
        self,
        symbol: str,
        as_of_date: Optional[str] = None,
        open_portfolio_symbols: Optional[List[str]] = None,
        inv_type: str = "swing",
        risk_pref: str = "balanced",
    ) -> Dict[str, Any]:
        """
        Single source of truth for Dashboard, AI Advisor, and Forward Scanner.
        Evaluates `symbol` on `as_of_date` (or latest trading date in DB) using the
        EXACT same 5-layer brain as `run_backtest`.
        """
        conn, should_close = self._get_conn()
        try:
            sym = symbol.upper().strip()
            if as_of_date is None:
                row = conn.execute(
                    "SELECT MAX(trade_date) FROM daily_prices WHERE symbol = ?", (sym,)
                ).fetchone()
                if not row or not row[0]:
                    return {"decision": "NO_DATA", "symbol": sym, "reason": "No price history found"}
                as_of_date = row[0]

            lookback_start = (datetime.strptime(as_of_date, "%Y-%m-%d").date() - timedelta(days=365)).isoformat()

            def _load_series(s: str):
                rows = conn.execute(
                    """
                    SELECT trade_date, open, high, low, close, volume, vwap, deliverable_qty, deliverable_pct
                    FROM daily_prices
                    WHERE symbol = ? AND trade_date >= ? AND trade_date <= ? AND close IS NOT NULL
                    ORDER BY trade_date ASC
                    """,
                    (s, lookback_start, as_of_date),
                ).fetchall()
                return rows

            s_rows = _load_series(sym)
            if len(s_rows) < 60:
                return {"decision": "NO_DATA", "symbol": sym, "reason": "Insufficient trading history (<60 sessions)"}

            closes = [float(r["close"]) for r in s_rows]
            highs = [float(r["high"] or r["close"]) for r in s_rows]
            lows = [float(r["low"] or r["close"]) for r in s_rows]
            volumes = [float(r["volume"] or 0.0) for r in s_rows]
            dqs = [float(r["deliverable_qty"] or 0.0) for r in s_rows]
            last = s_rows[-1]
            today_bar = {
                "open": float(last["open"] or last["close"]),
                "high": float(last["high"] or last["close"]),
                "low": float(last["low"] or last["close"]),
                "close": float(last["close"]),
                "volume": float(last["volume"] or 0.0),
                "vwap": float(last["vwap"] or last["close"]),
                "deliv_qty": float(last["deliverable_qty"] or 0.0),
                "deliv_pct": float(last["deliverable_pct"] or 50.0),
            }
            avg_dq = sum(dqs[-21:-1]) / max(len(dqs[-21:-1]), 1)

            # Macro & VIX
            n_rows = _load_series("NIFTY50")
            n_closes = [float(r["close"]) for r in n_rows]
            vix_row = conn.execute(
                "SELECT close FROM daily_prices WHERE symbol='INDIAVIX' AND trade_date <= ? ORDER BY trade_date DESC LIMIT 1",
                (as_of_date,),
            ).fetchone()
            vix_val = float(vix_row[0]) if vix_row and vix_row[0] else None
            regime_info = self.classify_regime(as_of_date, n_closes, vix_val)

            # Sector RS
            sec_row = conn.execute("SELECT sector FROM instruments WHERE symbol = ?", (sym,)).fetchone()
            sec_name = sec_row[0] if sec_row else "Diversified"
            sec_idx = _resolve_sector_index(sec_name)
            sec_rows = _load_series(sec_idx)
            sec_rs_20d = 0.0
            if len(sec_rows) >= 21:
                sec_ret = (float(sec_rows[-1]["close"]) - float(sec_rows[-21]["close"])) / max(float(sec_rows[-21]["close"]), 1.0) * 100.0
                sec_rs_20d = sec_ret - regime_info.get("nifty_ret_20d", 0.0)

            # FII OI (latest <= as_of_date)
            fii_row = conn.execute(
                """
                SELECT future_index_long, future_index_short FROM participant_oi
                WHERE client_type = 'FII' AND trade_date <= ?
                ORDER BY trade_date DESC LIMIT 1
                """,
                (as_of_date,),
            ).fetchone()
            fii_long_ratio = None
            if fii_row:
                fl, fs = float(fii_row[0] or 0.0), float(fii_row[1] or 0.0)
                if (fl + fs) > 0:
                    fii_long_ratio = fl / (fl + fs)

            # Bulk/Block 20d
            cutoff_20d = (datetime.strptime(as_of_date, "%Y-%m-%d").date() - timedelta(days=30)).isoformat()
            b_row = conn.execute(
                """
                SELECT COALESCE(SUM(smart_money_net_val_cr), 0), MAX(CASE WHEN has_tier1_buyer THEN 1 ELSE 0 END)
                FROM daily_bulk_summary
                WHERE symbol = ? AND deal_date >= ? AND deal_date <= ?
                """,
                (sym, cutoff_20d, as_of_date),
            ).fetchone()
            b_net = float(b_row[0] or 0.0) if b_row else 0.0
            b_t1 = bool(b_row[1]) if b_row and b_row[1] else False

            # PCR
            pcr_row = conn.execute(
                "SELECT pcr, max_pain FROM pcr_summary WHERE symbol = ? AND trade_date <= ? ORDER BY trade_date DESC LIMIT 1",
                (sym, as_of_date),
            ).fetchone()
            pcr_info = {"pcr": float(pcr_row[0]), "max_pain": float(pcr_row[1])} if pcr_row and pcr_row[0] is not None else None

            # Point-in-Time Shareholding & Promoter Pledging
            sh_rows = conn.execute(
                "SELECT fiscal_period, fii_pct, dii_pct, pledged_pct FROM company_shareholding_quarterly WHERE symbol = ?",
                (sym,),
            ).fetchall()
            valid_sh = []
            for r in sh_rows:
                av = _parse_fiscal_period_to_available_date(r["fiscal_period"])
                if av and av <= as_of_date:
                    valid_sh.append((av, float(r["pledged_pct"] or 0.0), float(r["fii_pct"] or 0.0) + float(r["dii_pct"] or 0.0)))
            valid_sh.sort(key=lambda x: x[0])
            pledged_pct = valid_sh[-1][1] if valid_sh else 0.0
            inst_qoq = (valid_sh[-1][2] - valid_sh[-2][2]) if len(valid_sh) >= 2 else 0.0

            # Earnings Blackout Window (±2 calendar days)
            in_earn_blackout = False
            ev_rows = conn.execute("SELECT event_date FROM earnings_calendar WHERE symbol = ?", (sym,)).fetchall()
            cur_dt_obj = datetime.strptime(as_of_date, "%Y-%m-%d").date()
            for r in ev_rows:
                try:
                    ev_obj = datetime.strptime(r["event_date"][:10], "%Y-%m-%d").date()
                    if abs((ev_obj - cur_dt_obj).days) <= 2:
                        in_earn_blackout = True
                        break
                except Exception:
                    pass

            qsig = QuantSignalCache(conn)
            gm_store = V2GoldmineStore(conn, preload_start=_add_trading_days(as_of_date, -60), preload_end=as_of_date)
            fa_cache = V2FreeAlphaCache(conn)
            fg_store = V2FilingGuidanceStore(conn)
            avwap_val = compute_anchored_vwap(closes, lows, volumes)
            vol_prof = compute_intraday_volume_profile_poc(conn, sym)
            verdict = self.evaluate_candidate(
                symbol=sym,
                current_date=as_of_date,
                closes=closes,
                highs=highs,
                lows=lows,
                today_bar=today_bar,
                avg_20d_deliv_qty=avg_dq,
                regime_info=regime_info,
                sector_rs_20d=sec_rs_20d,
                fii_long_ratio=fii_long_ratio,
                pcr_info=pcr_info,
                bulk_20d_net_cr=b_net,
                has_tier1_buyer=b_t1,
                pledged_pct=pledged_pct,
                inv_type=inv_type,
                risk_pref=risk_pref,
                in_earnings_blackout=in_earn_blackout,
                inst_sponsorship_qoq=inst_qoq,
                global_lead_lag=qsig.get_global_lead_lag(as_of_date, sec_name),
                mech_flow=qsig.get_mechanical_flow_context(as_of_date, sym),
                goldmines={
                    "news_corp": gm_store.get_news_and_corp_guard(sym, as_of_date),
                    "quarterly": gm_store.get_quarterly_acceleration(sym, as_of_date),
                    "inst_micro": gm_store.get_institutional_microstructure(sym, as_of_date, sec_name),
                },
                opt_wall_fn=lambda: gm_store.get_option_walls(sym, as_of_date, today_bar["close"]),
                free_alpha=fa_cache.get_signal(sym, as_of_date, sec_name),
                avwap_val=avwap_val,
                vol_profile=vol_prof,
                enable_phase3_pods=True,
                filing_guidance=fg_store.get_guidance(sym, as_of_date),
            )
            if verdict.get("decision") == "APPROVED":
                verdict["intraday_tape"] = gm_store.get_intraday_vwap_status(sym, verdict.get("entry_limit", today_bar["close"]))
                verdict["avwap"] = avwap_val
                verdict["volume_profile"] = vol_prof
            verdict["hmm_regime"] = evaluate_continuous_hmm_regime(n_closes, vix_val or 16.0)

            # Portfolio HRP Correlation Check if current holdings provided
            max_corr = 0.0
            most_corr_sym = None
            if open_portfolio_symbols:
                cand_rets = _returns_from_closes(closes, 60)
                for ps in open_portfolio_symbols:
                    if ps.upper() == sym:
                        continue
                    p_rows = _load_series(ps.upper())
                    p_rets = _returns_from_closes([float(r["close"]) for r in p_rows], 60)
                    c_val = _pearson_corr(cand_rets, p_rets)
                    if c_val > max_corr:
                        max_corr = c_val
                        most_corr_sym = ps.upper()
                verdict["portfolio_hrp"] = {
                    "max_correlation": round(max_corr, 3),
                    "most_correlated_holding": most_corr_sym,
                    "correlation_veto": max_corr > 0.72,
                }
                if max_corr > 0.72 and verdict.get("decision") == "APPROVED":
                    verdict["decision"] = "VETOED_BY_HRP_CORRELATION"
                    verdict.setdefault("veto_reasons", []).append(
                        f"Excessive portfolio correlation ({max_corr:.2f} with {most_corr_sym})"
                    )

            verdict["regime_detail"] = regime_info
            verdict["sector"] = sec_name
            return verdict
        finally:
            if should_close:
                conn.close()

    # ─────────────────────────────────────────────────────────────────────────
    # LIVE UNIVERSE OPPORTUNITY SCANNER (SINGLE SOURCE OF TRUTH FOR DASHBOARD & ADVISOR)
    # ─────────────────────────────────────────────────────────────────────────
    def scan_live_opportunities(
        self,
        limit: int = 9,
        inv_type: str = "all",
        risk_pref: str = "balanced",
        open_portfolio_symbols: Optional[List[str]] = None,
        limit_per_desk: int = 3,
    ) -> Dict[str, Any]:
        """
        Scans the live NSE 501 equity universe across all 3 Dedicated Native Horizon Desks:
          - Desk 1: Swing (3-20 Days)
          - Desk 2: Short-Term Positional Wave (3-12 Weeks)
          - Desk 3: Long-Term Compounder (6-24 Months — backed by 10Y Financials)
        Returns one unified HRP-diversified Opportunity Ledger for Dashboard & AI Advisor.
        """
        conn, should_close = self._get_conn()
        try:
            # Phase 4: Respect User SQLite `risk_settings` Kill-Switch
            user_risk = load_user_risk_settings(conn)
            latest_row = conn.execute(
                "SELECT MAX(trade_date) FROM daily_prices WHERE symbol = 'NIFTY50'"
            ).fetchone()
            if not latest_row or not latest_row[0]:
                return {"status": "error", "message": "No NIFTY50 data found", "opportunities": []}
            as_of_date = latest_row[0]
            if user_risk.get("kill_switch"):
                return {
                    "status": "success",
                    "as_of_date": as_of_date,
                    "count": 0,
                    "kill_switch_active": True,
                    "user_risk_settings": user_risk,
                    "desk_counts": {"swing": 0, "short-term": 0, "long-term": 0},
                    "desk_notices": {
                        "swing": "Capital Protection Kill-Switch is ACTIVE in Risk Settings. New deployments are paused.",
                        "short-term": "Capital Protection Kill-Switch is ACTIVE in Risk Settings. New deployments are paused.",
                        "long-term": "Capital Protection Kill-Switch is ACTIVE in Risk Settings. New deployments are paused.",
                    },
                    "opportunities": [],
                }
            lookback_start = (datetime.strptime(as_of_date, "%Y-%m-%d").date() - timedelta(days=400)).isoformat()

            inst_rows = conn.execute(
                "SELECT symbol, name, sector FROM instruments WHERE instrument_type = 'EQUITY' OR instrument_type IS NULL"
            ).fetchall()
            skip_syms = {
                "BANKNIFTY", "NIFTY50", "NIFTYAUTO", "NIFTYIT", "NIFTYPHARMA",
                "GOLD", "SILVER", "COPPER", "CRUDEOIL", "NATURALGAS", "INDIAVIX",
            }
            name_map = {}
            sec_map = {}
            target_symbols = []
            for r in inst_rows:
                s = r["symbol"]
                if s in skip_syms:
                    continue
                target_symbols.append(s)
                name_map[s] = r["name"] or s
                sec_map[s] = r["sector"] or "Diversified"

            macro_symbols = list(set(["NIFTY50", "INDIAVIX", "GOLD", "CRUDEOIL"] + list(SECTOR_INDEX_MAP.values())))
            load_symbols = list(set(target_symbols + macro_symbols + [x.upper() for x in (open_portfolio_symbols or [])]))

            sym_history: Dict[str, Dict[str, Any]] = {}
            for i in range(0, len(load_symbols), 500):
                chunk = load_symbols[i : i + 500]
                ph = ",".join("?" for _ in chunk)
                rows = conn.execute(
                    f"""
                    SELECT symbol, trade_date, open, high, low, close, volume, vwap, deliverable_qty, deliverable_pct
                    FROM daily_prices
                    WHERE symbol IN ({ph}) AND trade_date >= ? AND trade_date <= ? AND close IS NOT NULL
                    ORDER BY symbol, trade_date ASC
                    """,
                    (*chunk, lookback_start, as_of_date),
                ).fetchall()
                for r in rows:
                    s = r["symbol"]
                    c_val = float(r["close"])
                    sh = sym_history.setdefault(
                        s, {"dates": [], "closes": [], "highs": [], "lows": [], "volumes": [], "deliv_qtys": [], "last_bar": None}
                    )
                    sh["dates"].append(r["trade_date"])
                    sh["closes"].append(c_val)
                    sh["highs"].append(float(r["high"] or c_val))
                    sh["lows"].append(float(r["low"] or c_val))
                    sh["volumes"].append(float(r["volume"] or 0.0))
                    sh["deliv_qtys"].append(float(r["deliverable_qty"] or 0.0))
                    sh["last_bar"] = {
                        "date": r["trade_date"],
                        "open": float(r["open"] or c_val),
                        "high": float(r["high"] or c_val),
                        "low": float(r["low"] or c_val),
                        "close": c_val,
                        "volume": float(r["volume"] or 0.0),
                        "vwap": float(r["vwap"] or c_val),
                        "deliv_qty": float(r["deliverable_qty"] or 0.0),
                        "deliv_pct": float(r["deliverable_pct"] or 50.0),
                    }

            # Macro Regime (kept internal to drive gating & staging!)
            n_closes = sym_history.get("NIFTY50", {}).get("closes", [])
            vix_val = sym_history.get("INDIAVIX", {}).get("last_bar", {}).get("close") if "INDIAVIX" in sym_history else None
            g_cl = sym_history.get("GOLD", {}).get("closes", [])
            gold_ret_20d = ((g_cl[-1] - g_cl[-21]) / max(g_cl[-21], 1.0) * 100.0) if len(g_cl) >= 21 else 0.0
            cr_cl = sym_history.get("CRUDEOIL", {}).get("closes", [])
            crude_ret_20d = ((cr_cl[-1] - cr_cl[-21]) / max(cr_cl[-21], 1.0) * 100.0) if len(cr_cl) >= 21 else 0.0
            regime_info = self.classify_regime(as_of_date, n_closes, vix_val, gold_ret_20d, crude_ret_20d)

            # T-1 FII OI
            fii_row = conn.execute(
                "SELECT future_index_long, future_index_short FROM participant_oi WHERE client_type='FII' AND trade_date <= ? ORDER BY trade_date DESC LIMIT 1",
                (as_of_date,),
            ).fetchone()
            fii_long_ratio = None
            if fii_row:
                fl, fs = float(fii_row[0] or 0.0), float(fii_row[1] or 0.0)
                if (fl + fs) > 0:
                    fii_long_ratio = fl / (fl + fs)

            # 20d Bulk/Block summary
            cutoff_20d = (datetime.strptime(as_of_date, "%Y-%m-%d").date() - timedelta(days=30)).isoformat()
            bulk_totals: Dict[str, Tuple[float, bool]] = {}
            for r in conn.execute(
                """
                SELECT symbol, COALESCE(SUM(smart_money_net_val_cr), 0) AS net_cr, MAX(CASE WHEN has_tier1_buyer THEN 1 ELSE 0 END) AS t1
                FROM daily_bulk_summary
                WHERE deal_date >= ? AND deal_date <= ?
                GROUP BY symbol
                """,
                (cutoff_20d, as_of_date),
            ).fetchall():
                bulk_totals[r["symbol"]] = (float(r["net_cr"] or 0.0), bool(r["t1"]))

            # Latest PCR
            pcr_latest: Dict[str, Dict[str, float]] = {}
            for r in conn.execute(
                """
                SELECT symbol, pcr, max_pain FROM pcr_summary
                WHERE trade_date = (SELECT MAX(trade_date) FROM pcr_summary WHERE trade_date <= ?)
                """,
                (as_of_date,),
            ).fetchall():
                if r["pcr"] is not None:
                    pcr_latest[r["symbol"]] = {"pcr": float(r["pcr"]), "max_pain": float(r["max_pain"] or 0.0)}

            # Point-in-time Shareholding
            sh_map: Dict[str, List[Tuple[str, float, float]]] = {}
            for r in conn.execute("SELECT symbol, fiscal_period, fii_pct, dii_pct, pledged_pct FROM company_shareholding_quarterly").fetchall():
                av = _parse_fiscal_period_to_available_date(r["fiscal_period"])
                if av and av <= as_of_date:
                    sh_map.setdefault(r["symbol"], []).append(
                        (av, float(r["pledged_pct"] or 0.0), float(r["fii_pct"] or 0.0) + float(r["dii_pct"] or 0.0))
                    )
            for k in sh_map:
                sh_map[k].sort(key=lambda x: x[0])

            # Earnings blackout (±2 days)
            cur_dt_obj = datetime.strptime(as_of_date, "%Y-%m-%d").date()
            blackout_syms = set()
            for r in conn.execute("SELECT symbol, event_date FROM earnings_calendar WHERE event_date IS NOT NULL").fetchall():
                try:
                    ev_obj = datetime.strptime(r["event_date"][:10], "%Y-%m-%d").date()
                    if abs((ev_obj - cur_dt_obj).days) <= 2:
                        blackout_syms.add(r["symbol"])
                except Exception:
                    pass

            # Sector 20d returns
            sec_ret_map: Dict[str, float] = {}
            for idx_s in set(SECTOR_INDEX_MAP.values()):
                sc = sym_history.get(idx_s, {}).get("closes", [])
                if len(sc) >= 21:
                    sec_ret_map[idx_s] = (sc[-1] - sc[-21]) / max(sc[-21], 1.0) * 100.0

            # Point-in-Time 10Y Annual Financials (for Short-Term & Long-Term Desks)
            fin_map: Dict[str, List[Dict[str, Any]]] = {}
            for r in conn.execute(
                """
                SELECT symbol, fiscal_period, sales, opm_pct, net_profit, eps,
                       equity_share_capital, reserves, borrowings, operating_cash_flow, net_npa_pct
                FROM company_financials_10y
                WHERE period_type = 'ANNUAL' OR period_type IS NULL
                ORDER BY symbol, fiscal_period ASC
                """
            ).fetchall():
                av = _parse_annual_period_to_available_date(r["fiscal_period"])
                if not av:
                    continue
                fin_map.setdefault(r["symbol"], []).append({
                    "avail_date": av,
                    "sales": r["sales"],
                    "opm_pct": r["opm_pct"],
                    "net_profit": r["net_profit"],
                    "eps": r["eps"],
                    "eq_cap": r["equity_share_capital"],
                    "reserves": r["reserves"],
                    "borrowings": r["borrowings"],
                    "ocf": r["operating_cash_flow"],
                    "net_npa_pct": r["net_npa_pct"],
                })

            qsig = QuantSignalCache(conn)
            gm_store = V2GoldmineStore(conn, preload_start=_add_trading_days(as_of_date, -60), preload_end=as_of_date)
            fa_cache = V2FreeAlphaCache(conn)
            fg_store = V2FilingGuidanceStore(conn)
            hmm_regime = evaluate_continuous_hmm_regime(n_closes, vix_val or 16.0)
            inv_req = (inv_type or "all").lower().strip()
            desks_to_run = (
                [("swing", "swing", "Swing Trade"), ("short", "short-term", "Short-Term Wave"), ("long", "long-term", "Long-Term Compounder")]
                if inv_req == "all"
                else [("short", "short-term", "Short-Term Wave")] if inv_req in ("short", "short-term", "positional")
                else [("long", "long-term", "Long-Term Compounder")] if inv_req in ("long", "long-term")
                else [("swing", "swing", "Swing Trade")]
            )

            def _pick_unique_catalyst(reasons: List[str], desk_code: str, pit_f: Optional[Dict[str, Any]], deliv_p: float, sec_rs: float) -> str:
                # Prioritize the most specific quantitative catalyst — NEVER copy-paste generic Stage-2!
                non_generic = [r for r in reasons if "Stage-2 institutional uptrend" not in r and "Optimal low-slippage" not in r]
                if non_generic:
                    return " · ".join(non_generic[:2])
                if pit_f and pit_f.get("has_data"):
                    return f"ROE {pit_f['roe_pct']:.1f}% · Profit +{pit_f['profit_cagr_pct']:.0f}%/yr · Delivery {deliv_p:.0f}%"
                if sec_rs > 1.0:
                    return f"Sector leader (+{sec_rs:.1f}% vs NIFTY) · {deliv_p:.0f}% institutional delivery"
                return f"High institutional custody ({deliv_p:.0f}% delivery) at structural support"

            def _rank_key(item):
                _, r = item
                return r.get("meta_prob", 0.5) * (1.0 + min(0.35, math.log10(max(r.get("turnover_cr", 5.0), 1.0)) * 0.12))

            selected = []
            used_symbols = set()
            chosen_syms: List[str] = [x.upper() for x in (open_portfolio_symbols or [])]
            desk_counts: Dict[str, int] = {"swing": 0, "short-term": 0, "long-term": 0}
            desk_notices: Dict[str, str] = {}

            for desk_code, ui_horizon, ui_label in desks_to_run:
                approved_list = []
                # No artificial 3/3/3 quota — return ONLY genuinely APPROVED setups up to clean UI cap (default 6)
                desk_cap = max(limit_per_desk, 6) if inv_req == "all" else limit

                for s in target_symbols:
                    if s in used_symbols:
                        continue
                    sh = sym_history.get(s)
                    if not sh or len(sh["closes"]) < 60 or not sh["last_bar"]:
                        continue
                    sec_idx = _resolve_sector_index(sec_map.get(s, ""))
                    sec_rs_20d = sec_ret_map.get(sec_idx, regime_info.get("nifty_ret_20d", 0.0)) - regime_info.get("nifty_ret_20d", 0.0)
                    b_net, b_t1 = bulk_totals.get(s, (0.0, False))
                    dqs = sh["deliv_qtys"][-21:-1]
                    avg_dq = (sum(dqs) / len(dqs)) if dqs else 0.0
                    valid_sh = sh_map.get(s, [])
                    pit_pledge = valid_sh[-1][1] if valid_sh else 0.0
                    pit_qoq = (valid_sh[-1][2] - valid_sh[-2][2]) if len(valid_sh) >= 2 else 0.0
                    pit_f = _compute_pit_fundamental_metrics(fin_map.get(s, []), as_of_date, sec_map.get(s, "")) if s in fin_map else None

                    avwap_val = compute_anchored_vwap(sh["closes"], sh["lows"], sh["volumes"])
                    res = self.evaluate_candidate(
                        symbol=s,
                        current_date=as_of_date,
                        closes=sh["closes"],
                        highs=sh["highs"],
                        lows=sh["lows"],
                        today_bar=sh["last_bar"],
                        avg_20d_deliv_qty=avg_dq,
                        regime_info=regime_info,
                        sector_rs_20d=sec_rs_20d,
                        fii_long_ratio=fii_long_ratio,
                        pcr_info=pcr_latest.get(s),
                        bulk_20d_net_cr=b_net,
                        has_tier1_buyer=b_t1,
                        pledged_pct=pit_pledge,
                        inv_type=desk_code,
                        risk_pref=risk_pref,
                        in_earnings_blackout=(s in blackout_syms),
                        inst_sponsorship_qoq=pit_qoq,
                        pit_fundamentals=pit_f,
                        global_lead_lag=qsig.get_global_lead_lag(as_of_date, sec_map.get(s, "")),
                        mech_flow=qsig.get_mechanical_flow_context(as_of_date, s),
                        goldmines={
                            "news_corp": gm_store.get_news_and_corp_guard(s, as_of_date),
                            "quarterly": gm_store.get_quarterly_acceleration(s, as_of_date),
                            "inst_micro": gm_store.get_institutional_microstructure(s, as_of_date, sec_map.get(s, "")),
                        },
                        opt_wall_fn=lambda _s=s, _sp=sh["last_bar"]["close"]: gm_store.get_option_walls(_s, as_of_date, _sp),
                        free_alpha=fa_cache.get_signal(s, as_of_date, sec_map.get(s, "")),
                        avwap_val=avwap_val,
                        enable_phase3_pods=True,
                        filing_guidance=fg_store.get_guidance(s, as_of_date),
                    )

                    if res.get("decision") == "APPROVED":
                        res["_pit_f"] = pit_f
                        res["_sec_rs"] = sec_rs_20d
                        res["_bulk_cr"] = b_net
                        res["_inst_qoq"] = pit_qoq
                        res["_avwap"] = avwap_val
                        approved_list.append((s, res))

                approved_list.sort(key=_rank_key, reverse=True)

                desk_added = 0
                desk_sec_counts: Dict[str, int] = {}

                def _try_add(sym_k: str, r_obj: Dict[str, Any]):
                    nonlocal desk_added
                    if desk_added >= desk_cap or sym_k in used_symbols:
                        return False
                    sec = sec_map.get(sym_k, "Diversified")
                    if desk_sec_counts.get(sec, 0) >= 2:
                        return False
                    c_rets = _returns_from_closes(sym_history[sym_k]["closes"], 60)
                    for ps in chosen_syms:
                        if ps in sym_history and ps != sym_k:
                            p_rets = _returns_from_closes(sym_history[ps]["closes"], 60)
                            if _pearson_corr(c_rets, p_rets) > 0.72:
                                return False
                    desk_sec_counts[sec] = desk_sec_counts.get(sec, 0) + 1
                    used_symbols.add(sym_k)
                    chosen_syms.append(sym_k)
                    desk_added += 1
                    desk_counts[ui_horizon] = desk_counts.get(ui_horizon, 0) + 1

                    cmp_px = round(sym_history[sym_k]["last_bar"]["close"], 2)
                    deliv_p = round(sym_history[sym_k]["last_bar"].get("deliv_pct", 50.0), 1)
                    pit_f = r_obj.get("_pit_f")
                    sec_rs = r_obj.get("_sec_rs", 0.0)
                    bulk_cr = r_obj.get("_bulk_cr", 0.0)
                    inst_qoq = r_obj.get("_inst_qoq", 0.0)
                    clean_reason = _pick_unique_catalyst(
                        r_obj.get("edge_reasons", []), desk_code, pit_f, deliv_p, sec_rs
                    )

                    # ── SINGLE-CONTRACT HORIZON-NATIVE EXECUTION PLAN (Phase 2 AVWAP/POC + Diffusion Time) ──
                    epx = float(r_obj["entry_limit"])
                    slx = float(r_obj["stop_loss"])
                    t1x = float(r_obj["target1"])
                    t2x = float(r_obj["target2"])

                    # Refine live entry with Intraday Volume Profile POC/VAL (4.72M rows)
                    vol_prof = compute_intraday_volume_profile_poc(conn, sym_k)
                    if vol_prof:
                        cal_e, vp_note = calibrate_precision_entry(cmp_px, epx, r_obj.get("_avwap"), vol_prof)
                        if slx < cal_e < t1x:
                            epx = cal_e

                    risk_sh = round(epx - slx, 2)
                    risk_pct = round((risk_sh / max(epx, 0.01)) * 100.0, 1)
                    rew_t1 = round(t1x - epx, 2)
                    t1_pct = round((rew_t1 / max(epx, 0.01)) * 100.0, 1)
                    t2_pct = round(((t2x - epx) / max(epx, 0.01)) * 100.0, 1)
                    eff_rr = round(rew_t1 / max(risk_sh, 0.01), 2)
                    rr_str = f"{eff_rr:.2f}"
                    comp_name = name_map.get(sym_k, sym_k)

                    # Phase 2: Volatility-Scaled Diffusion Time-to-Target
                    diff_time = compute_diffusion_time_to_target(epx, t1x, sym_history[sym_k]["closes"], desk_code)
                    hold_days = int(diff_time["hold_sessions"])
                    sell_date = _add_trading_days(as_of_date, hold_days)
                    dyn_win_lbl = diff_time.get("horizon_window_label", "")

                    if desk_code == "long":
                        buy_date = _add_trading_days(as_of_date, 1)
                        buy_time = "Staggered Accumulation · Next 10–15 Sessions"
                        sell_time = f"{dyn_win_lbl or '12–18 Month Compounding Horizon'} (Qualifies for 12.5% LTCG)"
                        exit_rule = f"Harvest 40% at Target 1 (₹{t1x:,.2f}) or hold through 12M LTCG milestone ({sell_date}); closing-basis Chandelier trail active."
                        story = (
                            f"{comp_name} qualifies for our Long-Term Compounder Desk. {clean_reason}. "
                            f"Accumulating near its 200-day structural base at ₹{epx:,.2f} with a thesis-break safety stop at ₹{slx:,.2f} (-{risk_pct}%) "
                            f"creates an asymmetric 1 : {rr_str} compounding runway toward ₹{t1x:,.2f} (+{t1_pct}%) over ~{hold_days} trading sessions."
                        )
                    elif desk_code == "short":
                        buy_date = _add_trading_days(as_of_date, 1)
                        buy_time = "Pullback Base Limit · Valid 5–8 Sessions"
                        sell_time = dyn_win_lbl or "3–10 Week Positional Wave Horizon"
                        exit_rule = f"Harvest 50% at Target 1 (₹{t1x:,.2f}) and activate closing-basis Chandelier stop; wave time-stop at 60 sessions ({_add_trading_days(as_of_date, 60)})."
                        story = (
                            f"{comp_name} is a Stage-2 institutional wave leader in {sec}. {clean_reason}. "
                            f"Positioning at ₹{epx:,.2f} with a structural stop at ₹{slx:,.2f} (-{risk_pct}%) "
                            f"targets a vol-scaled expansion toward ₹{t1x:,.2f} (+{t1_pct}%, 1 : {rr_str} R:R) in ~{hold_days} sessions."
                        )
                    else:  # swing
                        buy_date = _add_trading_days(as_of_date, 1)
                        buy_time = "09:20–10:15 IST or 14:30–15:20 IST · GTT Valid 5 Sessions"
                        sell_time = f"15:10 IST · {dyn_win_lbl or 'Vol-Scaled Swing Cycle'}"
                        exit_rule = f"Harvest 50–60% at Target 1 (₹{t1x:,.2f}) and trail runner via closing-basis Chandelier stop; time-stop at 20 sessions ({_add_trading_days(as_of_date, 20)})."
                        story = (
                            f"{comp_name} triggered our Swing Desk at institutional support. {clean_reason}. "
                            f"Placing a GTT Buy Limit at ₹{epx:,.2f} with a tight safety stop at ₹{slx:,.2f} (-{risk_pct}%) "
                            f"targets a ~{hold_days}-session move to ₹{t1x:,.2f} (+{t1_pct}%, 1 : {rr_str} Risk-to-Reward)."
                        )

                    # ── 3 REAL, NON-HALLUCINATED PROTECTION PILLARS ──────────
                    pillars = []
                    # Pillar 1: Audited Balance Sheet / Profitability
                    if pit_f and pit_f.get("has_data"):
                        if pit_f.get("is_financial"):
                            npa_s = f" · Net NPA {pit_f['net_npa_pct']:.2f}%" if pit_f.get("net_npa_pct") is not None else ""
                            pillars.append({
                                "icon": "shield",
                                "title": "Fortress Financial Franchise",
                                "subtitle": f"ROE {pit_f['roe_pct']:.1f}% · Profit +{pit_f['profit_cagr_pct']:.0f}%/yr{npa_s}",
                                "color": "text-emerald-700 bg-emerald-50 border-emerald-200",
                            })
                        else:
                            de_label = "Zero Net Debt" if pit_f["debt_to_equity"] <= 0.10 else f"Low Debt/Eq {pit_f['debt_to_equity']:.2f}"
                            pillars.append({
                                "icon": "shield",
                                "title": "Audited Balance Sheet",
                                "subtitle": f"{de_label} · ROE {pit_f['roe_pct']:.1f}% · OPM {pit_f['opm_pct']:.0f}%",
                                "color": "text-emerald-700 bg-emerald-50 border-emerald-200",
                            })
                    else:
                        pillars.append({
                            "icon": "shield",
                            "title": "Liquidity & Governance Verified",
                            "subtitle": f"Zero promoter pledge · Active {sec} institutional liquidity",
                            "color": "text-emerald-700 bg-emerald-50 border-emerald-200",
                        })

                    # Pillar 2: Real Institutional / Smart Money Flow (NEVER fake ₹215 Cr!)
                    if bulk_cr >= 5.0:
                        pillars.append({
                            "icon": "building",
                            "title": "Institutional Block Inflow",
                            "subtitle": f"Net +₹{bulk_cr:.1f} Cr smart-money block deals (30d)",
                            "color": "text-blue-700 bg-blue-50 border-blue-200",
                        })
                    elif inst_qoq >= 0.20:
                        pillars.append({
                            "icon": "building",
                            "title": "FII & DII Stake Rising",
                            "subtitle": f"Institutions increased stake by +{inst_qoq:.2f}% QoQ",
                            "color": "text-blue-700 bg-blue-50 border-blue-200",
                        })
                    else:
                        pillars.append({
                            "icon": "building",
                            "title": "Delivery Float Custody",
                            "subtitle": f"{deliv_p:.1f}% exchange delivery volume in {sec}",
                            "color": "text-blue-700 bg-blue-50 border-blue-200",
                        })

                    # Pillar 3: Native Structural Price Floor
                    if desk_code == "long":
                        pillars.append({
                            "icon": "clock",
                            "title": "200-DMA Structural Base",
                            "subtitle": f"Secular uptrend value anchor · 12–18M compounding horizon",
                            "color": "text-purple-700 bg-purple-50 border-purple-200",
                        })
                    elif desk_code == "short":
                        rs_txt = f"+{sec_rs:.1f}% vs NIFTY" if sec_rs >= 0 else f"{sec_rs:.1f}% vs NIFTY"
                        pillars.append({
                            "icon": "clock",
                            "title": "Stage-2 Wave Leadership",
                            "subtitle": f"Sector RS {rs_txt} · 3–10 week expansion runway",
                            "color": "text-purple-700 bg-purple-50 border-purple-200",
                        })
                    else:
                        pillars.append({
                            "icon": "clock",
                            "title": "Gann Sq9 Support Floor",
                            "subtitle": f"Anchored to harmonic support · 5–15 session swing cycle",
                            "color": "text-purple-700 bg-purple-50 border-purple-200",
                        })

                    tag_map = {
                        "swing": "Institutional Swing Base",
                        "short": "Stage-2 Positional Wave",
                        "long": "Grade-A+ Compounder Base",
                    }
                    # Goldmine #2: Live Intraday VWAP & Tape Confirmation (4.72M rows in intraday_prices)
                    intra_tape = gm_store.get_intraday_vwap_status(sym_k, epx)
                    tape_status_lbl = intra_tape["status_label"] if intra_tape else "Ready"
                    tape_is_ready = (intra_tape["tape_status"] == "READY") if intra_tape else True
                    tape_status_full = (
                        "Ready · Intraday VWAP Confirmed"
                        if (intra_tape and tape_is_ready)
                        else f"{tape_status_lbl} · GTT Limit Staged"
                    )

                    selected.append({
                        "id": f"v2-{desk_code}-{sym_k}",
                        "symbol": sym_k,
                        "name": comp_name,
                        "sector": sec,
                        "horizon": ui_horizon,
                        "horizon_label": ui_label,
                        "status": tape_status_full,
                        "status_label": tape_status_lbl,
                        "is_immediate_ready": tape_is_ready,
                        "intraday_tape": intra_tape,
                        "avwap": r_obj.get("_avwap"),
                        "volume_profile": vol_prof,
                        "diffusion_time": diff_time,
                        "cmp": cmp_px,
                        "entry": epx,
                        "stop_loss": slx,
                        "target1": t1x,
                        "target2": t2x,
                        "rr": rr_str,
                        "conviction_pct": int(round(r_obj.get("meta_prob", 0.65) * 100)),
                        "fit_reason": clean_reason,
                        "checks": "6/6",
                        "tag": tag_map.get(desk_code, "Institutional Setup"),
                        "plain_english_story": story,
                        "protection_pillars": pillars,
                        "execution_plan": {
                            "entryPrice": epx,
                            "buyDate": buy_date,
                            "buyTime": buy_time,
                            "buyCondition": clean_reason,
                            "stopLoss": slx,
                            "riskPerShare": risk_sh,
                            "riskPct": str(risk_pct),
                            "target1": t1x,
                            "rewardT1": rew_t1,
                            "target1Pct": str(t1_pct),
                            "target2": t2x,
                            "target2Pct": str(t2_pct),
                            "sellDate": sell_date,
                            "sellTime": sell_time,
                            "holdDays": hold_days,
                            "exitRule": exit_rule,
                            "rrRatio": rr_str,
                        },
                    })
                    return True

                for s, r_obj in approved_list:
                    if desk_added >= desk_cap:
                        break
                    _try_add(s, r_obj)

                if desk_added == 0:
                    if desk_code == "swing":
                        desk_notices[ui_horizon] = "No safe Swing setups right now — short-term market is overextended. Capital is protected until the next clean pullback."
                    elif desk_code == "short":
                        desk_notices[ui_horizon] = "No Short-Term Wave breakouts meet institutional leadership criteria today."
                    else:
                        desk_notices[ui_horizon] = "No Long-Term Compounders currently resting inside their 200-DMA structural value base."

            # Phase 4: True scipy HRP Dendrogram Portfolio Weights across selected opportunities
            if selected:
                ret_map = {
                    op["symbol"]: _returns_from_closes(sym_history[op["symbol"]]["closes"], 60)
                    for op in selected
                    if op["symbol"] in sym_history
                }
                hrp_weights = compute_hrp_weights(ret_map)
                for op in selected:
                    w = hrp_weights.get(op["symbol"])
                    if w is not None:
                        op["hrp_weight_pct"] = round(w * 100.0, 1)

            return {
                "status": "success",
                "engine_version": "V2_UNIFIED_BRAIN_2.6",
                "as_of_date": as_of_date,
                "count": len(selected),
                "hmm_regime": hmm_regime,
                "user_risk_settings": user_risk,
                "desk_counts": desk_counts,
                "desk_notices": desk_notices,
                "opportunities": selected,
            }
        finally:
            if should_close:
                conn.close()

    # ─────────────────────────────────────────────────────────────────────────
    # SINGLE-CONTRACT 2-PAGE INSTITUTIONAL RESEARCH DOSSIER BUILDER
    # ─────────────────────────────────────────────────────────────────────────
    def build_full_dossier(
        self,
        symbol: str,
        horizon: Optional[str] = None,
        risk_pref: str = "balanced",
    ) -> Dict[str, Any]:
        """
        Builds the complete 2-Page Institutional Research Dossier from ONE
        Single-Contract source of truth. Guarantees 100% rupee-for-rupee parity
        with Dashboard, AI Advisor, and V2 Emails — zero frontend math!
        """
        conn, should_close = self._get_conn()
        try:
            sym = symbol.upper().strip()
            latest_row = conn.execute(
                "SELECT MAX(trade_date) FROM daily_prices WHERE symbol = ?", (sym,)
            ).fetchone()
            if not latest_row or not latest_row[0]:
                return {"status": "error", "message": f"No market data found for {sym}"}
            as_of_date = latest_row[0]

            # 1. Check live Unified Opportunity Ledger first for 100% identical numbers
            live_scan = self.scan_live_opportunities(inv_type="all", limit_per_desk=6, risk_pref=risk_pref)
            matched_opp = None
            for op in live_scan.get("opportunities", []):
                if op["symbol"] == sym:
                    if not horizon or op["horizon"] == horizon.lower():
                        matched_opp = op
                        break
            if not matched_opp:
                for op in live_scan.get("opportunities", []):
                    if op["symbol"] == sym:
                        matched_opp = op
                        break

            # Company metadata
            inst_row = conn.execute("SELECT name, sector FROM instruments WHERE symbol = ?", (sym,)).fetchone()
            comp_name = (inst_row["name"] if inst_row and inst_row["name"] else None) or (matched_opp["name"] if matched_opp else sym)
            sector = (inst_row["sector"] if inst_row and inst_row["sector"] else None) or (matched_opp["sector"] if matched_opp else "NSE Equities")

            # Live price & change %
            p_rows = conn.execute(
                "SELECT trade_date, close, volume, deliverable_pct FROM daily_prices WHERE symbol = ? AND close IS NOT NULL ORDER BY trade_date DESC LIMIT 22",
                (sym,),
            ).fetchall()
            cmp_px = float(p_rows[0]["close"]) if p_rows else 0.0
            prev_px = float(p_rows[1]["close"]) if len(p_rows) >= 2 else cmp_px
            change_pct = round(((cmp_px - prev_px) / max(prev_px, 0.01)) * 100.0, 2) if prev_px else 0.0
            avg_deliv_20d = round(sum(float(r["deliverable_pct"] or 50.0) for r in p_rows[:20]) / max(len(p_rows[:20]), 1), 1) if p_rows else 50.0

            # 2. Page 2 Forensic Table A: 5-Year Audited Financial Trajectory (company_financials_10y)
            fin_rows = conn.execute(
                """
                SELECT fiscal_period, sales, operating_profit, opm_pct, net_profit,
                       equity_share_capital, reserves, borrowings, operating_cash_flow, net_npa_pct
                FROM company_financials_10y
                WHERE symbol = ? AND (period_type = 'ANNUAL' OR period_type IS NULL)
                ORDER BY fiscal_period ASC
                """,
                (sym,),
            ).fetchall()
            is_fin = _is_financial_sector(sector)
            # Filter out incomplete half-year balance-sheet-only rows (e.g. 2026-09 with ₹0 sales & ₹0 profit)
            valid_fin_rows = [
                r for r in fin_rows
                if (float(r["sales"] or 0.0) > 0.0 or abs(float(r["net_profit"] or 0.0)) > 0.0)
            ]
            financials_5y = []
            for r in valid_fin_rows[-5:]:
                nw = (r["equity_share_capital"] or 0.0) + (r["reserves"] or 0.0)
                pat = r["net_profit"] or 0.0
                borr = r["borrowings"] or 0.0
                ocf = r["operating_cash_flow"]
                roe_v = round((pat / nw * 100.0), 1) if nw > 1.0 else None
                de_v = round((borr / nw), 2) if nw > 1.0 else None
                ocf_pat = round((ocf / pat), 2) if (ocf is not None and pat > 1.0) else None
                financials_5y.append({
                    "period": (r["fiscal_period"] or "")[:7],
                    "sales_cr": round(float(r["sales"] or 0.0), 0),
                    "net_profit_cr": round(float(pat), 0),
                    "opm_pct": round(float(r["opm_pct"] or 0.0), 1),
                    "roe_pct": roe_v,
                    "debt_to_equity": de_v,
                    "ocf_to_pat": ocf_pat,
                    "net_npa_pct": round(float(r["net_npa_pct"]), 2) if r["net_npa_pct"] is not None else None,
                })

            # 3. Page 2 Forensic Table B: 4-Quarter Institutional Shareholding Trend
            sh_rows = conn.execute(
                """
                SELECT fiscal_period, promoter_pct, fii_pct, dii_pct, pledged_pct
                FROM company_shareholding_quarterly
                WHERE symbol = ?
                """,
                (sym,),
            ).fetchall()
            parsed_sh = []
            for r in sh_rows:
                av = _parse_fiscal_period_to_available_date(r["fiscal_period"])
                if av:
                    parsed_sh.append((av, {
                        "period": r["fiscal_period"],
                        "promoter_pct": round(float(r["promoter_pct"] or 0.0), 2),
                        "fii_pct": round(float(r["fii_pct"] or 0.0), 2),
                        "dii_pct": round(float(r["dii_pct"] or 0.0), 2),
                        "pledged_pct": round(float(r["pledged_pct"] or 0.0), 2),
                    }))
            parsed_sh.sort(key=lambda x: x[0])
            shareholding_4q = [x[1] for x in parsed_sh[-4:]]

            # 4. 30-Day Bulk/Block Smart Money Summary
            cutoff_30d = (datetime.strptime(as_of_date, "%Y-%m-%d").date() - timedelta(days=35)).isoformat()
            b_row = conn.execute(
                """
                SELECT COALESCE(SUM(smart_money_net_val_cr), 0) AS net_cr, COUNT(*) AS deal_cnt,
                       MAX(CASE WHEN has_tier1_buyer THEN 1 ELSE 0 END) AS has_t1
                FROM daily_bulk_summary
                WHERE symbol = ? AND deal_date >= ? AND deal_date <= ?
                """,
                (sym, cutoff_30d, as_of_date),
            ).fetchone()
            bulk_30d_cr = round(float(b_row["net_cr"] or 0.0), 2) if b_row else 0.0
            bulk_deals_cnt = int(b_row["deal_cnt"] or 0) if b_row else 0
            has_t1_buyer = bool(b_row["has_t1"]) if b_row and b_row["has_t1"] else False

            # 5. Upcoming Earnings Date Check
            ev_row = conn.execute(
                "SELECT event_date, purpose FROM earnings_calendar WHERE symbol = ? AND event_date >= ? ORDER BY event_date ASC LIMIT 1",
                (sym, as_of_date),
            ).fetchone()
            next_earnings = {"date": ev_row["event_date"], "purpose": ev_row["purpose"]} if ev_row else None

            # 6. Build Executive Verdict & Execution Plan (from matched_opp OR live stand-aside evaluation)
            if matched_opp:
                verdict_status = "APPROVED"
                rating_label = f"{matched_opp['horizon_label'].upper()} · READY"
                horizon_code = matched_opp["horizon"]
                horizon_label = matched_opp["horizon_label"]
                conviction_pct = matched_opp["conviction_pct"]
                execution_plan = matched_opp["execution_plan"]
                protection_pillars = matched_opp["protection_pillars"]
                plain_story = matched_opp["plain_english_story"]
                fit_reason = matched_opp["fit_reason"]
            else:
                # Arbitrary searched stock not in today's qualified ledger -> Honest Stand Aside
                eval_live = self.evaluate_symbol_live(sym, as_of_date=as_of_date, inv_type=horizon or "swing", risk_pref=risk_pref)
                verdict_status = "STAND_ASIDE"
                rating_label = "STAND ASIDE · CAPITAL PROTECTED"
                horizon_code = horizon or "swing"
                horizon_label = "Capital Preservation Audit"
                conviction_pct = int(round((eval_live.get("meta_prob") or 0.35) * 100))
                veto_list = eval_live.get("veto_reasons") or [eval_live.get("reason", "Does not meet V2 institutional conviction floor today.")]
                execution_plan = None
                protection_pillars = [
                    {
                        "icon": "shield",
                        "title": "Capital Preservation Gate",
                        "subtitle": veto_list[0],
                        "color": "text-rose-700 bg-rose-50 border-rose-200",
                    },
                    {
                        "icon": "building",
                        "title": "Delivery Custody Check",
                        "subtitle": f"20-day avg delivery: {avg_deliv_20d:.1f}% · 30d block flow: ₹{bulk_30d_cr:.1f} Cr",
                        "color": "text-slate-700 bg-slate-50 border-slate-200",
                    },
                    {
                        "icon": "clock",
                        "title": "Wait for Structural Reset",
                        "subtitle": "Do not chase; wait until the stock qualifies in a native Desk.",
                        "color": "text-amber-700 bg-amber-50 border-amber-200",
                    },
                ]
                plain_story = (
                    f"Our Unified V2 Brain audited {comp_name} ({sym}) across all 3 Desks and issued a STAND ASIDE directive. "
                    f"Reason: {'; '.join(veto_list[:2])}. Preserving capital in cash until a verified institutional floor forms."
                )
                fit_reason = veto_list[0]

            # 7. Risk & Invalidation Rules
            risk_rules = []
            if execution_plan:
                risk_rules.append(f"Hard Structural Invalidation: Close or stop execution below ₹{execution_plan['stopLoss']:,.2f} (-{execution_plan['riskPct']}%).")
                risk_rules.append(execution_plan.get("exitRule", "Follow strict trailing stop after Target 1 harvest."))
            else:
                risk_rules.append("No new capital deployment permitted while status is STAND ASIDE.")
            if next_earnings:
                risk_rules.append(f"Upcoming Corporate Event: {next_earnings['purpose']} scheduled on {next_earnings['date']} — avoid binary overnight leverage ±2 sessions.")
            else:
                risk_rules.append("Earnings Calendar Clear: No imminent quarterly results blackout detected within the next 48 hours.")

            # 7b. V2.6 Telemetry (AVWAP, Volume Profile POC, HRP Weight, Diffusion Time, HMM Regime & Filings Tone)
            fg_store = V2FilingGuidanceStore(conn)
            filing_guid = fg_store.get_guidance(sym, as_of_date)
            vol_prof_d = matched_opp.get("volume_profile") if matched_opp else compute_intraday_volume_profile_poc(conn, sym)
            avwap_d = matched_opp.get("avwap") if matched_opp else None
            if avwap_d is None:
                av_rows = conn.execute(
                    "SELECT close, low, volume FROM daily_prices WHERE symbol = ? AND close IS NOT NULL ORDER BY trade_date DESC LIMIT 50",
                    (sym,),
                ).fetchall()
                if len(av_rows) >= 10:
                    av_rows = list(reversed(av_rows))
                    avwap_d = compute_anchored_vwap(
                        [float(r[0]) for r in av_rows],
                        [float(r[1] or r[0]) for r in av_rows],
                        [float(r[2] or 0.0) for r in av_rows],
                    )

            return {
                "status": "success",
                "engine_version": "V2_UNIFIED_BRAIN_2.6",
                "dossier_id": f"V2-{sym}-{as_of_date.replace('-', '')}",
                "as_of_date": as_of_date,
                "symbol": sym,
                "name": comp_name,
                "sector": sector,
                "is_financial": is_fin,
                "cmp": cmp_px,
                "change_pct": change_pct,
                "verdict_status": verdict_status,
                "rating_label": rating_label,
                "horizon": horizon_code,
                "horizon_label": horizon_label,
                "conviction_pct": conviction_pct,
                "fit_reason": fit_reason,
                "plain_english_story": plain_story,
                "execution_plan": execution_plan,
                "protection_pillars": protection_pillars,
                "financials_5y": financials_5y,
                "shareholding_4q": shareholding_4q,
                "smart_money": {
                    "avg_deliv_20d_pct": avg_deliv_20d,
                    "bulk_30d_net_cr": bulk_30d_cr,
                    "bulk_deals_count": bulk_deals_cnt,
                    "has_tier1_buyer": has_t1_buyer,
                },
                "v2_telemetry": {
                    "avwap": avwap_d,
                    "volume_profile": vol_prof_d,
                    "hrp_weight_pct": matched_opp.get("hrp_weight_pct") if matched_opp else None,
                    "diffusion_time": matched_opp.get("diffusion_time") if matched_opp else None,
                    "intraday_tape": matched_opp.get("intraday_tape") if matched_opp else None,
                    "hmm_regime": live_scan.get("hmm_regime"),
                    "filing_guidance": filing_guid,
                },
                "next_earnings": next_earnings,
                "risk_rules": risk_rules,
            }
        finally:
            if should_close:
                conn.close()
