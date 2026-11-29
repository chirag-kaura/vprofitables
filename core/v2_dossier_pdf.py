"""
core/v2_dossier_pdf.py — Executive 2-Page Institutional Research Dossier PDF
=============================================================================
Publication-grade A4 2-page equity research tear sheet built directly from the
Single-Contract V2UnifiedBrain dossier dictionary.

Features:
  - Bespoke vector VPROFITABLES monogram crest (sharp at any DPI)
  - Native Windows TrueType fonts (Segoe UI, Georgia, Consolas) for crisp ₹ rendering
  - Visual Trade Geometry Price Ladder (Stop -> Entry -> CMP -> Target 1 -> Target 2)
  - 3-Card Execution Flight Plan + Institutional Position Sizing Matrix
  - 5-Year Audited Financial Trajectory Table + Vector Revenue/Profit Growth Chart
  - 4-Quarter SEBI Institutional Sponsorship Table + Ownership Mix Bar
  - Smart Money Custody & Risk Invalidation Mandate + Institutional Disclaimer
"""

import io
import os
from typing import Dict, Any, List, Optional

from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    PageBreak,
    HRFlowable,
    KeepTogether,
)
from reportlab.lib.styles import ParagraphStyle
from reportlab.graphics.shapes import (
    Drawing,
    Rect,
    Line,
    Polygon,
    Circle,
    String,
    Group,
)

# ── EDITORIAL PRIVATE-BANK PALETTE ───────────────────────────────────────────
OBSIDIAN = colors.HexColor("#0B1220")
NAVY_MID = colors.HexColor("#162238")
GOLD = colors.HexColor("#C8A253")
GOLD_LIGHT = colors.HexColor("#F5ECD7")
INK = colors.HexColor("#0F172A")
SLATE = colors.HexColor("#475569")
MUTED = colors.HexColor("#64748B")
HAIRLINE = colors.HexColor("#CBD5E1")
SOFT_LINE = colors.HexColor("#E2E8F0")
SURFACE = colors.HexColor("#F8FAFC")
SURFACE_ALT = colors.HexColor("#F1F5F9")

BLUE = colors.HexColor("#1D4ED8")
BLUE_BG = colors.HexColor("#EFF6FF")
BLUE_BORDER = colors.HexColor("#BFDBFE")

EMERALD = colors.HexColor("#047857")
EMERALD_BRIGHT = colors.HexColor("#10B981")
EMERALD_BG = colors.HexColor("#ECFDF5")
EMERALD_BORDER = colors.HexColor("#A7F3D0")

ROSE = colors.HexColor("#BE123C")
ROSE_BG = colors.HexColor("#FFF1F2")
ROSE_BORDER = colors.HexColor("#FECDD3")

AMBER = colors.HexColor("#B45309")
AMBER_BG = colors.HexColor("#FFFBEB")

# ── FONT REGISTRATION (FULL UNICODE ₹ SUPPORT) ───────────────────────────────
_FONTS_REGISTERED = False
FONT_SANS = "Helvetica"
FONT_SANS_B = "Helvetica-Bold"
FONT_SANS_I = "Helvetica-Oblique"
FONT_SERIF_B = "Helvetica-Bold"
FONT_MONO = "Courier"
FONT_MONO_B = "Courier-Bold"
RUPEE_SYM = "Rs. "


def _ensure_fonts() -> None:
    global _FONTS_REGISTERED, FONT_SANS, FONT_SANS_B, FONT_SANS_I, FONT_SERIF_B, FONT_MONO, FONT_MONO_B, RUPEE_SYM
    if _FONTS_REGISTERED:
        return
    _FONTS_REGISTERED = True

    win_fonts = r"C:\Windows\Fonts"
    candidates = [
        ("VUI", os.path.join(win_fonts, "segoeui.ttf")),
        ("VUI-Bold", os.path.join(win_fonts, "segoeuib.ttf")),
        ("VUI-Italic", os.path.join(win_fonts, "segoeuii.ttf")),
        ("VSerif-Bold", os.path.join(win_fonts, "georgiab.ttf")),
        ("VMono", os.path.join(win_fonts, "consola.ttf")),
        ("VMono-Bold", os.path.join(win_fonts, "consolab.ttf")),
    ]
    loaded = set()
    for name, path in candidates:
        if os.path.exists(path):
            try:
                pdfmetrics.registerFont(TTFont(name, path))
                loaded.add(name)
            except Exception:
                pass

    if "VUI" in loaded and "VUI-Bold" in loaded:
        FONT_SANS = "VUI"
        FONT_SANS_B = "VUI-Bold"
        FONT_SANS_I = "VUI-Italic" if "VUI-Italic" in loaded else "VUI"
        RUPEE_SYM = "₹"
    if "VSerif-Bold" in loaded:
        FONT_SERIF_B = "VSerif-Bold"
    else:
        FONT_SERIF_B = FONT_SANS_B
    if "VMono" in loaded and "VMono-Bold" in loaded:
        FONT_MONO = "VMono"
        FONT_MONO_B = "VMono-Bold"
    else:
        FONT_MONO = FONT_SANS
        FONT_MONO_B = FONT_SANS_B


def _clean_text(text: Any) -> str:
    """Normalizes ₹ symbols if falling back to Type1 fonts, and escapes XML."""
    s = str(text or "")
    if RUPEE_SYM != "₹":
        s = s.replace("₹", "Rs. ")
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _fmt_inr(val: Any, decimals: int = 2) -> str:
    try:
        v = float(val)
        # Indian comma formatting (e.g., 1,00,000.00)
        neg = v < 0
        v = abs(v)
        fmt = f"{v:.{decimals}f}"
        parts = fmt.split(".")
        int_part = parts[0]
        if len(int_part) > 3:
            last3 = int_part[-3:]
            rest = int_part[:-3]
            groups = []
            while len(rest) > 2:
                groups.insert(0, rest[-2:])
                rest = rest[:-2]
            if rest:
                groups.insert(0, rest)
            int_part = ",".join(groups) + "," + last3
        out = f"{int_part}.{parts[1]}" if decimals > 0 else int_part
        return f"-{RUPEE_SYM}{out}" if neg else f"{RUPEE_SYM}{out}"
    except Exception:
        return f"{RUPEE_SYM}0.00"


def _fmt_cr(val: Any) -> str:
    try:
        v = float(val)
        return f"{v:,.0f}"
    except Exception:
        return "0"


# ── BESPOKE VPROFITABLES VECTOR LOGO MARK (DRAWN DIRECTLY ON CANVAS) ─────────
def _draw_vprofitables_logo_on_canvas(canvas, x: float, y: float, size: float = 24.0) -> None:
    """
    Draws the signature VPROFITABLES architectural crest at (x, y) bottom-left:
      - Faceted Obsidian Hex-Shield with Champagne Gold outer precision frame
      - Geometric ascending 'V' monogram in crisp white & emerald-gold apex
    """
    canvas.saveState()
    cx = x + size / 2.0
    cy = y + size / 2.0
    r = size / 2.0

    # Outer shield polygon (octagonal/chamfered executive crest)
    c = r * 0.28
    pts = [
        (x + c, y),
        (x + size - c, y),
        (x + size, y + c),
        (x + size, y + size - c),
        (x + size - c, y + size),
        (x + c, y + size),
        (x, y + size - c),
        (x, y + c),
    ]
    p = canvas.beginPath()
    p.moveTo(pts[0][0], pts[0][1])
    for px, py in pts[1:]:
        p.lineTo(px, py)
    p.close()
    canvas.setFillColor(NAVY_MID)
    canvas.setStrokeColor(GOLD)
    canvas.setLineWidth(1.15)
    canvas.drawPath(p, fill=1, stroke=1)

    # Left wing of 'V' (Crisp pure white architectural stroke)
    left_v = canvas.beginPath()
    left_v.moveTo(x + size * 0.22, y + size * 0.74)
    left_v.lineTo(x + size * 0.35, y + size * 0.74)
    left_v.lineTo(cx, y + size * 0.32)
    left_v.lineTo(cx, y + size * 0.18)
    left_v.close()
    canvas.setFillColor(colors.white)
    canvas.drawPath(left_v, fill=1, stroke=0)

    # Right ascending wing of 'V' (Champagne Gold -> Emerald upward precision vector)
    right_v = canvas.beginPath()
    right_v.moveTo(cx, y + size * 0.18)
    right_v.lineTo(cx, y + size * 0.32)
    right_v.lineTo(x + size * 0.67, y + size * 0.74)
    right_v.lineTo(x + size * 0.80, y + size * 0.74)
    right_v.close()
    canvas.setFillColor(GOLD)
    canvas.drawPath(right_v, fill=1, stroke=0)

    # Ascending emerald diamond spark at top-right apex
    apex_x = x + size * 0.75
    apex_y = y + size * 0.80
    d = size * 0.085
    spark = canvas.beginPath()
    spark.moveTo(apex_x, apex_y + d)
    spark.lineTo(apex_x + d, apex_y)
    spark.lineTo(apex_x, apex_y - d)
    spark.lineTo(apex_x - d, apex_y)
    spark.close()
    canvas.setFillColor(EMERALD_BRIGHT)
    canvas.drawPath(spark, fill=1, stroke=0)

    canvas.restoreState()


# ── VECTOR DIAGRAM 1: TRADE GEOMETRY PRICE LADDER ────────────────────────────
def _build_trade_geometry_bar(ep: Dict[str, Any], cmp_px: float, width: float = 178 * mm) -> Drawing:
    """Draws a crisp Bloomberg-style horizontal Risk-to-Reward price ladder."""
    h = 46
    d = Drawing(width, h)

    stop = float(ep.get("stopLoss", 0))
    entry = float(ep.get("entryPrice", 0))
    t1 = float(ep.get("target1", 0))
    t2 = float(ep.get("target2", t1))

    vals = [v for v in [stop, entry, cmp_px, t1, t2] if v > 0]
    lo = min(vals) * 0.985
    hi = max(vals) * 1.015
    span = max(hi - lo, 0.01)

    pad_l = 12
    pad_r = 12
    track_w = width - pad_l - pad_r
    track_y = 22

    def _x(val: float) -> float:
        return pad_l + max(0.0, min(1.0, (val - lo) / span)) * track_w

    # Background container
    d.add(Rect(0, 0, width, h, fillColor=SURFACE, strokeColor=SOFT_LINE, strokeWidth=0.6, rx=4, ry=4))

    # Full neutral rail
    d.add(Rect(pad_l, track_y - 3, track_w, 6, fillColor=SOFT_LINE, strokeColor=None, rx=3, ry=3))

    x_stop = _x(stop)
    x_entry = _x(entry)
    x_cmp = _x(cmp_px)
    x_t1 = _x(t1)
    x_t2 = _x(t2)

    # Crimson Risk Zone (Stop -> Entry)
    if x_entry > x_stop:
        d.add(Rect(x_stop, track_y - 3, x_entry - x_stop, 6, fillColor=ROSE, strokeColor=None))

    # Emerald Reward Zone 1 (Entry -> Target 1)
    if x_t1 > x_entry:
        d.add(Rect(x_entry, track_y - 3, x_t1 - x_entry, 6, fillColor=EMERALD, strokeColor=None))

    # Light Emerald Runner Zone (Target 1 -> Target 2)
    if x_t2 > x_t1:
        d.add(Rect(x_t1, track_y - 3, x_t2 - x_t1, 6, fillColor=EMERALD_BRIGHT, strokeColor=None))

    # Pins & Labels (carefully staggered above/below so zero collisions)
    pins = [
        (x_stop, ROSE, f"STOP {_fmt_inr(stop, 0)}", "below"),
        (x_entry, BLUE, f"BUY {_fmt_inr(entry, 0)}", "above"),
        (x_t1, EMERALD, f"T1 {_fmt_inr(t1, 0)}", "below"),
        (x_t2, EMERALD, f"T2 {_fmt_inr(t2, 0)}", "above"),
    ]
    for px, col, lbl, pos in pins:
        d.add(Circle(px, track_y, 3.8, fillColor=colors.white, strokeColor=col, strokeWidth=1.6))
        # Clamp label anchor
        anchor = "middle"
        lx = px
        if px < pad_l + 36:
            anchor = "start"
            lx = max(pad_l, px - 2)
        elif px > width - pad_r - 36:
            anchor = "end"
            lx = min(width - pad_r, px + 2)
        ly = track_y + 10 if pos == "above" else track_y - 14
        d.add(String(lx, ly, lbl, fontName=FONT_MONO_B, fontSize=7.2, fillColor=col, textAnchor=anchor))

    # CMP Diamond Marker
    d.add(Polygon(
        [x_cmp, track_y + 5.5, x_cmp + 4.5, track_y, x_cmp, track_y - 5.5, x_cmp - 4.5, track_y],
        fillColor=OBSIDIAN, strokeColor=GOLD, strokeWidth=0.9,
    ))
    return d


# ── VECTOR DIAGRAM 2: 5-YEAR REVENUE & NET PROFIT BAR CHART ──────────────────
def _build_financial_growth_chart(fin_list: List[Dict[str, Any]], width: float = 178 * mm) -> Drawing:
    """Compact institutional grouped bar chart for Revenue & Net Profit (₹ Cr)."""
    h = 84
    d = Drawing(width, h)
    d.add(Rect(0, 0, width, h, fillColor=SURFACE, strokeColor=SOFT_LINE, strokeWidth=0.6, rx=4, ry=4))

    # Legend top-right (generous vertical clearance above tallest bar)
    d.add(Rect(width - 118, h - 13, 7, 7, fillColor=OBSIDIAN, strokeColor=None, rx=1, ry=1))
    d.add(String(width - 108, h - 12, "Revenue (Cr)", fontName=FONT_SANS, fontSize=6.8, fillColor=SLATE))
    d.add(Rect(width - 54, h - 13, 7, 7, fillColor=EMERALD, strokeColor=None, rx=1, ry=1))
    d.add(String(width - 44, h - 12, "Net Profit", fontName=FONT_SANS, fontSize=6.8, fillColor=SLATE))
    d.add(String(10, h - 12, "5-Year Operating Scale Trajectory", fontName=FONT_SANS_B, fontSize=7.4, fillColor=INK))

    if not fin_list:
        return d

    max_val = max(max(float(f.get("sales_cr", 0) or 0), float(f.get("net_profit_cr", 0) or 0)) for f in fin_list)
    max_val = max(max_val, 1.0)

    chart_l = 16
    chart_r = width - 16
    base_y = 16
    max_bar_h = 40
    n = len(fin_list)
    slot_w = (chart_r - chart_l) / max(n, 1)
    bar_w = min(14.0, slot_w * 0.26)

    # Baseline
    d.add(Line(chart_l, base_y, chart_r, base_y, strokeColor=HAIRLINE, strokeWidth=0.6))

    for i, f in enumerate(fin_list):
        cx = chart_l + slot_w * (i + 0.5)
        rev = max(0.0, float(f.get("sales_cr", 0) or 0))
        pat = max(0.0, float(f.get("net_profit_cr", 0) or 0))
        h_rev = (rev / max_val) * max_bar_h
        h_pat = (pat / max_val) * max_bar_h

        # Revenue Bar
        d.add(Rect(cx - bar_w - 1.5, base_y, bar_w, max(h_rev, 1.5), fillColor=OBSIDIAN, strokeColor=None, rx=1, ry=1))
        # Net Profit Bar
        d.add(Rect(cx + 1.5, base_y, bar_w, max(h_pat, 1.5), fillColor=EMERALD, strokeColor=None, rx=1, ry=1))

        # Value label above revenue bar
        d.add(String(cx - bar_w / 2 - 1.5, base_y + max(h_rev, 1.5) + 2.5, _fmt_cr(rev), fontName=FONT_MONO, fontSize=6.2, fillColor=SLATE, textAnchor="middle"))
        # Period label below
        d.add(String(cx, 5, str(f.get("period", "")), fontName=FONT_SANS_B, fontSize=6.8, fillColor=INK, textAnchor="middle"))

    return d


# ── VECTOR DIAGRAM 3: OWNERSHIP STACKED HORIZONTAL BAR ───────────────────────
def _build_ownership_bar(latest_sh: Dict[str, Any], width: float = 178 * mm) -> Drawing:
    """Clean horizontal ownership bar (Promoter / FII / DII / Public)."""
    h = 30
    d = Drawing(width, h)
    prom = max(0.0, float(latest_sh.get("promoter_pct", 0) or 0))
    fii = max(0.0, float(latest_sh.get("fii_pct", 0) or 0))
    dii = max(0.0, float(latest_sh.get("dii_pct", 0) or 0))
    pub = max(0.0, round(100.0 - prom - fii - dii, 2))

    segs = [
        ("Promoter", prom, OBSIDIAN),
        ("FII", fii, BLUE),
        ("DII", dii, EMERALD),
        ("Public / Other", pub, colors.HexColor("#94A3B8")),
    ]
    bar_y = 16
    bar_h = 8
    cur_x = 0.0
    for _, pct, col in segs:
        seg_w = (pct / 100.0) * width
        if seg_w > 0.5:
            d.add(Rect(cur_x, bar_y, seg_w, bar_h, fillColor=col, strokeColor=colors.white, strokeWidth=0.6))
            cur_x += seg_w

    # Legend row below
    lx = 0.0
    for lbl, pct, col in segs:
        d.add(Rect(lx, 4, 6, 6, fillColor=col, strokeColor=None, rx=1, ry=1))
        txt = f"{lbl}: {pct:.1f}%"
        d.add(String(lx + 9, 4.5, txt, fontName=FONT_SANS_B, fontSize=6.8, fillColor=SLATE))
        lx += width / 4.0

    return d


# ── MAIN PDF RENDERER ────────────────────────────────────────────────────────
def render_dossier_pdf_bytes(dossier: Dict[str, Any]) -> bytes:
    """Renders the redesigned Executive 2-Page Institutional PDF Dossier."""
    _ensure_fonts()

    buf = io.BytesIO()
    sym = str(dossier.get("symbol", "")).upper()
    as_of = str(dossier.get("as_of_date", ""))
    comp_name = str(dossier.get("name", sym))

    # Full-bleed header/footer painted via canvas callbacks
    def _draw_page_chrome(canvas, doc_obj):
        canvas.saveState()
        pw, ph = A4
        page_num = canvas.getPageNumber()

        if page_num == 1:
            # ── PAGE 1 EXECUTIVE OBSIDIAN MASTHEAD ───────────────────────────
            hdr_h = 22 * mm
            canvas.setFillColor(OBSIDIAN)
            canvas.rect(0, ph - hdr_h, pw, hdr_h, fill=1, stroke=0)
            # Champagne Gold precision bottom rule
            canvas.setFillColor(GOLD)
            canvas.rect(0, ph - hdr_h - 1.2, pw, 1.2, fill=1, stroke=0)

            # Bespoke Vector Logo Crest
            _draw_vprofitables_logo_on_canvas(canvas, 16 * mm, ph - 16.5 * mm, size=11.5 * mm)

            # Brand Wordmark: strictly VPROFITABLES
            canvas.setFillColor(colors.white)
            canvas.setFont(FONT_SANS_B, 13.5)
            canvas.drawString(30.5 * mm, ph - 11.2 * mm, "VPROFITABLES")
            canvas.setFillColor(GOLD)
            canvas.setFont(FONT_SANS, 7.2)
            canvas.drawString(30.5 * mm, ph - 15.6 * mm, "INSTITUTIONAL RESEARCH DOSSIER")

            # Right Metadata
            canvas.setFillColor(colors.HexColor("#CBD5E1"))
            canvas.setFont(FONT_SANS_B, 7.5)
            canvas.drawRightString(pw - 16 * mm, ph - 10.6 * mm, f"NSE: {sym}")
            canvas.setFillColor(colors.HexColor("#94A3B8"))
            canvas.setFont(FONT_MONO, 7.5)
            canvas.drawRightString(pw - 16 * mm, ph - 15.2 * mm, f"Audit Date: {as_of}")
        else:
            # ── PAGE 2 SLIM EXECUTIVE RUNNING HEADER ─────────────────────────
            hdr_h = 14 * mm
            canvas.setFillColor(OBSIDIAN)
            canvas.rect(0, ph - hdr_h, pw, hdr_h, fill=1, stroke=0)
            canvas.setFillColor(GOLD)
            canvas.rect(0, ph - hdr_h - 1.0, pw, 1.0, fill=1, stroke=0)

            _draw_vprofitables_logo_on_canvas(canvas, 16 * mm, ph - 11.0 * mm, size=8.0 * mm)
            canvas.setFillColor(colors.white)
            canvas.setFont(FONT_SANS_B, 9.5)
            canvas.drawString(26.5 * mm, ph - 8.5 * mm, "VPROFITABLES")
            canvas.setFillColor(colors.HexColor("#94A3B8"))
            canvas.setFont(FONT_SANS, 7.8)
            canvas.drawString(56 * mm, ph - 8.5 * mm, f"|   {sym} · Forensic Financial, Ownership & Risk Audit")
            canvas.setFillColor(GOLD)
            canvas.setFont(FONT_MONO_B, 7.5)
            canvas.drawRightString(pw - 16 * mm, ph - 8.5 * mm, f"Audit Date: {as_of}")

        # ── RUNNING FOOTER ON BOTH PAGES ─────────────────────────────────────
        canvas.setStrokeColor(HAIRLINE)
        canvas.setLineWidth(0.5)
        canvas.line(16 * mm, 12.5 * mm, pw - 16 * mm, 12.5 * mm)
        canvas.setFillColor(OBSIDIAN)
        canvas.setFont(FONT_SANS_B, 8)
        canvas.drawString(16 * mm, 8.2 * mm, "Vprofitables")
        canvas.setFillColor(MUTED)
        canvas.setFont(FONT_SANS, 7.2)
        canvas.drawString(36 * mm, 8.2 * mm, "·  Institutional Research Dossier")
        canvas.setFont(FONT_MONO, 7.2)
        canvas.drawRightString(pw - 16 * mm, 8.2 * mm, f"Page {page_num} of 2")

        canvas.restoreState()

    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=16 * mm,
        rightMargin=16 * mm,
        topMargin=27 * mm,
        bottomMargin=17 * mm,
        title=f"Institutional Research Dossier - {sym}",
        author="Vprofitables",
    )

    # ── TYPOGRAPHY STYLES ────────────────────────────────────────────────────
    s_company = ParagraphStyle("CompTitle", fontName=FONT_SERIF_B, fontSize=18, leading=22, textColor=OBSIDIAN, spaceAfter=3)
    s_meta = ParagraphStyle("MetaLine", fontName=FONT_SANS, fontSize=8.5, leading=12, textColor=SLATE)
    s_sec = ParagraphStyle("SecTitle", fontName=FONT_SANS_B, fontSize=10.5, leading=14, textColor=OBSIDIAN, spaceBefore=8, spaceAfter=4)
    s_body = ParagraphStyle("BodyTxt", fontName=FONT_SANS, fontSize=9.0, leading=13.5, textColor=INK)
    s_small = ParagraphStyle("SmallTxt", fontName=FONT_SANS, fontSize=7.6, leading=10.8, textColor=SLATE)
    s_card_lbl = ParagraphStyle("CardLbl", fontName=FONT_SANS_B, fontSize=7.2, leading=9.5, textColor=SLATE, spaceAfter=3)
    s_card_val = ParagraphStyle("CardVal", fontName=FONT_MONO_B, fontSize=14.5, leading=18, textColor=OBSIDIAN, spaceAfter=3)
    s_card_meta = ParagraphStyle("CardMeta", fontName=FONT_SANS_B, fontSize=7.6, leading=10.5, textColor=INK, spaceAfter=2)
    s_card_sub = ParagraphStyle("CardSub", fontName=FONT_SANS, fontSize=7.4, leading=10.2, textColor=SLATE)
    s_disc_hdr = ParagraphStyle("DiscHdr", fontName=FONT_SANS_B, fontSize=7.4, leading=10, textColor=OBSIDIAN, spaceAfter=2)
    s_disc_txt = ParagraphStyle("DiscTxt", fontName=FONT_SANS, fontSize=6.8, leading=9.5, textColor=MUTED)

    story = []

    # ═════════════════════════════════════════════════════════════════════════
    # PAGE 1: EXECUTIVE CONVICTION, TRADE GEOMETRY & FLIGHT PLAN
    # ═════════════════════════════════════════════════════════════════════════
    sector = _clean_text(dossier.get("sector", "NSE Equities"))
    horizon_label = _clean_text(dossier.get("horizon_label", "Institutional Desk"))
    rating = _clean_text(dossier.get("rating_label", "READY"))
    cmp_px = float(dossier.get("cmp", 0.0) or 0.0)
    chg_pct = float(dossier.get("change_pct", 0.0) or 0.0)
    conv = int(dossier.get("conviction_pct", 85) or 85)
    is_approved = dossier.get("verdict_status") == "APPROVED"

    chg_str = f"+{chg_pct:.2f}%" if chg_pct >= 0 else f"{chg_pct:.2f}%"
    chg_hex = "#047857" if chg_pct >= 0 else "#BE123C"
    badge_hex = "#047857" if is_approved else "#BE123C"

    # Left Company Block
    hdr_left = [
        Paragraph(
            f"<font color='{badge_hex}'><b>● {rating}</b></font>",
            ParagraphStyle("BadgeP", fontName=FONT_SANS_B, fontSize=7.5, leading=10, spaceAfter=3),
        ),
        Paragraph(_clean_text(comp_name), s_company),
        Paragraph(
            f"<b>NSE: {sym}</b> &nbsp;·&nbsp; {sector} &nbsp;·&nbsp; Desk: <b>{horizon_label}</b>",
            s_meta,
        ),
    ]

    # Right Price + Conviction Card (strictly separated lines, ZERO overlap!)
    conv_bar_w = 48 * mm
    conv_d = Drawing(conv_bar_w, 12)
    conv_d.add(Rect(0, 4, conv_bar_w, 4.5, fillColor=SOFT_LINE, strokeColor=None, rx=2, ry=2))
    conv_d.add(Rect(0, 4, conv_bar_w * max(0.05, min(1.0, conv / 100.0)), 4.5, fillColor=EMERALD if is_approved else ROSE, strokeColor=None, rx=2, ry=2))

    hdr_right_inner = Table(
        [
            [Paragraph("CURRENT MARKET PRICE", ParagraphStyle("P1", fontName=FONT_SANS_B, fontSize=6.8, leading=9, textColor=MUTED, alignment=2))],
            [Paragraph(_fmt_inr(cmp_px), ParagraphStyle("P2", fontName=FONT_MONO_B, fontSize=16.5, leading=20, textColor=OBSIDIAN, alignment=2))],
            [Paragraph(f"<font color='{chg_hex}'><b>{chg_str}</b></font> <font color='#64748B'>(Last Close)</font>", ParagraphStyle("P3", fontName=FONT_SANS, fontSize=7.6, leading=11, alignment=2))],
            [Paragraph(f"Institutional Conviction: <b>{conv}%</b>", ParagraphStyle("P4", fontName=FONT_SANS, fontSize=7.2, leading=10, textColor=SLATE, alignment=2))],
            [conv_d],
        ],
        colWidths=[54 * mm],
    )
    hdr_right_inner.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), SURFACE),
        ("BOX", (0, 0), (-1, -1), 0.7, SOFT_LINE),
        ("LINEABOVE", (0, 0), (-1, 0), 2.2, GOLD),
        ("TOPPADDING", (0, 0), (-1, -1), 2),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
        ("TOPPADDING", (0, 0), (0, 0), 6),
        ("BOTTOMPADDING", (0, -1), (-1, -1), 5),
        ("LEFTPADDING", (0, 0), (-1, -1), 7),
        ("RIGHTPADDING", (0, 0), (-1, -1), 7),
        ("ALIGN", (0, -1), (0, -1), "RIGHT"),
    ]))

    hdr_tbl = Table([[hdr_left, hdr_right_inner]], colWidths=[120 * mm, 58 * mm])
    hdr_tbl.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("TOPPADDING", (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
    ]))
    story.append(hdr_tbl)
    story.append(Spacer(1, 3.5 * mm))
    story.append(HRFlowable(width="100%", thickness=0.8, color=HAIRLINE, spaceBefore=0, spaceAfter=4))

    # ── SECTION 1: EXACT EXECUTION FLIGHT PLAN + TRADE GEOMETRY LADDER ───────
    ep = dossier.get("execution_plan")
    if ep:
        story.append(Paragraph("1. Exact Execution Flight Plan", s_sec))
        story.append(_build_trade_geometry_bar(ep, cmp_px, width=178 * mm))
        story.append(Spacer(1, 3.5 * mm))

        c1 = [
            Paragraph("<font color='#1D4ED8'>1. GTT BUY LIMIT PRICE</font>", s_card_lbl),
            Paragraph(_fmt_inr(ep["entryPrice"]), s_card_val),
            Paragraph(f"{_clean_text(ep.get('buyDate',''))} · {_clean_text(ep.get('buyTime',''))}", s_card_meta),
            Paragraph(_clean_text(ep.get("buyCondition", "")), s_card_sub),
        ]
        c2 = [
            Paragraph(f"<font color='#047857'>2. TARGET 1 (+{ep.get('target1Pct','')}%)</font>", s_card_lbl),
            Paragraph(f"<font color='#047857'>{_fmt_inr(ep['target1'])}</font>", s_card_val),
            Paragraph(f"{_clean_text(ep.get('sellDate',''))} · {_clean_text(ep.get('sellTime',''))}", s_card_meta),
            Paragraph(f"Runner Target 2: <b>{_fmt_inr(ep['target2'])}</b> (+{ep.get('target2Pct','')}%)", s_card_sub),
        ]
        c3 = [
            Paragraph(f"<font color='#BE123C'>3. STRUCTURAL STOP (-{ep.get('riskPct','')}%)</font>", s_card_lbl),
            Paragraph(f"<font color='#BE123C'>{_fmt_inr(ep['stopLoss'])}</font>", s_card_val),
            Paragraph(f"Risk-to-Reward: <font color='#1D4ED8'><b>1 : {ep.get('rrRatio','')}</b></font>", s_card_meta),
            Paragraph(f"Risk per share: {_fmt_inr(ep.get('riskPerShare', 0))}", s_card_sub),
        ]

        fp_tbl = Table([[c1, "", c2, "", c3]], colWidths=[57.5 * mm, 2.75 * mm, 57.5 * mm, 2.75 * mm, 57.5 * mm])
        fp_tbl.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (0, 0), BLUE_BG),
            ("BACKGROUND", (2, 0), (2, 0), EMERALD_BG),
            ("BACKGROUND", (4, 0), (4, 0), ROSE_BG),
            ("BOX", (0, 0), (0, 0), 0.7, BLUE_BORDER),
            ("BOX", (2, 0), (2, 0), 0.7, EMERALD_BORDER),
            ("BOX", (4, 0), (4, 0), 0.7, ROSE_BORDER),
            ("LINEABOVE", (0, 0), (0, 0), 2.5, BLUE),
            ("LINEABOVE", (2, 0), (2, 0), 2.5, EMERALD),
            ("LINEABOVE", (4, 0), (4, 0), 2.5, ROSE),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING", (0, 0), (-1, -1), 7),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
            ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ("LEFTPADDING", (1, 0), (1, 0), 0),
            ("RIGHTPADDING", (1, 0), (1, 0), 0),
            ("LEFTPADDING", (3, 0), (3, 0), 0),
            ("RIGHTPADDING", (3, 0), (3, 0), 0),
        ]))
        story.append(fp_tbl)
    else:
        story.append(Paragraph("1. Capital Preservation Directive", s_sec))
        stand_box = Table([[Paragraph(_clean_text(dossier.get("fit_reason", "Stand aside until verified institutional setup emerges.")), s_body)]], colWidths=[178 * mm])
        stand_box.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), ROSE_BG),
            ("LINEBEFORE", (0, 0), (0, -1), 3.0, ROSE),
            ("BOX", (0, 0), (-1, -1), 0.6, ROSE_BORDER),
            ("TOPPADDING", (0, 0), (-1, -1), 8),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
            ("LEFTPADDING", (0, 0), (-1, -1), 10),
            ("RIGHTPADDING", (0, 0), (-1, -1), 10),
        ]))
        story.append(stand_box)

    story.append(Spacer(1, 2.5 * mm))

    # ── SECTION 2: EXECUTIVE THESIS (NO "(In Plain English)") ────────────────
    story.append(Paragraph("2. Executive Thesis", s_sec))
    thesis_box = Table([[Paragraph(_clean_text(dossier.get("plain_english_story", "")), s_body)]], colWidths=[178 * mm])
    thesis_box.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), SURFACE),
        ("LINEBEFORE", (0, 0), (0, -1), 3.0, GOLD),
        ("BOX", (0, 0), (-1, -1), 0.6, SOFT_LINE),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
        ("LEFTPADDING", (0, 0), (-1, -1), 11),
        ("RIGHTPADDING", (0, 0), (-1, -1), 10),
    ]))
    story.append(thesis_box)
    story.append(Spacer(1, 2.5 * mm))

    # ── SECTION 3: WHY THIS OPPORTUNITY IS PROTECTED (CLEAN HEADING) ─────────
    pillars = dossier.get("protection_pillars") or []
    if pillars:
        story.append(Paragraph("3. Why This Opportunity Is Protected", s_sec))
        p_row = []
        for idx, p in enumerate(pillars[:3]):
            num_tag = f"0{idx + 1}"
            p_row.append([
                Paragraph(
                    f"<font color='#C8A253'><b>{num_tag}</b></font> &nbsp;<b>{_clean_text(p.get('title', ''))}</b>",
                    ParagraphStyle("PT", fontName=FONT_SANS_B, fontSize=8.4, leading=11, textColor=OBSIDIAN, spaceAfter=3),
                ),
                Paragraph(_clean_text(p.get("subtitle", "")), s_card_sub),
            ])
            if idx < 2:
                p_row.append("")
        while len(p_row) < 5:
            p_row.append("")

        p_tbl = Table([p_row], colWidths=[57.5 * mm, 2.75 * mm, 57.5 * mm, 2.75 * mm, 57.5 * mm])
        p_tbl.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (0, 0), SURFACE),
            ("BACKGROUND", (2, 0), (2, 0), SURFACE),
            ("BACKGROUND", (4, 0), (4, 0), SURFACE),
            ("BOX", (0, 0), (0, 0), 0.6, SOFT_LINE),
            ("BOX", (2, 0), (2, 0), 0.6, SOFT_LINE),
            ("BOX", (4, 0), (4, 0), 0.6, SOFT_LINE),
            ("LINEABOVE", (0, 0), (0, 0), 1.8, OBSIDIAN),
            ("LINEABOVE", (2, 0), (2, 0), 1.8, OBSIDIAN),
            ("LINEABOVE", (4, 0), (4, 0), 1.8, OBSIDIAN),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING", (0, 0), (-1, -1), 7),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
            ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ("LEFTPADDING", (1, 0), (1, 0), 0),
            ("RIGHTPADDING", (1, 0), (1, 0), 0),
            ("LEFTPADDING", (3, 0), (3, 0), 0),
            ("RIGHTPADDING", (3, 0), (3, 0), 0),
        ]))
        story.append(p_tbl)
        story.append(Spacer(1, 2.5 * mm))

    # ── SECTION 4: INSTITUTIONAL POSITION SIZING & RISK ALLOCATION MATRIX ────
    if ep and float(ep.get("entryPrice", 0)) > 0:
        story.append(Paragraph("4. Position Sizing & Capital Risk Matrix (1.5% Portfolio Risk Discipline)", s_sec))
        entry_p = float(ep["entryPrice"])
        stop_p = float(ep["stopLoss"])
        t1_p = float(ep["target1"])
        rps = max(entry_p - stop_p, entry_p * 0.01)
        gps = max(t1_p - entry_p, 0.0)

        sz_rows = [[
            "Portfolio Capital",
            "Max Risk (1.5%)",
            "Suggested Qty",
            "Capital Deployed",
            "Loss at Stop",
            "Projected Gain (T1)",
        ]]
        for cap in (100000, 250000, 500000, 1000000):
            risk_budget = cap * 0.015
            max_alloc = cap * 0.18  # 18% single-position cap
            qty_by_risk = int(risk_budget // rps)
            qty_by_cap = int(max_alloc // entry_p)
            qty = max(1, min(qty_by_risk, qty_by_cap))
            deployed = qty * entry_p
            max_loss = qty * rps
            exp_gain = qty * gps
            sz_rows.append([
                _fmt_inr(cap, 0),
                _fmt_inr(risk_budget, 0),
                f"{qty:,} sh",
                f"{_fmt_inr(deployed, 0)} ({deployed/cap*100:.0f}%)",
                f"-{_fmt_inr(max_loss, 0)}",
                f"+{_fmt_inr(exp_gain, 0)}",
            ])

        sz_tbl = Table(sz_rows, colWidths=[30 * mm, 26 * mm, 24 * mm, 38 * mm, 28 * mm, 32 * mm])
        sz_tbl.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), OBSIDIAN),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), FONT_SANS_B),
            ("FONTSIZE", (0, 0), (-1, 0), 7.4),
            ("FONTNAME", (0, 1), (-1, -1), FONT_MONO),
            ("FONTSIZE", (0, 1), (-1, -1), 7.8),
            ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
            ("TEXTCOLOR", (4, 1), (4, -1), ROSE),
            ("TEXTCOLOR", (5, 1), (5, -1), EMERALD),
            ("FONTNAME", (5, 1), (5, -1), FONT_MONO_B),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, SURFACE]),
            ("LINEBELOW", (0, 0), (-1, 0), 1.2, GOLD),
            ("GRID", (0, 0), (-1, -1), 0.35, SOFT_LINE),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ("LEFTPADDING", (0, 0), (-1, -1), 6),
            ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ]))
        story.append(sz_tbl)

    # ═════════════════════════════════════════════════════════════════════════
    # PAGE 2: FORENSIC FINANCIAL, OWNERSHIP & RISK AUDIT (NO "Page 2 · ")
    # ═════════════════════════════════════════════════════════════════════════
    story.append(PageBreak())
    # Push slightly up since Page 2 header is slimmer (14mm vs 22mm)
    story.append(Spacer(1, -6 * mm))
    story.append(Paragraph("Forensic Financial, Ownership & Risk Audit", ParagraphStyle("P2Title", fontName=FONT_SERIF_B, fontSize=16.5, leading=20, textColor=OBSIDIAN, spaceAfter=2)))
    story.append(Paragraph(f"<b>NSE: {sym}</b> &nbsp;·&nbsp; Source: NSE Bhavcopy · Audited Annual Financials · SEBI Quarterly Shareholding Filings", s_meta))
    story.append(HRFlowable(width="100%", thickness=0.9, color=GOLD, spaceBefore=4, spaceAfter=6))

    # ── SECTION 5: 5-YEAR AUDITED FINANCIAL TRAJECTORY ───────────────────────
    story.append(Paragraph(f"5. 5-Year Audited Financial Trajectory ({RUPEE_SYM.strip()} Crores)", s_sec))
    fin_list = dossier.get("financials_5y") or []
    if fin_list:
        is_fin = dossier.get("is_financial", False)
        f_data = [["Fiscal Period", "Revenue (Cr)", "Net Profit (Cr)", "OPM %", "ROE %", "Net NPA %" if is_fin else "Debt / Equity", "OCF / PAT"]]
        for f in fin_list:
            f_data.append([
                str(f.get("period", "")),
                _fmt_cr(f.get("sales_cr", 0)),
                _fmt_cr(f.get("net_profit_cr", 0)),
                f"{f.get('opm_pct', 0)}%",
                f"{f['roe_pct']}%" if f.get("roe_pct") is not None else "—",
                (f"{f['net_npa_pct']}%" if f.get("net_npa_pct") is not None else "—") if is_fin else (f"{f['debt_to_equity']}x" if f.get("debt_to_equity") is not None else "—"),
                f"{f['ocf_to_pat']}x" if f.get("ocf_to_pat") is not None else "—",
            ])
        f_tbl = Table(f_data, colWidths=[26 * mm, 28 * mm, 28 * mm, 21 * mm, 22 * mm, 28 * mm, 25 * mm])
        f_tbl.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), OBSIDIAN),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), FONT_SANS_B),
            ("FONTSIZE", (0, 0), (-1, 0), 7.6),
            ("FONTNAME", (0, 1), (-1, -1), FONT_MONO),
            ("FONTSIZE", (0, 1), (-1, -1), 8.0),
            ("FONTNAME", (0, 1), (0, -1), FONT_SANS_B),
            ("TEXTCOLOR", (2, 1), (2, -1), EMERALD),
            ("FONTNAME", (2, 1), (2, -1), FONT_MONO_B),
            ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, SURFACE]),
            ("LINEBELOW", (0, 0), (-1, 0), 1.2, GOLD),
            ("GRID", (0, 0), (-1, -1), 0.35, SOFT_LINE),
            ("TOPPADDING", (0, 0), (-1, -1), 4.5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4.5),
            ("LEFTPADDING", (0, 0), (-1, -1), 6),
            ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ]))
        story.append(f_tbl)
        story.append(Spacer(1, 3 * mm))
        story.append(_build_financial_growth_chart(fin_list, width=178 * mm))
    else:
        story.append(Paragraph("Historical annual filings not available for this newly listed issuer.", s_small))
    story.append(Spacer(1, 3 * mm))

    # ── SECTION 6: 4-QUARTER INSTITUTIONAL SPONSORSHIP ───────────────────────
    story.append(Paragraph("6. 4-Quarter Institutional Sponsorship (SEBI Filings)", s_sec))
    sh_list = dossier.get("shareholding_4q") or []
    if sh_list:
        sh_data = [["Quarter", "Promoter %", "FII %", "DII %", "Total Inst. %", "Pledged %"]]
        for s in sh_list:
            fii_v = float(s.get("fii_pct", 0) or 0)
            dii_v = float(s.get("dii_pct", 0) or 0)
            sh_data.append([
                str(s.get("period", "")),
                f"{float(s.get('promoter_pct', 0) or 0):.2f}%",
                f"{fii_v:.2f}%",
                f"{dii_v:.2f}%",
                f"{(fii_v + dii_v):.2f}%",
                f"{float(s.get('pledged_pct', 0) or 0):.2f}%",
            ])
        sh_tbl = Table(sh_data, colWidths=[33 * mm, 29 * mm, 29 * mm, 29 * mm, 30 * mm, 28 * mm])
        sh_tbl.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), OBSIDIAN),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), FONT_SANS_B),
            ("FONTSIZE", (0, 0), (-1, 0), 7.6),
            ("FONTNAME", (0, 1), (-1, -1), FONT_MONO),
            ("FONTSIZE", (0, 1), (-1, -1), 8.0),
            ("FONTNAME", (0, 1), (0, -1), FONT_SANS_B),
            ("FONTNAME", (4, 1), (4, -1), FONT_MONO_B),
            ("TEXTCOLOR", (4, 1), (4, -1), BLUE),
            ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, SURFACE]),
            ("LINEBELOW", (0, 0), (-1, 0), 1.2, GOLD),
            ("GRID", (0, 0), (-1, -1), 0.35, SOFT_LINE),
            ("TOPPADDING", (0, 0), (-1, -1), 4.5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4.5),
            ("LEFTPADDING", (0, 0), (-1, -1), 6),
            ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ]))
        story.append(sh_tbl)
        story.append(Spacer(1, 2.5 * mm))
        story.append(_build_ownership_bar(sh_list[-1], width=178 * mm))
    story.append(Spacer(1, 2.5 * mm))

    # ── SECTION 7: SMART MONEY CUSTODY & RISK INVALIDATION MANDATE ───────────
    story.append(Paragraph("7. Smart Money Custody & Risk Invalidation Mandate", s_sec))
    sm = dossier.get("smart_money") or {}
    next_ev = dossier.get("next_earnings")
    ev_str = f"{next_ev['date']}" if next_ev else "Clear (No 48h Blackout)"

    kpi_tbl = Table([[
        [
            Paragraph("20-DAY AVG DELIVERY CUSTODY", ParagraphStyle("KL1", fontName=FONT_SANS_B, fontSize=6.6, textColor=MUTED)),
            Paragraph(f"{sm.get('avg_deliv_20d_pct', 50)}%", ParagraphStyle("KV1", fontName=FONT_MONO_B, fontSize=11.5, textColor=OBSIDIAN)),
        ],
        [
            Paragraph("30-DAY NET BLOCK FLOW", ParagraphStyle("KL2", fontName=FONT_SANS_B, fontSize=6.6, textColor=MUTED)),
            Paragraph(f"{RUPEE_SYM}{sm.get('bulk_30d_net_cr', 0)} Cr", ParagraphStyle("KV2", fontName=FONT_MONO_B, fontSize=11.5, textColor=EMERALD if float(sm.get('bulk_30d_net_cr', 0) or 0) >= 0 else ROSE)),
        ],
        [
            Paragraph("EARNINGS BLACKOUT GATE", ParagraphStyle("KL3", fontName=FONT_SANS_B, fontSize=6.6, textColor=MUTED)),
            Paragraph(_clean_text(ev_str), ParagraphStyle("KV3", fontName=FONT_SANS_B, fontSize=9.5, textColor=EMERALD if not next_ev else AMBER)),
        ],
    ]], colWidths=[59 * mm, 59 * mm, 60 * mm])
    kpi_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), SURFACE),
        ("GRID", (0, 0), (-1, -1), 0.5, SOFT_LINE),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
    ]))
    story.append(kpi_tbl)
    story.append(Spacer(1, 3 * mm))

    rules_paras = [
        Paragraph(f"<font color='#C8A253'><b>▪</b></font> &nbsp;{_clean_text(rule)}", ParagraphStyle("RuleP", fontName=FONT_SANS, fontSize=8.3, leading=12, textColor=INK, spaceAfter=2.5))
        for rule in (dossier.get("risk_rules") or [])
    ]
    if rules_paras:
        rules_box = Table([[rules_paras]], colWidths=[178 * mm])
        rules_box.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), colors.white),
            ("BOX", (0, 0), (-1, -1), 0.6, SOFT_LINE),
            ("LINEBEFORE", (0, 0), (0, -1), 2.5, OBSIDIAN),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ("LEFTPADDING", (0, 0), (-1, -1), 9),
            ("RIGHTPADDING", (0, 0), (-1, -1), 9),
        ]))
        story.append(rules_box)

    story.append(Spacer(1, 5 * mm))

    # ── INSTITUTIONAL DISCLAIMER BOX (FOR BUY-ZONE EMAIL DISTRIBUTION) ───────
    disc_content = [
        Paragraph("VPROFITABLES — IMPORTANT DISCLOSURE & RISK DISCLAIMER", s_disc_hdr),
        Paragraph(
            "This Institutional Research Dossier is automatically compiled and distributed by Vprofitables for systematic "
            "equity research, quantitative screening, and educational decision-support purposes only. It does not constitute "
            "personalized investment advice, a solicitation, or an offer to buy or sell any security under SEBI (Investment Advisers) "
            "Regulations, 2013. Investments in Indian equity securities are subject to market, liquidity, gap-risk, and company-specific "
            "risks; past performance and historical backtests are not indicative of future returns. While all financial statements, "
            "shareholding disclosures, and price levels are sourced from audited exchange and regulatory filings believed to be reliable, "
            "Vprofitables makes no warranty regarding completeness or execution fill prices. Investors must independently verify GTT limit "
            "prices, structural stop-losses, tax implications, and portfolio position sizing with their personal risk mandate or a "
            "SEBI-registered financial advisor prior to placing any order.",
            s_disc_txt,
        ),
    ]
    disc_tbl = Table([[disc_content]], colWidths=[178 * mm])
    disc_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), SURFACE_ALT),
        ("BOX", (0, 0), (-1, -1), 0.6, HAIRLINE),
        ("LINEABOVE", (0, 0), (-1, 0), 1.5, GOLD),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("LEFTPADDING", (0, 0), (-1, -1), 9),
        ("RIGHTPADDING", (0, 0), (-1, -1), 9),
    ]))
    story.append(KeepTogether(disc_tbl))

    doc.build(story, onFirstPage=_draw_page_chrome, onLaterPages=_draw_page_chrome)
    return buf.getvalue()
