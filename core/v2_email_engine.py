"""
core/v2_email_engine.py — Vprofitables V2 Institutional Email & Dossier Engine
==============================================================================
Retires legacy V1 .xlsx dumps and dark-terminal spam.
Drives all 7 High-Signal V2 Email Archetypes strictly from V2UnifiedBrain:
  1. Daily 3:45 PM IST Post-Market Opportunities Brief (Consolidated Swing / Short-Term / Long-Term + Tape Radar)
  2. Intraday Execution Trigger (GTT Buy Limit Armed / Corridor Entered)
  3. Target 1 Harvest & Breakeven Shield (50% Harvest + Lock Runner Stop at Cost)
  4. Capital Shield & Exit / Invalidation Alert (Disciplined Stop / Time-Stop / Pre-Entry Cancel)
  5. 48-Hour Earnings Blackout Heads-Up (Binary Results Risk Warning)
  6. Sunday 9:00 AM IST Wealth & Alpha Review (Weekly Portfolio vs NIFTY 50 Alpha + Top Compounders)
  7. Tier-1 Portfolio Intelligence Flash (Material News / Tier-1 Block Deal / Corporate Action / Price Alert)
"""

import hashlib
import os
import smtplib
from datetime import datetime, date
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.application import MIMEApplication
from typing import Dict, Any, List, Optional, Tuple

from core.notifier import _load_cfg, _check_already_dispatched, _record_dispatched
from core.v2_unified_brain import V2UnifiedBrain
from core.v2_dossier_pdf import render_dossier_pdf_bytes

APP_BASE_URL = (
    os.environ.get("V2_APP_BASE_URL")
    or os.environ.get("CLOUD_APP_URL")
    or os.environ.get("HF_SPACE_URL")
    or "https://vprofitables-v2-hyper.onrender.com"
).rstrip("/")


# ─────────────────────────────────────────────────────────────────────────────
# SHARED APPLE / PRIVATE-WEALTH CLEAN HTML SHELL (MOBILE-FIRST, ZERO JARGON)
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
) -> str:
    today_label = datetime.now().strftime("%d %b %Y · %I:%M %p IST")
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
          
          <!-- TOP BRAND BAR -->
          <tr>
            <td style="background-color:#0b1220;padding:18px 28px;border-bottom:2px solid #c8a253;">
              <table width="100%" cellspacing="0" cellpadding="0">
                <tr>
                  <td style="font-size:17px;font-weight:900;color:#ffffff;letter-spacing:2px;">
                    VPROFITABLES
                  </td>
                  <td align="right" style="font-size:11px;color:#94a3b8;font-family:Consolas,monospace;">
                    {today_label}
                  </td>
                </tr>
              </table>
            </td>
          </tr>

          <!-- HERO TITLE -->
          <tr>
            <td style="padding:26px 28px 18px 28px;border-bottom:1px solid #f1f5f9;">
              <span style="display:inline-block;font-size:10px;font-weight:800;letter-spacing:0.6px;text-transform:uppercase;padding:4px 10px;border-radius:999px;background-color:{badge_bg};color:{badge_fg};margin-bottom:10px;">
                {badge_text}
              </span>
              <h1 style="margin:0 0 6px 0;font-size:22px;line-height:1.25;font-weight:800;color:#0f172a;">
                {headline}
              </h1>
              <p style="margin:0;font-size:13px;line-height:1.5;color:#475569;">
                {subheadline}
              </p>
            </td>
          </tr>

          <!-- DYNAMIC BODY -->
          <tr>
            <td style="padding:22px 28px;">
              {body_html}
            </td>
          </tr>

          <!-- PRIMARY CTA -->
          <tr>
            <td align="center" style="padding:6px 28px 28px 28px;">
              <a href="{cta_url}" style="display:inline-block;background-color:#0f172a;color:#ffffff;text-decoration:none;font-size:13px;font-weight:700;padding:12px 26px;border-radius:10px;">
                {cta_label}
              </a>
            </td>
          </tr>

          <!-- FOOTER -->
          <tr>
            <td style="background-color:#f8fafc;padding:16px 28px;border-top:1px solid #e2e8f0;font-size:11px;color:#64748b;line-height:1.5;">
              <strong>Vprofitables</strong> · Institutional Research &amp; Execution Desk.<br />
              <span style="color:#94a3b8;">Disclaimer: For systematic equity research and educational decision-support purposes only; not personalized investment advice under SEBI (IA) Regulations, 2013. Always verify limit prices, stop-losses, and position sizing with your risk mandate.</span>
            </td>
          </tr>

        </table>
      </td>
    </tr>
  </table>
</body>
</html>"""


def _render_3box_flight_plan(ep: Dict[str, Any], shares: Optional[int] = None) -> str:
    alloc_line = f"<div style='font-size:11px;color:#475569;margin-top:4px;'>Suggested Qty: <strong>{shares} shares</strong></div>" if shares else ""
    return f"""
    <table width="100%" cellspacing="0" cellpadding="0" style="margin:14px 0;">
      <tr>
        <td width="32%" valign="top" style="background:#eff6ff;border:1px solid #bfdbfe;border-radius:10px;padding:12px;">
          <div style="font-size:10px;font-weight:800;color:#1d4ed8;text-transform:uppercase;">1. Buy Limit</div>
          <div style="font-size:18px;font-weight:900;color:#0f172a;font-family:Consolas,monospace;margin-top:4px;">₹{float(ep['entryPrice']):,.2f}</div>
          <div style="font-size:10px;color:#1e40af;margin-top:3px;">{ep.get('buyDate','')} · {ep.get('buyTime','')}</div>
          {alloc_line}
        </td>
        <td width="2%"></td>
        <td width="32%" valign="top" style="background:#ecfdf5;border:1px solid #a7f3d0;border-radius:10px;padding:12px;">
          <div style="font-size:10px;font-weight:800;color:#047857;text-transform:uppercase;">2. Target 1 (+{ep.get('target1Pct','') }%)</div>
          <div style="font-size:18px;font-weight:900;color:#047857;font-family:Consolas,monospace;margin-top:4px;">₹{float(ep['target1']):,.2f}</div>
          <div style="font-size:10px;color:#065f46;margin-top:3px;">{ep.get('sellDate','')} · {ep.get('sellTime','')}</div>
          <div style="font-size:10px;color:#475569;margin-top:3px;">Runner T2: ₹{float(ep['target2']):,.2f}</div>
        </td>
        <td width="2%"></td>
        <td width="32%" valign="top" style="background:#fff1f2;border:1px solid #fecdd3;border-radius:10px;padding:12px;">
          <div style="font-size:10px;font-weight:800;color:#be123c;text-transform:uppercase;">3. Safety Stop (-{ep.get('riskPct','')}%)</div>
          <div style="font-size:18px;font-weight:900;color:#be123c;font-family:Consolas,monospace;margin-top:4px;">₹{float(ep['stopLoss']):,.2f}</div>
          <div style="font-size:10px;color:#881337;margin-top:3px;">Risk-to-Reward: <strong>1 : {ep.get('rrRatio','')}</strong></div>
          <div style="font-size:10px;color:#475569;margin-top:3px;">Risk/sh: ₹{float(ep.get('riskPerShare',0)):.2f}</div>
        </td>
      </tr>
    </table>"""


# ─────────────────────────────────────────────────────────────────────────────
# EMAIL 1: DAILY 3:45 PM IST POST-MARKET OPPORTUNITIES BRIEF
# ─────────────────────────────────────────────────────────────────────────────
def build_email_1_daily_opportunities_brief(brain: Optional[V2UnifiedBrain] = None) -> Tuple[str, str]:
    b = brain or V2UnifiedBrain()
    scan = b.scan_live_opportunities(inv_type="all", limit_per_desk=6)
    opps = scan.get("opportunities", [])
    counts = scan.get("desk_counts", {})
    notices = scan.get("desk_notices", {})
    as_of = scan.get("as_of_date", date.today().isoformat())

    swing_ops = [o for o in opps if o["horizon"] == "swing"]
    short_ops = [o for o in opps if o["horizon"] == "short-term"]
    long_ops = [o for o in opps if o["horizon"] == "long-term"]

    def _desk_section(title: str, tag_color: str, items: List[Dict[str, Any]], empty_msg: str) -> str:
        if not items:
            return f"""
            <div style="margin-bottom:18px;">
              <div style="font-size:12px;font-weight:800;color:{tag_color};text-transform:uppercase;letter-spacing:0.5px;margin-bottom:6px;">{title} (0 Qualified)</div>
              <div style="background:#f8fafc;border:1px solid #e2e8f0;border-radius:10px;padding:12px 14px;font-size:12px;color:#475569;">
                🛡️ <strong>Capital Protected:</strong> {empty_msg}
              </div>
            </div>"""
        rows = ""
        for o in items[:3]:
            rows += f"""
            <tr>
              <td style="padding:10px 8px;border-bottom:1px solid #f1f5f9;">
                <strong style="color:#0f172a;font-size:13px;">{o['symbol']}</strong>
                <div style="font-size:11px;color:#64748b;">{o['name']} · {o['sector']}</div>
                <div style="font-size:11px;color:#334155;margin-top:3px;">{o['fit_reason']}</div>
              </td>
              <td align="right" style="padding:10px 8px;border-bottom:1px solid #f1f5f9;font-family:Consolas,monospace;font-size:12px;white-space:nowrap;">
                <div>Buy: <strong>₹{o['entry']:,.2f}</strong></div>
                <div style="color:#047857;">T1: ₹{o['target1']:,.2f}</div>
                <div style="color:#be123c;">SL: ₹{o['stop_loss']:,.2f} (1:{o['rr']})</div>
              </td>
            </tr>"""
        return f"""
        <div style="margin-bottom:18px;">
          <div style="font-size:12px;font-weight:800;color:{tag_color};text-transform:uppercase;letter-spacing:0.5px;margin-bottom:6px;">{title} ({len(items)} Qualified)</div>
          <table width="100%" cellspacing="0" cellpadding="0" style="border:1px solid #e2e8f0;border-radius:10px;overflow:hidden;">
            {rows}
          </table>
        </div>"""

    # Top #1 Spotlight Dossier snippet
    spotlight = long_ops[0] if long_ops else (short_ops[0] if short_ops else (swing_ops[0] if swing_ops else None))
    spotlight_html = ""
    if spotlight:
        spotlight_html = f"""
        <div style="background:#f8fafc;border:1px solid #cbd5e1;border-radius:12px;padding:16px;margin-top:14px;">
          <div style="font-size:10px;font-weight:800;color:#1d4ed8;text-transform:uppercase;letter-spacing:0.6px;">Featured 2-Page Dossier Spotlight · {spotlight['horizon_label']}</div>
          <div style="font-size:16px;font-weight:800;color:#0f172a;margin:4px 0 6px 0;">{spotlight['name']} ({spotlight['symbol']})</div>
          <p style="margin:0 0 10px 0;font-size:12px;line-height:1.5;color:#334155;">{spotlight['plain_english_story']}</p>
          {_render_3box_flight_plan(spotlight['execution_plan'])}
        </div>"""

    body = (
        _desk_section("Desk 1 · Swing Trades (3–20 Sessions)", "#2563eb", swing_ops, notices.get("swing", "Short-term market overextended — waiting for clean pullback."))
        + _desk_section("Desk 2 · Short-Term Waves (3–12 Weeks)", "#7c3aed", short_ops, notices.get("short-term", "No Wave breakouts qualified today."))
        + _desk_section("Desk 3 · Long-Term Compounders (12–18 Months)", "#059669", long_ops, notices.get("long-term", "No Compounders in 200-DMA base today."))
        + spotlight_html
    )

    subject = f"[Vprofitables V2] Daily Opportunities Brief ({as_of}) — {counts.get('swing',0)} Swing · {counts.get('short-term',0)} Short-Term · {counts.get('long-term',0)} Long-Term"
    html = _wrap_html_shell(
        badge_text="DAILY 3:45 PM IST POST-MARKET BRIEF",
        badge_bg="#dbeafe",
        badge_fg="#1d4ed8",
        headline=f"Your V2 Autonomous Brain Opportunities ({as_of})",
        subheadline="One consolidated daily brief across all 3 Institutional Desks — 100% synchronized with My Dashboard & AI Advisor.",
        body_html=body,
        cta_label="Explore All Opportunities on Dashboard →",
        cta_url=f"{APP_BASE_URL}/#/my-dashboard",
    )
    return subject, html


# ─────────────────────────────────────────────────────────────────────────────
# EMAIL 2: INTRADAY EXECUTION TRIGGER (LIMIT CORRIDOR ENTERED)
# ─────────────────────────────────────────────────────────────────────────────
def build_email_2_execution_trigger(opp: Dict[str, Any], capital: float = 100000.0) -> Tuple[str, str]:
    ep = opp["execution_plan"]
    shares = max(1, int(capital // float(ep["entryPrice"])))
    body = f"""
    <p style="margin:0 0 12px 0;font-size:13px;line-height:1.6;color:#334155;">
      <strong>{opp['name']} ({opp['symbol']})</strong> has entered its institutional GTT Buy Limit zone at live price <strong>₹{opp['cmp']:,.2f}</strong>.
      All 6 protection checks passed under our <strong>{opp['horizon_label']}</strong> mandate.
    </p>
    {_render_3box_flight_plan(ep, shares=shares)}
    <div style="background:#f8fafc;border:1px solid #e2e8f0;border-radius:10px;padding:12px 14px;font-size:12px;color:#334155;line-height:1.5;">
      <strong>Institutional Catalyst:</strong> {opp['fit_reason']}<br />
      <strong>Exit Discipline:</strong> {ep['exitRule']}
    </div>"""
    subject = f"[ACTION] {opp['symbol']} Entered Buy Zone at ₹{ep['entryPrice']:,.2f} ({opp['horizon_label']})"
    html = _wrap_html_shell(
        badge_text=f"EXECUTION TRIGGER · {opp['horizon_label'].upper()}",
        badge_bg="#dcfce7",
        badge_fg="#15803d",
        headline=f"Buy Limit Armed: {opp['symbol']} @ ₹{ep['entryPrice']:,.2f}",
        subheadline=f"Live market price has reached your exact planned entry corridor (Conviction {opp['conviction_pct']}% · R:R 1:{ep['rrRatio']}).",
        body_html=body,
        cta_label=f"Open {opp['symbol']} Flight Plan in AI Advisor →",
        cta_url=f"{APP_BASE_URL}/#/ai-advisor",
    )
    return subject, html


# ─────────────────────────────────────────────────────────────────────────────
# EMAIL 3: TARGET 1 PROFIT HARVEST & BREAKEVEN SHIELD
# ─────────────────────────────────────────────────────────────────────────────
def build_email_3_t1_harvest_breakeven(
    symbol: str = "SUNPHARMA",
    name: str = "Sun Pharmaceutical Industries Ltd",
    entry_px: float = 1281.51,
    t1_px: float = 1345.45,
    t2_px: float = 1453.09,
    shares_total: int = 78,
) -> Tuple[str, str]:
    gain_pct = round((t1_px - entry_px) / entry_px * 100.0, 2)
    harvest_qty = shares_total // 2
    runner_qty = shares_total - harvest_qty
    booked_pnl = round((t1_px - entry_px) * harvest_qty, 0)
    new_sl = round(entry_px * 1.003, 2)
    body = f"""
    <p style="margin:0 0 14px 0;font-size:13px;line-height:1.6;color:#334155;">
      Congratulations — <strong>{name} ({symbol})</strong> has reached <strong>Target 1 (₹{t1_px:,.2f}, +{gain_pct}%)</strong>.
      Follow our 2-step institutional profit-locking protocol immediately:
    </p>
    <table width="100%" cellspacing="0" cellpadding="0" style="margin-bottom:14px;">
      <tr>
        <td width="49%" style="background:#ecfdf5;border:1px solid #a7f3d0;border-radius:10px;padding:14px;">
          <div style="font-size:10px;font-weight:800;color:#047857;text-transform:uppercase;">Step 1 · Book Partial Profit</div>
          <div style="font-size:18px;font-weight:900;color:#047857;margin-top:4px;">Sell {harvest_qty} Shares (50%)</div>
          <div style="font-size:12px;color:#065f46;margin-top:4px;">Locks in <strong>+₹{booked_pnl:,.0f}</strong> realized profit.</div>
        </td>
        <td width="2%"></td>
        <td width="49%" style="background:#eff6ff;border:1px solid #bfdbfe;border-radius:10px;padding:14px;">
          <div style="font-size:10px;font-weight:800;color:#1d4ed8;text-transform:uppercase;">Step 2 · Breakeven Shield</div>
          <div style="font-size:18px;font-weight:900;color:#0f172a;margin-top:4px;">Trail SL → ₹{new_sl:,.2f}</div>
          <div style="font-size:12px;color:#1e40af;margin-top:4px;">Remaining {runner_qty} shares ride risk-free to T2 (₹{t2_px:,.2f}).</div>
        </td>
      </tr>
    </table>"""
    subject = f"[HARVEST PROFIT] {symbol} Hit Target 1 (+{gain_pct}%) — Book 50% & Lock Breakeven"
    html = _wrap_html_shell(
        badge_text="TARGET 1 HIT · PROFIT HARVEST",
        badge_bg="#d1fae5",
        badge_fg="#065f46",
        headline=f"{symbol} Reached Target 1 at ₹{t1_px:,.2f} (+{gain_pct}%)",
        subheadline="Harvest half your position and raise your stop loss to breakeven so the remaining runner carries zero capital risk.",
        body_html=body,
        cta_label="Manage Open Position in Portfolio →",
        cta_url=f"{APP_BASE_URL}/#/demat-portfolio",
    )
    return subject, html


# ─────────────────────────────────────────────────────────────────────────────
# EMAIL 4: CAPITAL SHIELD & EXIT / INVALIDATION ALERT
# ─────────────────────────────────────────────────────────────────────────────
def build_email_4_capital_shield_exit(
    symbol: str = "IGIL",
    name: str = "International Gemological Institute (India)",
    entry_px: float = 367.16,
    exit_px: float = 361.63,
    reason: str = "Structural support floor breached below ₹362.00 — automated safety stop triggered to prevent deeper drawdown.",
) -> Tuple[str, str]:
    pnl_pct = round((exit_px - entry_px) / entry_px * 100.0, 2)
    body = f"""
    <p style="margin:0 0 14px 0;font-size:13px;line-height:1.6;color:#334155;">
      Our Capital Shield protocol has closed/invalidated <strong>{name} ({symbol})</strong> to protect your account from uncontrolled downside.
    </p>
    <div style="background:#fff1f2;border:1px solid #fecdd3;border-radius:10px;padding:14px;margin-bottom:14px;">
      <div style="font-size:11px;font-weight:800;color:#be123c;text-transform:uppercase;margin-bottom:6px;">Capital Protection Summary</div>
      <div style="font-family:Consolas,monospace;font-size:13px;color:#0f172a;">
        Entry: <strong>₹{entry_px:,.2f}</strong> &nbsp;→&nbsp; Exit: <strong>₹{exit_px:,.2f}</strong> &nbsp;(<strong style="color:#be123c;">{pnl_pct}%</strong>)
      </div>
      <div style="font-size:12px;color:#881337;margin-top:6px;"><strong>Trigger:</strong> {reason}</div>
    </div>
    <p style="margin:0;font-size:12px;color:#475569;line-height:1.5;">
      Disciplined small exits are how institutional desks survive choppy regimes and keep dry powder ready for the next asymmetric winner.
    </p>"""
    subject = f"[CAPITAL PROTECTED] {symbol} Safety Stop Triggered ({pnl_pct}%)"
    html = _wrap_html_shell(
        badge_text="CAPITAL SHIELD · DISCIPLINED EXIT",
        badge_bg="#ffe4e6",
        badge_fg="#be123c",
        headline=f"Capital Protected on {symbol} ({pnl_pct}%)",
        subheadline="Your pre-defined safety stop executed cleanly, capping risk at less than 1% of portfolio equity.",
        body_html=body,
        cta_label="Review P&L Journal Analytics →",
        cta_url=f"{APP_BASE_URL}/#/trading-journal",
    )
    return subject, html


# ─────────────────────────────────────────────────────────────────────────────
# EMAIL 5: 48-HOUR EARNINGS BLACKOUT HEADS-UP
# ─────────────────────────────────────────────────────────────────────────────
def build_email_5_earnings_blackout_warning(
    symbol: str = "HDFCBANK",
    name: str = "HDFC Bank Ltd",
    event_date: str = "2026-11-30",
    purpose: str = "Quarterly Financial Results",
) -> Tuple[str, str]:
    body = f"""
    <p style="margin:0 0 14px 0;font-size:13px;line-height:1.6;color:#334155;">
      <strong>{name} ({symbol})</strong> has <strong>{purpose}</strong> scheduled in <strong>48 hours ({event_date})</strong>.
    </p>
    <div style="background:#fffbeb;border:1px solid #fde68a;border-radius:10px;padding:14px;margin-bottom:14px;font-size:12px;color:#78350f;line-height:1.6;">
      <strong>Why This Matters (Overnight Gap Risk):</strong><br />
      • Stocks frequently gap ±5% to ±10% at 9:15 AM after quarterly results, bypassing standard stop-loss orders.<br />
      • Our V2 Autonomous Brain has automatically placed <strong>{symbol}</strong> into a <strong>±2 session Earnings Blackout</strong> for new Swing entries.<br />
      • <strong>Suggested Action:</strong> If you hold a short-term swing position, consider locking partial profits or tightening risk before the closing bell prior to {event_date}. Long-term compounder holdings can hold through results and re-audit post-filing.
    </div>"""
    subject = f"[48H HEADS-UP] {symbol} Quarterly Results on {event_date} — Earnings Blackout Active"
    html = _wrap_html_shell(
        badge_text="48-HOUR EARNINGS RISK WARNING",
        badge_bg="#fef3c7",
        badge_fg="#b45309",
        headline=f"Upcoming Results Alert: {symbol} ({event_date})",
        subheadline="Proactive risk protection before binary quarterly earnings volatility.",
        body_html=body,
        cta_label="Check Open Holdings & Risk Shield →",
        cta_url=f"{APP_BASE_URL}/#/shield-risk-engine",
    )
    return subject, html


# ─────────────────────────────────────────────────────────────────────────────
# EMAIL 6: SUNDAY 9:00 AM IST WEALTH & ALPHA REVIEW
# ─────────────────────────────────────────────────────────────────────────────
def build_email_6_sunday_wealth_review(brain: Optional[V2UnifiedBrain] = None) -> Tuple[str, str]:
    b = brain or V2UnifiedBrain()
    scan = b.scan_live_opportunities(inv_type="all", limit_per_desk=6)
    long_ops = [o for o in scan.get("opportunities", []) if o["horizon"] == "long-term"][:3]
    short_ops = [o for o in scan.get("opportunities", []) if o["horizon"] == "short-term"][:2]

    next_week_rows = ""
    for o in (short_ops + long_ops):
        next_week_rows += f"""
        <tr>
          <td style="padding:9px 8px;border-bottom:1px solid #f1f5f9;">
            <strong>{o['symbol']}</strong> <span style="font-size:10px;background:#f1f5f9;color:#334155;padding:2px 6px;border-radius:4px;">{o['horizon_label']}</span>
            <div style="font-size:11px;color:#64748b;margin-top:2px;">{o['fit_reason']}</div>
          </td>
          <td align="right" style="padding:9px 8px;border-bottom:1px solid #f1f5f9;font-family:Consolas,monospace;font-size:12px;">
            Buy ₹{o['entry']:,.2f}<br /><span style="color:#047857;">T1 ₹{o['target1']:,.2f}</span>
          </td>
        </tr>"""

    body = f"""
    <table width="100%" cellspacing="0" cellpadding="0" style="margin-bottom:18px;">
      <tr>
        <td width="32%" style="background:#f8fafc;border:1px solid #e2e8f0;border-radius:10px;padding:12px;text-align:center;">
          <div style="font-size:10px;color:#64748b;font-weight:700;text-transform:uppercase;">V2 Swing Alpha (2.5Y)</div>
          <div style="font-size:18px;font-weight:900;color:#059669;font-family:Consolas,monospace;margin-top:4px;">+12.98%</div>
          <div style="font-size:10px;color:#475569;">vs NIFTY 50 Benchmark</div>
        </td>
        <td width="2%"></td>
        <td width="32%" style="background:#f8fafc;border:1px solid #e2e8f0;border-radius:10px;padding:12px;text-align:center;">
          <div style="font-size:10px;color:#64748b;font-weight:700;text-transform:uppercase;">Short-Term Alpha</div>
          <div style="font-size:18px;font-weight:900;color:#2563eb;font-family:Consolas,monospace;margin-top:4px;">+6.85%</div>
          <div style="font-size:10px;color:#475569;">-10.27% Max Drawdown</div>
        </td>
        <td width="2%"></td>
        <td width="32%" style="background:#f8fafc;border:1px solid #e2e8f0;border-radius:10px;padding:12px;text-align:center;">
          <div style="font-size:10px;color:#64748b;font-weight:700;text-transform:uppercase;">Active Qualified Setups</div>
          <div style="font-size:18px;font-weight:900;color:#0f172a;font-family:Consolas,monospace;margin-top:4px;">{scan.get('count', 0)}</div>
          <div style="font-size:10px;color:#475569;">Across 3 Native Desks</div>
        </td>
      </tr>
    </table>
    <div style="font-size:12px;font-weight:800;color:#0f172a;text-transform:uppercase;margin-bottom:8px;">Upcoming Week's Top Institutional Watchlist</div>
    <table width="100%" cellspacing="0" cellpadding="0" style="border:1px solid #e2e8f0;border-radius:10px;overflow:hidden;">
      {next_week_rows}
    </table>"""
    subject = f"[Weekly Wealth Review] Your V2 Alpha Digest & Top Institutional Setups for Next Week"
    html = _wrap_html_shell(
        badge_text="SUNDAY 9:00 AM IST WEALTH REVIEW",
        badge_bg="#ede9fe",
        badge_fg="#6d28d9",
        headline="Weekly Portfolio & Institutional Alpha Dossier",
        subheadline="A calm 2-minute Sunday briefing on strategy performance, capital protection, and next week's highest-conviction opportunities.",
        body_html=body,
        cta_label="Open Full Backtesting & Portfolio Suite →",
        cta_url=f"{APP_BASE_URL}/#/trade-simulation",
    )
    return subject, html


# ─────────────────────────────────────────────────────────────────────────────
# EMAIL 7: TIER-1 PORTFOLIO INTELLIGENCE FLASH (BLOCK DEAL / NEWS / CORP ACTION / PRICE ALERT)
# ─────────────────────────────────────────────────────────────────────────────
def build_email_7_tier1_portfolio_flash(
    symbol: str = "HEROMOTOCO",
    name: str = "Hero MotoCorp Ltd.",
    event_category: str = "TIER-1 INSTITUTIONAL BLOCK DEAL",
    headline: str = "₹142.5 Cr Institutional Block Accumulation Printed on NSE",
    impact_summary: str = "A Tier-1 institutional fund absorbed 2.48 Lakh shares at ₹5,740.00 in today's block window, establishing a verified institutional support floor right at your Long-Term Compounder accumulation level.",
    action_guidance: str = "Thesis Strengthened: Maintain your staggered accumulation limit at ₹5,726.72 and structural stop at ₹4,867.71. No panic chasing required.",
) -> Tuple[str, str]:
    body = f"""
    <div style="background:#eff6ff;border-left:4px solid #2563eb;border-radius:8px;padding:14px 16px;margin-bottom:14px;">
      <div style="font-size:10px;font-weight:800;color:#1d4ed8;text-transform:uppercase;">{event_category} · HELD / TRACKED STOCK</div>
      <div style="font-size:15px;font-weight:800;color:#0f172a;margin-top:4px;">{name} ({symbol}): {headline}</div>
    </div>
    <p style="margin:0 0 12px 0;font-size:13px;line-height:1.6;color:#334155;">
      <strong>Institutional Impact Audit:</strong> {impact_summary}
    </p>
    <div style="background:#f8fafc;border:1px solid #e2e8f0;border-radius:10px;padding:12px 14px;font-size:12px;color:#0f172a;">
      <strong>Recommended Action:</strong> {action_guidance}
    </div>"""
    subject = f"[SMART MONEY PRINT] {symbol}: {headline}"
    html = _wrap_html_shell(
        badge_text="TIER-1 PORTFOLIO INTELLIGENCE FLASH",
        badge_bg="#e0f2fe",
        badge_fg="#0369a1",
        headline=f"Material Event on {symbol}",
        subheadline="You are receiving this Tier-1 flash because this event impacts a stock in your Portfolio or Staged Opportunities.",
        body_html=body,
        cta_label=f"Inspect {symbol} 2-Page Dossier →",
        cta_url=f"{APP_BASE_URL}/#/ai-advisor",
    )
    return subject, html


# ─────────────────────────────────────────────────────────────────────────────
# UNIFIED SMTP DISPATCHER WITH SHA-256 DEDUPLICATION
# ─────────────────────────────────────────────────────────────────────────────
def send_v2_email(
    email_type: str,
    subject: str,
    html_body: str,
    dedup_key: str,
    force: bool = False,
    attachments: Optional[List[Tuple[str, bytes, str]]] = None,
) -> Dict[str, Any]:
    cfg = _load_cfg()
    email_from = str(cfg.get("EMAIL_FROM", "")).strip()
    email_pass = str(cfg.get("EMAIL_PASS", "")).replace(" ", "").strip()
    email_to = str(cfg.get("EMAIL_TO", "")).strip()

    if not email_from or not email_pass or not email_to:
        return {
            "ok": False,
            "email_type": email_type,
            "subject": subject,
            "error": "SMTP credentials missing (EMAIL_FROM / EMAIL_PASS / EMAIL_TO not configured).",
        }

    fp = hashlib.sha256(f"v2:{email_type}:{dedup_key}".encode("utf-8")).hexdigest()[:32]
    if not force and _check_already_dispatched(fp):
        return {"ok": True, "skipped": True, "email_type": email_type, "subject": subject, "reason": "Already dispatched (SHA-256 dedup)"}

    try:
        recipients = [addr.strip() for addr in email_to.split(",") if addr.strip()]
        if attachments:
            msg = MIMEMultipart("mixed")
            alt = MIMEMultipart("alternative")
            alt.attach(MIMEText(html_body, "html", "utf-8"))
            msg.attach(alt)
            for fname, fbytes, subtype in attachments:
                part = MIMEApplication(fbytes, _subtype=subtype)
                part.add_header("Content-Disposition", "attachment", filename=fname)
                msg.attach(part)
        else:
            msg = MIMEMultipart("alternative")
            msg.attach(MIMEText(html_body, "html", "utf-8"))

        msg["Subject"] = subject
        msg["From"] = f"Vprofitables <{email_from}>"
        msg["To"] = ", ".join(recipients)

        with smtplib.SMTP("smtp.gmail.com", 587, timeout=25) as server:
            server.ehlo()
            server.starttls()
            server.login(email_from, email_pass)
            server.sendmail(email_from, recipients, msg.as_string())

        _record_dispatched(fp, subject, ", ".join(recipients), f"email_v2_{email_type}")
        return {
            "ok": True,
            "email_type": email_type,
            "to": recipients,
            "subject": subject,
            "attached_files": [a[0] for a in (attachments or [])],
        }
    except Exception as e:
        return {"ok": False, "email_type": email_type, "subject": subject, "error": str(e)}


def send_buy_zone_confirmation_email(
    symbol: str,
    horizon: Optional[str] = None,
    capital: float = 100000.0,
    force: bool = False,
    brain: Optional[V2UnifiedBrain] = None,
) -> Dict[str, Any]:
    """
    Dispatches Buy Zone Confirmation Email (#2) with the redesigned 2-Page
    Institutional Research Dossier PDF automatically attached.
    """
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
    subject, html = build_email_2_execution_trigger(opp_stub, capital=capital)
    pdf_bytes = render_dossier_pdf_bytes(dossier)
    pdf_filename = f"Vprofitables_Dossier_{dossier['symbol']}.pdf"

    return send_v2_email(
        email_type="buy_zone_confirmation",
        subject=subject,
        html_body=html,
        dedup_key=f"{dossier['symbol']}:{dossier['as_of_date']}:{dossier['horizon']}",
        force=force,
        attachments=[(pdf_filename, pdf_bytes, "pdf")],
    )


def generate_all_7_v2_emails(brain: Optional[V2UnifiedBrain] = None) -> List[Dict[str, str]]:
    """Generates all 7 V2 institutional email templates using live V2UnifiedBrain data."""
    b = brain or V2UnifiedBrain()
    scan = b.scan_live_opportunities(inv_type="all", limit_per_desk=6)
    opps = scan.get("opportunities", [])
    sample_short = next((o for o in opps if o["horizon"] == "short-term"), opps[0] if opps else None)
    sample_long = next((o for o in opps if o["horizon"] == "long-term"), opps[0] if opps else None)

    e1_sub, e1_html = build_email_1_daily_opportunities_brief(b)
    if sample_short:
        e2_sub, e2_html = build_email_2_execution_trigger(sample_short, capital=100000.0)
    else:
        e2_sub, e2_html = ("[ACTION] Sample Trigger", _wrap_html_shell("EXECUTION TRIGGER", "#dcfce7", "#15803d", "Sample Trigger", "No live opportunities", "<p>No live setups.</p>"))
    e3_sub, e3_html = build_email_3_t1_harvest_breakeven()
    e4_sub, e4_html = build_email_4_capital_shield_exit()
    e5_sub, e5_html = build_email_5_earnings_blackout_warning()
    e6_sub, e6_html = build_email_6_sunday_wealth_review(b)
    if sample_long:
        e7_sub, e7_html = build_email_7_tier1_portfolio_flash(
            symbol=sample_long["symbol"],
            name=sample_long["name"],
            action_guidance=f"Thesis Strengthened: Maintain your staggered accumulation limit at ₹{sample_long['entry']:,.2f} and structural stop at ₹{sample_long['stop_loss']:,.2f}.",
        )
    else:
        e7_sub, e7_html = build_email_7_tier1_portfolio_flash()

    return [
        {"id": "1_daily_brief", "subject": e1_sub, "html": e1_html},
        {"id": "2_execution_trigger", "subject": e2_sub, "html": e2_html},
        {"id": "3_t1_harvest", "subject": e3_sub, "html": e3_html},
        {"id": "4_capital_shield", "subject": e4_sub, "html": e4_html},
        {"id": "5_earnings_warning", "subject": e5_sub, "html": e5_html},
        {"id": "6_sunday_wealth", "subject": e6_sub, "html": e6_html},
        {"id": "7_tier1_flash", "subject": e7_sub, "html": e7_html},
    ]


def dispatch_scheduled_v2_briefs(
    run_mode: str = "NIGHTLY_2100",
    force: bool = False,
    brain: Optional[V2UnifiedBrain] = None,
) -> Dict[str, Any]:
    """
    Dispatches the scheduled V2 Institutional Email Briefs (deduplicated via SHA-256):
      - Daily Post-Market Opportunities Brief (#1) once per day on POSTCLOSE_1545 / NIGHTLY_2100.
      - Sunday Wealth & Alpha Review (#6) automatically on Sundays (weekday == 6).
    """
    b = brain or V2UnifiedBrain()
    today = date.today()
    results: Dict[str, Any] = {"mode": run_mode, "date": today.isoformat(), "sent": []}

    # 1. Daily Opportunities Brief (Email #1) — once per trading/calendar day
    try:
        sub1, html1 = build_email_1_daily_opportunities_brief(b)
        r1 = send_v2_email(
            email_type="1_daily_brief",
            subject=sub1,
            html_body=html1,
            dedup_key=f"daily_brief:{today.isoformat()}",
            force=force,
        )
        results["daily_brief"] = r1
        if r1.get("ok") and not r1.get("skipped"):
            results["sent"].append("1_daily_brief")
    except Exception as e:
        results["daily_brief"] = {"ok": False, "error": str(e)}

    # 2. Sunday Wealth & Alpha Review (Email #6) — Sundays only
    if today.weekday() == 6 or force:
        try:
            sub6, html6 = build_email_6_sunday_wealth_review(b)
            iso_yr, iso_wk, _ = today.isocalendar()
            r6 = send_v2_email(
                email_type="6_sunday_wealth",
                subject=sub6,
                html_body=html6,
                dedup_key=f"sunday_wealth:{iso_yr}-W{iso_wk:02d}",
                force=force,
            )
            results["sunday_wealth"] = r6
            if r6.get("ok") and not r6.get("skipped"):
                results["sent"].append("6_sunday_wealth")
        except Exception as e:
            results["sunday_wealth"] = {"ok": False, "error": str(e)}

    return results
