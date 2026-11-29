"""
core/v2_email_engine.py — Multi-Tenant Personalized V2 Institutional Email & Outbox Engine
=========================================================================================
Architectural Principles (Fixes Flaws #1, #2, #8, #10, #11):
  1. STRICT 1-TO-1 PRIVACY: Every email is addressed to EXACTLY ONE user (`To: user@domain`).
     Zero shared recipient lists, zero cross-user PII leakage.
  2. PER-USER PERSONALIZATION: Shared Market Brain scan runs ONCE, then fans out per user using
     THAT user's `risk_profiles` (capital, excluded_sectors, preferred_sectors, horizon_weights),
     `risk_settings` (capital, max_risk_pct, kill_switch), open `positions`, `watchlists`,
     `user_mobile_pins`, and `user_safety_pings`.
  3. REAL PORTFOLIO MATH: Zero hardcoded fake alpha numbers. Every Sunday review & exit alert
     uses THAT user's actual open holdings, real P&L, and real position sizing.
  4. RBAC ENTITLEMENTS + PREFERENCES + SIGNED UNSUBSCRIBE: Enforces `users.role`
     (FREE / PREMIUM / ELITE / ADMIN), `notification_preferences`, daily rate caps, and includes
     HMAC-SHA256 signed 1-click unsubscribe links + `List-Unsubscribe` headers.
  5. DECOUPLED OUTBOX QUEUE + MULTI-PROVIDER DELIVERY: Enqueues into `notification_outbox` in
     the isolated User OLTP DB (`app_users.db` / PostgreSQL) and delivers via Resend HTTP API,
     Brevo HTTP API, or Gmail SMTP fallback with 3x retry + Dead-Letter isolation.
"""

import base64
from datetime import date, datetime, timezone
from email.mime.application import MIMEApplication
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
import hashlib
import json
import os
import smtplib
import sqlite3
from typing import Any, Dict, List, Optional, Set, Tuple
import urllib.request

from core.auth import sign_unsubscribe_token
from core.notifier import _load_cfg
from core.paths import DB_PATH
from core.user_store import (
    _row_to_dict,
    get_user_db_connection,
    get_user_notification_prefs,
    init_user_oltp_schema,
)
from core.v2_dossier_pdf import render_dossier_pdf_bytes
from core.v2_unified_brain import V2UnifiedBrain

APP_BASE_URL = (
    os.environ.get("V2_APP_BASE_URL")
    or os.environ.get("CLOUD_APP_URL")
    or os.environ.get("HF_SPACE_URL")
    or "https://vprofitables-v2-hyper.onrender.com"
).rstrip("/")

# RBAC tier entitlements for the 7 V2 email archetypes
ROLE_EMAIL_ENTITLEMENTS: Dict[str, Set[str]] = {
    "FREE": {"sunday_review"},
    "USER": {"sunday_review"},
    "PREMIUM": {"daily_brief", "portfolio_exits", "earnings_alerts", "sunday_review"},
    "ELITE": {
        "daily_brief",
        "execution_triggers",
        "portfolio_exits",
        "earnings_alerts",
        "sunday_review",
        "tier1_flashes",
    },
    "ADMIN": {
        "daily_brief",
        "execution_triggers",
        "portfolio_exits",
        "earnings_alerts",
        "sunday_review",
        "tier1_flashes",
    },
}


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _parse_json_list(raw: Any) -> List[str]:
    if not raw:
        return []
    if isinstance(raw, list):
        return [str(x).strip() for x in raw if str(x).strip()]
    try:
        v = json.loads(str(raw))
        if isinstance(v, list):
            return [str(x).strip() for x in v if str(x).strip()]
    except Exception:
        pass
    return []


def _parse_json_dict(raw: Any) -> Dict[str, Any]:
    if not raw:
        return {}
    if isinstance(raw, dict):
        return raw
    try:
        v = json.loads(str(raw))
        return v if isinstance(v, dict) else {}
    except Exception:
        return {}


def _unsubscribe_url(user_id: str) -> str:
    sig = sign_unsubscribe_token(user_id)
    return f"{APP_BASE_URL}/api/v2/notifications/unsubscribe?uid={user_id}&sig={sig}"


# ─────────────────────────────────────────────────────────────────────────────
# SHARED APPLE / PRIVATE-WEALTH CLEAN HTML SHELL (WITH SIGNED UNSUBSCRIBE)
# ─────────────────────────────────────────────────────────────────────────────
def _wrap_html_shell(
    badge_text: str,
    badge_bg: str,
    badge_fg: str,
    headline: str,
    subheadline: str,
    body_html: str,
    cta_label: str = "Open Vprofitables Dashboard →",
    cta_url: str = f"{APP_BASE_URL}/#/my-dashboard",
    user_id: Optional[str] = None,
    recipient_name: Optional[str] = None,
) -> str:
    today_label = datetime.now().strftime("%d %b %Y · %I:%M %p IST")
    greeting = f"Prepared exclusively for <strong>{recipient_name}</strong> · " if recipient_name else ""
    unsub_link = _unsubscribe_url(user_id) if user_id else f"{APP_BASE_URL}/#/settings"
    unsub_html = (
        f' · <a href="{unsub_link}" style="color:#64748b;text-decoration:underline;">Unsubscribe (1-Click)</a>'
        if user_id
        else ""
    )
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>{headline}</title>
</head>
<body style="margin:0;padding:0;background-color:#f1f5f9;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif;color:#0f172a;">
  <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="background-color:#f1f5f9;padding:24px 12px;">
    <tr>
      <td align="center">
        <table role="presentation" width="640" cellspacing="0" cellpadding="0" style="max-width:640px;width:100%;background-color:#ffffff;border-radius:16px;overflow:hidden;border:1px solid #e2e8f0;box-shadow:0 4px 20px rgba(15,23,42,0.06);">
          <tr>
            <td style="background-color:#0b1220;padding:18px 28px;border-bottom:2px solid #c8a253;">
              <table width="100%" cellspacing="0" cellpadding="0">
                <tr>
                  <td style="font-size:17px;font-weight:900;color:#ffffff;letter-spacing:2px;">VPROFITABLES</td>
                  <td align="right" style="font-size:11px;color:#94a3b8;font-family:Consolas,monospace;">{today_label}</td>
                </tr>
              </table>
            </td>
          </tr>
          <tr>
            <td style="padding:26px 28px 18px 28px;border-bottom:1px solid #f1f5f9;">
              <span style="display:inline-block;font-size:10px;font-weight:800;letter-spacing:0.6px;text-transform:uppercase;padding:4px 10px;border-radius:999px;background-color:{badge_bg};color:{badge_fg};margin-bottom:10px;">
                {badge_text}
              </span>
              <h1 style="margin:0 0 6px 0;font-size:22px;line-height:1.25;font-weight:800;color:#0f172a;">{headline}</h1>
              <p style="margin:0;font-size:13px;line-height:1.5;color:#475569;">{greeting}{subheadline}</p>
            </td>
          </tr>
          <tr>
            <td style="padding:22px 28px;">{body_html}</td>
          </tr>
          <tr>
            <td align="center" style="padding:6px 28px 28px 28px;">
              <a href="{cta_url}" style="display:inline-block;background-color:#0f172a;color:#ffffff;text-decoration:none;font-size:13px;font-weight:700;padding:12px 26px;border-radius:10px;">{cta_label}</a>
            </td>
          </tr>
          <tr>
            <td style="background-color:#f8fafc;padding:16px 28px;border-top:1px solid #e2e8f0;font-size:11px;color:#64748b;line-height:1.5;">
              <strong>Vprofitables V2</strong> · Private Institutional Research &amp; Execution Desk{unsub_html}<br />
              <span style="color:#94a3b8;">Disclaimer: For systematic equity research and educational decision-support purposes only; not personalized investment advice under SEBI (IA) Regulations, 2013.</span>
            </td>
          </tr>
        </table>
      </td>
    </tr>
  </table>
</body>
</html>"""


def _render_3box_flight_plan(ep: Dict[str, Any], shares: Optional[int] = None) -> str:
    alloc_line = f"<div style='font-size:11px;color:#475569;margin-top:4px;'>Sized for you: <strong>{shares} shares</strong></div>" if shares else ""
    return f"""
    <table width="100%" cellspacing="0" cellpadding="0" style="margin:14px 0;">
      <tr>
        <td width="32%" valign="top" style="background:#eff6ff;border:1px solid #bfdbfe;border-radius:10px;padding:12px;">
          <div style="font-size:10px;font-weight:800;color:#1d4ed8;text-transform:uppercase;">1. Buy Limit</div>
          <div style="font-size:18px;font-weight:900;color:#0f172a;font-family:Consolas,monospace;margin-top:4px;">₹{float(ep.get('entryPrice', 0)):,.2f}</div>
          <div style="font-size:10px;color:#1e40af;margin-top:3px;">{ep.get('buyDate','')} · {ep.get('buyTime','')}</div>
          {alloc_line}
        </td>
        <td width="2%"></td>
        <td width="32%" valign="top" style="background:#ecfdf5;border:1px solid #a7f3d0;border-radius:10px;padding:12px;">
          <div style="font-size:10px;font-weight:800;color:#047857;text-transform:uppercase;">2. Target 1</div>
          <div style="font-size:18px;font-weight:900;color:#047857;font-family:Consolas,monospace;margin-top:4px;">₹{float(ep.get('target1', 0)):,.2f}</div>
          <div style="font-size:10px;color:#065f46;margin-top:3px;">Runner T2: ₹{float(ep.get('target2', ep.get('target1', 0))):,.2f}</div>
        </td>
        <td width="2%"></td>
        <td width="32%" valign="top" style="background:#fff1f2;border:1px solid #fecdd3;border-radius:10px;padding:12px;">
          <div style="font-size:10px;font-weight:800;color:#be123c;text-transform:uppercase;">3. Safety Stop</div>
          <div style="font-size:18px;font-weight:900;color:#be123c;font-family:Consolas,monospace;margin-top:4px;">₹{float(ep.get('stopLoss', 0)):,.2f}</div>
          <div style="font-size:10px;color:#881337;margin-top:3px;">R:R <strong>1 : {ep.get('rrRatio', 2.0)}</strong></div>
        </td>
      </tr>
    </table>"""


# ─────────────────────────────────────────────────────────────────────────────
# PER-USER CONTEXT LOADER (ISOLATED PER TENANT)
# ─────────────────────────────────────────────────────────────────────────────
def load_user_personalization_context(
    user_conn,
    user_id: str,
    price_map: Optional[Dict[str, float]] = None,
) -> Optional[Dict[str, Any]]:
    urow = user_conn.execute(
        "SELECT id, email, display_name, role FROM users WHERE id = ?", (user_id,)
    ).fetchone()
    if not urow:
        return None
    u = _row_to_dict(urow)
    role = str(u.get("role") or "FREE").strip().upper()
    if role == "USER":
        role = "FREE"
    display_name = (u.get("display_name") or (u.get("email") or "Investor").split("@")[0]).strip()

    prow = user_conn.execute("SELECT * FROM risk_profiles WHERE user_id = ?", (user_id,)).fetchone()
    prof = _row_to_dict(prow) if prow else {}

    rrow = user_conn.execute(
        "SELECT * FROM risk_settings WHERE user_id = ? ORDER BY id DESC LIMIT 1", (user_id,)
    ).fetchone()
    rset = _row_to_dict(rrow) if rrow else {}

    capital = float(rset.get("capital") or prof.get("starting_capital") or 100000.0)
    max_risk_pct = float(rset.get("max_risk_pct") or 1.5)
    max_pos_pct = float(rset.get("max_position_pct") or prof.get("max_position_pct") or 15.0)
    kill_switch = bool(rset.get("kill_switch", 0))

    excluded_sectors = {s.lower() for s in _parse_json_list(prof.get("excluded_sectors"))}
    preferred_sectors = {s.lower() for s in _parse_json_list(prof.get("preferred_sectors"))}
    horizon_weights = _parse_json_dict(prof.get("horizon_weights"))

    # User's open positions (strictly via portfolios.user_id = user_id)
    pos_rows = user_conn.execute(
        """
        SELECT p.id, p.symbol, p.inv_type, p.entry_price, p.shares, p.stop_loss, p.target1, p.target2, p.entry_date
        FROM positions p
        INNER JOIN portfolios pf ON p.portfolio_id = pf.id
        WHERE pf.user_id = ? AND UPPER(COALESCE(p.status, 'OPEN')) = 'OPEN'
        """,
        (user_id,),
    ).fetchall()
    positions = []
    held_symbols: Set[str] = set()
    total_invested = 0.0
    total_mv = 0.0
    for pr in pos_rows:
        pd = _row_to_dict(pr)
        sym = str(pd.get("symbol", "")).upper().strip()
        ep = float(pd.get("entry_price") or 0.0)
        qty = int(pd.get("shares") or 0)
        cmp_px = float((price_map or {}).get(sym, ep) or ep)
        inv = ep * qty
        mv = cmp_px * qty
        pnl = mv - inv
        pnl_pct = round((pnl / inv) * 100.0, 2) if inv > 0 else 0.0
        total_invested += inv
        total_mv += mv
        held_symbols.add(sym)
        positions.append({**pd, "symbol": sym, "cmp": cmp_px, "invested": round(inv, 2), "mv": round(mv, 2), "pnl": round(pnl, 2), "pnl_pct": pnl_pct})

    # User's watchlists, mobile pins, and safety pings
    watched_symbols: Set[str] = set()
    for sql in (
        "SELECT ws.symbol FROM watchlist_stocks ws INNER JOIN watchlists w ON ws.watchlist_id = w.id WHERE w.user_id = ?",
        "SELECT symbol FROM user_mobile_pins WHERE user_id = ?",
        "SELECT symbol FROM user_safety_pings WHERE user_id = ? AND UPPER(COALESCE(status,'ACTIVE')) = 'ACTIVE'",
        "SELECT symbol FROM price_alerts WHERE user_id = ? AND UPPER(COALESCE(status,'ACTIVE')) = 'ACTIVE'",
    ):
        try:
            for r in user_conn.execute(sql, (user_id,)).fetchall():
                sym = str((_row_to_dict(r).get("symbol") if isinstance(r, (dict, sqlite3.Row)) else r[0]) or "").upper().strip()
                if sym:
                    watched_symbols.add(sym)
        except Exception:
            pass

    prefs = get_user_notification_prefs(user_conn, user_id)
    entitlements = ROLE_EMAIL_ENTITLEMENTS.get(role, ROLE_EMAIL_ENTITLEMENTS["FREE"])

    return {
        "user_id": user_id,
        "email": str(u.get("email") or "").strip(),
        "display_name": display_name,
        "role": role,
        "entitlements": entitlements,
        "prefs": prefs,
        "capital": capital,
        "max_risk_pct": max_risk_pct,
        "max_pos_pct": max_pos_pct,
        "kill_switch": kill_switch,
        "risk_comfort": str(prof.get("risk_comfort") or "balanced").lower(),
        "investment_horizon": str(prof.get("investment_horizon") or "all").lower(),
        "horizon_weights": horizon_weights,
        "excluded_sectors": excluded_sectors,
        "preferred_sectors": preferred_sectors,
        "positions": positions,
        "held_symbols": held_symbols,
        "watched_symbols": watched_symbols,
        "tracked_symbols": held_symbols | watched_symbols,
        "portfolio_summary": {
            "open_count": len(positions),
            "invested": round(total_invested, 2),
            "market_value": round(total_mv, 2),
            "unrealized_pnl": round(total_mv - total_invested, 2),
            "unrealized_pnl_pct": round(((total_mv - total_invested) / total_invested) * 100.0, 2) if total_invested > 0 else 0.0,
        },
    }


def _size_shares_for_user(entry_px: float, stop_px: float, capital: float, max_risk_pct: float, max_pos_pct: float) -> int:
    if entry_px <= 0:
        return 0
    risk_budget = capital * (max_risk_pct / 100.0)
    risk_per_share = max(entry_px - stop_px, entry_px * 0.02)
    qty_by_risk = int(risk_budget // risk_per_share)
    qty_by_cap = int((capital * (max_pos_pct / 100.0)) // entry_px)
    return max(1, min(qty_by_risk, qty_by_cap)) if qty_by_cap > 0 else 0


def _filter_opportunities_for_user(
    shared_opps: List[Dict[str, Any]],
    uctx: Dict[str, Any],
    sector_map: Dict[str, str],
) -> List[Dict[str, Any]]:
    excl = uctx["excluded_sectors"]
    pref = uctx["preferred_sectors"]
    tracked = uctx["tracked_symbols"]
    filtered = []
    for o in shared_opps:
        sym = str(o.get("symbol", "")).upper().strip()
        sec = str(o.get("sector") or sector_map.get(sym) or "Diversified").strip()
        if sec.lower() in excl:
            continue
        is_pref = sec.lower() in pref
        is_tracked = sym in tracked
        ep = float(o.get("entry") or 0.0)
        sl = float(o.get("stop_loss") or (ep * 0.94))
        qty = _size_shares_for_user(ep, sl, uctx["capital"], uctx["max_risk_pct"], uctx["max_pos_pct"])
        tag = "IN YOUR PORTFOLIO/WATCHLIST" if is_tracked else ("PREFERRED SECTOR" if is_pref else "")
        filtered.append({
            **o,
            "sector": sec,
            "user_qty": qty,
            "user_tag": tag,
            "_priority": (2 if is_tracked else 0) + (1 if is_pref else 0),
        })
    filtered.sort(key=lambda x: (-x["_priority"], -float(x.get("conviction_score") or x.get("score") or 0)))
    return filtered


# ─────────────────────────────────────────────────────────────────────────────
# PERSONALIZED EMAIL BUILDERS (#1 - #7)
# ─────────────────────────────────────────────────────────────────────────────
def build_personalized_email_1_daily_brief(
    uctx: Dict[str, Any],
    shared_scan: Dict[str, Any],
    sector_map: Dict[str, str],
) -> Tuple[str, str]:
    all_opps = shared_scan.get("opportunities", [])
    personal_opps = _filter_opportunities_for_user(all_opps, uctx, sector_map)

    if uctx["kill_switch"]:
        ks_banner = """
        <div style="background:#fff1f2;border:1px solid #fecdd3;border-radius:10px;padding:12px 14px;margin-bottom:14px;font-size:12px;color:#9f1239;">
          <strong>Your Risk Shield Kill-Switch is ACTIVE:</strong> New entries are paused on your account. Showing monitoring watchlist only.
        </div>"""
    else:
        ks_banner = ""

    rows_html = ""
    for o in personal_opps[:8]:
        tag_html = (
            f'<span style="font-size:9px;font-weight:800;background:#fef3c7;color:#92400e;padding:2px 6px;border-radius:4px;margin-left:6px;">{o["user_tag"]}</span>'
            if o.get("user_tag")
            else ""
        )
        rows_html += f"""
        <tr>
          <td style="padding:10px 8px;border-bottom:1px solid #f1f5f9;">
            <strong>{o['symbol']}</strong> <span style="font-size:10px;color:#64748b;">({o['sector']})</span>{tag_html}
            <div style="font-size:11px;color:#475569;margin-top:2px;">{o.get('horizon_label', o.get('horizon', 'Swing'))} · Sized Qty: <strong>{o['user_qty']} sh</strong> (on ₹{uctx['capital']:,.0f})</div>
          </td>
          <td align="right" style="padding:10px 8px;border-bottom:1px solid #f1f5f9;font-family:Consolas,monospace;font-size:12px;">
            Buy ₹{float(o.get('entry', 0)):,.2f}<br />
            <span style="color:#047857;">T1 ₹{float(o.get('target1', o.get('target_1', 0))):,.2f}</span> · <span style="color:#be123c;">SL ₹{float(o.get('stop_loss', 0)):,.2f}</span>
          </td>
        </tr>"""

    if not rows_html:
        rows_html = """<tr><td colspan="2" style="padding:14px;text-align:center;color:#64748b;font-size:12px;">No setups matched your sector exclusions &amp; risk filters today. Cash remains safely parked.</td></tr>"""

    ps = uctx["portfolio_summary"]
    excl_note = f" · Excluded: {', '.join(sorted(uctx['excluded_sectors'])).title()}" if uctx["excluded_sectors"] else ""
    body = f"""
    {ks_banner}
    <table width="100%" cellspacing="0" cellpadding="0" style="margin-bottom:16px;">
      <tr>
        <td width="32%" style="background:#f8fafc;border:1px solid #e2e8f0;border-radius:10px;padding:10px;text-align:center;">
          <div style="font-size:10px;color:#64748b;font-weight:700;text-transform:uppercase;">Your Capital</div>
          <div style="font-size:16px;font-weight:900;color:#0f172a;font-family:Consolas,monospace;margin-top:3px;">₹{uctx['capital']:,.0f}</div>
        </td>
        <td width="2%"></td>
        <td width="32%" style="background:#f8fafc;border:1px solid #e2e8f0;border-radius:10px;padding:10px;text-align:center;">
          <div style="font-size:10px;color:#64748b;font-weight:700;text-transform:uppercase;">Open Holdings</div>
          <div style="font-size:16px;font-weight:900;color:#0f172a;font-family:Consolas,monospace;margin-top:3px;">{ps['open_count']} ({ps['unrealized_pnl_pct']:+.2f}%)</div>
        </td>
        <td width="2%"></td>
        <td width="32%" style="background:#f8fafc;border:1px solid #e2e8f0;border-radius:10px;padding:10px;text-align:center;">
          <div style="font-size:10px;color:#64748b;font-weight:700;text-transform:uppercase;">Matched Setups</div>
          <div style="font-size:16px;font-weight:900;color:#059669;font-family:Consolas,monospace;margin-top:3px;">{len(personal_opps)}</div>
        </td>
      </tr>
    </table>
    <div style="font-size:11px;color:#64748b;margin-bottom:10px;">
      Personalized for your <strong>{uctx['risk_comfort'].title()}</strong> mandate ({uctx['max_risk_pct']}% risk/trade{excl_note}).
    </div>
    <table width="100%" cellspacing="0" cellpadding="0" style="border:1px solid #e2e8f0;border-radius:10px;overflow:hidden;">
      {rows_html}
    </table>"""

    today_str = date.today().isoformat()
    subject = f"[Vprofitables V2] {uctx['display_name']}'s Personalized Brief ({today_str}) — {len(personal_opps)} Matched Setups"
    html = _wrap_html_shell(
        badge_text=f"PERSONALIZED BRIEF · {uctx['role']}",
        badge_bg="#dbeafe",
        badge_fg="#1e40af",
        headline=f"{len(personal_opps)} Setups Tailored to Your Portfolio",
        subheadline=f"Filtered by your sector preferences and sized for your ₹{uctx['capital']:,.0f} risk budget.",
        body_html=body,
        cta_label="Open Your Personal Dashboard →",
        cta_url=f"{APP_BASE_URL}/#/my-dashboard",
        user_id=uctx["user_id"],
        recipient_name=uctx["display_name"],
    )
    return subject, html


def build_email_2_execution_trigger(
    opp: Dict[str, Any],
    capital: float = 100000.0,
    max_risk_pct: float = 1.5,
    max_pos_pct: float = 15.0,
    user_id: Optional[str] = None,
    recipient_name: Optional[str] = None,
) -> Tuple[str, str]:
    sym = opp["symbol"]
    ep = opp.get("execution_plan") or {
        "entryPrice": opp.get("entry", 0),
        "target1": opp.get("target_1", opp.get("target1", 0)),
        "target2": opp.get("target2", opp.get("target_1", 0)),
        "stopLoss": opp.get("stop_loss", 0),
        "rrRatio": 2.0,
    }
    shares = _size_shares_for_user(float(ep["entryPrice"]), float(ep["stopLoss"]), capital, max_risk_pct, max_pos_pct)
    body = f"""
    <p style="margin:0 0 12px 0;font-size:13px;line-height:1.6;color:#334155;">
      {opp.get('plain_english_story', f'{sym} has entered your institutional execution corridor.')}
    </p>
    {_render_3box_flight_plan(ep, shares=shares)}"""
    subject = f"[ACTION] {sym} Buy Zone Confirmed — {shares} Shares Sized for Your ₹{capital:,.0f} Account"
    html = _wrap_html_shell(
        badge_text=f"EXECUTION TRIGGER · {opp.get('horizon_label', 'SWING')}",
        badge_bg="#dcfce7",
        badge_fg="#15803d",
        headline=f"Buy Corridor Armed: {opp.get('name', sym)} ({sym})",
        subheadline="Full 2-Page Institutional Dossier PDF is attached for your review.",
        body_html=body,
        cta_label=f"Open {sym} Execution Plan →",
        cta_url=f"{APP_BASE_URL}/#/ai-advisor",
        user_id=user_id,
        recipient_name=recipient_name,
    )
    return subject, html


def build_email_3_t1_harvest_breakeven(
    symbol: str,
    entry_px: float,
    t1_px: float,
    t2_px: float,
    total_qty: int,
    user_id: Optional[str] = None,
    recipient_name: Optional[str] = None,
) -> Tuple[str, str]:
    harvest_qty = max(1, total_qty // 2)
    runner_qty = max(0, total_qty - harvest_qty)
    booked_pnl = (t1_px - entry_px) * harvest_qty
    gain_pct = round(((t1_px - entry_px) / max(entry_px, 1e-6)) * 100.0, 2)
    body = f"""
    <table width="100%" cellspacing="0" cellpadding="0" style="margin-bottom:14px;">
      <tr>
        <td width="49%" style="background:#ecfdf5;border:1px solid #a7f3d0;border-radius:10px;padding:14px;">
          <div style="font-size:10px;font-weight:800;color:#047857;text-transform:uppercase;">Step 1 · Book Partial Profit</div>
          <div style="font-size:18px;font-weight:900;color:#047857;margin-top:4px;">Sell {harvest_qty} of {total_qty} Shares</div>
          <div style="font-size:12px;color:#065f46;margin-top:4px;">Locks in <strong>+₹{booked_pnl:,.0f}</strong> realized profit.</div>
        </td>
        <td width="2%"></td>
        <td width="49%" style="background:#eff6ff;border:1px solid #bfdbfe;border-radius:10px;padding:14px;">
          <div style="font-size:10px;font-weight:800;color:#1d4ed8;text-transform:uppercase;">Step 2 · Breakeven Shield</div>
          <div style="font-size:18px;font-weight:900;color:#0f172a;margin-top:4px;">Trail SL → ₹{entry_px:,.2f}</div>
          <div style="font-size:12px;color:#1e40af;margin-top:4px;">Remaining {runner_qty} shares ride risk-free toward ₹{t2_px:,.2f}.</div>
        </td>
      </tr>
    </table>"""
    subject = f"[HARVEST PROFIT] Your {symbol} Holding Hit Target 1 (+{gain_pct}%)"
    html = _wrap_html_shell(
        badge_text="TARGET 1 HIT · YOUR POSITION",
        badge_bg="#d1fae5",
        badge_fg="#065f46",
        headline=f"{symbol} Reached Target 1 at ₹{t1_px:,.2f} (+{gain_pct}%)",
        subheadline="Harvest half of your open position and trail stop-loss to your exact entry price.",
        body_html=body,
        cta_label="Manage Your Open Position →",
        cta_url=f"{APP_BASE_URL}/#/demat-portfolio",
        user_id=user_id,
        recipient_name=recipient_name,
    )
    return subject, html


def build_email_4_capital_shield_exit(
    symbol: str,
    name: str,
    entry_px: float,
    exit_px: float,
    reason: str,
    user_id: Optional[str] = None,
    recipient_name: Optional[str] = None,
) -> Tuple[str, str]:
    pnl_pct = round((exit_px - entry_px) / max(entry_px, 1e-6) * 100.0, 2)
    body = f"""
    <p style="margin:0 0 14px 0;font-size:13px;line-height:1.6;color:#334155;">
      Our Capital Shield flagged <strong>{name} ({symbol})</strong> in your active holdings/watchlist.
    </p>
    <div style="background:#fff1f2;border:1px solid #fecdd3;border-radius:10px;padding:14px;margin-bottom:14px;">
      <div style="font-size:11px;font-weight:800;color:#be123c;text-transform:uppercase;margin-bottom:6px;">Capital Protection Summary</div>
      <div style="font-family:Consolas,monospace;font-size:13px;color:#0f172a;">
        Reference: <strong>₹{entry_px:,.2f}</strong> → Stop/Exit: <strong>₹{exit_px:,.2f}</strong> (<strong style="color:#be123c;">{pnl_pct:+.2f}%</strong>)
      </div>
      <div style="font-size:12px;color:#881337;margin-top:6px;"><strong>Trigger:</strong> {reason}</div>
    </div>"""
    subject = f"[CAPITAL SHIELD] {symbol} Stop / Invalidation Alert ({pnl_pct:+.2f}%)"
    html = _wrap_html_shell(
        badge_text="CAPITAL SHIELD · RISK ALERT",
        badge_bg="#ffe4e6",
        badge_fg="#be123c",
        headline=f"Capital Protection Alert on {symbol}",
        subheadline="Disciplined stop enforcement keeps dry powder ready for the next asymmetric setup.",
        body_html=body,
        cta_label="Review Your Portfolio & Risk Shield →",
        cta_url=f"{APP_BASE_URL}/#/demat-portfolio",
        user_id=user_id,
        recipient_name=recipient_name,
    )
    return subject, html


def build_email_5_earnings_blackout_warning(
    symbol: str,
    name: str,
    event_date: str,
    purpose: str = "Quarterly Financial Results",
    user_id: Optional[str] = None,
    recipient_name: Optional[str] = None,
) -> Tuple[str, str]:
    body = f"""
    <p style="margin:0 0 14px 0;font-size:13px;line-height:1.6;color:#334155;">
      <strong>{name} ({symbol})</strong> — which is in your active holdings/watchlist — has <strong>{purpose}</strong> on <strong>{event_date}</strong>.
    </p>
    <div style="background:#fffbeb;border:1px solid #fde68a;border-radius:10px;padding:14px;font-size:12px;color:#78350f;line-height:1.6;">
      • Stocks frequently gap ±5%–10% at 9:15 AM post-results.<br />
      • New short-term entries on <strong>{symbol}</strong> are automatically paused during the ±2 session Earnings Blackout.
    </div>"""
    subject = f"[48H HEADS-UP] Your Holding {symbol} Reports Results on {event_date}"
    html = _wrap_html_shell(
        badge_text="48-HOUR EARNINGS RISK WARNING",
        badge_bg="#fef3c7",
        badge_fg="#b45309",
        headline=f"Upcoming Earnings Alert: {symbol} ({event_date})",
        subheadline="Proactive protection on a stock you actively hold or watch.",
        body_html=body,
        cta_label="Inspect Holdings & Risk Shield →",
        cta_url=f"{APP_BASE_URL}/#/shield-risk-engine",
        user_id=user_id,
        recipient_name=recipient_name,
    )
    return subject, html


def build_personalized_email_6_sunday_review(
    uctx: Dict[str, Any],
    shared_scan: Dict[str, Any],
    sector_map: Dict[str, str],
) -> Tuple[str, str]:
    ps = uctx["portfolio_summary"]
    personal_opps = _filter_opportunities_for_user(shared_scan.get("opportunities", []), uctx, sector_map)[:5]

    holdings_rows = ""
    for p in uctx["positions"][:8]:
        col = "#059669" if p["pnl"] >= 0 else "#be123c"
        holdings_rows += f"""
        <tr>
          <td style="padding:8px;border-bottom:1px solid #f1f5f9;"><strong>{p['symbol']}</strong> ({p['shares']} sh)</td>
          <td align="right" style="padding:8px;border-bottom:1px solid #f1f5f9;font-family:Consolas,monospace;font-size:12px;">
            CMP ₹{p['cmp']:,.2f} · <strong style="color:{col};">{p['pnl_pct']:+.2f}% (₹{p['pnl']:+,.0f})</strong>
          </td>
        </tr>"""
    if not holdings_rows:
        holdings_rows = """<tr><td colspan="2" style="padding:12px;color:#64748b;font-size:12px;">No open positions recorded in your portfolio yet.</td></tr>"""

    watch_rows = ""
    for o in personal_opps:
        watch_rows += f"""
        <tr>
          <td style="padding:8px;border-bottom:1px solid #f1f5f9;">
            <strong>{o['symbol']}</strong> <span style="font-size:10px;color:#64748b;">({o['sector']})</span>
            <div style="font-size:11px;color:#475569;">Sized Qty: {o['user_qty']} sh</div>
          </td>
          <td align="right" style="padding:8px;border-bottom:1px solid #f1f5f9;font-family:Consolas,monospace;font-size:12px;">
            Buy ₹{float(o.get('entry', 0)):,.2f} · <span style="color:#047857;">T1 ₹{float(o.get('target1', o.get('target_1', 0))):,.2f}</span>
          </td>
        </tr>"""

    pnl_col = "#059669" if ps["unrealized_pnl"] >= 0 else "#be123c"
    body = f"""
    <table width="100%" cellspacing="0" cellpadding="0" style="margin-bottom:16px;">
      <tr>
        <td width="32%" style="background:#f8fafc;border:1px solid #e2e8f0;border-radius:10px;padding:12px;text-align:center;">
          <div style="font-size:10px;color:#64748b;font-weight:700;text-transform:uppercase;">Your Invested</div>
          <div style="font-size:16px;font-weight:900;color:#0f172a;font-family:Consolas,monospace;margin-top:4px;">₹{ps['invested']:,.0f}</div>
        </td>
        <td width="2%"></td>
        <td width="32%" style="background:#f8fafc;border:1px solid #e2e8f0;border-radius:10px;padding:12px;text-align:center;">
          <div style="font-size:10px;color:#64748b;font-weight:700;text-transform:uppercase;">Live Market Value</div>
          <div style="font-size:16px;font-weight:900;color:#0f172a;font-family:Consolas,monospace;margin-top:4px;">₹{ps['market_value']:,.0f}</div>
        </td>
        <td width="2%"></td>
        <td width="32%" style="background:#f8fafc;border:1px solid #e2e8f0;border-radius:10px;padding:12px;text-align:center;">
          <div style="font-size:10px;color:#64748b;font-weight:700;text-transform:uppercase;">Your Live P&amp;L</div>
          <div style="font-size:16px;font-weight:900;color:{pnl_col};font-family:Consolas,monospace;margin-top:4px;">{ps['unrealized_pnl_pct']:+.2f}%</div>
        </td>
      </tr>
    </table>
    <div style="font-size:12px;font-weight:800;color:#0f172a;text-transform:uppercase;margin-bottom:6px;">Your Open Holdings ({ps['open_count']})</div>
    <table width="100%" cellspacing="0" cellpadding="0" style="border:1px solid #e2e8f0;border-radius:10px;overflow:hidden;margin-bottom:16px;">
      {holdings_rows}
    </table>
    <div style="font-size:12px;font-weight:800;color:#0f172a;text-transform:uppercase;margin-bottom:6px;">Next Week's Top Setups For Your Mandate</div>
    <table width="100%" cellspacing="0" cellpadding="0" style="border:1px solid #e2e8f0;border-radius:10px;overflow:hidden;">
      {watch_rows}
    </table>"""
    subject = f"[Weekly Review] {uctx['display_name']}'s Portfolio ({ps['unrealized_pnl_pct']:+.2f}%) & Next Week's Watchlist"
    html = _wrap_html_shell(
        badge_text="SUNDAY PERSONAL WEALTH REVIEW",
        badge_bg="#ede9fe",
        badge_fg="#6d28d9",
        headline=f"Weekly Portfolio Audit for {uctx['display_name']}",
        subheadline="Computed live from your actual holdings, sector preferences, and capital mandate.",
        body_html=body,
        cta_label="Open Your Portfolio & Wealth Advisor →",
        cta_url=f"{APP_BASE_URL}/#/demat-portfolio",
        user_id=uctx["user_id"],
        recipient_name=uctx["display_name"],
    )
    return subject, html


def build_email_7_tier1_portfolio_flash(
    symbol: str,
    name: str,
    event_category: str,
    headline: str,
    impact_summary: str,
    action_guidance: str,
    user_id: Optional[str] = None,
    recipient_name: Optional[str] = None,
) -> Tuple[str, str]:
    body = f"""
    <div style="background:#eff6ff;border-left:4px solid #2563eb;border-radius:8px;padding:14px 16px;margin-bottom:14px;">
      <div style="font-size:10px;font-weight:800;color:#1d4ed8;text-transform:uppercase;">{event_category} · YOUR HELD / WATCHED STOCK</div>
      <div style="font-size:15px;font-weight:800;color:#0f172a;margin-top:4px;">{name} ({symbol}): {headline}</div>
    </div>
    <p style="margin:0 0 12px 0;font-size:13px;line-height:1.6;color:#334155;">
      <strong>Institutional Impact Audit:</strong> {impact_summary}
    </p>
    <div style="background:#f8fafc;border:1px solid #e2e8f0;border-radius:10px;padding:12px 14px;font-size:12px;color:#0f172a;">
      <strong>Recommended Action:</strong> {action_guidance}
    </div>"""
    subject = f"[SMART MONEY FLASH] {symbol}: {headline}"
    html = _wrap_html_shell(
        badge_text="TIER-1 PORTFOLIO INTELLIGENCE FLASH",
        badge_bg="#e0f2fe",
        badge_fg="#0369a1",
        headline=f"Material Event on {symbol}",
        subheadline="Sent strictly because this symbol is in your portfolio or watchlist.",
        body_html=body,
        cta_label=f"Inspect {symbol} 2-Page Dossier →",
        cta_url=f"{APP_BASE_URL}/#/ai-advisor",
        user_id=user_id,
        recipient_name=recipient_name,
    )
    return subject, html


# ─────────────────────────────────────────────────────────────────────────────
# DECOUPLED OUTBOX ENQUEUE & MULTI-PROVIDER WORKER (1-TO-1 PRIVATE DELIVERY)
# ─────────────────────────────────────────────────────────────────────────────
def _count_user_emails_today(user_conn, user_id: str) -> int:
    today_prefix = date.today().isoformat()
    row = user_conn.execute(
        "SELECT COUNT(*) AS c FROM notification_outbox WHERE user_id = ? AND created_at LIKE ? AND status IN ('PENDING','SENT')",
        (user_id, f"{today_prefix}%"),
    ).fetchone()
    if not row:
        return 0
    return int(_row_to_dict(row).get("c", 0) if isinstance(row, (dict, sqlite3.Row)) else row[0])


def enqueue_outbox_email(
    user_conn,
    user_id: str,
    recipient_email: str,
    email_type: str,
    dedup_key: str,
    subject: str,
    html_body: str,
    attachment_name: Optional[str] = None,
    attachment_bytes: Optional[bytes] = None,
    max_per_day: int = 5,
) -> Dict[str, Any]:
    """Queues ONE private 1-to-1 email in `notification_outbox` with dedup & daily rate cap."""
    addr = recipient_email.strip().lower()
    if not addr or "@" not in addr or "," in addr:
        return {"queued": False, "reason": "invalid_single_recipient"}

    if _count_user_emails_today(user_conn, user_id) >= max_per_day:
        return {"queued": False, "reason": "daily_cap_reached"}

    fp = hashlib.sha256(f"v2:{user_id}:{email_type}:{dedup_key}".encode("utf-8")).hexdigest()[:40]
    exists = user_conn.execute("SELECT id FROM notification_outbox WHERE dedup_key = ?", (fp,)).fetchone()
    if exists:
        return {"queued": False, "reason": "dedup_already_exists", "dedup_key": fp}

    att_b64 = base64.b64encode(attachment_bytes).decode("ascii") if attachment_bytes else None
    user_conn.execute(
        """
        INSERT INTO notification_outbox
        (user_id, recipient_email, email_type, dedup_key, subject, html_body,
         attachment_name, attachment_b64, status, attempts, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'PENDING', 0, ?)
        """,
        (user_id, addr, email_type, fp, subject, html_body, attachment_name, att_b64, _utc_now()),
    )
    user_conn.commit()
    return {"queued": True, "user_id": user_id, "recipient": addr, "email_type": email_type, "dedup_key": fp}


def _deliver_single_via_resend(to_email: str, subject: str, html: str, unsub_url: str, att_name: Optional[str], att_b64: Optional[str]) -> Tuple[bool, str]:
    api_key = os.environ.get("RESEND_API_KEY", "").strip()
    if not api_key:
        return False, "resend_not_configured"
    from_addr = os.environ.get("EMAIL_FROM_DISPLAY", "Vprofitables <alerts@vprofitables.com>")
    payload: Dict[str, Any] = {
        "from": from_addr,
        "to": [to_email],
        "subject": subject,
        "html": html,
        "headers": {"List-Unsubscribe": f"<{unsub_url}>"},
    }
    if att_name and att_b64:
        payload["attachments"] = [{"filename": att_name, "content": att_b64}]
    req = urllib.request.Request(
        "https://api.resend.com/emails",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        return (200 <= resp.status < 300), f"resend_http_{resp.status}"


def _deliver_single_via_brevo(to_email: str, subject: str, html: str, unsub_url: str, att_name: Optional[str], att_b64: Optional[str]) -> Tuple[bool, str]:
    api_key = os.environ.get("BREVO_API_KEY", "").strip()
    if not api_key:
        return False, "brevo_not_configured"
    sender_email = os.environ.get("BREVO_SENDER_EMAIL") or _load_cfg().get("EMAIL_FROM", "").strip()
    if not sender_email:
        return False, "brevo_sender_missing"
    payload: Dict[str, Any] = {
        "sender": {"name": "Vprofitables", "email": sender_email},
        "to": [{"email": to_email}],
        "subject": subject,
        "htmlContent": html,
        "headers": {"List-Unsubscribe": f"<{unsub_url}>"},
    }
    if att_name and att_b64:
        payload["attachment"] = [{"name": att_name, "content": att_b64}]
    req = urllib.request.Request(
        "https://api.brevo.com/v3/smtp/email",
        data=json.dumps(payload).encode("utf-8"),
        headers={"api-key": api_key, "Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        return (200 <= resp.status < 300), f"brevo_http_{resp.status}"


def _deliver_single_via_smtp(to_email: str, subject: str, html: str, unsub_url: str, att_name: Optional[str], att_b64: Optional[str]) -> Tuple[bool, str]:
    cfg = _load_cfg()
    email_from = str(cfg.get("EMAIL_FROM", "")).strip()
    email_pass = str(cfg.get("EMAIL_PASS", "")).replace(" ", "").strip()
    if not email_from or not email_pass:
        return False, "smtp_credentials_missing"

    if att_name and att_b64:
        msg = MIMEMultipart("mixed")
        alt = MIMEMultipart("alternative")
        alt.attach(MIMEText(html, "html", "utf-8"))
        msg.attach(alt)
        part = MIMEApplication(base64.b64decode(att_b64), _subtype="pdf")
        part.add_header("Content-Disposition", "attachment", filename=att_name)
        msg.attach(part)
    else:
        msg = MIMEMultipart("alternative")
        msg.attach(MIMEText(html, "html", "utf-8"))

    # STRICT 1-TO-1 SINGLE RECIPIENT HEADER
    msg["Subject"] = subject
    msg["From"] = f"Vprofitables <{email_from}>"
    msg["To"] = to_email
    msg["List-Unsubscribe"] = f"<{unsub_url}>"

    with smtplib.SMTP("smtp.gmail.com", 587, timeout=25) as server:
        server.ehlo()
        server.starttls()
        server.login(email_from, email_pass)
        server.sendmail(email_from, [to_email], msg.as_string())
    return True, "gmail_smtp"


def process_notification_outbox(
    batch_size: int = 50,
    dry_run: bool = False,
    user_db_path: Optional[str] = None,
) -> Dict[str, Any]:
    """Drains `PENDING` / retryable `FAILED` rows from `notification_outbox` 1-by-1."""
    init_user_oltp_schema(db_path=user_db_path)
    conn = get_user_db_connection(db_path=user_db_path)
    sent = 0
    failed = 0
    dead = 0
    try:
        rows = conn.execute(
            """
            SELECT id, user_id, recipient_email, subject, html_body, attachment_name, attachment_b64, attempts
            FROM notification_outbox
            WHERE status IN ('PENDING', 'FAILED') AND attempts < 3
            ORDER BY id ASC
            LIMIT ?
            """,
            (batch_size,),
        ).fetchall()

        for r in rows:
            d = _row_to_dict(r)
            oid = d["id"]
            uid = d["user_id"]
            to_email = d["recipient_email"]
            unsub = _unsubscribe_url(uid)

            if dry_run:
                conn.execute(
                    "UPDATE notification_outbox SET status = 'SENT', attempts = attempts + 1, provider = 'dry_run', sent_at = ? WHERE id = ?",
                    (_utc_now(), oid),
                )
                sent += 1
                continue

            ok = False
            provider = "none"
            err = ""
            for prov_name, fn in (
                ("resend", _deliver_single_via_resend),
                ("brevo", _deliver_single_via_brevo),
                ("gmail_smtp", _deliver_single_via_smtp),
            ):
                try:
                    ok, info = fn(to_email, d["subject"], d["html_body"], unsub, d.get("attachment_name"), d.get("attachment_b64"))
                    if ok:
                        provider = prov_name
                        break
                    err = info
                except Exception as exc:
                    err = f"{prov_name}: {exc}"

            new_attempts = int(d.get("attempts") or 0) + 1
            if ok:
                conn.execute(
                    "UPDATE notification_outbox SET status = 'SENT', attempts = ?, provider = ?, last_error = NULL, sent_at = ? WHERE id = ?",
                    (new_attempts, provider, _utc_now(), oid),
                )
                sent += 1
            else:
                new_status = "DEAD" if new_attempts >= 3 else "FAILED"
                conn.execute(
                    "UPDATE notification_outbox SET status = ?, attempts = ?, last_error = ? WHERE id = ?",
                    (new_status, new_attempts, err[:300], oid),
                )
                if new_status == "DEAD":
                    dead += 1
                else:
                    failed += 1
        conn.commit()
    finally:
        conn.close()
    return {"ok": True, "processed": sent + failed + dead, "sent": sent, "failed": failed, "dead": dead}


# ─────────────────────────────────────────────────────────────────────────────
# SHARED-COMPUTE -> PER-USER PERSONALIZED FAN-OUT ORCHESTRATORS
# ─────────────────────────────────────────────────────────────────────────────
def _load_market_lookups(market_db_path: Optional[str] = None) -> Tuple[Dict[str, float], Dict[str, str]]:
    price_map: Dict[str, float] = {}
    sector_map: Dict[str, str] = {}
    mp = market_db_path or DB_PATH
    if not os.path.exists(mp):
        return price_map, sector_map
    mc = sqlite3.connect(mp)
    try:
        for sym, sec in mc.execute("SELECT symbol, COALESCE(sector, 'Diversified') FROM instruments").fetchall():
            sector_map[str(sym).upper()] = str(sec)
        for sym, cl in mc.execute(
            """
            SELECT symbol, close FROM daily_prices
            WHERE (symbol, trade_date) IN (
                SELECT symbol, MAX(trade_date) FROM daily_prices WHERE close IS NOT NULL GROUP BY symbol
            )
            """
        ).fetchall():
            price_map[str(sym).upper()] = float(cl)
    finally:
        mc.close()
    return price_map, sector_map


def dispatch_scheduled_v2_briefs(
    run_mode: str = "NIGHTLY_2100",
    force: bool = False,
    brain: Optional[V2UnifiedBrain] = None,
    dry_run: bool = False,
    user_db_path: Optional[str] = None,
    market_db_path: Optional[str] = None,
    shared_scan_override: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Computes the Shared V2.6 Market Scan ONCE, then fans out personalized 1-to-1 emails
    for EVERY active user respecting RBAC role, preferences, excluded sectors, capital,
    and open holdings, before draining `notification_outbox`.
    """
    init_user_oltp_schema(db_path=user_db_path)
    price_map, sector_map = _load_market_lookups(market_db_path)
    if shared_scan_override is not None:
        shared_scan = shared_scan_override
    else:
        b = brain or V2UnifiedBrain()
        shared_scan = b.scan_live_opportunities(inv_type="all", limit=24, limit_per_desk=8)

    today = date.today()
    iso_yr, iso_wk, _ = today.isocalendar()
    uconn = get_user_db_connection(db_path=user_db_path)
    queued_count = 0
    skipped_users = 0
    per_user_summary: List[Dict[str, Any]] = []

    try:
        users = uconn.execute("SELECT id FROM users WHERE email IS NOT NULL AND email != ''").fetchall()
        for ur in users:
            uid = _row_to_dict(ur).get("id") if isinstance(ur, (dict, sqlite3.Row)) else ur[0]
            uctx = load_user_personalization_context(uconn, uid, price_map)
            if not uctx or not uctx["prefs"]["email_enabled"]:
                skipped_users += 1
                continue

            # 1. Personalized Daily Brief (#1) — entitled roles & opt-in users only
            if "daily_brief" in uctx["entitlements"] and uctx["prefs"]["daily_brief"]:
                sub1, html1 = build_personalized_email_1_daily_brief(uctx, shared_scan, sector_map)
                dk1 = f"daily_brief:{today.isoformat()}" if not force else f"daily_brief:{today.isoformat()}:{_utc_now()}"
                q1 = enqueue_outbox_email(
                    uconn, uid, uctx["email"], "daily_brief", dk1, sub1, html1,
                    max_per_day=uctx["prefs"]["max_emails_per_day"],
                )
                if q1.get("queued"):
                    queued_count += 1
                    per_user_summary.append({"user_id": uid, "email": uctx["email"], "type": "daily_brief"})

            # 2. Personalized Sunday Wealth Review (#6) — Sundays (all roles with opt-in)
            if (today.weekday() == 6 or force) and "sunday_review" in uctx["entitlements"] and uctx["prefs"]["sunday_review"]:
                sub6, html6 = build_personalized_email_6_sunday_review(uctx, shared_scan, sector_map)
                dk6 = f"sunday_review:{iso_yr}-W{iso_wk:02d}" if not force else f"sunday_review:{iso_yr}-W{iso_wk:02d}:{_utc_now()}"
                q6 = enqueue_outbox_email(
                    uconn, uid, uctx["email"], "sunday_review", dk6, sub6, html6,
                    max_per_day=uctx["prefs"]["max_emails_per_day"],
                )
                if q6.get("queued"):
                    queued_count += 1
                    per_user_summary.append({"user_id": uid, "email": uctx["email"], "type": "sunday_review"})

            # 3. Position-Specific T1 Harvest (#3) & Stop Breach (#4) Alerts for THAT user's open holdings
            if "portfolio_exits" in uctx["entitlements"] and uctx["prefs"]["portfolio_exits"]:
                for p in uctx["positions"]:
                    sym = p["symbol"]
                    cmp_px = float(p["cmp"])
                    ep = float(p["entry_price"])
                    t1 = float(p.get("target1") or 0)
                    t2 = float(p.get("target2") or (t1 * 1.08 if t1 else 0))
                    sl = float(p.get("stop_loss") or 0)
                    if t1 > 0 and cmp_px >= t1:
                        sub3, html3 = build_email_3_t1_harvest_breakeven(sym, ep, t1, t2, int(p["shares"]), uid, uctx["display_name"])
                        q3 = enqueue_outbox_email(uconn, uid, uctx["email"], "portfolio_exits", f"t1:{sym}:{today.isoformat()}", sub3, html3, max_per_day=uctx["prefs"]["max_emails_per_day"])
                        if q3.get("queued"):
                            queued_count += 1
                    elif sl > 0 and cmp_px <= sl:
                        sub4, html4 = build_email_4_capital_shield_exit(sym, sym, ep, cmp_px, f"Live price ₹{cmp_px:,.2f} breached your safety stop ₹{sl:,.2f}.", uid, uctx["display_name"])
                        q4 = enqueue_outbox_email(uconn, uid, uctx["email"], "portfolio_exits", f"sl:{sym}:{today.isoformat()}", sub4, html4, max_per_day=uctx["prefs"]["max_emails_per_day"])
                        if q4.get("queued"):
                            queued_count += 1
    finally:
        uconn.close()

    delivery = process_notification_outbox(batch_size=100, dry_run=dry_run, user_db_path=user_db_path)
    return {
        "ok": True,
        "mode": run_mode,
        "users_skipped_or_unsub": skipped_users,
        "emails_queued": queued_count,
        "delivery": delivery,
        "enqueued_preview": per_user_summary[:10],
    }


def enqueue_targeted_symbol_alert(
    symbol: str,
    archetype: str,
    subject_builder,
    dedup_suffix: str,
    attachment_builder=None,
    dry_run: bool = False,
    user_db_path: Optional[str] = None,
    market_db_path: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Fans out a symbol-specific alert (Execution Trigger, Tier-1 Flash, Invalidation, Earnings)
    STRICTLY ONLY to users who hold/watch `symbol` (or opted-in ADMINs) and are entitled by role.
    """
    sym = symbol.upper().strip()
    init_user_oltp_schema(db_path=user_db_path)
    price_map, _ = _load_market_lookups(market_db_path)
    uconn = get_user_db_connection(db_path=user_db_path)
    matched_users = []
    att_name, att_bytes = (None, None)

    try:
        users = uconn.execute("SELECT id FROM users WHERE email IS NOT NULL AND email != ''").fetchall()
        for ur in users:
            uid = _row_to_dict(ur).get("id") if isinstance(ur, (dict, sqlite3.Row)) else ur[0]
            uctx = load_user_personalization_context(uconn, uid, price_map)
            if not uctx or not uctx["prefs"]["email_enabled"]:
                continue
            if archetype not in uctx["entitlements"]:
                continue
            if not uctx["prefs"].get(archetype, True):
                continue
            # STRICT RELEVANCE FILTER: User must actually hold or watch `symbol`!
            if sym not in uctx["tracked_symbols"]:
                continue

            sub, html = subject_builder(uctx)
            if attachment_builder and att_bytes is None:
                att_name, att_bytes = attachment_builder()
            q = enqueue_outbox_email(
                uconn, uid, uctx["email"], archetype, f"{sym}:{dedup_suffix}", sub, html,
                attachment_name=att_name, attachment_bytes=att_bytes,
                max_per_day=uctx["prefs"]["max_emails_per_day"],
            )
            if q.get("queued"):
                matched_users.append({"user_id": uid, "email": uctx["email"]})
    finally:
        uconn.close()

    delivery = process_notification_outbox(batch_size=50, dry_run=dry_run, user_db_path=user_db_path) if matched_users else {"ok": True, "sent": 0}
    return {"ok": True, "symbol": sym, "archetype": archetype, "matched_users": matched_users, "delivery": delivery}


def send_buy_zone_confirmation_email(
    symbol: str,
    horizon: Optional[str] = None,
    capital: float = 100000.0,
    force: bool = False,
    brain: Optional[V2UnifiedBrain] = None,
    user_id: Optional[str] = None,
    dry_run: bool = False,
    user_db_path: Optional[str] = None,
) -> Dict[str, Any]:
    """Dispatches Personalized Execution Trigger (#2) + 2-Page PDF Dossier strictly 1-to-1."""
    b = brain or V2UnifiedBrain()
    dossier = b.build_full_dossier(symbol=symbol, horizon=horizon)
    if not dossier or dossier.get("status") == "error":
        return {"ok": False, "error": dossier.get("message", f"Could not build dossier for {symbol}")}

    ep = dossier.get("execution_plan") or {}
    opp_stub = {
        "symbol": dossier["symbol"],
        "name": dossier["name"],
        "horizon_label": dossier["horizon_label"],
        "entry": ep.get("entryPrice", dossier["cmp"]),
        "stop_loss": ep.get("stopLoss", dossier["cmp"] * 0.92),
        "target_1": ep.get("target1", dossier["cmp"] * 1.15),
        "execution_plan": ep,
        "plain_english_story": dossier.get("plain_english_story", ""),
    }
    pdf_bytes = render_dossier_pdf_bytes(dossier)
    pdf_filename = f"Vprofitables_Dossier_{dossier['symbol']}.pdf"

    if user_id:
        init_user_oltp_schema(db_path=user_db_path)
        uconn = get_user_db_connection(db_path=user_db_path)
        try:
            uctx = load_user_personalization_context(uconn, user_id)
            if not uctx or not uctx["prefs"]["email_enabled"]:
                return {"ok": False, "reason": "user_disabled_or_missing"}
            sub, html = build_email_2_execution_trigger(
                opp_stub, capital=uctx["capital"], max_risk_pct=uctx["max_risk_pct"],
                max_pos_pct=uctx["max_pos_pct"], user_id=user_id, recipient_name=uctx["display_name"],
            )
            dk = f"{dossier['symbol']}:{dossier['as_of_date']}:{_utc_now() if force else dossier['horizon']}"
            q = enqueue_outbox_email(uconn, user_id, uctx["email"], "execution_triggers", dk, sub, html, pdf_filename, pdf_bytes)
        finally:
            uconn.close()
        delivery = process_notification_outbox(batch_size=5, dry_run=dry_run, user_db_path=user_db_path) if q.get("queued") else {"ok": True, "sent": 0}
        return {"ok": True, "queued": q, "delivery": delivery}

    return enqueue_targeted_symbol_alert(
        symbol=dossier["symbol"],
        archetype="execution_triggers",
        subject_builder=lambda uctx: build_email_2_execution_trigger(
            opp_stub, capital=uctx["capital"], max_risk_pct=uctx["max_risk_pct"],
            max_pos_pct=uctx["max_pos_pct"], user_id=uctx["user_id"], recipient_name=uctx["display_name"],
        ),
        dedup_suffix=f"exec:{dossier['as_of_date']}:{_utc_now() if force else dossier['horizon']}",
        attachment_builder=lambda: (pdf_filename, pdf_bytes),
        dry_run=dry_run,
        user_db_path=user_db_path,
    )


def generate_all_7_v2_emails(brain: Optional[V2UnifiedBrain] = None, user_id: Optional[str] = None) -> List[Dict[str, str]]:
    """Preview helper for all 7 V2 archetypes personalized for a given user (or sample context)."""
    b = brain or V2UnifiedBrain()
    scan = b.scan_live_opportunities(inv_type="all", limit_per_desk=6)
    price_map, sector_map = _load_market_lookups()
    uconn = get_user_db_connection()
    try:
        if not user_id:
            row = uconn.execute("SELECT id FROM users ORDER BY created_at ASC LIMIT 1").fetchone()
            user_id = _row_to_dict(row).get("id") if row else None
        uctx = load_user_personalization_context(uconn, user_id, price_map) if user_id else None
    finally:
        uconn.close()

    if not uctx:
        uctx = {
            "user_id": "preview", "email": "preview@vprofitables.local", "display_name": "Investor",
            "role": "ADMIN", "entitlements": ROLE_EMAIL_ENTITLEMENTS["ADMIN"], "prefs": {"email_enabled": True},
            "capital": 100000.0, "max_risk_pct": 1.5, "max_pos_pct": 15.0, "kill_switch": False,
            "risk_comfort": "balanced", "investment_horizon": "all", "horizon_weights": {},
            "excluded_sectors": set(), "preferred_sectors": set(), "positions": [],
            "held_symbols": set(), "watched_symbols": set(), "tracked_symbols": set(),
            "portfolio_summary": {"open_count": 0, "invested": 0.0, "market_value": 0.0, "unrealized_pnl": 0.0, "unrealized_pnl_pct": 0.0},
        }

    opps = scan.get("opportunities", [])
    s0 = opps[0] if opps else {"symbol": "NIFTY50", "name": "NIFTY 50", "horizon_label": "SWING", "entry": 1000, "stop_loss": 950, "target_1": 1100}
    e1_sub, e1_html = build_personalized_email_1_daily_brief(uctx, scan, sector_map)
    e2_sub, e2_html = build_email_2_execution_trigger(s0, uctx["capital"], uctx["max_risk_pct"], uctx["max_pos_pct"], uctx["user_id"], uctx["display_name"])
    e3_sub, e3_html = build_email_3_t1_harvest_breakeven(s0["symbol"], float(s0.get("entry", 100)), float(s0.get("target1", s0.get("target_1", 112))), float(s0.get("target2", 120)), 20, uctx["user_id"], uctx["display_name"])
    e4_sub, e4_html = build_email_4_capital_shield_exit(s0["symbol"], s0.get("name", s0["symbol"]), float(s0.get("entry", 100)), float(s0.get("stop_loss", 95)), "Structural stop level breached.", uctx["user_id"], uctx["display_name"])
    e5_sub, e5_html = build_email_5_earnings_blackout_warning(s0["symbol"], s0.get("name", s0["symbol"]), date.today().isoformat(), "Quarterly Results", uctx["user_id"], uctx["display_name"])
    e6_sub, e6_html = build_personalized_email_6_sunday_review(uctx, scan, sector_map)
    e7_sub, e7_html = build_email_7_tier1_portfolio_flash(s0["symbol"], s0.get("name", s0["symbol"]), "TIER-1 SMART MONEY PRINT", "Institutional Block Accumulation", "Verified institutional absorption on NSE.", "Maintain your staged limit and structural stop.", uctx["user_id"], uctx["display_name"])

    return [
        {"id": "1_daily_brief", "subject": e1_sub, "html": e1_html},
        {"id": "2_execution_trigger", "subject": e2_sub, "html": e2_html},
        {"id": "3_t1_harvest", "subject": e3_sub, "html": e3_html},
        {"id": "4_capital_shield", "subject": e4_sub, "html": e4_html},
        {"id": "5_earnings_warning", "subject": e5_sub, "html": e5_html},
        {"id": "6_sunday_wealth", "subject": e6_sub, "html": e6_html},
        {"id": "7_tier1_flash", "subject": e7_sub, "html": e7_html},
    ]
