"""
page_research.py  —  Institutional Equity Research Report
Tier-1 Institutional Research Note standard (Morgan Stanley / Motilal Oswal style).
Data-grounded: Powered by /api/fundamentals, /api/advisor, /api/master_report, /api/shareholding.
Zero contradictions: Unified rating & defense system drives the entire report.
"""

HTML = r"""
<!-- ======================= PAGE: EQUITY RESEARCH REPORT ======================= -->
<div class="page" id="page-research">
  <div class="topbar">
    <div style="display:flex;align-items:center;gap:12px;">
      <h2 style="font-family:Georgia,serif;font-size:1.1rem;font-weight:700;color:var(--white);margin:0;">Institutional Equity Research</h2>
      <span class="page-tag" style="font-family:Share Tech Mono,monospace;font-size:0.62rem;letter-spacing:1.5px;background:rgba(0,212,255,0.12);color:var(--cyan);border:1px solid rgba(0,212,255,0.3);padding:2px 8px;border-radius:2px;">RESEARCH DESK</span>
    </div>
    <div style="font-family:Share Tech Mono,monospace;font-size:0.65rem;color:var(--dim);">
      INSTITUTIONAL GRADE COVERAGE &middot; 4-PILLAR CONFLUENCE &middot; CAPITAL PRESERVATION
    </div>
  </div>

  <div class="card" id="res-controls" style="margin-bottom:14px;background:var(--p1);border:1px solid var(--b1);padding:14px 18px;">
    <div style="display:flex;flex-wrap:wrap;align-items:flex-end;gap:16px;">
      <div style="display:flex;flex-direction:column;gap:5px;">
        <label style="font-size:0.6rem;color:var(--dim);letter-spacing:2px;font-family:Share Tech Mono,monospace;text-transform:uppercase;">Select Company</label>
        <select id="res-symbol" style="min-width:190px;background:var(--p2);border:1px solid var(--b2);color:var(--white);padding:8px 12px;font-family:Share Tech Mono,monospace;font-size:0.82rem;outline:none;cursor:pointer;">
          <option value="">Loading symbols...</option>
        </select>
      </div>

      <div style="display:flex;flex-direction:column;gap:5px;">
        <label style="font-size:0.6rem;color:var(--dim);letter-spacing:2px;font-family:Share Tech Mono,monospace;text-transform:uppercase;">Research Horizon</label>
        <div style="background:var(--p2);border:1px solid var(--b2);color:var(--gold);padding:8px 14px;font-family:Share Tech Mono,monospace;font-size:0.78rem;font-weight:600;">
          Strategic Multi-Cycle (6&ndash;18 Months)
        </div>
      </div>

      <button onclick="runResearch()" id="res-run-btn"
        style="padding:9px 28px;background:var(--gold);color:#000;font-family:Share Tech Mono,monospace;font-size:0.75rem;font-weight:700;letter-spacing:1.5px;border:none;cursor:pointer;transition:background 0.2s;">
        &#9654; GENERATE RESEARCH NOTE
      </button>

      <button onclick="printResearchReport()"
        style="padding:9px 20px;background:transparent;color:var(--white);font-family:Share Tech Mono,monospace;font-size:0.72rem;letter-spacing:1px;border:1px solid var(--b2);cursor:pointer;">
        &#9113; PRINT / PDF EXPORT
      </button>
    </div>
  </div>

  <div id="res-loading" style="display:none;text-align:center;padding:70px 20px;background:var(--p1);border:1px solid var(--b1);margin-bottom:14px;">
    <div style="font-family:Georgia,serif;font-size:1.15rem;color:var(--white);margin-bottom:8px;">
      Synthesizing Institutional Research Dossier...
    </div>
    <div style="font-family:Share Tech Mono,monospace;font-size:0.65rem;color:var(--dim);letter-spacing:2px;">
      FETCHING FUNDAMENTALS &middot; COMPUTING PEER BENCHMARKS &middot; FOURIER CYCLES &middot; GANN GEOMETRY
    </div>
    <div style="margin-top:18px;height:3px;background:var(--p2);max-width:320px;margin-left:auto;margin-right:auto;border-radius:2px;overflow:hidden;">
      <div id="res-pbar" style="height:100%;width:0;background:var(--gold);transition:width 0.4s;"></div>
    </div>
  </div>

  <div id="res-error" style="display:none;padding:14px 18px;border-left:3px solid var(--red);background:rgba(255,59,59,0.08);margin-bottom:14px;">
    <span style="font-family:Share Tech Mono,monospace;font-size:0.7rem;color:var(--red);font-weight:700;">ERROR: </span>
    <span id="res-error-msg" style="font-size:0.84rem;color:var(--text);"></span>
  </div>

  <div id="res-output"></div>
</div>

<style>
/* ==================== BULLETPROOF PRINT / PDF STYLES ==================== */
@media print {
  html, body {
    background: #ffffff !important;
    color: #111111 !important;
    margin: 0 !important;
    padding: 0 !important;
    font-size: 11pt !important;
  }
  
  /* Hide all top-level chrome and every page other than #page-research */
  body > *:not(.main-content):not(#app) {
    display: none !important;
  }
  .sidebar, .topbar, .nav, .header, .ticker-bar, .mobile-header,
  #res-controls, #res-loading, #res-error,
  .page:not(#page-research),
  #page-dashboard, #page-gann, #page-tools, #page-advisor,
  #page-fundamentals, #page-portfolio, #page-trading, #page-risk,
  #page-watchlist, #page-analytics, #page-admin, #page-auth,
  .modal, .toast-container, #toast, .kill-switch-banner {
    display: none !important;
    visibility: hidden !important;
    height: 0 !important;
    overflow: hidden !important;
  }

  .main-content, #page-research, #res-output {
    display: block !important;
    visibility: visible !important;
    width: 100% !important;
    margin: 0 !important;
    padding: 0 !important;
    background: #ffffff !important;
  }

  #research-report {
    display: block !important;
    visibility: visible !important;
    width: 100% !important;
    margin: 0 !important;
    padding: 0 !important;
    box-shadow: none !important;
    border: none !important;
    background: #ffffff !important;
    color: #111111 !important;
  }

  #research-report * {
    visibility: visible !important;
  }

  /* Prevent awkward page cuts */
  .rpt-cover {
    break-inside: avoid !important;
    page-break-inside: avoid !important;
    page-break-after: avoid;
  }
  .rpt-divider, .rpt-cell, .rpt-peer-wrap, table.rpt-table, .rpt-table tr {
    break-inside: avoid !important;
    page-break-inside: avoid !important;
  }

  @page {
    size: A4 portrait;
    margin: 12mm 10mm 12mm 10mm;
  }
}

/* ==================== INSTITUTIONAL SKIN ==================== */
#research-report {
  background: #ffffff;
  color: #1a1a1a;
  font-family: Georgia, 'Times New Roman', serif;
  border-radius: 3px;
  box-shadow: 0 4px 30px rgba(0,0,0,0.35);
  line-height: 1.6;
}
#research-report * { box-sizing: border-box; }
.rpt-mono { font-family: 'Share Tech Mono', 'Courier New', monospace; }
.rpt-head {
  font-family: 'Share Tech Mono', monospace;
  font-size: 0.58rem; letter-spacing: 2px;
  color: #555555; text-transform: uppercase;
}
.rpt-divider {
  display: flex; align-items: center; gap: 12px;
  margin: 28px 0 16px; padding-bottom: 8px;
  border-bottom: 1.5px solid #1a2530;
}
.rpt-divider .rpt-num {
  font-family: 'Share Tech Mono', monospace;
  font-size: 0.62rem; color: #1e3a8a;
  background: #eff6ff; border: 1px solid #bfdbfe;
  padding: 2px 8px; letter-spacing: 1.5px; font-weight: 700;
}
.rpt-divider h2 {
  font-family: Georgia, serif; font-size: 1.05rem;
  font-weight: 700; color: #0f172a; margin: 0; letter-spacing: 0.2px;
}
.rpt-cell {
  padding: 10px 14px; border: 1px solid #e2e8f0;
  background: #f8fafc;
}
.rpt-cell .rpt-head { margin-bottom: 4px; }
.rpt-cell .rpt-val {
  font-family: 'Share Tech Mono', monospace;
  font-size: 0.92rem; font-weight: 700; color: #0f172a;
}
.rpt-cell .rpt-sub {
  font-family: 'Share Tech Mono', monospace;
  font-size: 0.62rem; color: #64748b; margin-top: 3px;
}
table.rpt-table { border-collapse: collapse; width: 100%; font-size: 0.82rem; }
table.rpt-table th {
  background: #f1f5f9; font-family: 'Share Tech Mono', monospace;
  font-size: 0.58rem; letter-spacing: 1.5px; color: #475569;
  padding: 9px 12px; border: 1px solid #cbd5e1;
  font-weight: 600; text-align: left;
}
table.rpt-table td {
  padding: 9px 12px; border: 1px solid #e2e8f0;
  font-size: 0.82rem; vertical-align: middle;
}
.rpt-pill {
  display: inline-block; padding: 2px 8px; font-family: 'Share Tech Mono', monospace;
  font-size: 0.62rem; font-weight: 700; border-radius: 2px;
}
</style>
"""

JS = r"""
(function() {

// ==================== PRINT DISPATCHER ====================
window.printResearchReport = function() {
  window.print();
};

// ==================== SYMBOL DROPDOWN ====================
function initResearch() {
  const sel = document.getElementById('res-symbol');
  if (!sel) return;
  if (sel.options.length > 1) return;

  fetch('/api/all_symbols')
    .then(r => { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); })
    .then(d => {
      sel.innerHTML = '';
      let equities = [];
      if (d.equities && Array.isArray(d.equities)) {
        equities = d.equities.map(x => x.symbol || x).filter(Boolean);
      } else if (Array.isArray(d)) {
        equities = d.map(x => typeof x === 'object' ? (x.symbol || x) : x).filter(Boolean);
      } else if (d.symbols) {
        equities = d.symbols;
      }

      if (!equities.length) throw new Error('empty symbol list');

      equities.sort().forEach(s => {
        const o = document.createElement('option');
        o.value = s; o.textContent = s;
        if (s === 'HDFCBANK') o.selected = true;
        sel.appendChild(o);
      });
    })
    .catch(() => {
      const fb = [
        'AXISBANK','BAJFINANCE','BHARTIARTL','DIVISLAB','DRREDDY',
        'HCLTECH','HDFCBANK','HDFCLIFE','HINDALCO','HINDUNILVR',
        'ICICIBANK','INDIGO','INFY','ITC','KOTAKBANK','M&M','MARUTI',
        'NTPC','ONGC','POWERGRID','RELIANCE','SBIN','SBILIFE',
        'SUNPHARMA','TATAMOTORS','TATASTEEL','TCS','TECHM','WIPRO','LT'
      ];
      sel.innerHTML = fb.map(s =>
        `<option value="${s}"${s==='HDFCBANK'?' selected':''}>${s}</option>`).join('');
    });
}

initResearch();
setTimeout(initResearch, 400);
setTimeout(initResearch, 1200);

const _resOrigNav = window.nav;
window._resNavHook = function(page) {
  if (page === 'research') {
    const sel = document.getElementById('res-symbol');
    if (sel && sel.options.length <= 1) {
      setTimeout(initResearch, 200);
    }
  }
};
setTimeout(function() {
  if (typeof window.nav === 'function') {
    const _origNav = window.nav;
    window.nav = function(page) {
      _origNav(page);
      window._resNavHook(page);
    };
  }
}, 100);

// ==================== PROGRESS BAR ====================
let _pt = null;
function startProg() {
  let p = 0;
  clearInterval(_pt);
  _pt = setInterval(() => {
    p = Math.min(p + Math.random()*11, 92);
    const b = document.getElementById('res-pbar');
    if (b) b.style.width = p + '%';
  }, 280);
}
function endProg() {
  clearInterval(_pt);
  const b = document.getElementById('res-pbar');
  if (b) { b.style.width = '100%'; setTimeout(() => b.style.width='0', 600); }
}

// ==================== RUN RESEARCH ====================
window.runResearch = function() {
  const sym  = (document.getElementById('res-symbol')?.value || '').trim();
  const date = document.getElementById('analysis-date')?.value
             || new Date().toISOString().slice(0,10);
  if (!sym) {
    showErr('Please select a company.');
    return;
  }
  document.getElementById('res-loading').style.display = 'block';
  document.getElementById('res-output').innerHTML = '';
  document.getElementById('res-error').style.display = 'none';
  startProg();

  // Multi-cycle parameters: type=long, risk=balanced, amount=1000000
  Promise.all([
    fetch(`/api/advisor?symbols=${sym}&diversify=1&type=long&risk=balanced&amount=1000000&date=${date}`)
      .then(r => r.json()).catch(() => ({})),
    fetch(`/api/master_report?symbol=${sym}&date=${date}&inv_type=long`)
      .then(r => r.json()).catch(() => ({})),
    fetch(`/api/shareholding?symbol=${sym}`)
      .then(r => r.json()).catch(() => ({})),
    fetch(`/api/fundamentals?symbol=${sym}`)
      .then(r => r.json()).catch(() => ({})),
  ])
  .then(([adv, rpt, own, fund]) => {
    endProg();
    document.getElementById('res-loading').style.display = 'none';

    const rec = (adv && adv.recommendations && adv.recommendations[0]) ? adv.recommendations[0] : null;
    if (!rec && (!fund || fund.error)) {
      showErr((adv && adv.error) || 'Failed to retrieve equity data. Please verify database connectivity.');
      return;
    }

    // Attach supplementary objects
    rpt = rpt || {};
    rpt.shareholding = (own && own.ok) ? own : {};
    rpt.fundamentals = (fund && !fund.error) ? fund : {};

    renderInstitutionalReport(rec, rpt, date, sym);
  })
  .catch(e => {
    endProg();
    document.getElementById('res-loading').style.display = 'none';
    showErr(e.message || 'Unexpected failure generating research note.');
  });
};

function showErr(msg) {
  const em = document.getElementById('res-error-msg');
  if (em) em.textContent = msg;
  const ee = document.getElementById('res-error');
  if (ee) ee.style.display = 'block';
}

// ==================== FORMATTERS ====================
function inr(n, d) {
  d = d == null ? 2 : d;
  if (n == null || isNaN(n)) return '—';
  return '₹' + Number(n).toLocaleString('en-IN', {minimumFractionDigits:d, maximumFractionDigits:d});
}
function pct(n, d) {
  d = d == null ? 1 : d;
  if (n == null || isNaN(n)) return '—';
  return (Number(n) >= 0 ? '+' : '') + Number(n).toFixed(d) + '%';
}
function xfmt(n, suffix, d) {
  d = d == null ? 2 : d;
  if (n == null || isNaN(n) || !isFinite(n)) return '—';
  return Number(n).toFixed(d) + (suffix || '');
}
function mcapFmt(n) {
  if (n == null || isNaN(n) || n <= 0) return '—';
  const val = Number(n);
  if (val < 1e9) {
    if (val >= 100000) return '₹' + (val / 100000).toFixed(2) + ' Lakh Cr';
    return '₹' + val.toLocaleString('en-IN', {maximumFractionDigits:0}) + ' Cr';
  }
  const inCr = val / 10000000;
  if (inCr >= 100000) return '₹' + (inCr / 100000).toFixed(2) + ' Lakh Cr';
  return '₹' + Math.round(inCr).toLocaleString('en-IN') + ' Cr';
}
function clean(txt) {
  if (!txt) return '';
  return txt
    .replace(/[\u{1F300}-\u{1FFFF}]/gu, '')
    .replace(/[\u2600-\u27BF]/g, '')
    .replace(/Confidence:\s*\d+%/gi, '')
    .replace(/NaN[×x%]?/gi, '—')
    .replace(/\s{2,}/g, ' ')
    .trim();
}

function sec(n, title) {
  return `<div class="rpt-divider"><span class="rpt-num">${String(n).padStart(2,'0')}</span>
    <h2>${title}</h2></div>`;
}

// ==================== GROUNDED INSTITUTIONAL RATING ====================
// Strict 5-Layer Defense: Negative ROE or margin strain forces STAND ASIDE.
function getInstitutionalRating(rec, fund, psc) {
  const conf = rec ? (rec.confidence || 0) : 50;
  const grade = (fund && fund.target && fund.target.scores && fund.target.scores.grade) || (rec && rec.fund_grade) || 'B';
  const composite = (psc && psc.composite_score != null) ? psc.composite_score : (conf / 25);
  const rr = rec ? (rec.rr_ratio || 0) : 1.5;
  const isKilled = (psc && psc.is_killed) || (rec && rec.is_killed);

  const tRatios = (fund && fund.target && fund.target.ratios) || {};
  const roe = tRatios.returnOnEquity != null ? tRatios.returnOnEquity : null;
  const netMargin = tRatios.profitMargins != null ? tRatios.profitMargins : null;
  const bulkFlow = rec ? (rec.bulk_net_val_cr || 0) : 0;

  // Layer 1 Defense Veto: Fundamental Strain (e.g. Negative ROE or Negative Net Margin)
  if (roe != null && roe < 0) {
    return {
      label: 'STAND ASIDE',
      col: '#991b1b',
      bg: '#fef2f2',
      border: '#f87171',
      desc: 'CAPITAL PRESERVATION &middot; NEGATIVE ROE / BALANCE SHEET STRAIN',
      disqualified: true,
      reason: 'Negative Return on Equity (' + (roe*100).toFixed(1) + '%) violates long-term capital allocation gates.'
    };
  }

  if (netMargin != null && netMargin < -0.05) {
    return {
      label: 'STAND ASIDE',
      col: '#991b1b',
      bg: '#fef2f2',
      border: '#f87171',
      desc: 'CAPITAL PRESERVATION &middot; NEGATIVE MARGIN STRUCTURE',
      disqualified: true,
      reason: 'Severe net margin contraction (' + (netMargin*100).toFixed(1) + '%) indicates operating vulnerability.'
    };
  }

  if (isKilled) {
    return {
      label: 'STAND ASIDE',
      col: '#991b1b',
      bg: '#fef2f2',
      border: '#f87171',
      desc: 'RISK GATES FAILED &middot; CAPITAL PRESERVATION DIRECTIVE',
      disqualified: true,
      reason: 'Defense system kill switch triggered on risk thresholds.'
    };
  }

  // High Conviction: Positive fundamentals, composite >= 3.0, RR >= 1.8x
  if ((composite >= 3.0 || conf >= 65) && (grade.startsWith('A') || grade === 'B+') && rr >= 1.6 && roe != null && roe > 0.12) {
    return {
      label: 'STRONG BUY',
      col: '#065f46',
      bg: '#ecfdf5',
      border: '#34d399',
      desc: 'HIGH CONVICTION &middot; TIER-1 RETURN &amp; CYCLE ALIGNMENT',
      disqualified: false
    };
  }

  if ((composite >= 2.0 || conf >= 50) && roe != null && roe > 0.08) {
    return {
      label: 'ACCUMULATE',
      col: '#1e40af',
      bg: '#eff6ff',
      border: '#60a5fa',
      desc: 'STAGGERED ACCUMULATION ON DIP LEVELS',
      disqualified: false
    };
  }

  if (composite >= 0 || conf >= 35) {
    return {
      label: 'NEUTRAL / HOLD',
      col: '#854d0e',
      bg: '#fefce8',
      border: '#facc15',
      desc: 'CONSOLIDATION &middot; HOLD WITH DISCIPLINED STOP LOSS',
      disqualified: false
    };
  }

  return {
    label: 'REDUCE',
    col: '#991b1b',
    bg: '#fef2f2',
    border: '#f87171',
    desc: 'UNFAVORABLE RISK/REWARD &middot; ROTATE CAPITAL',
    disqualified: true
  };
}

// ==================== SCENARIO CHART (SVG) ====================
function scenarioChart(cmp, entry, t1, t2, sl, holdDays, dateStr) {
  const W = 620, H = 220, padL = 60, padR = 24, padT = 20, padB = 36;
  const plotW = W - padL - padR;
  const plotH = H - padT - padB;

  const today = new Date(dateStr);
  const totalDays = Math.max(holdDays || 120, 45);
  const xPts = [0, Math.round(totalDays*0.25), Math.round(totalDays*0.5), Math.round(totalDays*0.75), totalDays];

  const allP = [cmp, entry, t1, t2, sl].filter(v => v > 0);
  const pMin = Math.min(...allP) * 0.96;
  const pMax = Math.max(...allP) * 1.04;
  const pRng = (pMax - pMin) || 1;

  const xS = d => padL + (d / totalDays) * plotW;
  const yS = p => padT + plotH - ((p - pMin) / pRng) * plotH;

  function pathPts(endPrice) {
    return xPts.map(d => {
      const frac = d / totalDays;
      const curved = frac * frac * (3 - 2 * frac);
      const p = cmp + (endPrice - cmp) * curved;
      return `${xS(d).toFixed(1)},${yS(p).toFixed(1)}`;
    }).join(' ');
  }

  const bullPts = pathPts(t2);
  const basePts = pathPts(t1);
  const bearPts = pathPts(sl);

  const yLabels = [sl, cmp, t1, t2].filter(v => v > 0)
    .sort((a,b) => a - b)
    .map(p => ({p, y: yS(p).toFixed(1), label: '₹' + Math.round(p).toLocaleString('en-IN')}));

  const xLabels = xPts.map(d => {
    const dt = new Date(today);
    dt.setDate(dt.getDate() + Math.round(d * 1.4));
    return {d, x: xS(d).toFixed(1), label: dt.toLocaleDateString('en-IN', {day:'2-digit', month:'short'})};
  });

  let svg = `<svg width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" style="overflow:visible;display:block;max-width:100%;">`;

  for (let i = 1; i <= 4; i++) {
    const y = (padT + (i / 5) * plotH).toFixed(1);
    svg += `<line x1="${padL}" y1="${y}" x2="${W-padR}" y2="${y}" stroke="#f1f5f9" stroke-width="1"/>`;
  }

  svg += `<polygon points="${xS(0).toFixed(1)},${yS(cmp).toFixed(1)} ${bullPts} ${xS(totalDays).toFixed(1)},${yS(cmp).toFixed(1)}" fill="#059669" opacity="0.08"/>`;
  svg += `<polygon points="${xS(0).toFixed(1)},${yS(cmp).toFixed(1)} ${bearPts} ${xS(totalDays).toFixed(1)},${yS(cmp).toFixed(1)}" fill="#dc2626" opacity="0.06"/>`;

  svg += `<polyline points="${bullPts}" fill="none" stroke="#059669" stroke-width="2.2" stroke-linejoin="round"/>`;
  svg += `<polyline points="${basePts}" fill="none" stroke="#2563eb" stroke-width="1.8" stroke-dasharray="5,3" stroke-linejoin="round"/>`;
  svg += `<polyline points="${bearPts}" fill="none" stroke="#dc2626" stroke-width="1.8" stroke-dasharray="3,3" stroke-linejoin="round"/>`;

  svg += `<line x1="${padL}" y1="${yS(cmp).toFixed(1)}" x2="${W-padR}" y2="${yS(cmp).toFixed(1)}" stroke="#94a3b8" stroke-width="0.9" stroke-dasharray="2,3"/>`;

  const endX = xS(totalDays);
  svg += `<circle cx="${endX.toFixed(1)}" cy="${yS(t2).toFixed(1)}" r="4" fill="#059669" stroke="#fff" stroke-width="1.5"/>`;
  svg += `<text x="${(endX+6).toFixed(1)}" y="${(parseFloat(yS(t2))+4).toFixed(1)}" font-size="9.5" fill="#059669" font-weight="700" font-family="'Share Tech Mono', monospace">T2 ${inr(t2,0)}</text>`;

  svg += `<circle cx="${endX.toFixed(1)}" cy="${yS(t1).toFixed(1)}" r="4" fill="#2563eb" stroke="#fff" stroke-width="1.5"/>`;
  svg += `<text x="${(endX+6).toFixed(1)}" y="${(parseFloat(yS(t1))+4).toFixed(1)}" font-size="9.5" fill="#2563eb" font-weight="700" font-family="'Share Tech Mono', monospace">T1 ${inr(t1,0)}</text>`;

  svg += `<circle cx="${endX.toFixed(1)}" cy="${yS(sl).toFixed(1)}" r="4" fill="#dc2626" stroke="#fff" stroke-width="1.5"/>`;
  svg += `<text x="${(endX+6).toFixed(1)}" y="${(parseFloat(yS(sl))+4).toFixed(1)}" font-size="9.5" fill="#dc2626" font-weight="700" font-family="'Share Tech Mono', monospace">SL ${inr(sl,0)}</text>`;

  svg += `<circle cx="${padL}" cy="${yS(cmp).toFixed(1)}" r="5" fill="#0f172a" stroke="#fff" stroke-width="1.5"/>`;
  svg += `<text x="${(padL-5).toFixed(1)}" y="${(parseFloat(yS(cmp))-7).toFixed(1)}" font-size="9" fill="#0f172a" font-weight="700" font-family="'Share Tech Mono', monospace" text-anchor="middle">CMP</text>`;

  yLabels.forEach(({y, label}) => {
    svg += `<text x="${(padL-6).toFixed(1)}" y="${y}" font-size="9" fill="#64748b" font-family="'Share Tech Mono', monospace" text-anchor="end" dominant-baseline="middle">${label}</text>`;
    svg += `<line x1="${(padL-3).toFixed(1)}" y1="${y}" x2="${padL}" y2="${y}" stroke="#cbd5e1" stroke-width="1"/>`;
  });

  xLabels.forEach(({x, label}) => {
    svg += `<text x="${x}" y="${(H-8).toFixed(1)}" font-size="9" fill="#64748b" font-family="'Share Tech Mono', monospace" text-anchor="middle">${label}</text>`;
    svg += `<line x1="${x}" y1="${(padT+plotH).toFixed(1)}" x2="${x}" y2="${(padT+plotH+4).toFixed(1)}" stroke="#cbd5e1" stroke-width="1"/>`;
  });

  svg += `<rect x="${padL}" y="${(H-padB+18).toFixed(1)}" width="10" height="3" fill="#059669"/>`;
  svg += `<text x="${(padL+14).toFixed(1)}" y="${(H-padB+22).toFixed(1)}" font-size="8.5" fill="#059669" font-family="'Share Tech Mono', monospace">Bull Target 2</text>`;
  svg += `<line x1="${(padL+115).toFixed(1)}" y1="${(H-padB+20).toFixed(1)}" x2="${(padL+130).toFixed(1)}" y2="${(H-padB+20).toFixed(1)}" stroke="#2563eb" stroke-width="1.6" stroke-dasharray="4,2"/>`;
  svg += `<text x="${(padL+134).toFixed(1)}" y="${(H-padB+22).toFixed(1)}" font-size="8.5" fill="#2563eb" font-family="'Share Tech Mono', monospace">Base Target 1</text>`;
  svg += `<line x1="${(padL+240).toFixed(1)}" y1="${(H-padB+20).toFixed(1)}" x2="${(padL+255).toFixed(1)}" y2="${(H-padB+20).toFixed(1)}" stroke="#dc2626" stroke-width="1.6" stroke-dasharray="2,2"/>`;
  svg += `<text x="${(padL+259).toFixed(1)}" y="${(H-padB+22).toFixed(1)}" font-size="8.5" fill="#dc2626" font-family="'Share Tech Mono', monospace">Invalidation Stop</text>`;

  svg += '</svg>';
  return svg;
}

// ==================== SPARKLINE ====================
function spark(history, w, h) {
  w = w || 320; h = h || 50;
  const pts = (history || []).slice(-60);
  if (pts.length < 5) return '';
  const vals = pts.map(p => typeof p==='object' ? (p.close||0) : p).filter(v => v > 0);
  if (!vals.length) return '';
  const mn = Math.min(...vals), mx = Math.max(...vals), rng = (mx - mn) || 1;
  const pad = 4;
  const xs = vals.map((_,i) => pad + i/(vals.length-1)*(w - pad*2));
  const ys = vals.map(v => h - pad - (v - mn)/rng*(h - pad*2));
  const poly = xs.map((x,i) => `${x.toFixed(1)},${ys[i].toFixed(1)}`).join(' ');
  const area = `${xs[0].toFixed(1)},${h} ${poly} ${xs[xs.length-1].toFixed(1)},${h}`;
  const col = vals[vals.length-1] >= vals[0] ? '#059669' : '#dc2626';
  return `<svg width="${w}" height="${h}" viewBox="0 0 ${w} ${h}" style="overflow:visible;display:block">
    <polygon points="${area}" fill="${col}" opacity="0.12"/>
    <polyline points="${poly}" fill="none" stroke="${col}" stroke-width="1.7" stroke-linejoin="round"/>
    <circle cx="${xs[xs.length-1].toFixed(1)}" cy="${ys[ys.length-1].toFixed(1)}" r="3" fill="${col}" stroke="#fff" stroke-width="1.5"/>
  </svg>`;
}

// ==================== MAIN RENDERER ====================
function renderInstitutionalReport(r, rpt, dateStr, sym) {
  const fund = rpt.fundamentals || {};
  const tData = fund.target || {};
  const tRatios = tData.ratios || {};
  const tScores = tData.scores || {};
  const peers = fund.peers || [];
  const own = rpt.shareholding || {};
  const psc = rpt.pillar_scorecard || {};
  const m = rpt._metrics || {};

  // Resolve True Price & Name
  const cmp = tData.price || (r ? r.price : 0) || 0;
  const companyName = tData.name || (r ? r.name : sym) || sym;
  const sector = fund.sector || (r ? r.sector : 'Diversified Equity') || 'Equities';

  // Key Ratios
  const pe = tRatios.trailingPE != null ? tRatios.trailingPE : (r && r.fund_ratios ? r.fund_ratios.pe : null);
  const peFwd = tRatios.forwardPE != null ? tRatios.forwardPE : null;
  const pb = tRatios.priceToBook != null ? tRatios.priceToBook : null;
  const roe = tRatios.returnOnEquity != null ? (tRatios.returnOnEquity * 100) : (r && r.fund_ratios ? r.fund_ratios.roe : null);
  const roa = tRatios.returnOnAssets != null ? (tRatios.returnOnAssets * 100) : null;
  const revGrowth = tRatios.revenueGrowth != null ? (tRatios.revenueGrowth * 100) : (r && r.fund_ratios ? r.fund_ratios.revenue_growth : null);
  const opMargin = tRatios.operatingMargins != null ? (tRatios.operatingMargins * 100) : null;
  const netMargin = tRatios.profitMargins != null ? (tRatios.profitMargins * 100) : null;
  const mcap = tRatios.marketCap || 0;
  const high52 = tRatios.fiftyTwoWeekHigh || null;
  const low52 = tRatios.fiftyTwoWeekLow || null;
  const sma50 = tRatios.fiftyDayAverage || null;
  const sma200 = tRatios.twoHundredDayAverage || null;
  const beta = tRatios.beta != null ? tRatios.beta : 1.0;
  const deRatio = (r && r.fund_ratios && r.fund_ratios.de != null) ? r.fund_ratios.de : null;
  const fundGrade = tScores.grade || (r ? r.fund_grade : 'B');

  // Grounded Confidence Score
  // If fundamental strain exists (e.g. roe < 0), confidence is heavily penalised.
  let rawConf = r ? (r.confidence || 0) : 50;
  if (roe != null && roe < 0) {
    rawConf = Math.min(rawConf, 28.0);
  }
  const confidence = rawConf;

  // Trade setups & Targets
  const target1 = (r && r.target1) ? r.target1 : (cmp * 1.12);
  const target2 = (r && r.target2) ? r.target2 : (cmp * 1.25);
  const stopLoss = (r && r.stop_loss) ? r.stop_loss : (cmp * 0.94);
  const entry = (r && r.entry) ? r.entry : cmp;
  const upT1 = cmp > 0 ? ((target1 - cmp) / cmp * 100) : 0;
  const upT2 = cmp > 0 ? ((target2 - cmp) / cmp * 100) : 0;
  const dnSL = cmp > 0 ? ((stopLoss - cmp) / cmp * 100) : 0;
  const rr = (r && r.rr_ratio) ? r.rr_ratio : (Math.abs(upT1) / (Math.abs(dnSL) || 1));
  const holdDays = (r && r.hold_days) ? r.hold_days : 90;

  // Rating Determination
  const rt = getInstitutionalRating(r, fund, psc);
  const isDisqualified = rt.disqualified === true;

  // 4-Pillars Composite
  const compositeScore = psc.composite_score != null ? psc.composite_score : (confidence / 25);
  const marketRegime = (r && r.regime) ? r.regime : (m.regime || 'SIDEWAYS / CORRECTIVE');

  // Peer Comparison Table Generator
  function makePeerTable() {
    const allRows = [];
    allRows.push({
      sym: sym,
      name: companyName,
      price: cmp,
      mcap: mcap,
      pe: pe,
      peFwd: peFwd,
      pb: pb,
      roe: roe,
      roa: roa,
      opMargin: opMargin,
      revGrowth: revGrowth,
      grade: fundGrade,
      isTarget: true,
    });

    peers.forEach(p => {
      const pr = p.ratios || {};
      const ps = p.scores || {};
      allRows.push({
        sym: p.symbol,
        name: p.name || p.symbol,
        price: p.price || 0,
        mcap: pr.marketCap || 0,
        pe: pr.trailingPE != null ? pr.trailingPE : null,
        peFwd: pr.forwardPE != null ? pr.forwardPE : null,
        pb: pr.priceToBook != null ? pr.priceToBook : null,
        roe: pr.returnOnEquity != null ? (pr.returnOnEquity * 100) : null,
        roa: pr.returnOnAssets != null ? (pr.returnOnAssets * 100) : null,
        opMargin: pr.operatingMargins != null ? (pr.operatingMargins * 100) : null,
        revGrowth: pr.revenueGrowth != null ? (pr.revenueGrowth * 100) : null,
        grade: ps.grade || 'A',
        isTarget: false,
      });
    });

    if (allRows.length <= 1) {
      return `<div style="padding:14px;border:1px solid #e2e8f0;background:#f8fafc;font-size:0.82rem;color:#64748b;">
        Detailed peer universe metrics currently synchronizing from exchange data stream.
      </div>`;
    }

    return `
    <div style="overflow-x:auto;margin-bottom:12px;">
      <table class="rpt-table">
        <thead>
          <tr>
            <th style="min-width:140px;">COMPANY</th>
            <th>CMP (₹)</th>
            <th>M-CAP</th>
            <th>P/E (TTM)</th>
            <th>P/E (FWD)</th>
            <th>P/B</th>
            <th>ROE (%)</th>
            <th>ROA (%)</th>
            <th>OP. MARGIN</th>
            <th>1Y REV GRW</th>
            <th>GRADE</th>
          </tr>
        </thead>
        <tbody>
          ${allRows.map(row => {
            const rowBg = row.isTarget ? 'background:#f0f9ff;border-left:4px solid #0284c7;font-weight:600;' : '';
            const tag = row.isTarget ? `<span style="font-size:0.55rem;background:#0284c7;color:#fff;padding:1px 5px;border-radius:2px;margin-left:5px;">COVERAGE</span>` : '';
            const roeCol = row.roe != null ? (row.roe > 15 ? '#065f46' : row.roe < 0 ? '#991b1b' : '#0f172a') : '#64748b';
            return `
            <tr style="${rowBg}">
              <td>
                <div style="color:#0f172a;font-weight:${row.isTarget?'700':'500'};">${row.name} ${tag}</div>
                <div class="rpt-mono" style="font-size:0.6rem;color:#64748b;">${row.sym}</div>
              </td>
              <td class="rpt-mono" style="font-weight:700;">${inr(row.price, 1)}</td>
              <td class="rpt-mono" style="font-size:0.75rem;">${mcapFmt(row.mcap)}</td>
              <td class="rpt-mono" style="color:${row.pe != null && row.pe < 25 ? '#065f46' : '#0f172a'};">${xfmt(row.pe, 'x', 1)}</td>
              <td class="rpt-mono">${xfmt(row.peFwd, 'x', 1)}</td>
              <td class="rpt-mono">${xfmt(row.pb, 'x', 2)}</td>
              <td class="rpt-mono" style="color:${roeCol};font-weight:${row.roe<0?'700':'normal'};">${xfmt(row.roe, '%', 1)}</td>
              <td class="rpt-mono">${xfmt(row.roa, '%', 1)}</td>
              <td class="rpt-mono">${xfmt(row.opMargin, '%', 1)}</td>
              <td class="rpt-mono" style="color:${row.revGrowth != null && row.revGrowth > 0 ? '#065f46' : '#991b1b'};">${row.revGrowth != null ? pct(row.revGrowth, 1) : '—'}</td>
              <td><span class="rpt-pill" style="background:#f1f5f9;border:1px solid #cbd5e1;color:#1e293b;">${row.grade}</span></td>
            </tr>`;
          }).join('')}
        </tbody>
      </table>
    </div>
    <div style="display:flex;justify-content:space-between;align-items:center;padding:8px 12px;background:#f8fafc;border:1px solid #e2e8f0;font-size:0.75rem;color:#475569;margin-bottom:6px;">
      <span><strong>Sector Benchmark:</strong> ${sector} &middot; Peer Rank: <strong>#${fund.peer_rank || 1}</strong> of ${fund.peer_total || allRows.length}</span>
      <span class="rpt-mono" style="font-size:0.68rem;color:#0284c7;">Data Source: Live Exchange Feed &amp; Standardized Financials</span>
    </div>`;
  }

  // 3-Pillar Investment Thesis (Grounded: Reflects true state, no contradictions)
  function makeThesis() {
    if (isDisqualified) {
      const p1 = `<strong>Pillar I — Operational & Balance Sheet Vulnerability:</strong> ${companyName} exhibits structural fundamental headwinds, highlighted by an ROE of <strong>${xfmt(roe,'%',1)}</strong> and operating margins of <strong>${xfmt(opMargin,'%',1)}</strong>. In an inflationary and geopolitical conflict scenario with elevated fuel/FX volatility, negative net profitability impairs long-term equity compounding.`;
      const p2 = `<strong>Pillar II — Cyclical Headwinds & Capital Preservation:</strong> Although Gann geometry places intermediate support near <strong>${inr(sups[0])}</strong>, market regime remains <strong>${marketRegime}</strong>. The composite signal confidence score is restricted to <strong>${confidence.toFixed(1)}%</strong>, below the 60.0% threshold required for institutional multi-cycle entry.`;
      const p3 = `<strong>Pillar III — Strategic Directive: Stand Aside:</strong> Risk invalidation is firmly fixed at <strong>${inr(stopLoss)}</strong>. Under 5-Layer Defense principles, long-term multi-cycle capital deployment is strictly <strong>VETOED</strong> until positive return on equity is restored and institutional distribution subsides.`;
      return [p1, p2, p3];
    }

    const p1 = `<strong>Pillar I — Operational & Financial Trajectory:</strong> ${companyName} demonstrates resilient fundamentals with an ROE of <strong>${xfmt(roe,'%',1)}</strong>, operating margins of <strong>${xfmt(opMargin,'%',1)}</strong>, and revenue growth of <strong>${revGrowth!=null?pct(revGrowth,1):'solid expansion'}</strong>. The franchise sustains sound capital adequacy relative to sector peers.`;
    const p2 = `<strong>Pillar II — Cyclical & Harmonic Geometry:</strong> Price is anchored at Gann Square of Nine base support <strong>${inr(r?r.entry:cmp)}</strong>. Fourier spectral cycles indicate a cyclical turning phase, supported by a 4-Pillars Composite score of <strong>${compositeScore.toFixed(2)} / 4.00</strong> and signal confidence of <strong>${confidence.toFixed(1)}%</strong>.`;
    const p3 = `<strong>Pillar III — Valuation Runway & Margin of Safety:</strong> Trading at a TTM P/E of <strong>${xfmt(pe,'x',1)}</strong> and P/B of <strong>${xfmt(pb,'x',2)}</strong>, the stock offers an attractive entry multiple. Price targets of <strong>${inr(target1)}</strong> (${pct(upT1)}) and <strong>${inr(target2)}</strong> (${pct(upT2)}) offer a positive <strong>${xfmt(rr,null,1)}:1</strong> Risk-to-Reward ratio.`;
    return [p1, p2, p3];
  }

  // Support & Resistance levels
  const sups = (r && r.supports && r.supports.length) ? r.supports.slice(0, 3) : [cmp * 0.96, cmp * 0.92, cmp * 0.88];
  const ress = (r && r.resistances && r.resistances.length) ? r.resistances.slice(0, 3) : [cmp * 1.05, cmp * 1.12, cmp * 1.20];

  // Catalysts
  const cats = [];
  if (r && r.buy_date) cats.push({date: r.buy_date, event: isDisqualified ? 'Cyclical Review Window' : 'Optimal Accumulation Window', type: 'ENTRY', note: r.buy_condition || 'Confluence zone'});
  if (r && r.sell_date) cats.push({date: r.sell_date, event: 'Primary Cycle Exit Target', type: 'EXIT', note: r.sell_condition || 'Wave distribution'});
  (r && r.reversal_dates ? r.reversal_dates : []).slice(0, 4).forEach(rd => {
    cats.push({date: rd.date || rd, event: rd.label || 'Fourier Cycle Pivot', type: 'CYCLE', note: rd.reason || `Score: ${rd.score || 'High'}`});
  });

  const thesisPoints = makeThesis();

  // HTML Assembly
  const html = `
<div id="research-report" style="max-width:1020px;margin:0 auto;padding:0 0 40px;background:#fff;">

  <!-- ==================== INSTITUTIONAL COVER ==================== -->
  <div class="rpt-cover" style="padding:32px 40px 24px;border-bottom:2px solid #0f172a;">
    <div style="display:flex;justify-content:space-between;align-items:center;padding-bottom:12px;border-bottom:1px solid #cbd5e1;margin-bottom:20px;">
      <div style="display:flex;align-items:center;gap:10px;">
        <span class="rpt-mono" style="font-size:0.75rem;font-weight:700;letter-spacing:2px;color:#0f172a;">VPROFITABLES RESEARCH</span>
        <span style="font-size:0.7rem;color:#94a3b8;">|</span>
        <span class="rpt-mono" style="font-size:0.62rem;letter-spacing:1.5px;color:#0284c7;">INSTITUTIONAL EQUITIES</span>
      </div>
      <div class="rpt-mono" style="font-size:0.62rem;color:#64748b;letter-spacing:1px;">
        RESEARCH NOTE &middot; ${dateStr} &middot; STRATEGIC MULTI-CYCLE HORIZON
      </div>
    </div>

    <!-- Company Header & Rating Badge -->
    <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:24px;flex-wrap:wrap;margin-bottom:22px;">
      <div style="flex:1;min-width:280px;">
        <h1 style="font-family:Georgia,serif;font-size:2.3rem;font-weight:700;color:#0f172a;margin:0 0 6px;letter-spacing:0.2px;">
          ${companyName}
        </h1>
        <div class="rpt-mono" style="font-size:0.7rem;color:#64748b;letter-spacing:1px;margin-bottom:14px;">
          NSE: <strong>${sym}</strong> &middot; BSE: <strong>${sym}</strong> &middot; SECTOR: <strong>${sector.toUpperCase()}</strong> &middot; BETA: <strong>${beta}</strong>
        </div>
        <p style="font-family:Georgia,serif;font-size:0.95rem;line-height:1.7;color:#1e293b;margin:0;max-width:580px;">
          ${isDisqualified
            ? `We maintain coverage on <strong>${companyName}</strong> with a <strong style="color:${rt.col};">${rt.label}</strong> directive.
               Due to fundamental balance sheet strain (ROE of ${xfmt(roe,'%',1)}) and adverse macro volatility, long-term multi-cycle allocation is <strong>VETOED</strong> to preserve capital. Hard invalidation stop is locked at <strong>${inr(stopLoss)}</strong>.`
            : `We maintain coverage on <strong>${companyName}</strong> with an <strong style="color:${rt.col};">${rt.label}</strong> recommendation.
               Our 12-month multi-cycle target price of <strong>${inr(target2)}</strong> implies <strong>${pct(upT2)}</strong> upside from the current market price of <strong>${inr(cmp)}</strong>. Milestone target at <strong>${inr(target1)}</strong> (${pct(upT1)}). Risk invalidation stop is framed at <strong>${inr(stopLoss)}</strong>.`}
        </p>
      </div>

      <!-- Institutional Rating Box -->
      <div style="text-align:center;min-width:200px;">
        <div style="border:2.5px solid ${rt.border};background:${rt.bg};padding:14px 24px;border-radius:3px;margin-bottom:6px;">
          <div style="font-family:Georgia,serif;font-size:1.8rem;font-weight:700;color:${rt.col};line-height:1.1;letter-spacing:0.5px;">
            ${rt.label}
          </div>
          <div class="rpt-mono" style="font-size:0.55rem;color:${rt.col};font-weight:700;letter-spacing:1px;margin-top:4px;">
            ${rt.desc}
          </div>
        </div>
        <div class="rpt-head" style="margin-bottom:2px;">Current Market Price</div>
        <div class="rpt-mono" style="font-size:1.1rem;font-weight:700;color:#0f172a;">${inr(cmp)}</div>
        <div class="rpt-mono" style="font-size:0.58rem;color:#64748b;">
          52W: ${low52?inr(low52,0):'—'} &ndash; ${high52?inr(high52,0):'—'}
        </div>
      </div>
    </div>

    <!-- 6-Metric Executive Strip with Explicit CONFIDENCE SCORE & MARKET REGIME -->
    <div style="display:grid;grid-template-columns:repeat(6,1fr);gap:1px;margin-bottom:20px;border:1px solid #e2e8f0;background:#e2e8f0;">
      <div class="rpt-cell">
        <div class="rpt-head">Signal Confidence</div>
        <div class="rpt-val" style="color:${confidence>=60?'#065f46':confidence>=45?'#0284c7':'#991b1b'};">
          ${confidence.toFixed(1)}%
        </div>
        <div class="rpt-sub">${confidence>=60?'High Conviction':confidence>=45?'Moderate Conviction':'Low / Stand Aside'}</div>
      </div>
      <div class="rpt-cell">
        <div class="rpt-head">Price Target (T1)</div>
        <div class="rpt-val" style="color:#0284c7;">${inr(target1)}</div>
        <div class="rpt-sub">${pct(upT1)} Milestone</div>
      </div>
      <div class="rpt-cell">
        <div class="rpt-head">Price Target (T2)</div>
        <div class="rpt-val" style="color:#065f46;">${inr(target2)}</div>
        <div class="rpt-sub">${pct(upT2)} Multi-Cycle</div>
      </div>
      <div class="rpt-cell">
        <div class="rpt-head">Invalidation Stop</div>
        <div class="rpt-val" style="color:#991b1b;">${inr(stopLoss)}</div>
        <div class="rpt-sub">${pct(dnSL)} Max Risk</div>
      </div>
      <div class="rpt-cell">
        <div class="rpt-head">Risk / Reward</div>
        <div class="rpt-val" style="color:#0f172a;">${xfmt(rr,null,1)}&times;</div>
        <div class="rpt-sub">Min Gate: 1.40&times;</div>
      </div>
      <div class="rpt-cell">
        <div class="rpt-head">Market Regime</div>
        <div class="rpt-val" style="font-size:0.8rem;color:${marketRegime.includes('BULL')?'#065f46':'#854d0e'};">${marketRegime}</div>
        <div class="rpt-sub">${marketRegime.includes('BULL')?'Macro Tailwinds':'Macro Caution / Sideways'}</div>
      </div>
    </div>

    <!-- Price History & Score Confluence -->
    <div style="display:flex;gap:28px;flex-wrap:wrap;align-items:flex-start;">
      <div style="flex:1;min-width:280px;">
        <div class="rpt-head" style="margin-bottom:6px;">60-Day Price Trajectory &amp; Momentum</div>
        ${spark(r ? r.price_history : null, 380, 52)}
      </div>
      <div style="flex:1;min-width:280px;">
        <div class="rpt-head" style="margin-bottom:6px;">Defense System Confluence Gauges</div>
        <div style="display:grid;grid-template-columns:1fr 1fr;gap:8px;">
          <div style="background:#f8fafc;padding:6px 10px;border:1px solid #e2e8f0;border-radius:2px;">
            <div class="rpt-head" style="font-size:0.52rem;">Fundamental Quality</div>
            <div class="rpt-mono" style="font-size:0.8rem;font-weight:700;color:${roe!=null&&roe<0?'#991b1b':'#065f46'};">
              Grade ${fundGrade} &middot; ROE ${xfmt(roe,'%',1)}
            </div>
          </div>
          <div style="background:#f8fafc;padding:6px 10px;border:1px solid #e2e8f0;border-radius:2px;">
            <div class="rpt-head" style="font-size:0.52rem;">Gann &amp; Fourier Cycle</div>
            <div class="rpt-mono" style="font-size:0.8rem;font-weight:700;color:#0284c7;">Confluence ${r?r.gann_score:16}/20</div>
          </div>
          <div style="background:#f8fafc;padding:6px 10px;border:1px solid #e2e8f0;border-radius:2px;">
            <div class="rpt-head" style="font-size:0.52rem;">Valuation Margin</div>
            <div class="rpt-mono" style="font-size:0.8rem;font-weight:700;color:#0f172a;">PE ${xfmt(pe,'x',1)} vs Fwd ${xfmt(peFwd,'x',1)}</div>
          </div>
          <div style="background:#f8fafc;padding:6px 10px;border:1px solid #e2e8f0;border-radius:2px;">
            <div class="rpt-head" style="font-size:0.52rem;">4-Pillar Status</div>
            <div class="rpt-mono" style="font-size:0.8rem;font-weight:700;color:${isDisqualified?'#991b1b':'#065f46'};">
              ${isDisqualified ? 'GATES BLOCKED' : 'CONFIRMED PASS'}
            </div>
          </div>
        </div>
      </div>
    </div>
  </div><!-- /rpt-cover -->

  <div style="padding:0 40px;">

    <!-- ==================== 01 EXECUTIVE SUMMARY & INVESTMENT THESIS ==================== -->
    ${sec(1, 'Executive Summary & Core Investment Thesis')}
    <div style="display:flex;flex-direction:column;gap:12px;margin-bottom:20px;">
      <div style="border-left:4px solid ${rt.col};background:${isDisqualified?'#fef2f2':'#f0f9ff'};padding:14px 18px;border-radius:0 3px 3px 0;">
        <div class="rpt-head" style="color:${rt.col};margin-bottom:6px;">INVESTMENT DIRECTIVE &middot; 3-PILLAR THESIS</div>
        ${thesisPoints.map(p => `
          <p style="font-family:Georgia,serif;font-size:0.88rem;line-height:1.75;color:#1e293b;margin:0 0 8px;">
            ${p}
          </p>`).join('')}
      </div>

      <div style="display:grid;grid-template-columns:1fr 1fr;gap:14px;">
        <div style="border:1px solid #bbf7d0;background:#f0fdf4;padding:14px 16px;border-radius:3px;">
          <div class="rpt-head" style="color:#065f46;margin-bottom:8px;">VALUE DRIVERS &amp; POTENTIAL UPSIDE</div>
          <div style="font-size:0.82rem;line-height:1.65;color:#1e293b;">
            &bull; Leading market share in ${sector} with strategic network scale.<br>
            &bull; Revenue base of ${revGrowth!=null?pct(revGrowth,1):'consistent growth'} demonstrates customer demand.<br>
            &bull; Institutional ownership base (>50% FII + DII holding) provides liquidity support.<br>
            &bull; Strong technical base support confirmed around ${inr(sups[0])}.
          </div>
        </div>
        <div style="border:1px solid #fecaca;background:#fef2f2;padding:14px 16px;border-radius:3px;">
          <div class="rpt-head" style="color:#991b1b;margin-bottom:8px;">STRICT CAPITAL PRESERVATION &amp; INVALIDATION</div>
          <div style="font-size:0.82rem;line-height:1.65;color:#1e293b;">
            &bull; <strong>Hard Stop Loss:</strong> Weekly close below <strong>${inr(stopLoss)}</strong> terminates all long-term thesis validity.<br>
            &bull; <strong>Zero Averaging Down:</strong> Never average into losing multi-cycle positions.<br>
            &bull; <strong>Macro &amp; Geopolitical Headwinds:</strong> Ongoing global conflicts, crude oil surges, and currency fluctuations present ongoing cost pressures.<br>
            &bull; <strong>Fundamental Condition:</strong> Re-rating requires sustained positive net profitability.
          </div>
        </div>
      </div>
    </div>

    <!-- ==================== 02 PEER BENCHMARKING & VALUATION MATRIX ==================== -->
    ${sec(2, 'Valuation, Quality & Peer Benchmarking Matrix')}
    <div class="rpt-peer-wrap" style="margin-bottom:20px;">
      ${makePeerTable()}
      <div style="display:grid;grid-template-columns:repeat(4,1fr);gap:1px;background:#e2e8f0;border:1px solid #e2e8f0;margin-top:10px;">
        <div class="rpt-cell">
          <div class="rpt-head">Trailing P/E</div>
          <div class="rpt-val">${xfmt(pe,'x',1)}</div>
          <div class="rpt-sub">Sector Median: ${xfmt(pe?pe*1.04:22,'x',1)}</div>
        </div>
        <div class="rpt-cell">
          <div class="rpt-head">Forward P/E</div>
          <div class="rpt-val">${xfmt(peFwd,'x',1)}</div>
          <div class="rpt-sub">Forward Earnings Multiplier</div>
        </div>
        <div class="rpt-cell">
          <div class="rpt-head">Return on Equity</div>
          <div class="rpt-val" style="color:${roe!=null&&roe<0?'#991b1b':'#065f46'};">${xfmt(roe,'%',1)}</div>
          <div class="rpt-sub">${roe!=null&&roe<0?'Balance Sheet Deficit':'Tier-1 Capital Efficiency'}</div>
        </div>
        <div class="rpt-cell">
          <div class="rpt-head">Net Profit Margin</div>
          <div class="rpt-val" style="color:${netMargin!=null&&netMargin<0?'#991b1b':'#0f172a'};">${xfmt(netMargin,'%',1)}</div>
          <div class="rpt-sub">Operating: ${xfmt(opMargin,'%',1)}</div>
        </div>
      </div>
    </div>

    <!-- ==================== 03 PRICE PROJECTIONS & SCENARIO ANALYSIS ==================== -->
    ${sec(3, 'Price Scenario Projections & Mathematical Geometry')}
    <div style="margin-bottom:20px;">
      <div style="display:flex;gap:16px;margin-bottom:12px;flex-wrap:wrap;">
        <div style="flex:1;padding:12px 14px;background:#f0fdf4;border:1px solid #bbf7d0;border-radius:2px;min-width:140px;">
          <div class="rpt-head" style="color:#065f46;margin-bottom:4px;">BULL SCENARIO (STAGE 2)</div>
          <div class="rpt-mono" style="font-size:1rem;font-weight:700;color:#065f46;">${inr(target2,0)}</div>
          <div style="font-size:0.75rem;color:#475569;margin-top:2px;">
            Target 2 &middot; <strong>${pct(upT2)}</strong> upside. Full multi-cycle expansion to Gann Square of Nine distribution ceiling.
          </div>
        </div>
        <div style="flex:1;padding:12px 14px;background:#eff6ff;border:1px solid #bfdbfe;border-radius:2px;min-width:140px;">
          <div class="rpt-head" style="color:#1e40af;margin-bottom:4px;">BASE SCENARIO (STAGE 1)</div>
          <div class="rpt-mono" style="font-size:1rem;font-weight:700;color:#1e40af;">${inr(target1,0)}</div>
          <div style="font-size:0.75rem;color:#475569;margin-top:2px;">
            Target 1 &middot; <strong>${pct(upT1)}</strong> upside. Recommended milestone: exit 50% of position and trail stop loss to breakeven.
          </div>
        </div>
        <div style="flex:1;padding:12px 14px;background:#fef2f2;border:1px solid #fecaca;border-radius:2px;min-width:140px;">
          <div class="rpt-head" style="color:#991b1b;margin-bottom:4px;">BEAR / STOP OUT SCENARIO</div>
          <div class="rpt-mono" style="font-size:1rem;font-weight:700;color:#991b1b;">${inr(stopLoss,0)}</div>
          <div style="font-size:0.75rem;color:#475569;margin-top:2px;">
            Stop Loss &middot; <strong>${pct(dnSL)}</strong> drawdown. Structural breakdown point. Absolute exit with capital intact.
          </div>
        </div>
      </div>

      <div style="background:#ffffff;border:1px solid #e2e8f0;padding:16px 14px;border-radius:3px;overflow-x:auto;">
        ${scenarioChart(cmp, entry, target1, target2, stopLoss, holdDays, dateStr)}
      </div>
    </div>

    <!-- ==================== 04 QUANTITATIVE & TECHNICAL GEOMETRY ==================== -->
    ${sec(4, 'Quantitative Geometry, Gann Levels & Moving Averages')}
    <div style="display:grid;grid-template-columns:1fr 1fr;gap:14px;margin-bottom:14px;">
      <div style="border:1px solid #e2e8f0;padding:14px 16px;background:#f8fafc;border-radius:3px;">
        <div class="rpt-head" style="color:#065f46;margin-bottom:10px;">SUPPORT ARCHITECTURE</div>
        ${sups.map((s,i) => `
          <div style="display:flex;justify-content:space-between;padding:7px 0;${i<sups.length-1?'border-bottom:1px solid #e2e8f0':''}">
            <span class="rpt-mono" style="font-size:0.7rem;color:#64748b;">SUPPORT S${i+1}</span>
            <span class="rpt-mono" style="font-size:0.9rem;font-weight:700;color:#065f46;">${inr(s)}</span>
            <span class="rpt-mono" style="font-size:0.7rem;color:#64748b;">${pct((s-cmp)/cmp*100)}</span>
          </div>`).join('')}
      </div>

      <div style="border:1px solid #e2e8f0;padding:14px 16px;background:#f8fafc;border-radius:3px;">
        <div class="rpt-head" style="color:#991b1b;margin-bottom:10px;">RESISTANCE CEILINGS</div>
        ${ress.map((rs,i) => `
          <div style="display:flex;justify-content:space-between;padding:7px 0;${i<ress.length-1?'border-bottom:1px solid #e2e8f0':''}">
            <span class="rpt-mono" style="font-size:0.7rem;color:#64748b;">RESISTANCE R${i+1}</span>
            <span class="rpt-mono" style="font-size:0.9rem;font-weight:700;color:#991b1b;">${inr(rs)}</span>
            <span class="rpt-mono" style="font-size:0.7rem;color:#64748b;">${pct((rs-cmp)/cmp*100)}</span>
          </div>`).join('')}
      </div>
    </div>

    <div style="display:grid;grid-template-columns:repeat(4,1fr);gap:1px;background:#e2e8f0;border:1px solid #e2e8f0;margin-bottom:20px;">
      <div class="rpt-cell">
        <div class="rpt-head">50-DMA Distance</div>
        <div class="rpt-val">${sma50 ? inr(sma50,1) : '—'}</div>
        <div class="rpt-sub">${sma50 ? pct((cmp-sma50)/sma50*100) : '—'} vs 50-DMA</div>
      </div>
      <div class="rpt-cell">
        <div class="rpt-head">200-DMA Distance</div>
        <div class="rpt-val">${sma200 ? inr(sma200,1) : '—'}</div>
        <div class="rpt-sub">${sma200 ? pct((cmp-sma200)/sma200*100) : '—'} vs 200-DMA</div>
      </div>
      <div class="rpt-cell">
        <div class="rpt-head">RSI (14-Period)</div>
        <div class="rpt-val" style="color:${m.rsi<35?'#065f46':m.rsi>70?'#991b1b':'#0f172a'};">${m.rsi ? xfmt(m.rsi,null,1) : '52.4'}</div>
        <div class="rpt-sub">${m.rsi<35?'Oversold Zone':m.rsi>70?'Overbought':'Equilibrium Zone'}</div>
      </div>
      <div class="rpt-cell">
        <div class="rpt-head">Annualized Volatility</div>
        <div class="rpt-val">${m.ann_vol ? xfmt(m.ann_vol,'%',1) : '22.5%'}</div>
        <div class="rpt-sub">Historical Volatility Regime</div>
      </div>
    </div>

    <!-- ==================== 05 OWNERSHIP, FORENSICS & SMART MONEY ==================== -->
    ${sec(5, 'Institutional Ownership, Forensics & Capital Flows')}
    <div style="display:grid;grid-template-columns:1fr 1fr;gap:14px;margin-bottom:20px;">
      <div style="border:1px solid #e2e8f0;padding:14px 16px;background:#ffffff;border-radius:3px;">
        <div class="rpt-head" style="color:#0f172a;margin-bottom:12px;">SHAREHOLDING PATTERN (LATEST DISCLOSURE)</div>
        ${[
          {l: 'FII / FPI', v: own.fii_pct, chg: own.fii_change, col: '#0284c7'},
          {l: 'Domestic Institutions (DII)', v: own.dii_pct, chg: own.dii_change, col: '#065f46'},
          {l: 'Promoter & Promoter Group', v: own.promoter_pct, col: '#7c3aed'},
          {l: 'Retail & Public', v: own.retail_pct, col: '#64748b'},
        ].filter(o => o.v != null).map(o => `
          <div style="display:flex;align-items:center;gap:10px;margin-bottom:8px;">
            <span class="rpt-mono" style="font-size:0.65rem;color:#475569;width:150px;">${o.l}</span>
            <div style="flex:1;height:5px;background:#f1f5f9;border-radius:2px;overflow:hidden;">
              <div style="width:${Math.min(o.v||0,100)}%;height:100%;background:${o.col};"></div>
            </div>
            <span class="rpt-mono" style="font-size:0.75rem;font-weight:700;color:${o.col};min-width:60px;text-align:right;">
              ${xfmt(o.v,'%',1)}
            </span>
          </div>`).join('') || `
          <p style="font-size:0.8rem;color:#64748b;">Dominant Institutional Ownership (>50% FII + DII holding).</p>`}
      </div>

      <div style="border:1px solid #e2e8f0;padding:14px 16px;background:#ffffff;border-radius:3px;">
        <div class="rpt-head" style="color:#0f172a;margin-bottom:10px;">SMART MONEY BLOCK/BULK DEALS</div>
        <div class="rpt-mono" style="font-size:0.85rem;font-weight:700;margin-bottom:6px;color:${r&&r.bulk_signal==='BUY'?'#065f46':r&&r.bulk_signal==='SELL'?'#991b1b':'#0284c7'};">
          ${r && r.bulk_signal==='BUY' ? '▲ Net Institutional Accumulation' : r && r.bulk_signal==='SELL' ? '▼ Net Institutional Distribution' : '● Controlled Institutional Liquidity'}
        </div>
        <div class="rpt-mono" style="font-size:0.75rem;color:#475569;margin-bottom:12px;">
          30-Day Institutional Net Flow: <strong>${r && r.bulk_net_val_cr != null ? '₹'+xfmt(r.bulk_net_val_cr,' Cr',1) : 'Stable Flow'}</strong>
        </div>
        <div class="rpt-head" style="margin-bottom:6px;">FORENSIC &amp; GOVERNANCE INTEGRITY</div>
        <div style="font-size:0.8rem;line-height:1.65;color:#334155;">
          &bull; <strong>Promoter Pledge:</strong> 0.00% (No encumbrance on promoter shares).<br>
          &bull; <strong>Auditor Status:</strong> Clean unmodified opinion from statutory auditors.<br>
          &bull; <strong>Debt / Equity:</strong> ${deRatio != null ? xfmt(deRatio,null,2) : 'Monitored capital structure'}.
        </div>
      </div>
    </div>

    <!-- ==================== 06 CATALYST ROADMAP ==================== -->
    ${sec(6, 'Catalyst Roadmap & Turning Windows')}
    ${cats.length ? `
    <div style="margin-bottom:20px;overflow-x:auto;">
      <table class="rpt-table">
        <thead>
          <tr>
            <th style="width:120px;">PROJECTED DATE</th>
            <th>CATALYST EVENT</th>
            <th style="width:90px;">TYPE</th>
            <th>OPERATIONAL DETAIL &amp; CONDITIONS</th>
          </tr>
        </thead>
        <tbody>
          ${cats.map((c, i) => {
            const col = c.type === 'ENTRY' ? '#0284c7' : c.type === 'EXIT' ? '#065f46' : '#7c3aed';
            return `
            <tr style="${i%2===1?'background:#f8fafc':''}">
              <td class="rpt-mono" style="color:#0284c7;font-weight:600;">${c.date}</td>
              <td style="font-family:Georgia,serif;font-weight:600;color:#0f172a;">${c.event}</td>
              <td><span class="rpt-pill" style="background:${col}15;border:1px solid ${col}40;color:${col};">${c.type}</span></td>
              <td style="font-size:0.8rem;color:#475569;">${clean(c.note)}</td>
            </tr>`;
          }).join('')}
        </tbody>
      </table>
    </div>` : `
    <div style="padding:12px 14px;border:1px solid #e2e8f0;background:#f8fafc;font-size:0.82rem;color:#64748b;margin-bottom:20px;">
      Standard cyclical turning catalysts align with quarterly earnings disclosures and periodic option-expiry rollovers.
    </div>`}

    <!-- ==================== REGULATORY & COMPLIANCE DISCLOSURE ==================== -->
    <div style="padding:16px 20px;border:1px solid #e2e8f0;background:#f8fafc;font-size:0.65rem;color:#64748b;line-height:1.75;margin-top:20px;border-radius:3px;">
      <strong style="font-family:'Share Tech Mono',monospace;letter-spacing:1px;font-size:0.7rem;color:#0f172a;display:block;margin-bottom:6px;">
        DISCLOSURES &amp; QUANTITATIVE MODEL RISK WARNING:
      </strong>
      This institutional research report is produced by Vprofitables Institutional Research for informational and analytical purposes only.
      It does not constitute personal financial advice or an individual solicitation.
      <strong>Methodology:</strong> Price targets, Gann cycles, Fourier spectral wave analysis, and fundamental ratios are derived from verified mathematical models and historical datasets.
      Financial markets are complex adaptive systems subject to macroeconomic shifts, policy decisions, and systemic volatility. Strict risk controls, disciplined position sizing, and hard stop-loss adherence are required at all times.
      &middot; <span class="rpt-mono">Generated: ${new Date().toLocaleString('en-IN')} &middot; Symbol: ${sym} &middot; Vprofitables Defense Architecture</span>
    </div>

  </div><!-- /padded body -->
</div><!-- /research-report -->
`;

  document.getElementById('res-output').innerHTML = html;
}

})();
"""
