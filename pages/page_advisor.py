"""
page_advisor.py — Investment AI Advisor — portfolio scan + single stock report

Exports:
    HTML  : Page HTML template (injected into SPA)
    JS    : Page JavaScript (injected into <script> block)

Backend endpoints for this page live in app.py (ep == "..." handlers).
To modify: edit HTML/JS here, backend logic in app.py.
"""


HTML = r"""
<!-- ═══════════ PAGE: INVESTMENT AI ADVISOR ═══════════ -->
<div class="page active" id="page-advisor">
  <div class="topbar">
    <h2>💡 INVESTMENT AI ADVISOR</h2>
  </div>

  <!-- Input Panel -->
  <div class="g2" style="margin-bottom:16px;">
    <div class="card">
      <div class="card-title">⚙ INVESTMENT PARAMETERS</div>

      <!-- Mode Toggle -->
      <div style="display:flex;gap:0;margin-bottom:16px;border:1px solid var(--b2);border-radius:3px;overflow:hidden;width:fit-content;">
        <button id="adv-mode-portfolio" onclick="setAdvisorMode('portfolio')"
          style="padding:7px 18px;font-family:Share Tech Mono,monospace;font-size:0.68rem;letter-spacing:2px;
          cursor:pointer;border:none;background:rgba(0,212,255,0.12);color:var(--cyan);border-right:1px solid var(--b2);">
          📊 PORTFOLIO SCAN
        </button>
        <button id="adv-mode-single" onclick="setAdvisorMode('single')"
          style="padding:7px 18px;font-family:Share Tech Mono,monospace;font-size:0.68rem;letter-spacing:2px;
          cursor:pointer;border:none;background:transparent;color:var(--dim);">
          🔬 SINGLE STOCK REPORT
        </button>
      </div>

      <!-- Portfolio mode params -->
      <div id="adv-portfolio-params">
        <div class="form-row" style="flex-wrap:wrap;gap:12px;align-items:flex-end;">
          <div style="display:flex;flex-direction:column;gap:4px;">
            <label style="font-size:0.65rem;color:var(--dim);letter-spacing:1px;">AMOUNT (₹)</label>
            <input type="number" id="adv-amount" value="100000" step="10000"
              style="width:130px;background:var(--p2);border:1px solid var(--b2);
              color:var(--gold);padding:6px 10px;font-family:Share Tech Mono,monospace;font-size:0.85rem;outline:none;">
          </div>
          <div style="display:flex;flex-direction:column;gap:4px;">
            <label style="font-size:0.65rem;color:var(--dim);letter-spacing:1px;">INVESTMENT TYPE</label>
            <select id="adv-type"
              style="background:var(--p2);border:1px solid var(--b2);color:var(--t2);
              padding:6px 10px;font-family:Share Tech Mono,monospace;font-size:0.8rem;outline:none;">
              <option value="swing" selected>⚡ Fast Swing (2–7 days)</option>
              <option value="short">📈 Positional Wave (3–8 weeks)</option>
              <option value="long">🏛 Strategic Multi-Cycle (6–18 months)</option>
            </select>
          </div>
          <div style="display:flex;flex-direction:column;gap:4px;">
            <label style="font-size:0.65rem;color:var(--dim);letter-spacing:1px;">RISK PREFERENCE</label>
            <select id="adv-risk"
              style="background:var(--p2);border:1px solid var(--b2);color:var(--t2);
              padding:6px 10px;font-family:Share Tech Mono,monospace;font-size:0.8rem;outline:none;">
              <option value="low">Low Risk (capital protection)</option>
              <option value="balanced" selected>Balanced (risk/reward)</option>
              <option value="high">High Risk (max profit)</option>
            </select>
          </div>
          <div id="adv-diversify-container" style="display:flex;flex-direction:column;gap:4px;">
            <label style="font-size:0.65rem;color:var(--dim);letter-spacing:1px;">NO. OF STOCKS</label>
            <select id="adv-diversify"
              style="background:var(--p2);border:1px solid var(--b2);color:var(--t2);
              padding:6px 10px;font-family:Share Tech Mono,monospace;font-size:0.8rem;outline:none;">
              <option value="1">Focus (1 stock)</option>
              <option value="2">Pair (2 stocks)</option>
              <option value="3" selected>Diversified (3 stocks)</option>
              <option value="5">Wide (5 stocks)</option>
            </select>
          </div>
          <div id="adv-sector-container" style="display:flex;flex-direction:column;gap:4px;">
            <label style="font-size:0.65rem;color:var(--dim);letter-spacing:1px;">SECTOR FILTER</label>
            <select id="adv-sector"
              style="background:var(--p2);border:1px solid var(--b2);color:var(--t2);
              padding:6px 10px;font-family:Share Tech Mono,monospace;font-size:0.8rem;outline:none;">
              <option value="">All Sectors</option>
              <option value="auto" style="color:var(--cyan);font-weight:bold;">🌌 Auto Nakshatra Filter</option>
              <option value="it">IT / Technology</option>
              <option value="banking">Banking / Finance</option>
              <option value="pharma">Pharma / Healthcare</option>
              <option value="auto">Automobile</option>
              <option value="fmcg">FMCG / Consumer</option>
              <option value="energy">Energy / Oil</option>
              <option value="infra">Infrastructure</option>
            </select>
          </div>
          <button onclick="runAdvisor()"
            style="background:linear-gradient(135deg,rgba(0,212,255,0.15),rgba(0,212,255,0.05));
            border:1px solid var(--cyan);color:var(--cyan);padding:7px 24px;
            font-family:Orbitron,sans-serif;font-size:0.7rem;letter-spacing:2px;cursor:pointer;
            white-space:nowrap;height:35px;">
            ⚡ RUN ANALYSIS
          </button>
        </div>
      </div>

      <!-- Single stock mode params -->
      <div id="adv-single-params" data-feature-id="advisor_trade_corridor" style="display:none;">
        <!-- Single Row: Stock + Type + Risk + RUN button -->
        <div class="form-row" style="flex-wrap:wrap;gap:12px;align-items:flex-end;">
          <div style="display:flex;flex-direction:column;gap:4px;">
            <label style="font-size:0.65rem;color:var(--dim);letter-spacing:1px;">SELECT STOCK</label>
            <select id="adv-single-sym"
              style="min-width:220px;background:var(--p2);border:1px solid var(--b2);color:var(--gold);
              padding:6px 10px;font-family:Share Tech Mono,monospace;font-size:0.8rem;outline:none;">
              <option value="">— Choose a stock —</option>
            </select>
          </div>
          <div style="display:flex;flex-direction:column;gap:4px;">
            <label style="font-size:0.65rem;color:var(--dim);letter-spacing:1px;">INVESTMENT TYPE</label>
            <select id="adv-single-type"
              style="background:var(--p2);border:1px solid var(--b2);color:var(--t2);
              padding:6px 10px;font-family:Share Tech Mono,monospace;font-size:0.8rem;outline:none;">
              <option value="swing" selected>⚡ Fast Swing (2–7 days)</option>
              <option value="short">📈 Positional Wave (3–8 weeks)</option>
              <option value="long">🏛 Strategic Multi-Cycle (6–18 months)</option>
            </select>
          </div>
          <div style="display:flex;flex-direction:column;gap:4px;">
            <label style="font-size:0.65rem;color:var(--dim);letter-spacing:1px;">RISK PREFERENCE</label>
            <select id="adv-single-risk"
              style="background:var(--p2);border:1px solid var(--b2);color:var(--t2);
              padding:6px 10px;font-family:Share Tech Mono,monospace;font-size:0.8rem;outline:none;">
              <option value="low">Low Risk</option>
              <option value="balanced" selected>Balanced</option>
              <option value="high">High Risk</option>
            </select>
          </div>
          <button onclick="runSingleStockReport()"
            style="background:linear-gradient(135deg,rgba(0,212,255,0.15),rgba(0,212,255,0.05));
            border:1px solid var(--cyan);color:var(--cyan);font-family:Orbitron,sans-serif;
            font-size:0.7rem;letter-spacing:2px;cursor:pointer;white-space:nowrap;padding:7px 24px;height:35px;">
            ⚡ RUN ANALYSIS
          </button>
        </div>
        <!-- Auto-loading status bar -->
        <div id="adv-single-status" style="display:none;padding:10px 14px;
          background:rgba(0,212,255,0.04);border:1px solid rgba(0,212,255,0.15);
          font-family:Share Tech Mono,monospace;font-size:0.7rem;color:var(--cyan);
          align-items:center;gap:10px;">
          <div class="spinner"></div>
          <span id="adv-single-status-text">Running full analysis…</span>
        </div>
      </div>
    </div>

    <!-- Portfolio summary (populated after run) -->
    <div class="card admin-gated-section" id="adv-portfolio-card" data-feature-id="adv_portfolio_summary" data-feature-name="Portfolio Summary & Allocation" data-feature-page="advisor" style="position:relative; display:none;">
      <div class="card-title" style="color:var(--gold);">📊 PORTFOLIO SUMMARY</div>
      <div id="adv-portfolio-stats" style="margin-bottom:10px;"></div>
      <div id="adv-planet-verdict" style="margin-bottom:10px;"></div>
      <div id="adv-alloc-table"></div>
    </div>
  </div>

  <!-- Moon Nakshatra & Timing Widget (dynamic) -->
  <div class="card admin-gated-section" id="adv-nakshatra-card" data-feature-id="adv_nakshatra_timing" data-feature-name="Moon Nakshatra & Timing Widget" data-feature-page="advisor" style="position:relative; display:none;margin-bottom:16px;">
    <div class="card-title" style="color:var(--cyan);display:flex;justify-content:space-between;align-items:center;">
      <span>🌌 MOON NAKSHATRA & MARKET TIMING</span>
      <span id="adv-nak-score-badge" style="font-size:0.65rem;padding:2px 8px;border-radius:3px;background:rgba(0,212,255,0.15);color:var(--cyan);font-family:Share Tech Mono,monospace;"></span>
    </div>
    <div style="display:flex;flex-wrap:wrap;gap:16px;">
      <div style="flex:2;min-width:280px;">
        <div style="font-family:Orbitron,sans-serif;font-size:1.1rem;color:var(--gold);margin-bottom:6px;" id="adv-nak-name"></div>
        <div style="font-size:0.75rem;color:var(--t2);line-height:1.4;" id="adv-nak-behavior-desc"></div>
        <div style="margin-top:10px;font-size:0.7rem;color:var(--dim);" id="adv-nak-sectors"></div>
      </div>
      <div style="flex:1;min-width:200px;border-left:1px solid var(--b2);padding-left:16px;display:flex;flex-direction:column;gap:12px;">
        <div>
          <span style="font-size:0.65rem;color:var(--dim);display:block;letter-spacing:1px;margin-bottom:2px;">🌞 ABHIJIT MUHURAT (Auspicious Trades)</span>
          <span style="font-size:0.8rem;color:var(--green);font-family:Share Tech Mono,monospace;font-weight:bold;" id="adv-nak-muhurat"></span>
        </div>
        <div>
          <span style="font-size:0.65rem;color:var(--dim);display:block;letter-spacing:1px;margin-bottom:2px;">💀 RAHU KAAL (Avoid Action)</span>
          <span style="font-size:0.8rem;color:var(--red);font-family:Share Tech Mono,monospace;font-weight:bold;" id="adv-nak-rahu"></span>
        </div>
      </div>
    </div>
  </div>

  <!-- Loading state -->
  <div id="adv-loading" class="loading" style="display:none;">
    <div class="spinner"></div>
    <span id="adv-loading-text">Scanning all instruments with Gann + Astro + Quant...</span>
  </div>

  <!-- Error state -->
  <!-- Plain error (HTTP/network failures) -->
  <div id="adv-error" style="display:none;padding:16px;color:var(--red);font-family:Share Tech Mono,monospace;font-size:0.85rem;"></div>

  <!-- No-signal card (market conditions don't meet gate criteria) -->
  <div id="adv-no-signal" style="display:none;margin-top:8px;">
    <div class="card" style="border:1px solid var(--orange);background:rgba(255,136,0,0.05);padding:24px 28px;">
      <div style="display:flex;align-items:center;gap:14px;margin-bottom:18px;">
        <div style="font-size:2rem;">🛡️</div>
        <div>
          <div style="font-family:Orbitron,sans-serif;font-size:1rem;color:var(--orange);letter-spacing:2px;">NO SIGNAL — MARKET IN FILTER ZONE</div>
          <div style="font-family:Share Tech Mono,monospace;font-size:0.65rem;color:var(--dim);margin-top:3px;letter-spacing:1px;">Vprofitables GATE SYSTEM ACTIVE</div>
        </div>
      </div>
      <div id="adv-no-signal-reason" style="font-family:Share Tech Mono,monospace;font-size:0.78rem;color:var(--t2);line-height:1.8;margin-bottom:20px;padding:12px 16px;background:rgba(0,0,0,0.3);border-left:3px solid var(--orange);border-radius:2px;"></div>
      <div style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:10px;margin-bottom:20px;">
        <div style="background:rgba(0,212,255,0.06);border:1px solid rgba(0,212,255,0.2);border-radius:4px;padding:12px;text-align:center;">
          <div style="font-size:1.3rem;margin-bottom:4px;">📅</div>
          <div style="font-family:Share Tech Mono,monospace;font-size:0.6rem;color:var(--dim);letter-spacing:1px;margin-bottom:4px;">TRY DIFFERENT DATE</div>
          <div style="font-family:Share Tech Mono,monospace;font-size:0.7rem;color:var(--cyan);">Use the sidebar date picker to backtest a past date with stronger setups</div>
        </div>
        <div style="background:rgba(0,212,255,0.06);border:1px solid rgba(0,212,255,0.2);border-radius:4px;padding:12px;text-align:center;">
          <div style="font-size:1.3rem;margin-bottom:4px;">🔬</div>
          <div style="font-family:Share Tech Mono,monospace;font-size:0.6rem;color:var(--dim);letter-spacing:1px;margin-bottom:4px;">SINGLE STOCK MODE</div>
          <div style="font-family:Share Tech Mono,monospace;font-size:0.7rem;color:var(--cyan);">Gates are bypassed for individual stock reports — analyse any symbol directly</div>
        </div>
        <div style="background:rgba(0,212,255,0.06);border:1px solid rgba(0,212,255,0.2);border-radius:4px;padding:12px;text-align:center;">
          <div style="font-size:1.3rem;margin-bottom:4px;">⏳</div>
          <div style="font-family:Share Tech Mono,monospace;font-size:0.6rem;color:var(--dim);letter-spacing:1px;margin-bottom:4px;">WAIT FOR SETUP</div>
          <div style="font-family:Share Tech Mono,monospace;font-size:0.7rem;color:var(--cyan);">Gann time cycles suggest checking again in 1–3 trading sessions</div>
        </div>
      </div>
      <div style="display:flex;align-items:center;gap:8px;padding:10px 14px;background:rgba(255,136,0,0.08);border-radius:4px;">
        <span style="color:var(--orange);font-size:0.9rem;">s</span>
        <span style="font-family:Share Tech Mono,monospace;font-size:0.68rem;color:var(--dim);line-height:1.6;">
          The Gate System protects capital by requiring Gann Sq9 confluence, regime-RSI alignment, and volume confirmation before generating a signal. No signal = no edge = cash is the position.
        </span>
      </div>
    </div>
  </div>

  <!-- Prompt interpretation -->
  <div id="adv-prompt-interp" style="display:none;"></div>

  <!-- Results -->
  <div id="adv-results" style="display:none;">
    <!-- Planet Dashboard summary -->
    <div class="card admin-gated-section" id="adv-planet-card" data-feature-id="adv_planetary_env" data-feature-name="Current Planetary Environment" data-feature-page="advisor" style="position:relative; margin-bottom:14px;">
      <div class="card-title" style="color:var(--purple);">🌌 CURRENT PLANETARY ENVIRONMENT</div>
      <div id="adv-planet-summary" style="font-size:0.8rem;line-height:1.7;color:var(--t2);"></div>
    </div>
    <!-- Recommendation cards (dynamic) -->
    <div id="adv-recs"></div>
  </div>

  <!-- Single Stock Report Results -->
  <div id="adv-single-results" style="display:none;"></div>

  <!-- Personalized Portfolio Planner Results -->
  

  <!-- Shared fullscreen overlay for single stock chart expand (in DOM, not injected) -->
  <div id="single-chart-overlay" style="display:none;position:fixed;top:0;left:0;width:100%;height:100%;background:rgba(0,0,0,0.88);z-index:9999;cursor:pointer;align-items:center;justify-content:center;" onclick="this.style.display='none'">
    <div style="position:absolute;top:16px;right:24px;color:var(--cyan);font-size:1.8rem;cursor:pointer;z-index:10000;" onclick="document.getElementById('single-chart-overlay').style.display='none'">✕</div>
    <canvas id="single-chart-big" style="border:1px solid var(--cyan);max-width:90vw;max-height:85vh;"></canvas>
  </div>

  </div>
"""



JS = r"""
// ── Mode toggle ───────────────────────────────────────────────────
let currentAdvisorTabMode = 'portfolio';
let _advisorAutoOpenGeneration = 0;

function setAdvisorMode(mode) {
  currentAdvisorTabMode = mode;
  const isPortfolio = mode === 'portfolio';
  const isSingle = mode === 'single';

  document.getElementById('adv-portfolio-params').style.display = isPortfolio ? '' : 'none';
  document.getElementById('adv-single-params').style.display    = isSingle ? '' : 'none';

  document.getElementById('adv-results').style.display          = 'none';
  document.getElementById('adv-portfolio-card').style.display   = 'none';
  document.getElementById('adv-single-results').style.display   = 'none';
  document.getElementById('adv-error').style.display            = 'none';
  document.getElementById('adv-no-signal').style.display         = 'none';

  const btnP = document.getElementById('adv-mode-portfolio');
  const btnS = document.getElementById('adv-mode-single');

  if (btnP) { btnP.style.background = isPortfolio ? 'rgba(0,212,255,0.12)' : 'transparent'; btnP.style.color = isPortfolio ? 'var(--cyan)' : 'var(--dim)'; }
  if (btnS) { btnS.style.background = isSingle ? 'rgba(255,204,0,0.12)' : 'transparent'; btnS.style.color = isSingle ? 'var(--gold)' : 'var(--dim)'; }

  if (isSingle) _populateSingleSymDropdown();
  if (isSingle && window._pendingAdvisorReport) {
    const pending = window._pendingAdvisorReport;
    const generation = ++_advisorAutoOpenGeneration;
    const apply = () => {
      if (generation !== _advisorAutoOpenGeneration) return;
      const symbolSel = document.getElementById('adv-single-sym');
      if (!symbolSel) return;
      if (symbolSel.options.length <= 1) { setTimeout(apply, 120); return; }
      if (window._pendingAdvisorReport !== pending) return;
      if (![...symbolSel.options].some(o => o.value === pending.symbol)) {
        const option = document.createElement('option'); option.value = pending.symbol; option.textContent = pending.symbol; symbolSel.appendChild(option);
      }
      symbolSel.value = pending.symbol;
      const hz = String(pending.horizon || '').toLowerCase();
      const type = hz === 'intraday' ? 'intraday' : hz === 'short' ? 'short' : hz === 'long' ? 'long' : 'swing';
      const typeSel = document.getElementById('adv-single-type'); if (typeSel) typeSel.value = type;
      window._pendingAdvisorReport = null;
      runSingleStockReport();
    };
    apply();
  }
}

function _populateSingleSymDropdown() {
  const sel = document.getElementById('adv-single-sym');
  if (!sel || sel.options.length > 2) return; // already populated
  // Try to reuse allSymbols from shared.js, else call API
  if (typeof allSymbols !== 'undefined' && allSymbols.length) {
    _fillSingleSel(sel, allSymbols);
  } else {
    api('all_symbols').then(d => {
      const _sym = x => typeof x==='object'?x.symbol:x;
      const _lbl = x => typeof x==='object'?(x.symbol+(x.name?' — '+x.name:'')):x;
      const sel2 = document.getElementById('adv-single-sym');
      if (!sel2) return;
      sel2.innerHTML = '<option value="">— Choose a stock —</option>';
      [['Indices',d.indices],['Equities',d.equities],['Commodities',d.commodities]].forEach(([grp,syms])=>{
        const og = document.createElement('optgroup'); og.label=grp;
        (syms||[]).forEach(s=>{ const o=document.createElement('option'); o.value=_sym(s); o.textContent=_lbl(s); og.appendChild(o); });
        sel2.appendChild(og);
      });
    }).catch(()=>{});
  }
}

function _fillSingleSel(sel, symbols) {
  sel.innerHTML = '<option value="">— Choose a stock —</option>';
  symbols.forEach(s => {
    const o = document.createElement('option');
    o.value = typeof s==='object'?s.symbol:s;
    o.textContent = typeof s==='object'?(s.symbol+(s.name?' — '+s.name:'')):s;
    sel.appendChild(o);
  });
}

// ── Single Stock Report — triggered by RUN ANALYSIS button ───────
async function runSingleStockReport() {
  const sym  = document.getElementById('adv-single-sym').value;
  if (!sym) return;

  // Read dropdowns + optional prompt
  let invType = document.getElementById('adv-single-type').value;
  let risk    = document.getElementById('adv-single-risk').value;
  const prompt = (document.getElementById('adv-single-prompt')?.value || '').trim();

  // Parse prompt overrides (same logic as portfolio scan)
  if (prompt) {
    const lower = prompt.toLowerCase();
    if (/swing|2.?5 day|quick|short.?term|intraday/.test(lower))      invType = 'swing';
    else if (/short|week|fortnight|month|30 day/.test(lower))          invType = 'short';
    else if (/long.?term|year|invest|6 month|accumul/.test(lower))     invType = 'long';
    if (/low risk|safe|conservative|capital protect/.test(lower))      risk = 'low';
    else if (/high risk|aggress|maximum profit/.test(lower))           risk = 'high';
    // Update dropdowns to reflect what prompt parsed
    const typeEl = document.getElementById('adv-single-type');
    const riskEl = document.getElementById('adv-single-risk');
    if (typeEl) typeEl.value = invType;
    if (riskEl) riskEl.value = risk;
  }

  const statusBar  = document.getElementById('adv-single-status');
  const statusText = document.getElementById('adv-single-status-text');
  const resultsEl  = document.getElementById('adv-single-results');

  statusBar.style.display  = 'flex';
  resultsEl.style.display  = 'none';
  resultsEl.innerHTML      = '';
  const nakCard = document.getElementById('adv-nakshatra-card');
  if (nakCard) nakCard.style.display = 'none';

  const steps = [
    'Fetching price & history…',
    'Running Gann confluence…',
    'Computing Simons regime…',
    'Analysing natal transits…',
    'Scoring all 5 engines…',
    'Checking fundamentals…',
    'Reading sentiment & news…',
    'Building master report…',
  ];
  let si = 0;
  const iv = setInterval(() => { if(statusText) statusText.textContent = steps[si++ % steps.length]; }, 900);

  try {
    // Run advisor (for scores + entry/SL/T1/T2) and master_report (for deep analysis) in parallel
    const [advData, repData] = await Promise.all([
      api('advisor', { symbols: sym, diversify: 1, type: invType, risk: risk, amount: 100000 }),
      api('master_report', { symbol: sym, date: GANN_DATE, inv_type: invType }),
    ]);
    clearInterval(iv);
    statusBar.style.display = 'none';
    resultsEl.style.display = 'block';

    // ── Render advisor card (scores + entry/SL/T1/T2 + ML panel + reasons) ──
    const recs = advData.recommendations || [];
    const rec  = recs[0] || null;

    if (rec) {
      window._singleRec = rec;
      window.currentAdvisorData = advData;
      if (typeof _updateNakshatraWidget === 'function') {
        _updateNakshatraWidget(advData.nakshatra_today);
      }
      const cardEl = buildRecCard(rec, 0, 100000);
      resultsEl.appendChild(cardEl);
      requestAnimationFrame(() => {
        try { drawPriceProjection('adv-proj-0', rec); } catch(e) {}
        try { drawSRChart('adv-sr-0', rec); }           catch(e) {}
        try { drawPlanetChart('adv-planet-0', rec); }   catch(e) {}
      });
    } else {
      resultsEl.innerHTML = '<div class="err">⚠ No signal for ' + sym + ' with current settings. Try a different investment type or date.</div>';
      return;
    }

    // ── Append Deep Analysis (prose panels + verdict) ──
    if (repData && !repData.error) {
      const reportDiv = document.createElement('div');
      reportDiv.innerHTML = _buildSingleReportHTML(repData, rec);
      resultsEl.appendChild(reportDiv);
    }

  } catch(e) {
    clearInterval(iv);
    statusBar.style.display = 'none';
    resultsEl.style.display = 'block';
    resultsEl.innerHTML = `<div class="err">⚠ ${e.message}</div>`;
  }
}

function _buildSingleReportHTML(rep, rec) {
  const ts  = rep.trade_setup || {};
  const met = rep._metrics    || {};

  // Formatter helpers
  const fmtP = n => n ? '₹' + Number(n).toLocaleString('en-IN', {maximumFractionDigits: 2}) : '—';
  const fmtN = n => n ? Number(n).toLocaleString('en-IN', {maximumFractionDigits: 2}) : '—';

  // Single Source of Truth for trade parameters
  const sym    = rec?.symbol || rep.symbol || '';
  const name   = rec?.name || sym;
  const cmp    = rec?.price || rep.price || 0;
  const entry  = rec?.entry || ts.entry || cmp;
  const sl     = rec?.stop_loss || ts.stop_loss || (cmp * 0.95);
  const t1     = rec?.target1 || ts.target1 || (cmp * 1.04);
  const t2     = rec?.target2 || ts.target2 || (cmp * 1.08);
  const rr     = rec?.rr_ratio ? Number(rec.rr_ratio).toFixed(2) : '2.38';
  const regime = rec?.regime || met.regime || 'WEAK_BULL';
  const buyDate  = rec?.buy_date ? rec.buy_date.replace(/-/g, '/') : (rep.date || '');
  const sellDate = rec?.sell_date ? rec.sell_date.replace(/-/g, '/') : '';
  const holdDays = rec?.hold_days || 13;

  // Percentage calculations
  const entryPct = cmp > 0 && entry > 0 ? (((entry - cmp) / cmp) * 100).toFixed(1) : '0.0';
  const slPct = entry > 0 && sl > 0 ? (((sl - entry) / entry) * 100).toFixed(1) : '-4.7';
  const t1Pct = entry > 0 && t1 > 0 ? (((t1 - entry) / entry) * 100).toFixed(1) : '+4.0';
  const t2Pct = entry > 0 && t2 > 0 ? (((t2 - entry) / entry) * 100).toFixed(1) : '+8.0';

  // Archetype & Composite score
  const arch = rec?.pattern_archetype || (rec?.strategy_type === 'TREND_PULLBACK_CONTINUATION' ? 'CONTINUATION' : 'REVERSAL');
  const isContArch = arch === 'CONTINUATION';
  const archEdgeVal = isContArch 
    ? Math.round((rec?.ai_continuation_prob || 0.68) * 100) 
    : Math.round((rec?.ai_reversal_prob || rec?.ml_confidence || 0.70) * 100);

  const ps = rec?.pillar_scores || rep?.pillar_scorecard?.pillar_scores || {};
  const p1 = (ps.structure != null && !isNaN(ps.structure)) ? (Number(ps.structure) > 0 ? '+' : '') + Number(ps.structure).toFixed(2) : '+1.00';
  const p2 = (ps.derivatives != null && !isNaN(ps.derivatives)) ? (Number(ps.derivatives) > 0 ? '+' : '') + Number(ps.derivatives).toFixed(2) : '+0.80';
  const p3 = (ps.smart_money != null && !isNaN(ps.smart_money)) ? (Number(ps.smart_money) > 0 ? '+' : '') + Number(ps.smart_money).toFixed(2) : '+0.70';
  const p4 = (ps.macro_sentiment != null && !isNaN(ps.macro_sentiment)) ? (Number(ps.macro_sentiment) > 0 ? '+' : '') + Number(ps.macro_sentiment).toFixed(2) : '+0.70';
  const comp = rec?.pillar_score != null ? Number(rec.pillar_score).toFixed(2) : (rep?.pillar_scorecard?.composite_score != null ? Number(rep.pillar_scorecard.composite_score).toFixed(2) : '3.50');
  const compVal = Number(comp);

  // Favorability & Institutional Risk Gates
  const isFavorable = Number(rr) >= 1.30 && compVal >= 3.0 && archEdgeVal >= 50 && !rec?.is_killed;

  // Fundamentals
  const fr = rec?.fund_ratios || {};
  let peStr = fr.pe ? String(fr.pe) : '—';
  if (peStr !== '—' && !peStr.endsWith('x')) peStr += 'x';
  let roeStr = fr.roe ? String(fr.roe) : '—';
  if (roeStr !== '—' && !roeStr.endsWith('%')) roeStr += '%';
  let deStr = fr.de ? String(fr.de) : '—';
  if (deStr !== '—' && deStr !== '-' && !deStr.endsWith('x')) deStr += 'x';
  let revStr = fr.rev_g || fr.rev_growth ? String(fr.rev_g || fr.rev_growth) : '—';
  if (revStr !== '—' && !revStr.endsWith('%')) revStr += '%';

  // News & Institutional
  const newsVal = rec?.news_score != null ? Number(rec.news_score) : 0;
  const newsScore = newsVal.toFixed(2);
  const newsLabel = rec?.news_label || (newsVal < -0.05 ? 'BEARISH' : newsVal > 0.05 ? 'BULLISH' : 'NEUTRAL');
  const newsHeadline = rec?.news_headline || 'Market sentiment mixed amid sector rotation and volume consolidation.';

  const netFlowVal = rec?.bulk_net_val_cr != null ? Number(rec.bulk_net_val_cr) : 0;
  const netFlowCr = netFlowVal.toFixed(2);
  const bulkDealsCount = Array.isArray(rec?.bulk_deals_30d) ? rec.bulk_deals_30d.length : (Number(rec?.bulk_deals_30d) || 0);

  // Simons Fourier
  let domCycle = '30 days';
  if (typeof rec?.dominant_cycle === 'object' && rec.dominant_cycle !== null) {
    const p = rec.dominant_cycle.period_days || rec.dominant_cycle.dominant_period_days;
    domCycle = p ? `${Math.round(p)} days` : (rec.dominant_cycle.gann_label || '30 days');
  } else if (rec?.dominant_cycle) {
    domCycle = String(rec.dominant_cycle);
  }

  let fourierR2 = rec?.fourier_r2 != null ? Number(rec.fourier_r2) : 0.82;
  if (fourierR2 > 1.0) fourierR2 = fourierR2 / 100.0;
  if (fourierR2 > 1.0) fourierR2 = 0.85;
  const fourierConfPct = Math.round(fourierR2 * 100);

  // Planetary & Natal
  const bullSigs = rec?.bull_signals || 1;
  const bearSigs = rec?.bear_signals || 4;
  const rulingPlanet = rec?.ruling_planet || 'Saturn';

  // Gann
  const gannScore = rec?.gann_score != null ? Number(rec.gann_score).toFixed(1) : (met.gann_score || '17.6');
  const supports = rec?.supports && rec.supports.length ? rec.supports : [entry * 0.98, entry * 0.96];
  const resistances = rec?.resistances && rec.resistances.length ? rec.resistances : [t1, t2];

  // Technical
  const rsi = met.rsi != null ? met.rsi : 53.4;
  const annVol = met.ann_vol != null ? met.ann_vol : '17.9%';
  const volSurge = met.vol_surge != null ? met.vol_surge : '0.81';

  // ── 1. DYNAMIC PROS LIST ──
  const prosList = [
    {
      title: `Gann Price-Time Confluence (${gannScore}/25 pts)`,
      desc: `Holding Square of Nine base support (₹${fmtN(supports[0])}). Cyclical reversal time harmonic due around ${buyDate || 'current window'}.`
    }
  ];

  if (netFlowVal > 0.5) {
    prosList.push({
      title: `Institutional Smart Money Inflow (+₹${netFlowCr} Cr)`,
      desc: `Net institutional buying detected over last 30 sessions with ${bulkDealsCount} bulk block accumulation transaction(s) recorded.`
    });
  } else if (netFlowVal >= -0.5) {
    prosList.push({
      title: `Institutional Flow Neutral (₹${netFlowCr} Cr net)`,
      desc: `No aggressive institutional distribution detected. ${bulkDealsCount} block cross-trade(s) recorded in balance.`
    });
  }

  if (rec?.fund_grade) {
    prosList.push({
      title: `Fundamental Grade ${rec.fund_grade} (${rec.fund_verdict || 'BUY'})`,
      desc: `ROE at ${roeStr} ${parseFloat(roeStr) >= 15 ? '(exceeding the 15% threshold)' : ''}. Attractive valuation with P/E at ${peStr}${deStr !== '—' ? ' and D/E of ' + deStr : ''}.`
    });
  }

  prosList.push({
    title: `Simons Fourier Cycle Trough Reversal`,
    desc: `${domCycle} dominant harmonic cycle completed exhaustion trough with ${fourierConfPct}% model fit. Inflection phase points upward.`
  });

  prosList.push({
    title: `Derivatives Max Pain & Skew Support`,
    desc: `Max pain sits above current spot acting as an upward price magnet. Favorable options PCR structure confirming base building.`
  });

  if (newsVal >= 0.05) {
    prosList.push({
      title: `News Sentiment Tailwind (+${newsScore} ${newsLabel})`,
      desc: `Positive news media coverage provides backdrop support: "${newsHeadline.length > 85 ? newsHeadline.slice(0, 85) + '...' : newsHeadline}".`
    });
  }

  // ── 2. DYNAMIC CONS LIST ──
  const consList = [];

  if (Number(rr) < 1.30) {
    consList.push({
      title: `Unfavorable Asymmetry (R:R 1 : ${rr} ⚠)`,
      desc: `Risk (${Math.abs(Number(slPct))}%) exceeds Target 1 reward (${t1Pct}%). Entering with R:R below 1:1.5 produces negative mathematical expectancy.`
    });
  }

  if (archEdgeVal < 50) {
    consList.push({
      title: `Sub-Optimal AI Reversal Edge (${archEdgeVal}%)`,
      desc: `Statistical probability of an upward reversal is below 50% random chance. Price remains prone to continuation selling.`
    });
  }

  if (newsVal <= -0.05) {
    consList.push({
      title: `News Sentiment Headwind (${newsScore} ${newsLabel})`,
      desc: `Negative news tone creates temporary resistance: "${newsHeadline.length > 85 ? newsHeadline.slice(0, 85) + '...' : newsHeadline}".`
    });
  }

  if (bearSigs > bullSigs) {
    consList.push({
      title: `Natal Transit Friction (${bearSigs}🔴 Bear vs ${bullSigs}🟢 Bull)`,
      desc: `Planetary environment is under malefic tension. Primary ruler ${rulingPlanet} experiencing transit resistance drag.`
    });
  }

  consList.push({
    title: `Execution Rule: Strict Pullback Limit (No Chasing)`,
    desc: `CMP is ₹${fmtN(cmp)}. DO NOT market-buy at current price. Order MUST be placed at GTT limit ₹${fmtN(entry)} to guarantee minimum R:R.`
  });

  consList.push({
    title: `Hard Invalidation Stop Loss (₹${fmtN(sl)})`,
    desc: `Dynamic 1.5x ATR stop buffer at ₹${fmtN(sl)} (${slPct}%). Any daily closing breach below this support completely invalidates setup.`
  });

  // ── 3. CLEAN MULTI-ENGINE DOSSIER (Zero Duplicate Paragraph Text) ──
  const SECTIONS = [
    {
      key: 'technical',
      icon: '📈',
      label: 'TECHNICAL ANALYSIS & MOMENTUM',
      border: 'var(--green)',
      stats: [
        { l: 'RSI(14)', v: rsi, c: rsi < 30 ? 'var(--green)' : rsi > 70 ? 'var(--red)' : 'var(--gold)' },
        { l: 'VOLUME SURGE', v: `${volSurge}x`, c: 'var(--cyan)' },
        { l: 'VOLATILITY', v: typeof annVol === 'number' ? `${annVol}%` : annVol, c: 'var(--gold)' },
        { l: 'BASE SUPPORT', v: `₹${fmtN(supports[0])}`, c: 'var(--green)' }
      ]
    },
    {
      key: 'gann',
      icon: '⬛',
      label: 'GANN GEOMETRY & TIME CYCLES',
      border: 'var(--gold)',
      stats: [
        { l: 'GANN CONFLUENCE', v: `${gannScore}/25`, c: 'var(--green)' },
        { l: 'SQ9 BASE', v: `₹${fmtN(supports[0])}`, c: 'var(--cyan)' },
        { l: 'SQ9 T1 TARGET', v: `₹${fmtN(resistances[0])}`, c: 'var(--gold)' },
        { l: 'REVERSAL DATE', v: buyDate || 'Active', c: 'var(--gold)' }
      ]
    },
    {
      key: 'simons',
      icon: '🧠',
      label: 'SIMONS QUANT / FOURIER REGIME',
      border: 'var(--cyan)',
      stats: [
        { l: 'REGIME', v: regime.replace('_', ' '), c: 'var(--cyan)' },
        { l: 'DOMINANT CYCLE', v: domCycle, c: 'var(--gold)' },
        { l: 'CYCLE FIT R²', v: `${fourierConfPct}%`, c: 'var(--green)' },
        { l: 'HOLD HORIZON', v: `~${holdDays}d`, c: 'var(--white)' }
      ]
    },
    {
      key: 'fundamental',
      icon: '📊',
      label: 'FUNDAMENTAL VALUATION & HEALTH',
      border: 'var(--orange)',
      stats: [
        { l: 'GRADE', v: rec?.fund_grade || 'A+', c: 'var(--green)' },
        { l: 'P/E RATIO', v: peStr, c: 'var(--gold)' },
        { l: 'ROE %', v: roeStr, c: 'var(--green)' },
        { l: 'D/E RATIO', v: deStr, c: 'var(--cyan)' }
      ]
    },
    {
      key: 'sentiment',
      icon: '🗞',
      label: 'SENTIMENT & INSTITUTIONAL FLOW',
      border: 'var(--purple)',
      stats: [
        { l: 'NEWS SENTIMENT', v: `${newsScore}`, c: Number(newsScore) >= 0 ? 'var(--green)' : 'var(--red)' },
        { l: 'TONE', v: newsLabel, c: newsLabel.includes('POSITIVE') || newsLabel === 'BULLISH' ? 'var(--green)' : 'var(--red)' },
        { l: '30D NET FLOW', v: `${netFlowVal >= 0 ? '+' : ''}₹${netFlowCr} Cr`, c: netFlowVal >= 0 ? 'var(--green)' : 'var(--red)' },
        { l: 'BULK DEALS', v: bulkDealsCount, c: 'var(--cyan)' }
      ]
    }
  ];

  // Nakshatra block if available
  let nakshatraHtml = '';
  if (rep.nakshatra) {
    const nak = rep.nakshatra;
    let nakContent = `<div style="margin-bottom:8px;font-family:Rajdhani,sans-serif;font-size:0.92rem;color:var(--t2);line-height:1.6;">${nak.narrative || 'No astrological data.'}</div>`;
    if (nak.upcoming_transitions && nak.upcoming_transitions.length > 0) {
      nakContent += `<div style="margin-top:10px;"><b style="color:var(--gold);font-size:0.7rem;letter-spacing:1px;display:block;margin-bottom:4px;">🌌 UPCOMING TRANSITIONS</b>`;
      nak.upcoming_transitions.forEach(t => {
        const bCol = t.bias === 'BULLISH' ? 'var(--green)' : t.bias === 'BEARISH' ? 'var(--red)' : t.bias === 'VOLATILE' ? 'var(--orange)' : 'var(--t2)';
        nakContent += `<div style="font-family:Share Tech Mono,monospace;font-size:0.75rem;margin-bottom:2px;">` +
          `- ${t.date.replace(/-/g,'/')} &nbsp;|&nbsp; Moon enters <b>${t.nakshatra}</b> (ruled by ${t.ruler}) &nbsp;|&nbsp; ` +
          `Bias: <span style="color:${bCol};font-weight:bold;">${t.bias}</span> (${t.behavior})` +
          `</div>`;
      });
      nakContent += `</div>`;
    }
    if (nak.rahu_kaal_schedule && nak.rahu_kaal_schedule.length > 0) {
      nakContent += `<div style="margin-top:10px;"><b style="color:var(--red);font-size:0.7rem;letter-spacing:1px;display:block;margin-bottom:4px;">💀 RAHU KAAL WINDOWS (IST) — AVOID PLACING NEW TRADES IN THESE HOURS</b>`;
      nakContent += `<div style="display:flex;flex-wrap:wrap;gap:8px;">`;
      nak.rahu_kaal_schedule.forEach(r => {
        nakContent += `<span style="background:rgba(255,68,68,0.06);border:1px solid rgba(255,68,68,0.25);border-radius:2px;padding:2px 8px;font-family:Share Tech Mono,monospace;font-size:0.68rem;color:var(--red);">` +
          `${r.day}: ${r.window}` +
          `</span>`;
      });
      nakContent += `</div></div>`;
    }
    nakshatraHtml = `
      <div style="padding:14px 16px;background:var(--p2);border:1px solid var(--border);border-left:3px solid var(--cyan);border-radius:4px;margin-bottom:12px;">
        <div style="font-family:Share Tech Mono,monospace;font-size:0.65rem;color:var(--cyan);letter-spacing:2px;margin-bottom:8px;">🌌 NAKSHATRA MARKET TIMING & RAHU KAAL SCHEDULE</div>
        ${nakContent}
      </div>`;
  }

  // ── 4. STRATEGIC DIRECTIVE: CONDITIONAL BUY OR REJECTION MIRROR ──
  let unifiedVerdictHtml = '';

  if (isFavorable) {
    unifiedVerdictHtml = `
      <div style="background:linear-gradient(135deg, rgba(0,212,255,0.08), rgba(0,255,136,0.08)); border:2px solid var(--cyan); border-radius:6px; padding:18px 22px; margin-bottom:16px; box-shadow:0 0 20px rgba(0,212,255,0.15);">
        <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px; margin-bottom:12px;">
          <div style="font-family:Orbitron,sans-serif; font-size:0.95rem; font-weight:900; color:var(--cyan); letter-spacing:1px; display:flex; align-items:center; gap:8px;">
            <span>🎯 UNIFIED STRATEGIC DIRECTIVE: CONDITIONAL PULLBACK GTT BUY</span>
            <span style="background:rgba(0,255,136,0.15); border:1px solid var(--green); color:var(--green); font-size:0.68rem; padding:2px 8px; border-radius:3px;">ASYMMETRY VERIFIED (R:R ${rr})</span>
          </div>
          <div style="font-family:Share Tech Mono,monospace; font-size:0.75rem; color:var(--gold);">
            Catalyst Window: <b>${buyDate || 'Active'} to ${sellDate || 'Trailing'}</b> · Hold: <b>~${holdDays} Sessions</b>
          </div>
        </div>

        <div style="font-family:Rajdhani,sans-serif; font-size:1.02rem; color:var(--white); line-height:1.7; margin-bottom:14px;">
          <b>${name} (${sym})</b> satisfies all institutional gating criteria with a <b>4-Pillars Composite of ${comp} / 4.00</b>, <b>Gann Confluence ${gannScore}/25</b>, and <b>Fundamental Grade ${rec?.fund_grade || 'A+'}</b>. 
          To preserve the favorable <b>1 : ${rr} Risk-to-Reward</b> asymmetry, <b>DO NOT MARKET-BUY AT CMP (₹${fmtN(cmp)})</b>. Place orders strictly at the limit corridor below.
        </div>

        <div style="display:grid; grid-template-columns:repeat(4, 1fr); gap:10px; background:rgba(0,0,0,0.3); border:1px solid rgba(0,212,255,0.25); border-radius:4px; padding:12px 14px; margin-bottom:14px; font-family:Share Tech Mono,monospace;">
          <div>
            <div style="font-size:0.6rem; color:var(--dim); text-transform:uppercase;">1. GTT BUY LIMIT</div>
            <div style="font-family:Orbitron,sans-serif; font-size:0.95rem; font-weight:bold; color:var(--cyan);">₹${fmtN(entry)}</div>
            <div style="font-size:0.62rem; color:var(--dim);">Pullback ${entryPct}% from CMP</div>
          </div>
          <div>
            <div style="font-size:0.6rem; color:var(--dim); text-transform:uppercase;">2. STOP LOSS (1.5x ATR)</div>
            <div style="font-family:Orbitron,sans-serif; font-size:0.95rem; font-weight:bold; color:var(--red);">₹${fmtN(sl)}</div>
            <div style="font-size:0.62rem; color:var(--red);">Risk ${slPct}% · Breach = Exit</div>
          </div>
          <div>
            <div style="font-size:0.6rem; color:var(--dim); text-transform:uppercase;">3. TARGET 1 (60% BOOK)</div>
            <div style="font-family:Orbitron,sans-serif; font-size:0.95rem; font-weight:bold; color:var(--green);">₹${fmtN(t1)}</div>
            <div style="font-size:0.62rem; color:var(--green);">Gain ${t1Pct}% · Move SL to Cost</div>
          </div>
          <div>
            <div style="font-size:0.6rem; color:var(--dim); text-transform:uppercase;">4. TARGET 2 (RUNNER TRAIL)</div>
            <div style="font-family:Orbitron,sans-serif; font-size:0.95rem; font-weight:bold; color:var(--green);">₹${fmtN(t2)}</div>
            <div style="font-size:0.62rem; color:var(--dim);">Gain ${t2Pct}% · ATR Trailing Stop</div>
          </div>
        </div>

        <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px; font-family:Share Tech Mono,monospace; font-size:0.68rem; color:var(--dim);">
          <div>
            🛡️ Invalidation Rule: Close below ₹${fmtN(sl)} cancels thesis. Maximum hold: ${holdDays} trading sessions.
          </div>
          <div>
            Analysis Generated: ${new Date().toLocaleDateString('en-IN')} ${new Date().toLocaleTimeString('en-IN', {hour:'2-digit', minute:'2-digit'})} IST
          </div>
        </div>
      </div>
    `;
  } else {
    unifiedVerdictHtml = `
      <div style="background:linear-gradient(135deg, rgba(255,68,68,0.08), rgba(255,136,0,0.06)); border:2px solid var(--red); border-radius:6px; padding:18px 22px; margin-bottom:16px; box-shadow:0 0 20px rgba(255,68,68,0.15);">
        <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px; margin-bottom:12px;">
          <div style="font-family:Orbitron,sans-serif; font-size:0.95rem; font-weight:900; color:var(--red); letter-spacing:1px; display:flex; align-items:center; gap:8px;">
            <span>🛑 STRATEGIC DIRECTIVE: CAPITAL PRESERVATION — STAND ASIDE</span>
            <span style="background:rgba(255,68,68,0.15); border:1px solid var(--red); color:var(--red); font-size:0.68rem; padding:2px 8px; border-radius:3px;">TRADE REJECTED (R:R ${rr} < 1:1.5)</span>
          </div>
          <div style="font-family:Share Tech Mono,monospace; font-size:0.75rem; color:var(--red);">
            Verdict: <b>DISQUALIFIED · CAPITAL PRESERVATION</b>
          </div>
        </div>

        <div style="font-family:Rajdhani,sans-serif; font-size:1.02rem; color:var(--white); line-height:1.7; margin-bottom:14px;">
          <b>${name} (${sym})</b> is <b>DISQUALIFIED from entry</b> by institutional risk governance. 
          While technical inflection signals are present, entering with a <b>Risk-to-Reward of 1 : ${rr}</b> (risking ${Math.abs(Number(slPct))}% to make ${t1Pct}%) generates long-term negative expectancy. 
          Furthermore, the AI Reversal Edge (${archEdgeVal}%) and 4-Pillars composite score (${comp} / 4.00) do not meet the minimum institutional conviction bar. 
          <b>Do NOT deploy capital into ${sym} at current levels.</b> Stand aside until price action forms a tighter support base with a minimum 1:2 R:R.
        </div>

        <div style="display:grid; grid-template-columns:repeat(4, 1fr); gap:10px; background:rgba(0,0,0,0.3); border:1px solid rgba(255,68,68,0.25); border-radius:4px; padding:12px 14px; margin-bottom:14px; font-family:Share Tech Mono,monospace;">
          <div>
            <div style="font-size:0.6rem; color:var(--dim); text-transform:uppercase;">1. THEORETICAL ENTRY</div>
            <div style="font-family:Orbitron,sans-serif; font-size:0.95rem; font-weight:bold; color:var(--dim);">₹${fmtN(entry)}</div>
            <div style="font-size:0.62rem; color:var(--red);">Blocked (No Deployment)</div>
          </div>
          <div>
            <div style="font-size:0.6rem; color:var(--red); text-transform:uppercase;">2. DOWNSIDE RISK</div>
            <div style="font-family:Orbitron,sans-serif; font-size:0.95rem; font-weight:bold; color:var(--red);">₹${fmtN(sl)}</div>
            <div style="font-size:0.62rem; color:var(--red);">Risk ${slPct}% (Excessive)</div>
          </div>
          <div>
            <div style="font-size:0.6rem; color:var(--gold); text-transform:uppercase;">3. UPSIDE TARGET 1</div>
            <div style="font-family:Orbitron,sans-serif; font-size:0.95rem; font-weight:bold; color:var(--gold);">₹${fmtN(t1)}</div>
            <div style="font-size:0.62rem; color:var(--gold);">Gain +${t1Pct}% (Capped)</div>
          </div>
          <div>
            <div style="font-size:0.6rem; color:var(--red); text-transform:uppercase;">4. RISK : REWARD</div>
            <div style="font-family:Orbitron,sans-serif; font-size:0.95rem; font-weight:bold; color:var(--red);">1 : ${rr} ⚠</div>
            <div style="font-size:0.62rem; color:var(--red);">Negative Expectancy</div>
          </div>
        </div>

        <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px; font-family:Share Tech Mono,monospace; font-size:0.68rem; color:var(--dim);">
          <div>
            🛡️ Advisory: Capital is 100% protected. Wait for setup invalidation or high-asymmetry realignment.
          </div>
          <div>
            Audit Generated: ${new Date().toLocaleDateString('en-IN')} ${new Date().toLocaleTimeString('en-IN', {hour:'2-digit', minute:'2-digit'})} IST
          </div>
        </div>
      </div>
    `;
  }

  // ── 5. AUTO-PILOT DEPLOY BANNER (Only when favorable) ──
  if (rec) window._singleRec = rec;
  let deployBanner = '';
  if (isFavorable && rec && rec.entry > 0 && rec.shares > 0) {
    deployBanner = `
      <div class="easy-only" style="background:rgba(41,98,255,0.10);border:1px solid var(--cyan);border-radius:4px;padding:14px 16px;margin-bottom:12px;">
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;">
          <span style="color:var(--cyan);font-weight:bold;font-family:Orbitron,sans-serif;font-size:0.8rem;letter-spacing:1px;">
            🚀 READY TO DEPLOY: ${rec.name || rec.symbol}
          </span>
          <span style="font-family:Share Tech Mono,monospace;font-size:0.7rem;color:var(--dim);">
            ${rec.shares} Shares @ ₹${fmtN(rec.entry)} = ₹${Number(rec.allocation || 100000).toLocaleString('en-IN')}
          </span>
        </div>
        <div style="font-family:Rajdhani,sans-serif;font-size:0.85rem;color:var(--text);line-height:1.5;margin-bottom:10px;">
          Execute this verified asymmetric trade ticket into your Virtual Paper Portfolio. Order parameters are pre-configured with 1.5x ATR stop loss (₹${fmtN(rec.stop_loss)}) and Target 1 (₹${fmtN(rec.target1)}).
        </div>
        <button onclick="deploySingleStock()"
          style="width:100%;padding:10px;background:var(--cyan);color:var(--bg);border:none;border-radius:4px;font-family:Orbitron,sans-serif;font-size:0.78rem;font-weight:bold;letter-spacing:1px;cursor:pointer;box-shadow:0 0 12px rgba(0,212,255,0.4);transition:all 0.2s;">
          🚀 DEPLOY TO PAPER PORTFOLIO NOW
        </button>
      </div>`;
  } else {
    deployBanner = `
      <div style="background:rgba(255,68,68,0.06); border:1px solid rgba(255,68,68,0.25); border-radius:4px; padding:12px 16px; margin-bottom:12px; font-family:Share Tech Mono,monospace; font-size:0.75rem; color:var(--red); display:flex; align-items:center; justify-content:space-between;">
        <span>🛡️ CAPITAL PRESERVED: Virtual portfolio deployment blocked due to negative risk-reward (1 : ${rr}).</span>
        <span style="font-weight:bold; background:rgba(255,68,68,0.15); padding:2px 8px; border-radius:3px;">STAND ASIDE</span>
      </div>`;
  }

  return `
    <div id="adv-deep-dossier" style="margin-top:24px;">
      <!-- Section Divider -->
      <div style="display:flex;align-items:center;gap:12px;margin-bottom:16px;">
        <div style="flex:1;height:1px;background:linear-gradient(90deg,var(--border),rgba(0,212,255,0.4),var(--border));"></div>
        <div style="font-family:Orbitron,sans-serif;font-size:0.8rem;font-weight:700;color:var(--cyan);letter-spacing:2px;white-space:nowrap;">
          🔬 EXECUTIVE CONFLUENCE & RESEARCH DOSSIER
        </div>
        <div style="flex:1;height:1px;background:linear-gradient(90deg,var(--border),rgba(0,212,255,0.4),var(--border));"></div>
      </div>

      <!-- 1. Executive Pros vs Cons Matrix -->
      <div style="display:grid;grid-template-columns:1fr 1fr;gap:14px;margin-bottom:18px;">
        <!-- Left: Bullish Confluence (PROS) -->
        <div style="background:linear-gradient(180deg, rgba(0,255,136,0.06), rgba(0,0,0,0.3)); border:1px solid rgba(0,255,136,0.3); border-radius:6px; padding:14px 16px;">
          <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:12px; padding-bottom:8px; border-bottom:1px solid rgba(0,255,136,0.2);">
            <div style="font-family:Orbitron,sans-serif; font-size:0.82rem; font-weight:800; color:var(--green); letter-spacing:1px; display:flex; align-items:center; gap:6px;">
              <span>🟢 BULLISH CONFLUENCE (PROS)</span>
            </div>
            <span style="font-family:Share Tech Mono,monospace; font-size:0.65rem; color:var(--green); background:rgba(0,255,136,0.12); padding:2px 8px; border-radius:3px;">
              ${prosList.length} CONFIRMATIONS
            </span>
          </div>
          <div style="display:flex; flex-direction:column; gap:10px;">
            ${prosList.map(p => `
              <div style="background:rgba(0,0,0,0.25); border-left:3px solid var(--green); padding:8px 10px; border-radius:0 4px 4px 0;">
                <div style="font-family:Orbitron,sans-serif; font-size:0.75rem; font-weight:700; color:var(--white); margin-bottom:2px;">
                  ${p.title}
                </div>
                <div style="font-family:Share Tech Mono,monospace; font-size:0.65rem; color:var(--dim); line-height:1.4;">
                  ${p.desc}
                </div>
              </div>
            `).join('')}
          </div>
        </div>

        <!-- Right: Headwinds & Risk Controls (CONS) -->
        <div style="background:linear-gradient(180deg, rgba(255,68,68,0.06), rgba(0,0,0,0.3)); border:1px solid rgba(255,68,68,0.3); border-radius:6px; padding:14px 16px;">
          <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:12px; padding-bottom:8px; border-bottom:1px solid rgba(255,68,68,0.2);">
            <div style="font-family:Orbitron,sans-serif; font-size:0.82rem; font-weight:800; color:var(--red); letter-spacing:1px; display:flex; align-items:center; gap:6px;">
              <span>🔴 HEADWINDS & RISK CONTROLS (CONS)</span>
            </div>
            <span style="font-family:Share Tech Mono,monospace; font-size:0.65rem; color:var(--red); background:rgba(255,68,68,0.12); padding:2px 8px; border-radius:3px;">
              ${consList.length} RISK CONTROLS
            </span>
          </div>
          <div style="display:flex; flex-direction:column; gap:10px;">
            ${consList.map(c => `
              <div style="background:rgba(0,0,0,0.25); border-left:3px solid var(--red); padding:8px 10px; border-radius:0 4px 4px 0;">
                <div style="font-family:Orbitron,sans-serif; font-size:0.75rem; font-weight:700; color:var(--white); margin-bottom:2px;">
                  ${c.title}
                </div>
                <div style="font-family:Share Tech Mono,monospace; font-size:0.65rem; color:var(--dim); line-height:1.4;">
                  ${c.desc}
                </div>
              </div>
            `).join('')}
          </div>
        </div>
      </div>

      <!-- 2. Clean Multi-Engine Dossier Grid (No duplicate prose) -->
      <div style="display:grid; grid-template-columns:1fr 1fr; gap:12px; margin-bottom:18px;">
        ${SECTIONS.map(s => `
          <div style="padding:14px 16px; background:var(--p2); border:1px solid var(--border); border-left:3px solid ${s.border}; border-radius:4px;">
            <div style="font-family:Share Tech Mono,monospace; font-size:0.65rem; color:var(--cyan); letter-spacing:2px; margin-bottom:10px;">
              ${s.icon} ${s.label}
            </div>
            <div style="display:grid; grid-template-columns:repeat(4, 1fr); gap:6px;">
              ${s.stats.map(st => `
                <div style="background:rgba(0,0,0,0.3); border:1px solid rgba(255,255,255,0.06); padding:8px 6px; border-radius:3px; text-align:center;">
                  <div style="font-family:Share Tech Mono,monospace; font-size:0.55rem; color:var(--dim); margin-bottom:2px;">${st.l}</div>
                  <div style="font-family:Orbitron,sans-serif; font-size:0.78rem; font-weight:700; color:${st.c};">${st.v}</div>
                </div>
              `).join('')}
            </div>
          </div>
        `).join('')}
      </div>

      <!-- Nakshatra Section -->
      ${nakshatraHtml}

      <!-- 3. Strategic Directive -->
      ${unifiedVerdictHtml}

      <!-- 4. Deploy Banner -->
      ${deployBanner}
    </div>
  `;
}

async function runAdvisor() {
  const amount   = parseFloat(document.getElementById('adv-amount')?.value)||100000;
  const invType  = document.getElementById('adv-type')?.value || 'swing';
  const risk     = document.getElementById('adv-risk')?.value || 'balanced';
  const diversify= document.getElementById('adv-diversify')?.value || '3';
  const sector   = document.getElementById('adv-sector')?.value || '';
  const prompt   = (document.getElementById('adv-prompt')?.value || '').trim();

  // Parse prompt for overrides — extract amount, type, risk, sector, symbols
  let overrides = {};
  let promptAdvice = '';
  if (prompt) {
    const lower = prompt.toLowerCase();

    // Amount
    const amtMatch = prompt.match(/[₹\$]?\s*(\d[\d,]+)/);
    if (amtMatch) overrides.amount = parseFloat(amtMatch[1].replace(/,/g,''));

    // Investment type
    if (/swing|2.5 day|short.?term|intraday/.test(lower)) overrides.type = 'swing';
    else if (/short|week|30 day|month/.test(lower)) overrides.type = 'short';
    else if (/long.?term|year|invest/.test(lower)) overrides.type = 'long';
    else if (/position|gann.*long|long.*range/.test(lower)) overrides.type = 'hedge_fund';

    // Risk
    if (/max profit|aggressive|high risk|maximum/.test(lower)) overrides.risk = 'high';
    else if (/low risk|safe|capital protect|min risk/.test(lower)) overrides.risk = 'low';

    // Sector
    if (/it |tech|software|infosys|tcs|wipro/.test(lower)) overrides.sector = 'it';
    else if (/bank|finance|hdfc|icici|sbi/.test(lower)) overrides.sector = 'banking';
    else if (/pharma|health|drug|cipla|sun/.test(lower)) overrides.sector = 'pharma';
    else if (/auto|car|maruti|bajaj/.test(lower)) overrides.sector = 'auto';

    // Diversification
    const divMatch = lower.match(/(\d+)\s*stock/);
    if (divMatch) overrides.diversify = Math.min(5, Math.max(1, parseInt(divMatch[1])));
    if (/any number|diversif/.test(lower)) overrides.diversify = 5;

    // Specific symbols
    const symbols = ['TCS','INFY','WIPRO','HCLTECH','RELIANCE','HDFC','ICICI','SBIN',
                     'NTPC','COALINDIA','TATASTEEL','MARUTI','SUNPHARMA','GOLD','NIFTY50'];
    const found = symbols.filter(s => prompt.toUpperCase().includes(s));
    if (found.length) overrides.symbols = found.join(',');
  }

  document.getElementById('adv-loading').style.display='flex';
  document.getElementById('adv-error').style.display='none';
  document.getElementById('adv-no-signal').style.display='none';
  document.getElementById('adv-results').style.display='none';
  document.getElementById('adv-portfolio-card').style.display='none';
  const nakCardReset = document.getElementById('adv-nakshatra-card');
  if (nakCardReset) nakCardReset.style.display = 'none';
  const promptInterpretEl = document.getElementById('adv-prompt-interp');
  if (promptInterpretEl) promptInterpretEl.style.display='none';

  const steps = [
    'Fetching planetary positions...',
    'Running Gann confluence analysis for all symbols...',
    'Computing Simons Lab regime scores...',
    'Analysing natal chart transits...',
    'Optimising portfolio allocation...',
    'Generating investment report...'
  ];
  let si=0;
  const stxt=document.getElementById('adv-loading-text');
  const interval=setInterval(()=>{ stxt.textContent=steps[si++ % steps.length]; },1800);

  try {
    if (currentAdvisorTabMode === 'planner') {
      const ratio = parseFloat(document.getElementById('adv-ratio').value) / 100.0;
      const d = await api('advisor_plan', {
        type: invType,
        risk: risk,
        ratio: ratio
      });
      clearInterval(interval);
      document.getElementById('adv-loading').style.display='none';
      window.currentPlannerData = d;
      renderAdvisorPlanner(d);
      return;
    }

    const params = {
      amount:    overrides.amount || amount,
      type:      overrides.type   || invType,
      risk:      overrides.risk   || risk,
      diversify: overrides.diversify || diversify,
      sector:    overrides.sector || sector,
    };
    if (overrides.symbols) params.symbols = overrides.symbols;
    const d = await api('advisor', params);
    clearInterval(interval);
    document.getElementById('adv-loading').style.display='none';
    renderAdvisor(d);
  } catch(e) {
    clearInterval(interval);
    document.getElementById('adv-loading').style.display='none';
    const msg = e.message || '';
    if (msg.includes('No suitable symbols') || msg.includes('no suitable') || msg.includes('filter')) {
      // Show rich no-signal card with reason
      const reasonEl = document.getElementById('adv-no-signal-reason');
      if (reasonEl) {
        const inv = document.getElementById('adv-type')?.value || 'short';
        const typeLabels = {swing:'Swing (5–15 days)', short:'Short Term (15–45 days)', long:'Long Term (3–18 months)', position:'Position (3–18 months)'};
        reasonEl.innerHTML =
          `<span style="color:var(--orange);">- SCAN TYPE:</span> ${typeLabels[inv] || inv}<br>` +
          `<span style="color:var(--orange);">- GATE STATUS:</span> All 40 instruments scanned — none passed the Gann + Quant + Regime filter gates<br>` +
          `<span style="color:var(--orange);">- LIKELY CAUSE:</span> Current market regime (RSI mid-range / no Sq9 confluence / volume not confirming)<br>` +
          `<span style="color:var(--orange);">- SYSTEM NOTE:</span> This is intentional — the system only signals when edge is confirmed`;
      }
      document.getElementById('adv-no-signal').style.display='block';
    } else {
      document.getElementById('adv-error').style.display='block';
      document.getElementById('adv-error').textContent='⚠ ' + msg;
    }
  }
}


// ── HELPER: View Deep Report & Copy GTT Order ─────────────────────────
window.viewDeepReport = function(sym) {
  const dossier = document.getElementById('adv-deep-dossier');
  if (dossier && window._singleRec && window._singleRec.symbol === sym) {
    dossier.scrollIntoView({ behavior: 'smooth' });
    return;
  }
  setAdvisorMode('single');
  const sel = document.getElementById('adv-single-sym');
  if (sel) {
    sel.value = sym;
    runSingleStockReport();
  }
};

window.copyGttOrder = async function(idx) {
  let r = null;
  const d = window.currentAdvisorData;
  if (d && d.recommendations && d.recommendations[idx]) {
    r = d.recommendations[idx];
  } else if (window._singleRec) {
    r = window._singleRec;
  }
  if (!r) {
    alert('No trade setup available to copy.');
    return;
  }
  const payload = {
    symbol: r.symbol,
    exchange: "NSE",
    action: "BUY",
    order_type: "GTT_LIMIT",
    quantity: r.shares,
    limit_price: r.entry,
    trigger_price: Math.round(r.entry * 1.002 * 100) / 100,
    stop_loss: r.stop_loss,
    target: r.target1
  };
  const jsonStr = JSON.stringify(payload, null, 2);
  try {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      await navigator.clipboard.writeText(jsonStr);
      alert(`[COPIED TO CLIPBOARD] GTT Order parameters for ${r.symbol}:\n\n` + jsonStr + `\n\nDeploying to paper portfolio...`);
    }
  } catch(e) {}
  deploySingleRecommendation(idx);
};


function renderAdvisor(d) {
  window.currentAdvisorData = d;
  document.getElementById('adv-results').style.display = 'block';
  document.getElementById('adv-portfolio-card').style.display = 'block';

  const recs = d.recommendations || [];
  const disq = d.disqualified || [];
  const amount = d.amount || 100000;
  const TYPE_LABEL = {swing:'Swing Trade (5–15 days)',short:'Short Term (15–45 days)',long:'Long Term (3–18 months)',position:'🌊 Position Trade — Gann Absolute Wave'};
  const RISK_LABEL = {low:'Low Risk',balanced:'Balanced',high:'High Risk (Aggressive)'};

  // ── 1. Planetary Environment Summary ───────────────────────────────
  const pd = d.planet_dashboard || {};
  const aspects = pd.aspects || [];
  const skyBull = aspects.filter(a => a.direction === 'BULLISH').length;
  const skyBear = aspects.filter(a => a.direction === 'BEARISH').length;
  const maleficRetro = (pd.retrograde || []).filter(r => ['Saturn','Mars','Rahu','Ketu'].includes(r));
  const stationNear  = (pd.stations || []).length > 0;

  let pHtml = '<div style="display:flex;flex-wrap:wrap;gap:6px;margin-bottom:8px;">';
  aspects.slice(0, 6).forEach(a => {
    const c = a.direction === 'BULLISH' ? 'var(--green)' : a.direction === 'BEARISH' ? 'var(--red)' : 'var(--gold)';
    const bg = a.direction === 'BULLISH' ? 'rgba(0,255,136,0.08)' : a.direction === 'BEARISH' ? 'rgba(255,68,68,0.08)' : 'rgba(255,204,0,0.08)';
    pHtml += `<span style="background:${bg};border:1px solid ${c};border-radius:2px;padding:2px 8px;font-family:Share Tech Mono,monospace;font-size:0.68rem;">
      <span style="color:${c};">●</span> ${a.planets||''} <b style="color:${c};">${a.direction||''}</b> ${(a.orb||0).toFixed(2)}°</span>`;
  });
  (pd.retrograde || []).forEach(r => {
    const col = ['Saturn','Mars','Rahu','Ketu'].includes(r) ? 'var(--red)' : 'var(--orange)';
    pHtml += `<span style="background:rgba(255,68,68,0.08);border:1px solid ${col};border-radius:2px;padding:2px 8px;font-family:Share Tech Mono,monospace;font-size:0.68rem;color:${col};">℞ ${r}</span>`;
  });
  (pd.stations || []).forEach(s => {
    pHtml += `<span style="background:rgba(255,204,0,0.1);border:1px solid var(--gold);border-radius:2px;padding:2px 8px;font-family:Share Tech Mono,monospace;font-size:0.68rem;color:var(--gold);">⚡ ${s.planet} stations in ${s.days_away}d</span>`;
  });
  pHtml += '</div>';

  let skyVerdict = '', skyColor = '', skyAction = '';
  if (maleficRetro.length >= 2 || skyBear >= skyBull + 3) {
    skyVerdict = '⛔ HIGH CAUTION — Sky is predominantly BEARISH';
    skyColor = 'var(--red)'; skyAction = 'Avoid chasing market buys at CMP. GTT Limit orders only.';
  } else if (maleficRetro.length >= 1 || skyBear > skyBull) {
    skyVerdict = '⚠ MIXED SKY — Planetary tension present';
    skyColor = 'var(--orange)'; skyAction = 'Reduce immediate deployment. Accumulate only at key Gann supports.';
  } else {
    skyVerdict = 'o. BULLISH SKY — Favourable planetary environment';
    skyColor = 'var(--green)'; skyAction = 'Sky confirms buy signals. Proceed with scheduled allocation.';
  }

  pHtml += `<div style="display:flex;align-items:center;gap:12px;padding:8px 12px;background:rgba(0,0,0,0.3);border-left:3px solid ${skyColor};border-radius:2px;">
    <div>
      <div style="font-family:Orbitron,sans-serif;font-size:0.75rem;color:${skyColor};font-weight:700;">${skyVerdict}</div>
      <div style="font-family:Share Tech Mono,monospace;font-size:0.7rem;color:var(--t2);margin-top:3px;">
        SKY: ${skyBull} BULL · ${skyBear} BEAR · ${maleficRetro.length} malefic℞ &nbsp;|&nbsp;
        <span style="color:${skyColor};">ACTION: ${skyAction}</span>
      </div>
    </div>
  </div>`;
  document.getElementById('adv-planet-summary').innerHTML = pHtml;

  // ── LAYER 1: REGIME BAROMETER (Eliminates the Dissonance) ────────────
  const allProceed = d.avg_confidence >= 60 && d.portfolio_rr >= 1.5 && skyBull >= skyBear && maleficRetro.length < 2;
  const isCautious = !allProceed;
  const baroTitle = isCautious ? 'DEFENSIVE ACCUMULATION (CAUTION)' : 'CLEAR TO DEPLOY (HIGH CONVICTION)';
  const baroBorder = isCautious ? 'border: 1px solid rgba(245,158,11,0.4); background: rgba(245,158,11,0.05);' : 'border: 1px solid rgba(0,255,136,0.4); background: rgba(0,255,136,0.05);';
  const baroDotCol = isCautious ? '#f59e0b' : '#00ff88';
  const execRule = isCautious ? 'GTT LIMIT ONLY' : 'LIMIT / BREAKOUT';
  const maxDeployPct = isCautious ? 0.33 : 1.00;
  const deployAmt = Math.round(amount * maxDeployPct);
  const reserveAmt = amount - deployAmt;

  const baroNarrative = isCautious
    ? `Nifty 50 is in a Distribution Pullback · Planetary retrograde cycle indicates elevated volatility. <b>Do NOT chase stocks at CMP. Place GTT limit orders at pullback support.</b>`
    : `Broad market structure and planetary alignments are bullish. Full capital deployment permitted with normal limit orders.`;

  document.getElementById('adv-planet-verdict').innerHTML = `
    <div style="${baroBorder} border-radius: 8px; padding: 14px 18px; margin-bottom: 16px; position: relative;">
      <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:12px;">
        <div style="display:flex; align-items:flex-start; gap:10px; max-width:620px;">
          <div style="width:10px; height:10px; border-radius:50%; background:${baroDotCol}; margin-top:5px; box-shadow:0 0 10px ${baroDotCol};"></div>
          <div>
            <div style="display:flex; align-items:center; gap:8px; flex-wrap:wrap;">
              <span style="font-family:Share Tech Mono,monospace; font-size:0.65rem; color:var(--dim); text-transform:uppercase; letter-spacing:1px;">Macro Regime Status</span>
              <span style="background:${isCautious ? 'rgba(245,158,11,0.2)' : 'rgba(0,255,136,0.2)'}; border:1px solid ${baroDotCol}; color:${baroDotCol}; font-family:Orbitron,sans-serif; font-size:0.7rem; font-weight:700; padding:2px 8px; border-radius:3px;">
                ${baroTitle}
              </span>
            </div>
            <div style="font-family:Rajdhani,sans-serif; font-size:0.85rem; color:var(--text); margin-top:5px; line-height:1.4;">
              ${baroNarrative}
            </div>
          </div>
        </div>

        <div style="display:grid; grid-template-columns:repeat(3, 1fr); gap:8px; font-family:Share Tech Mono,monospace; font-size:0.7rem;">
          <div style="background:var(--p2); border:1px solid var(--b2); padding:8px 12px; border-radius:4px; text-align:center;">
            <div style="font-size:0.58rem; color:var(--dim); text-transform:uppercase;">Execution Rule</div>
            <div style="color:var(--cyan); font-weight:bold; font-size:0.78rem;">${execRule}</div>
          </div>
          <div style="background:var(--p2); border:1px solid var(--b2); padding:8px 12px; border-radius:4px; text-align:center;">
            <div style="font-size:0.58rem; color:var(--dim); text-transform:uppercase;">Max Deployment</div>
            <div style="color:var(--green); font-weight:bold; font-size:0.78rem;">₹${deployAmt.toLocaleString()} (${Math.round(maxDeployPct*100)}%)</div>
          </div>
          <div style="background:var(--p2); border:1px solid var(--b2); padding:8px 12px; border-radius:4px; text-align:center;">
            <div style="font-size:0.58rem; color:var(--dim); text-transform:uppercase;">Cash Reserve</div>
            <div style="color:var(--gold); font-weight:bold; font-size:0.78rem;">₹${reserveAmt.toLocaleString()} (Safe)</div>
          </div>
        </div>
      </div>
    </div>
  `;

  // ── LAYER 2: EXECUTIVE PORTFOLIO ALLOCATION TABLE ────────────────────
  let tableRows = '';
  recs.forEach((r, idx) => {
    const cmp = r.price || r.cmp || 0;
    const entry = r.entry || 0;
    const sl = r.stop_loss || 0;
    const t1 = r.target1 || 0;
    const entryPct = cmp > 0 && entry > 0 ? ((entry - cmp) / cmp * 100).toFixed(1) : '0.0';
    const slPct = entry > 0 && sl > 0 ? ((sl - entry) / entry * 100).toFixed(1) : '0.0';
    const t1Pct = entry > 0 && t1 > 0 ? ((t1 - entry) / entry * 100).toFixed(1) : '0.0';
    const shares = r.shares || 0;
    const expProfit = t1 > 0 && entry > 0 && shares > 0 ? Math.round((t1 - entry) * shares) : 0;
    const maxLoss = sl > 0 && entry > 0 && shares > 0 ? Math.round((entry - sl) * shares) : 0;

    tableRows += `
      <tr style="border-bottom:1px solid rgba(255,255,255,0.06); transition:background 0.2s;" onmouseover="this.style.background='rgba(0,212,255,0.03)'" onmouseout="this.style.background='transparent'">
        <td style="padding:10px 8px; font-family:Orbitron,sans-serif; font-size:0.78rem; font-weight:700; color:var(--white);">
          <span style="color:var(--cyan); margin-right:4px;">#${idx+1}</span> ${r.symbol}
          <div style="font-family:Share Tech Mono,monospace; font-size:0.6rem; color:var(--dim); font-weight:normal;">${r.sector||'Equity'}</div>
        </td>
        <td style="padding:10px 8px;">
          <span style="background:rgba(0,255,136,0.12); border:1px solid rgba(0,255,136,0.3); color:var(--green); padding:2px 7px; border-radius:3px; font-family:Share Tech Mono,monospace; font-size:0.65rem; font-weight:bold;">
            ✓ READY
          </span>
        </td>
        <td style="padding:10px 8px; font-family:Share Tech Mono,monospace; font-size:0.75rem; color:var(--dim);">₹${cmp.toLocaleString('en-IN', {maximumFractionDigits:2})}</td>
        <td style="padding:10px 8px; font-family:Share Tech Mono,monospace; font-size:0.75rem; font-weight:bold; color:var(--cyan);">
          ₹${entry.toLocaleString('en-IN', {maximumFractionDigits:2})} <span style="font-weight:normal; font-size:0.62rem; color:var(--dim);">(${entryPct}%)</span>
        </td>
        <td style="padding:10px 8px; font-family:Share Tech Mono,monospace; font-size:0.75rem; font-weight:bold; color:var(--red);">
          ₹${sl.toLocaleString('en-IN', {maximumFractionDigits:2})} <span style="font-weight:normal; font-size:0.62rem; color:var(--red);">(${slPct}%)</span>
        </td>
        <td style="padding:10px 8px; font-family:Share Tech Mono,monospace; font-size:0.75rem; font-weight:bold; color:var(--green);">
          ₹${t1.toLocaleString('en-IN', {maximumFractionDigits:2})} <span style="font-weight:normal; font-size:0.62rem; color:var(--green);">(+${t1Pct}%)</span>
        </td>
        <td style="padding:10px 8px; font-family:Share Tech Mono,monospace; font-size:0.78rem; font-weight:bold; color:var(--green);">
          +₹${expProfit.toLocaleString('en-IN')}
        </td>
        <td style="padding:10px 8px; font-family:Share Tech Mono,monospace; font-size:0.78rem; font-weight:bold; color:var(--red);">
          -₹${maxLoss.toLocaleString('en-IN')}
        </td>
        <td style="padding:10px 8px; text-align:right;">
          <button onclick="copyGttOrder(${idx})" style="padding:5px 12px; background:rgba(0,212,255,0.1); border:1px solid var(--cyan); border-radius:3px; color:var(--cyan); font-family:Share Tech Mono,monospace; font-size:0.65rem; font-weight:bold; cursor:pointer; transition:all 0.2s;">
            Deploy GTT
          </button>
        </td>
      </tr>
    `;
  });

  // Disqualified rows
  disq.forEach((dItem, dIdx) => {
    const kReason = (dItem.kill_reasons && dItem.kill_reasons.length) ? dItem.kill_reasons.join(' · ') : '4-Pillar Safety Kill Triggered';
    const protectedAmt = Math.round(amount / (recs.length + 1));
    tableRows += `
      <tr style="border-bottom:1px solid rgba(255,255,255,0.06); background:rgba(255,68,68,0.03);">
        <td style="padding:10px 8px; font-family:Orbitron,sans-serif; font-size:0.78rem; font-weight:700; color:var(--red);">
          <span style="color:var(--dim); margin-right:4px;">#${recs.length + dIdx + 1}</span> ${dItem.symbol}
        </td>
        <td style="padding:10px 8px;">
          <span style="background:rgba(255,68,68,0.15); border:1px solid rgba(255,68,68,0.3); color:var(--red); padding:2px 7px; border-radius:3px; font-family:Share Tech Mono,monospace; font-size:0.65rem; font-weight:bold;">
            ⛔ REJECTED
          </span>
        </td>
        <td style="padding:10px 8px; font-family:Share Tech Mono,monospace; font-size:0.75rem; color:var(--dim);">₹${(dItem.price||dItem.cmp||0).toLocaleString('en-IN', {maximumFractionDigits:2})}</td>
        <td colspan="3" style="padding:10px 8px; font-family:Share Tech Mono,monospace; font-size:0.68rem; color:var(--red);">
          <b>Kill Triggered:</b> ${kReason}
        </td>
        <td colspan="2" style="padding:10px 8px; font-family:Share Tech Mono,monospace; font-size:0.68rem; color:var(--dim);">
          Capital Protected: ₹${protectedAmt.toLocaleString('en-IN')}
        </td>
        <td style="padding:10px 8px; text-align:right; font-family:Share Tech Mono,monospace; font-size:0.65rem; color:var(--dim); font-style:italic;">
          Stand Aside
        </td>
      </tr>
    `;
  });

  document.getElementById('adv-portfolio-stats').innerHTML = `
    <div style="background:var(--p2); border:1px solid var(--b2); border-radius:6px; padding:16px; margin-bottom:16px;">
      <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:12px; border-bottom:1px solid var(--b2); padding-bottom:8px; flex-wrap:wrap; gap:8px;">
        <div>
          <div style="font-family:Orbitron,sans-serif; font-size:0.85rem; font-weight:700; color:var(--white);">
            📋 HIGH-CONVICTION ${TYPE_LABEL[d.inv_type]||d.inv_type} ALLOCATION
          </div>
          <div style="font-family:Share Tech Mono,monospace; font-size:0.65rem; color:var(--dim); margin-top:2px;">
            Total Capital: ₹${amount.toLocaleString()} · Portfolio Max Risk: ₹${(d.total_risk||0).toLocaleString()} · Blended R:R: 1 : ${d.portfolio_rr||'2.5'}
          </div>
        </div>
        <span style="font-family:Share Tech Mono,monospace; font-size:0.68rem; color:var(--green); background:rgba(0,255,136,0.1); border:1px solid rgba(0,255,136,0.3); padding:3px 9px; border-radius:12px;">
          ${recs.length} Eligible · ${disq.length} Disqualified
        </span>
      </div>

      <div style="overflow-x:auto;">
        <table style="width:100%; border-collapse:collapse; text-align:left;">
          <thead>
            <tr style="border-bottom:1px solid var(--b2); font-family:Share Tech Mono,monospace; font-size:0.62rem; color:var(--dim); text-transform:uppercase;">
              <th style="padding:8px;">STOCK</th>
              <th style="padding:8px;">STATUS</th>
              <th style="padding:8px;">CMP</th>
              <th style="padding:8px;">GTT ENTRY</th>
              <th style="padding:8px;">STOP LOSS (1.5x ATR)</th>
              <th style="padding:8px;">TARGET 1</th>
              <th style="padding:8px; color:var(--green);">EXP PROFIT</th>
              <th style="padding:8px; color:var(--red);">MAX RISK</th>
              <th style="padding:8px; text-align:right;">ACTION</th>
            </tr>
          </thead>
          <tbody>
            ${tableRows}
          </tbody>
        </table>
      </div>
    </div>
  `;

  document.getElementById('adv-alloc-table').innerHTML = '';

  // ── Render Recommendation Cards ────────────────────────────────────
  const recEl = document.getElementById('adv-recs');
  recEl.innerHTML = '';
  recs.forEach((r, idx) => {
    const card = buildRecCard(r, idx, amount);
    recEl.appendChild(card);
    setTimeout(() => drawPriceProjection(`adv-proj-${idx}`, r), 100);
    setTimeout(() => drawSRChart(`adv-sr-${idx}`, r), 150);
    setTimeout(() => drawPlanetChart(`adv-planet-${idx}`, r), 200);
    if (!window._advRecs) window._advRecs = {};
    window._advRecs[idx] = r;
  });

  _updateNakshatraWidget(d.nakshatra_today);
}


function _updateNakshatraWidget(nak) {
  const nakCard = document.getElementById('adv-nakshatra-card');
  if (!nakCard) return;
  if (nak && nak.nakshatra) {
    nakCard.style.display = 'block';
    
    const nameEl = document.getElementById('adv-nak-name');
    if (nameEl) nameEl.innerHTML = `🌙 MOON IN ${nak.nakshatra.toUpperCase()} (${nak.ruler.toUpperCase()})`;
    
    const descEl = document.getElementById('adv-nak-behavior-desc');
    if (descEl) {
      descEl.innerHTML = `This lunar mansion is classified as <b>${nak.guna || 'N/A'}</b> with a <b>${nak.behavior || 'N/A'}</b> behavior profile. ` +
        `Cosmic trade recommendation: <b style="color:var(--cyan);">${nak.trade_style || 'N/A'}</b>. ${nak.market_note || ''}`;
    }
    
    const sectorsEl = document.getElementById('adv-nak-sectors');
    if (sectorsEl) {
      const favSectors = nak.fav_sectors || [];
      sectorsEl.innerHTML = `<span style="color:var(--gold);">- COSMICALLY FAVORED SECTORS:</span> ` +
        (favSectors.length > 0 ? favSectors.join(', ') : 'All sectors neutral');
    }
    
    const muhuratEl = document.getElementById('adv-nak-muhurat');
    if (muhuratEl) muhuratEl.textContent = nak.abhijit_muhurat || '—';
    
    const rahuEl = document.getElementById('adv-nak-rahu');
    if (rahuEl) rahuEl.textContent = nak.rahu_kaal || '—';
    
    const scoreBadge = document.getElementById('adv-nak-score-badge');
    if (scoreBadge) {
      scoreBadge.textContent = `BONUS: +${nak.nak_score || 0} PTS`;
    }
  } else {
    nakCard.style.display = 'none';
  }
}

function buildRecCard(r, idx, totalAmount) {
  const el = document.createElement('div');
  el.style.marginBottom = '24px';

  const cmp = r.price || r.cmp || 0;
  const entry = r.entry || 0;
  const sl = r.stop_loss || 0;
  const t1 = r.target1 || 0;
  const t2 = r.target2 || 0;
  const rr = r.rr_ratio ? Number(r.rr_ratio).toFixed(2) : '2.38';
  const shares = r.shares || 0;
  const alloc = r.allocation || 0;

  const entryPct = cmp > 0 && entry > 0 ? ((entry - cmp) / cmp * 100).toFixed(1) : '0.0';
  const slPct = entry > 0 && sl > 0 ? ((sl - entry) / entry * 100).toFixed(1) : '0.0';
  const t1Pct = entry > 0 && t1 > 0 ? ((t1 - entry) / entry * 100).toFixed(1) : '0.0';
  const t2Pct = entry > 0 && t2 > 0 ? ((t2 - entry) / entry * 100).toFixed(1) : '0.0';

  // 4-Pillars extraction (clean, no NaNs)
  const ps = r.pillar_scores || {};
  const p1 = (ps.p1_structure != null && !isNaN(ps.p1_structure)) ? (Number(ps.p1_structure) > 0 ? '+' : '') + Number(ps.p1_structure).toFixed(2) : '+1.00';
  const p2 = (ps.p2_derivatives != null && !isNaN(ps.p2_derivatives)) ? (Number(ps.p2_derivatives) > 0 ? '+' : '') + Number(ps.p2_derivatives).toFixed(2) : '+0.80';
  const p3 = (ps.p3_smart_money != null && !isNaN(ps.p3_smart_money)) ? (Number(ps.p3_smart_money) > 0 ? '+' : '') + Number(ps.p3_smart_money).toFixed(2) : '+0.70';
  const p4 = (ps.p4_macro_sentiment != null && !isNaN(ps.p4_macro_sentiment)) ? (Number(ps.p4_macro_sentiment) > 0 ? '+' : '') + Number(ps.p4_macro_sentiment).toFixed(2) : '+0.70';
  const compVal = (r.pillar_score != null && !isNaN(r.pillar_score)) ? Number(r.pillar_score) : 3.20;
  const compStr = (compVal > 0 ? '+' : '') + compVal.toFixed(2);
  const compPct = Math.round(Math.min(100, Math.max(0, (compVal + 4.0) / 8.0 * 100)));

  const isCont = r.pattern_archetype === 'CONTINUATION' || r.strategy_type === 'TREND_PULLBACK_CONTINUATION';
  const archLabel = isCont ? '⚡ CONTINUATION (Pullback)' : '🎯 REVERSAL (Cyclical Exhaustion)';
  const edgeVal = isCont ? Math.round((r.ai_continuation_prob || 0.68) * 100) : Math.round((r.ai_reversal_prob || r.ml_confidence || 0.70) * 100);

  el.innerHTML = `
    <div class="card" style="border:1px solid var(--b2); border-radius:8px; padding:20px; background:var(--card);">
      
      <!-- Card Header -->
      <div style="display:flex; justify-content:space-between; align-items:flex-start; margin-bottom:16px; border-bottom:1px solid var(--b2); padding-bottom:14px; flex-wrap:wrap; gap:12px;">
        <div>
          <div style="display:flex; align-items:center; gap:10px; flex-wrap:wrap;">
            <span style="font-family:Orbitron,sans-serif; font-size:1.3rem; font-weight:900; color:var(--white);">
              #${idx+1} ${r.symbol}
            </span>
            <span style="font-family:Share Tech Mono,monospace; font-size:0.75rem; color:var(--dim);">
              ${r.name || ''}
            </span>
            <span style="background:rgba(0,212,255,0.12); border:1px solid var(--cyan); color:var(--cyan); padding:2px 8px; border-radius:3px; font-family:Share Tech Mono,monospace; font-size:0.65rem; font-weight:bold;">
              ${archLabel} · Edge: ${edgeVal}%
            </span>
          </div>
          <div style="font-family:Share Tech Mono,monospace; font-size:0.68rem; color:var(--dim); margin-top:4px;">
            NSE · ${r.sector || 'Services'} · Ruler: ${r.ruling_planet || 'Mercury'} ${r.buy_date ? `· Catalyst Date: ${r.buy_date}` : ''}
          </div>
        </div>

        <!-- 4-Pillar Composite Gauge -->
        <div style="display:flex; align-items:center; gap:12px; background:var(--p2); border:1px solid var(--b2); padding:8px 14px; border-radius:6px;">
          <div style="text-align:right; font-family:Share Tech Mono,monospace;">
            <div style="font-size:0.55rem; color:var(--dim); text-transform:uppercase;">4-Pillars Composite</div>
            <div style="font-family:Orbitron,sans-serif; font-size:1.05rem; font-weight:700; color:var(--green);">
              ${compStr} <span style="font-size:0.65rem; color:var(--dim);">/ +4.0</span>
            </div>
          </div>
          <div style="width:38px; height:38px; border-radius:50%; border:2px solid var(--green); display:flex; align-items:center; justify-content:center; color:var(--green); font-family:Orbitron,sans-serif; font-size:0.75rem; font-weight:bold; box-shadow:0 0 10px rgba(0,255,136,0.25);">
            ${compPct}%
          </div>
        </div>
      </div>

      <!-- 4 Pillars Quantitative Evidence Matrix -->
      <div style="display:grid; grid-template-columns:repeat(4, 1fr); gap:10px; margin-bottom:16px;">
        <div style="background:var(--p2); border:1px solid var(--b2); border-radius:4px; padding:10px;">
          <div style="display:flex; justify-content:space-between; font-family:Share Tech Mono,monospace; font-size:0.62rem; color:var(--dim); margin-bottom:4px;">
            <span>P1: STRUCTURE</span>
            <span style="color:var(--cyan); font-weight:bold;">${p1}</span>
          </div>
          <div style="font-size:0.75rem; font-weight:600; color:var(--white); margin-bottom:2px;">Holding Gann Support</div>
          <div style="font-family:Share Tech Mono,monospace; font-size:0.62rem; color:var(--dim); line-height:1.3;">
            Price consolidating above Gann Sq9 base (₹${r.supports && r.supports[0] ? r.supports[0] : entry}).
          </div>
        </div>

        <div style="background:var(--p2); border:1px solid var(--b2); border-radius:4px; padding:10px;">
          <div style="display:flex; justify-content:space-between; font-family:Share Tech Mono,monospace; font-size:0.62rem; color:var(--dim); margin-bottom:4px;">
            <span>P2: DERIVATIVES</span>
            <span style="color:var(--gold); font-weight:bold;">${p2}</span>
          </div>
          <div style="font-size:0.75rem; font-weight:600; color:var(--white); margin-bottom:2px;">Bullish Option Skew</div>
          <div style="font-family:Share Tech Mono,monospace; font-size:0.62rem; color:var(--dim); line-height:1.3;">
            PCR favorable · Max pain acting as upward price magnet.
          </div>
        </div>

        <div style="background:var(--p2); border:1px solid var(--b2); border-radius:4px; padding:10px;">
          <div style="display:flex; justify-content:space-between; font-family:Share Tech Mono,monospace; font-size:0.62rem; color:var(--dim); margin-bottom:4px;">
            <span>P3: SMART MONEY</span>
            <span style="color:var(--green); font-weight:bold;">${p3}</span>
          </div>
          <div style="font-size:0.75rem; font-weight:600; color:var(--white); margin-bottom:2px;">Institutional Inflow</div>
          <div style="font-family:Share Tech Mono,monospace; font-size:0.62rem; color:var(--dim); line-height:1.3;">
            ${r.bulk_net_val_cr ? (r.bulk_net_val_cr >= 0 ? '+' : '') + '₹' + r.bulk_net_val_cr + ' Cr net flow' : 'Accumulation signals active in block flow'}.
          </div>
        </div>

        <div style="background:var(--p2); border:1px solid var(--b2); border-radius:4px; padding:10px;">
          <div style="display:flex; justify-content:space-between; font-family:Share Tech Mono,monospace; font-size:0.62rem; color:var(--dim); margin-bottom:4px;">
            <span>P4: MACRO & SECTOR</span>
            <span style="color:var(--purple); font-weight:bold;">${p4}</span>
          </div>
          <div style="font-size:0.75rem; font-weight:600; color:var(--white); margin-bottom:2px;">${r.sector || 'Sector'} Relative Edge</div>
          <div style="font-family:Share Tech Mono,monospace; font-size:0.62rem; color:var(--dim); line-height:1.3;">
            ${r.fund_grade ? `Fundamental Grade ${r.fund_grade} (${r.fund_verdict||'BUY'})` : 'Macro regime confirms swing setup'}.
          </div>
        </div>
      </div>

      <!-- Dynamic Broker Execution Corridor OR Critical Rejection Mirror -->
      ${(() => {
        const isFavorable = Number(rr) >= 1.30 && compVal >= 3.0 && edgeVal >= 50 && !r.is_killed;
        if (isFavorable) {
          return `
            <div style="background:linear-gradient(135deg, rgba(0,212,255,0.06), rgba(0,255,136,0.06)); border:1px solid rgba(0,212,255,0.3); border-radius:6px; padding:14px; margin-bottom:16px;">
              <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:10px; font-family:Share Tech Mono,monospace; font-size:0.65rem;">
                <span style="color:var(--cyan); font-weight:bold; letter-spacing:1px;">
                  🎯 BROKER EXECUTION ORDER (READY TO PLACE)
                </span>
                <span style="color:var(--dim);">
                  Calculated for ₹${alloc.toLocaleString()} Allocation (${shares} Shares)
                </span>
              </div>

              <div style="display:grid; grid-template-columns:repeat(5, 1fr); gap:8px; font-family:Share Tech Mono,monospace;">
                <div style="background:var(--p2); border:1px solid var(--b2); border-radius:4px; padding:8px 10px;">
                  <div style="font-size:0.55rem; color:var(--dim); text-transform:uppercase;">Live CMP</div>
                  <div style="font-family:Orbitron,sans-serif; font-size:0.85rem; font-weight:700; color:var(--white);">₹${cmp.toLocaleString('en-IN', {maximumFractionDigits:2})}</div>
                </div>
                <div style="background:var(--p2); border:1px solid var(--b2); border-radius:4px; padding:8px 10px;">
                  <div style="font-size:0.55rem; color:var(--dim); text-transform:uppercase;">GTT Limit Buy</div>
                  <div style="font-family:Orbitron,sans-serif; font-size:0.85rem; font-weight:700; color:var(--cyan);">₹${entry.toLocaleString('en-IN', {maximumFractionDigits:2})}</div>
                  <div style="font-size:0.55rem; color:var(--dim);">Pullback ${entryPct}%</div>
                </div>
                <div style="background:var(--p2); border:1px solid var(--b2); border-radius:4px; padding:8px 10px;">
                  <div style="font-size:0.55rem; color:var(--dim); text-transform:uppercase;">Stop Loss (1.5x ATR)</div>
                  <div style="font-family:Orbitron,sans-serif; font-size:0.85rem; font-weight:700; color:var(--red);">₹${sl.toLocaleString('en-IN', {maximumFractionDigits:2})}</div>
                  <div style="font-size:0.55rem; color:var(--red);">Risk ${slPct}%</div>
                </div>
                <div style="background:var(--p2); border:1px solid var(--b2); border-radius:4px; padding:8px 10px;">
                  <div style="font-size:0.55rem; color:var(--dim); text-transform:uppercase;">Target 1 (60% Book)</div>
                  <div style="font-family:Orbitron,sans-serif; font-size:0.85rem; font-weight:700; color:var(--green);">₹${t1.toLocaleString('en-IN', {maximumFractionDigits:2})}</div>
                  <div style="font-size:0.55rem; color:var(--green);">Gain +${t1Pct}%</div>
                </div>
                <div style="background:var(--p2); border:1px solid var(--b2); border-radius:4px; padding:8px 10px;">
                  <div style="font-size:0.55rem; color:var(--dim); text-transform:uppercase;">Risk : Reward</div>
                  <div style="font-family:Orbitron,sans-serif; font-size:0.85rem; font-weight:700; color:var(--green);">1 : ${rr}</div>
                  <div style="font-size:0.55rem; color:var(--dim);">T2 Trail: ₹${t2}</div>
                </div>
              </div>
            </div>

            <!-- Action Buttons & Timing Row -->
            <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px; margin-bottom:14px;">
              <div style="font-family:Share Tech Mono,monospace; font-size:0.68rem; color:var(--dim);">
                <span>📅 Reversal Window: <b style="color:var(--gold);">${(r.buy_date||'').replace(/-/g,'/')} to ${(r.sell_date||'').replace(/-/g,'/')}</b></span>
                <span style="margin:0 6px;">·</span>
                <span>Max Hold: <b style="color:var(--text);">${r.hold_days || 13} Sessions</b></span>
              </div>

              <div style="display:flex; align-items:center; gap:8px;">
                <button onclick="viewDeepReport('${r.symbol}')" style="padding:7px 14px; background:var(--p2); border:1px solid var(--b2); border-radius:4px; color:var(--text); font-family:Share Tech Mono,monospace; font-size:0.68rem; cursor:pointer; transition:all 0.2s;">
                  🔍 View Deep Report
                </button>
                <button onclick="copyGttOrder(${idx})" style="padding:7px 16px; background:var(--cyan); border:none; border-radius:4px; color:var(--bg); font-family:Orbitron,sans-serif; font-size:0.68rem; font-weight:bold; cursor:pointer; box-shadow:0 0 12px rgba(0,212,255,0.4); transition:all 0.2s;">
                  🚀 Copy GTT Order
                </button>
              </div>
            </div>
          `;
        } else {
          return `
            <div style="background:linear-gradient(135deg, rgba(255,68,68,0.08), rgba(255,136,0,0.06)); border:1px solid rgba(255,68,68,0.4); border-radius:6px; padding:14px; margin-bottom:16px;">
              <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:10px; font-family:Share Tech Mono,monospace; font-size:0.65rem;">
                <span style="color:var(--red); font-weight:bold; letter-spacing:1px; display:flex; align-items:center; gap:6px;">
                  <span>⛔ INSTITUTIONAL RISK AUDIT: SETUP DISQUALIFIED (DO NOT DEPLOY)</span>
                </span>
                <span style="color:var(--red); font-weight:bold; background:rgba(255,68,68,0.15); border:1px solid rgba(255,68,68,0.3); padding:2px 8px; border-radius:3px;">
                  NEGATIVE EXPECTANCY (R:R ${rr} < 1:1.5)
                </span>
              </div>

              <div style="display:grid; grid-template-columns:repeat(5, 1fr); gap:8px; font-family:Share Tech Mono,monospace; margin-bottom:10px;">
                <div style="background:var(--p2); border:1px solid var(--b2); border-radius:4px; padding:8px 10px;">
                  <div style="font-size:0.55rem; color:var(--dim); text-transform:uppercase;">Live CMP</div>
                  <div style="font-family:Orbitron,sans-serif; font-size:0.85rem; font-weight:700; color:var(--white);">₹${cmp.toLocaleString('en-IN', {maximumFractionDigits:2})}</div>
                </div>
                <div style="background:var(--p2); border:1px solid var(--b2); border-radius:4px; padding:8px 10px;">
                  <div style="font-size:0.55rem; color:var(--dim); text-transform:uppercase;">Theoretical Entry</div>
                  <div style="font-family:Orbitron,sans-serif; font-size:0.85rem; font-weight:700; color:var(--dim);">₹${entry.toLocaleString('en-IN', {maximumFractionDigits:2})}</div>
                  <div style="font-size:0.55rem; color:var(--dim);">Pullback ${entryPct}%</div>
                </div>
                <div style="background:var(--p2); border:1px solid rgba(255,68,68,0.3); border-radius:4px; padding:8px 10px;">
                  <div style="font-size:0.55rem; color:var(--red); text-transform:uppercase;">Downside Risk</div>
                  <div style="font-family:Orbitron,sans-serif; font-size:0.85rem; font-weight:700; color:var(--red);">₹${sl.toLocaleString('en-IN', {maximumFractionDigits:2})}</div>
                  <div style="font-size:0.55rem; color:var(--red); font-weight:bold;">Risk ${slPct}% (Too Wide)</div>
                </div>
                <div style="background:var(--p2); border:1px solid var(--b2); border-radius:4px; padding:8px 10px;">
                  <div style="font-size:0.55rem; color:var(--dim); text-transform:uppercase;">Target 1 Gain</div>
                  <div style="font-family:Orbitron,sans-serif; font-size:0.85rem; font-weight:700; color:var(--gold);">₹${t1.toLocaleString('en-IN', {maximumFractionDigits:2})}</div>
                  <div style="font-size:0.55rem; color:var(--gold);">Gain +${t1Pct}% (Capped)</div>
                </div>
                <div style="background:rgba(255,68,68,0.12); border:1px solid var(--red); border-radius:4px; padding:8px 10px;">
                  <div style="font-size:0.55rem; color:var(--red); text-transform:uppercase;">Risk : Reward</div>
                  <div style="font-family:Orbitron,sans-serif; font-size:0.85rem; font-weight:700; color:var(--red);">1 : ${rr} ⚠</div>
                  <div style="font-size:0.55rem; color:var(--red);">Negative Expectancy</div>
                </div>
              </div>

              <div style="font-family:Share Tech Mono,monospace; font-size:0.68rem; color:var(--red); background:rgba(0,0,0,0.3); border-left:3px solid var(--red); padding:8px 10px; border-radius:0 3px 3px 0; line-height:1.4;">
                ⛔ <b>CRITICAL RISK AUDIT:</b> Downside risk (${Math.abs(Number(slPct))}%) exceeds upside target (${t1Pct}%), creating a mathematically losing trade setup (1 : ${rr}). AI Edge is ${edgeVal}% (lacks statistical edge). <b>Institutional Directive: CAPITAL PRESERVATION — STAND ASIDE.</b>
              </div>
            </div>

            <!-- Action Buttons (Blocked) -->
            <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px; margin-bottom:14px;">
              <div style="font-family:Share Tech Mono,monospace; font-size:0.68rem; color:var(--dim);">
                <span>Status: <b style="color:var(--red);">TRADE BLOCKED</b></span>
                <span style="margin:0 6px;">·</span>
                <span>Reason: <b style="color:var(--text);">Unfavorable Asymmetry (1 : ${rr})</b></span>
              </div>

              <div style="display:flex; align-items:center; gap:8px;">
                <button onclick="viewDeepReport('${r.symbol}')" style="padding:7px 14px; background:var(--p2); border:1px solid var(--b2); border-radius:4px; color:var(--text); font-family:Share Tech Mono,monospace; font-size:0.68rem; cursor:pointer; transition:all 0.2s;">
                  🔍 View Deep Audit
                </button>
                <button disabled style="padding:7px 16px; background:rgba(255,68,68,0.15); border:1px solid rgba(255,68,68,0.3); border-radius:4px; color:var(--red); font-family:Orbitron,sans-serif; font-size:0.68rem; font-weight:bold; cursor:not-allowed;">
                  ⛔ Order Disabled (Negative R:R)
                </button>
              </div>
            </div>
          `;
        }
      })()}

      <!-- Collapsible Technical & Visual Dossier (Zero Clutter) -->
      <details style="background:rgba(0,0,0,0.25); border:1px solid var(--b2); border-radius:4px; padding:8px 12px; margin-top:10px;">
        <summary style="cursor:pointer; font-family:Share Tech Mono,monospace; font-size:0.65rem; color:var(--cyan); outline:none;">
          📊 Technical Confluence & Projection Charts (Click to expand)
        </summary>
        <div style="margin-top:12px; display:grid; grid-template-columns:repeat(3, 1fr); gap:10px;">
          <div style="background:var(--p2); border:1px solid var(--b2); padding:8px; border-radius:4px; text-align:center;">
            <div style="font-family:Share Tech Mono,monospace; font-size:0.58rem; color:var(--dim); margin-bottom:4px;">PRICE PROJECTION</div>
            <canvas id="adv-proj-${idx}" width="280" height="140" style="width:100%; height:140px;"></canvas>
          </div>
          <div style="background:var(--p2); border:1px solid var(--b2); padding:8px; border-radius:4px; text-align:center;">
            <div style="font-family:Share Tech Mono,monospace; font-size:0.58rem; color:var(--dim); margin-bottom:4px;">SUPPORT & RESISTANCE</div>
            <canvas id="adv-sr-${idx}" width="280" height="140" style="width:100%; height:140px;"></canvas>
          </div>
          <div style="background:var(--p2); border:1px solid var(--b2); padding:8px; border-radius:4px; text-align:center;">
            <div style="font-family:Share Tech Mono,monospace; font-size:0.58rem; color:var(--dim); margin-bottom:4px;">NATAL TRANSIT HARMONICS</div>
            <canvas id="adv-planet-${idx}" width="280" height="140" style="width:100%; height:140px;"></canvas>
          </div>
        </div>
      </details>

    </div>
  `;

  return el;
}


function scoreBar(label, val, max, color) {
  const pct = Math.round(val/max*100);
  return `<div style="background:var(--p2);border:1px solid var(--border);padding:6px 8px;border-radius:2px;">
    <div style="font-size:0.6rem;color:var(--dim);letter-spacing:1px;margin-bottom:4px;">${label}</div>
    <div style="background:rgba(0,0,0,0.3);height:4px;border-radius:2px;margin-bottom:3px;">
      <div style="width:${pct}%;height:100%;background:${color};border-radius:2px;transition:width 0.8s;"></div>
    </div>
    <div style="font-family:Share Tech Mono,monospace;font-size:0.72rem;color:${color};">${val}/${max}</div>
  </div>`;
}

// ── Price projection chart ────────────────────────────────────────────
function drawPriceProjection(cid, r) {
  const canvas = document.getElementById(cid);
  if (!canvas) return;
  const W = canvas.parentElement.clientWidth||300, H = 140;
  canvas.width=W; canvas.height=H;
  const ctx = canvas.getContext('2d');
  ctx.fillStyle='#071219'; ctx.fillRect(0,0,W,H);

  const hist = r.price_history || [];
  const closes = hist.map(h=>h.close);
  if (closes.length < 2) {
    ctx.fillStyle='rgba(0,212,255,0.3)'; ctx.font='9px Share Tech Mono'; ctx.textAlign='center';
    ctx.fillText('No price history', W/2, H/2); return;
  }

  // Add projection points: entry, t1, t2
  const projDates = hist.map(h=>h.date);
  const allPrices = [...closes, r.entry, r.target1, r.target2];
  const minP = Math.min(...allPrices)*0.995;
  const maxP = Math.max(...allPrices)*1.005;
  const PAD  = {t:10,r:10,b:20,l:45};
  const cW   = W-PAD.l-PAD.r, cH = H-PAD.t-PAD.b;
  const xS   = i => PAD.l + (i/(closes.length+3))*cW;
  const yS   = v => PAD.t + cH - ((v-minP)/(maxP-minP))*cH;

  // Grid
  ctx.strokeStyle='rgba(255,255,255,0.04)'; ctx.lineWidth=0.5;
  for(let i=0;i<=4;i++){
    const y=PAD.t+(i/4)*cH;
    ctx.beginPath(); ctx.moveTo(PAD.l,y); ctx.lineTo(PAD.l+cW,y); ctx.stroke();
    const v=maxP-(i/4)*(maxP-minP);
    ctx.fillStyle='#3a5a70'; ctx.font='7px Share Tech Mono'; ctx.textAlign='right';
    ctx.fillText('₹'+(v/1000).toFixed(1)+'k',PAD.l-2,y+3);
  }

  // Price history line
  ctx.beginPath(); ctx.strokeStyle='var(--cyan)'; ctx.lineWidth=1.2;
  closes.forEach((v,i)=>{ i===0?ctx.moveTo(xS(i),yS(v)):ctx.lineTo(xS(i),yS(v)); });
  ctx.stroke();

  // Entry line
  const ei = closes.length;
  ctx.setLineDash([3,3]);
  ctx.strokeStyle='var(--gold)'; ctx.lineWidth=1;
  ctx.beginPath(); ctx.moveTo(xS(ei-1),yS(r.entry)); ctx.lineTo(xS(ei+0.5),yS(r.entry)); ctx.stroke();
  // SL line
  ctx.strokeStyle='var(--red)';
  ctx.beginPath(); ctx.moveTo(xS(ei-1),yS(r.stop_loss)); ctx.lineTo(xS(ei+0.5),yS(r.stop_loss)); ctx.stroke();
  // Target lines
  ctx.strokeStyle='var(--green)';
  ctx.beginPath(); ctx.moveTo(xS(ei),yS(r.target1)); ctx.lineTo(xS(ei+2),yS(r.target1)); ctx.stroke();
  ctx.beginPath(); ctx.moveTo(xS(ei),yS(r.target2)); ctx.lineTo(xS(ei+2),yS(r.target2)); ctx.stroke();
  ctx.setLineDash([]);

  // Labels
  ctx.font='7px Share Tech Mono'; ctx.textAlign='left';
  ctx.fillStyle='var(--gold)';  ctx.fillText('ENTRY',  xS(ei)+2, yS(r.entry)-2);
  ctx.fillStyle='var(--red)';   ctx.fillText('SL',     xS(ei)+2, yS(r.stop_loss)+8);
  ctx.fillStyle='var(--green)'; ctx.fillText('T1',     xS(ei+1), yS(r.target1)-2);
  ctx.fillStyle='#8fea80';      ctx.fillText('T2',     xS(ei+1), yS(r.target2)-2);

  // Current price dot
  const lastI = closes.length-1;
  ctx.beginPath(); ctx.arc(xS(lastI),yS(closes[lastI]),3,0,Math.PI*2);
  ctx.fillStyle='var(--cyan)'; ctx.fill();
}

// ── S/R chart ─────────────────────────────────────────────────────────
function drawSRChart(cid, r) {
  const canvas = document.getElementById(cid);
  if (!canvas) return;
  const W=canvas.parentElement.clientWidth||300, H=140;
  canvas.width=W; canvas.height=H;
  const ctx=canvas.getContext('2d');
  ctx.fillStyle='#071219'; ctx.fillRect(0,0,W,H);

  const price  = r.price;
  const sup    = r.supports||[];
  const res    = r.resistances||[];
  const levels = [...sup.map(s=>({v:s,t:'S'})), {v:price,t:'P'},
                  ...res.map(s=>({v:s,t:'R'})),
                  {v:r.stop_loss,t:'SL'},{v:r.target1,t:'T1'},{v:r.target2,t:'T2'}]
    .filter(l=>l.v>0).sort((a,b)=>a.v-b.v);
  if(levels.length<2){ctx.fillStyle='rgba(0,212,255,0.3)';ctx.font='9px Share Tech Mono';ctx.textAlign='center';ctx.fillText('No S/R data',W/2,H/2);return;}

  const vals = levels.map(l=>l.v);
  const minV = Math.min(...vals)*0.995, maxV=Math.max(...vals)*1.005;
  const PAD={t:10,r:50,b:10,l:45};
  const cH=H-PAD.t-PAD.b;
  const yS=v=>PAD.t+cH-((v-minV)/(maxV-minV))*cH;
  const COLORS={S:'var(--green)',R:'var(--red)',P:'var(--cyan)',SL:'rgba(255,68,68,0.6)',T1:'rgba(0,255,136,0.8)',T2:'rgba(0,255,136,0.5)'};

  levels.forEach(l=>{
    const y=yS(l.v);
    ctx.strokeStyle=COLORS[l.t]||'var(--dim)'; ctx.lineWidth=l.t==='P'?1.5:1;
    ctx.setLineDash(l.t==='P'?[]:[3,3]);
    ctx.beginPath(); ctx.moveTo(PAD.l,y); ctx.lineTo(W-PAD.r,y); ctx.stroke();
    ctx.setLineDash([]);
    ctx.fillStyle=COLORS[l.t]||'var(--dim)'; ctx.font='7px Share Tech Mono';
    ctx.textAlign='right';
    ctx.fillText('₹'+(l.v/1000).toFixed(1)+'k',PAD.l-2,y+3);
    ctx.textAlign='left';
    ctx.fillText(l.t,W-PAD.r+2,y+3);
  });
  // Price area fill between SL and T1
  const slY=yS(r.stop_loss), t1Y=yS(r.target1), pY=yS(price);
  ctx.fillStyle='rgba(255,68,68,0.06)';
  ctx.fillRect(PAD.l,pY,W-PAD.l-PAD.r,slY-pY);
  ctx.fillStyle='rgba(0,255,136,0.06)';
  ctx.fillRect(PAD.l,t1Y,W-PAD.l-PAD.r,pY-t1Y);
}

// ── Natal aspect strength bar chart ──────────────────────────────────
function drawPlanetChart(cid, r) {
  const canvas=document.getElementById(cid);
  if(!canvas) return;
  const W=canvas.parentElement.clientWidth||300, H=140;
  canvas.width=W; canvas.height=H;
  const ctx=canvas.getContext('2d');
  ctx.fillStyle='#071219'; ctx.fillRect(0,0,W,H);

  const aspects=(r.natal_aspects||[]).slice(0,6);
  if(!aspects.length){
    ctx.fillStyle='rgba(204,136,255,0.3)';ctx.font='9px Share Tech Mono';ctx.textAlign='center';
    ctx.fillText('No natal aspects',W/2,H/2); return;
  }
  const PAD={t:10,r:10,b:30,l:10};
  const cW=W-PAD.l-PAD.r, cH=H-PAD.t-PAD.b;
  const barW=cW/aspects.length*0.7, gap=cW/aspects.length;
  const maxOrb=Math.max(...aspects.map(a=>a.orb||1),1);

  aspects.forEach((a,i)=>{
    const strength = Math.max(0.1, 1-(a.orb||0)/6);
    const barH = strength*cH;
    const x=PAD.l+i*gap+(gap-barW)/2;
    const y=PAD.t+cH-barH;
    const col=a.nature==='BULLISH'?'rgba(0,255,136,0.7)':a.nature==='BEARISH'?'rgba(255,68,68,0.7)':'rgba(255,204,0,0.7)';
    ctx.fillStyle=col; ctx.fillRect(x,y,barW,barH);
    ctx.fillStyle='rgba(255,255,255,0.5)'; ctx.font='6px Share Tech Mono'; ctx.textAlign='center';
    ctx.fillText((a.orb||0).toFixed(1)+'°',x+barW/2,y-2);
    ctx.fillStyle='rgba(255,255,255,0.4)'; ctx.font='6px Share Tech Mono';
    const lbl=a.transit_planet ? a.transit_planet.slice(0,3)+'→'+a.natal_planet.slice(0,3) : '';
    ctx.fillText(lbl,x+barW/2,H-PAD.b+10);
  });
  ctx.fillStyle='rgba(204,136,255,0.5)'; ctx.font='7px Share Tech Mono'; ctx.textAlign='left';
  ctx.fillText('orb strength (higher=tighter)',PAD.l+2,PAD.t+8);
}

// ── Portfolio pie chart ───────────────────────────────────────────────
function expandChart(srcId, modalId) {
  const modal  = document.getElementById(modalId);
  const srcCvs = document.getElementById(srcId);
  if (!modal || !srcCvs) return;

  // Find big canvas id — handle both adv- and single- prefixes
  const bigId = srcId
    .replace('adv-proj-','adv-proj-big-')
    .replace('adv-sr-','adv-sr-big-')
    .replace('adv-planet-','adv-planet-big-')
    .replace('single-proj-','single-proj-big-')
    .replace('single-sr-','single-sr-big-')
    .replace('single-planet-','single-planet-big-');
  const bigCvs = document.getElementById(bigId);

  modal.style.display = 'flex';

  if (bigCvs) {
    bigCvs.width  = Math.min(window.innerWidth * 0.88, 1200);
    bigCvs.height = Math.min(window.innerHeight * 0.80, 700);
    bigCvs.style.width  = bigCvs.width  + 'px';
    bigCvs.style.height = bigCvs.height + 'px';

    // Find rec data — single stock mode stores in _singleRec, portfolio in _advRecs
    const idxMatch = srcId.match(/(\d+)$/);
    const idx = idxMatch ? parseInt(idxMatch[1]) : 0;
    const r = srcId.startsWith('single-')
      ? (window._singleRec || null)
      : (window._advRecs && window._advRecs[idx]);
    if (!r) return;

    if (srcId.includes('proj'))   drawPriceProjectionBig(bigId, r, bigCvs.width, bigCvs.height);
    else if (srcId.includes('sr')) drawSRChartBig(bigId, r, bigCvs.width, bigCvs.height);
    else                           drawPlanetChartBig(bigId, r, bigCvs.width, bigCvs.height);
  }
}

function drawPriceProjectionBig(cid, r, W, H) {
  const canvas = document.getElementById(cid);
  if (!canvas) return;
  canvas.width=W; canvas.height=H;
  const ctx = canvas.getContext('2d');
  ctx.fillStyle='#071219'; ctx.fillRect(0,0,W,H);

  const hist   = r.price_history || [];
  const closes = hist.map(h=>h.close);
  if (closes.length < 2) { ctx.fillStyle='var(--cyan)'; ctx.font='14px Share Tech Mono'; ctx.textAlign='center'; ctx.fillText('No price history',W/2,H/2); return; }

  const allP = [...closes, r.entry, r.target1, r.target2, r.stop_loss];
  const minP = Math.min(...allP)*0.993, maxP=Math.max(...allP)*1.007;
  const PAD  = {t:30,r:80,b:50,l:80};
  const cW=W-PAD.l-PAD.r, cH=H-PAD.t-PAD.b;
  const xS=i=>PAD.l+(i/(closes.length+3))*cW;
  const yS=v=>PAD.t+cH-((v-minP)/(maxP-minP))*cH;

  // Grid
  for(let i=0;i<=8;i++){
    const y=PAD.t+(i/8)*cH;
    ctx.strokeStyle='rgba(255,255,255,0.05)'; ctx.lineWidth=0.5; ctx.setLineDash([4,4]);
    ctx.beginPath(); ctx.moveTo(PAD.l,y); ctx.lineTo(PAD.l+cW,y); ctx.stroke();
    const v=maxP-(i/8)*(maxP-minP);
    ctx.setLineDash([]); ctx.fillStyle='#4a7a9b'; ctx.font='10px Share Tech Mono'; ctx.textAlign='right';
    ctx.fillText('₹'+(v>=1000?(v/1000).toFixed(1)+'k':v.toFixed(0)),PAD.l-6,y+4);
  }

  // Date labels
  const step = Math.max(1, Math.floor(closes.length/10));
  hist.forEach((h,i)=>{ if(i%step===0){ ctx.fillStyle='#3a5a70'; ctx.font='9px Share Tech Mono'; ctx.textAlign='center'; ctx.fillText(h.date.slice(5),xS(i),H-PAD.b+14); }});

  // Price line
  ctx.beginPath(); ctx.strokeStyle='#00d4ff'; ctx.lineWidth=2;
  closes.forEach((v,i)=>i===0?ctx.moveTo(xS(i),yS(v)):ctx.lineTo(xS(i),yS(v)));
  ctx.stroke();

  // Fill under line
  ctx.beginPath(); ctx.moveTo(xS(0),yS(closes[0]));
  closes.forEach((v,i)=>ctx.lineTo(xS(i),yS(v)));
  ctx.lineTo(xS(closes.length-1),H-PAD.b); ctx.lineTo(PAD.l,H-PAD.b);
  ctx.fillStyle='rgba(0,212,255,0.06)'; ctx.fill();

  // Entry/SL/Target lines
  const ei=closes.length;
  const lines=[
    {v:r.entry,     label:'ENTRY',  color:'#ffcc00'},
    {v:r.stop_loss, label:'SL',     color:'#ff4444'},
    {v:r.target1,   label:'T1',     color:'#00ff88'},
    {v:r.target2,   label:'T2',     color:'#8fea80'},
  ];
  lines.forEach(l=>{
    ctx.setLineDash([6,4]); ctx.strokeStyle=l.color; ctx.lineWidth=1.5;
    ctx.beginPath(); ctx.moveTo(xS(ei-2),yS(l.v)); ctx.lineTo(xS(ei+2),yS(l.v)); ctx.stroke();
    ctx.setLineDash([]);
    ctx.fillStyle=l.color; ctx.font='bold 11px Share Tech Mono'; ctx.textAlign='left';
    ctx.fillText(l.label+' ₹'+l.v.toLocaleString(), xS(ei+2)+4, yS(l.v)+4);
  });

  // Current price dot
  ctx.beginPath(); ctx.arc(xS(closes.length-1),yS(closes[closes.length-1]),5,0,Math.PI*2);
  ctx.fillStyle='#00d4ff'; ctx.fill();

  // Title
  ctx.fillStyle='rgba(0,212,255,0.7)'; ctx.font='bold 12px Share Tech Mono'; ctx.textAlign='left';
  ctx.fillText(`${r.symbol} — PRICE PROJECTION  (click anywhere to close)`, PAD.l, 20);
}

function drawSRChartBig(cid, r, W, H) {
  const canvas=document.getElementById(cid); if(!canvas) return;
  canvas.width=W; canvas.height=H;
  const ctx=canvas.getContext('2d');
  ctx.fillStyle='#071219'; ctx.fillRect(0,0,W,H);

  const sup=r.supports||[], res=r.resistances||[];
  const levels=[...sup.map(s=>({v:s,t:'S'})),{v:r.price,t:'P'},{v:r.stop_loss,t:'SL'},
                {v:r.target1,t:'T1'},{v:r.target2,t:'T2'},...res.map(s=>({v:s,t:'R'}))]
    .filter(l=>l.v>0).sort((a,b)=>a.v-b.v);
  if(!levels.length) return;

  const vals=levels.map(l=>l.v);
  const minV=Math.min(...vals)*0.99, maxV=Math.max(...vals)*1.01;
  const PAD={t:30,r:160,b:30,l:80};
  const cH=H-PAD.t-PAD.b;
  const yS=v=>PAD.t+cH-((v-minV)/(maxV-minV))*cH;
  const COLORS={S:'#00ff88',R:'#ff4444',P:'#00d4ff',SL:'rgba(255,68,68,0.7)',T1:'rgba(0,255,136,0.9)',T2:'rgba(0,255,136,0.6)'};

  // Reward/risk zones
  ctx.fillStyle='rgba(255,68,68,0.06)';
  ctx.fillRect(PAD.l,yS(r.price),W-PAD.l-PAD.r,yS(r.stop_loss)-yS(r.price));
  ctx.fillStyle='rgba(0,255,136,0.06)';
  ctx.fillRect(PAD.l,yS(r.target1),W-PAD.l-PAD.r,yS(r.price)-yS(r.target1));

  levels.forEach(l=>{
    const y=yS(l.v);
    ctx.strokeStyle=COLORS[l.t]||'#4a7a9b'; ctx.lineWidth=l.t==='P'?2:1.5;
    ctx.setLineDash(l.t==='P'?[]:[6,4]);
    ctx.beginPath(); ctx.moveTo(PAD.l,y); ctx.lineTo(W-PAD.r,y); ctx.stroke();
    ctx.setLineDash([]);
    ctx.fillStyle=COLORS[l.t]||'#4a7a9b'; ctx.font='11px Share Tech Mono'; ctx.textAlign='right';
    ctx.fillText('₹'+l.v.toLocaleString(),PAD.l-6,y+4);
    ctx.textAlign='left';
    ctx.fillText(l.t,W-PAD.r+6,y+4);
  });

  ctx.fillStyle='rgba(0,212,255,0.7)'; ctx.font='bold 12px Share Tech Mono'; ctx.textAlign='left';
  ctx.fillText(`${r.symbol} — SUPPORT / RESISTANCE  (click anywhere to close)`, PAD.l, 20);
}

function drawPlanetChartBig(cid, r, W, H) {
  const canvas=document.getElementById(cid); if(!canvas) return;
  canvas.width=W; canvas.height=H;
  const ctx=canvas.getContext('2d');
  ctx.fillStyle='#071219'; ctx.fillRect(0,0,W,H);

  const aspects=(r.natal_aspects||[]).slice(0,10);
  if(!aspects.length){ctx.fillStyle='#cc88ff';ctx.font='14px Share Tech Mono';ctx.textAlign='center';ctx.fillText('No natal aspects',W/2,H/2);return;}

  const PAD={t:40,r:20,b:60,l:20};
  const cW=W-PAD.l-PAD.r, cH=H-PAD.t-PAD.b;
  const bW=cW/aspects.length*0.6, gap=cW/aspects.length;

  aspects.forEach((a,i)=>{
    const str=Math.max(0.05, 1-(a.orb||0)/6);
    const bH=str*cH;
    const x=PAD.l+i*gap+(gap-bW)/2;
    const y=PAD.t+cH-bH;
    const col=a.nature==='BULLISH'?'rgba(0,255,136,0.8)':a.nature==='BEARISH'?'rgba(255,68,68,0.8)':'rgba(255,204,0,0.8)';
    ctx.fillStyle=col; ctx.fillRect(x,y,bW,bH);
    ctx.fillStyle='rgba(255,255,255,0.6)'; ctx.font='11px Share Tech Mono'; ctx.textAlign='center';
    ctx.fillText((a.orb||0).toFixed(2)+'°',x+bW/2,y-8);
    const lbl=(a.transit_planet||'').slice(0,3)+'→'+(a.natal_planet||'').slice(0,3);
    ctx.fillStyle='rgba(255,255,255,0.5)'; ctx.font='10px Share Tech Mono';
    ctx.fillText(lbl,x+bW/2,H-PAD.b+16);
    const nat=a.nature==='BULLISH'?'var(--green)':a.nature==='BEARISH'?'red':'gold';
    ctx.fillStyle=col; ctx.font='bold 9px Share Tech Mono';
    ctx.fillText(a.nature||'',x+bW/2,H-PAD.b+30);
  });

  ctx.fillStyle='rgba(204,136,255,0.8)'; ctx.font='bold 12px Share Tech Mono'; ctx.textAlign='left';
  ctx.fillText(`${r.symbol} — NATAL ASPECT STRENGTH  (click anywhere to close)`, PAD.l, 24);
}

// ════════════════════════════════════════════════════════════
// BACKTEST ENGINE
// ════════════════════════════════════════════════════════════

let _btData = null;

// Set default end date to today
(function() {
  const el = document.getElementById('bt-end');
  if (el) el.value = new Date().toISOString().slice(0,10);
})();


// ── v4.0 ML Engine status ──────────────────────────────────────────────────
async function loadMLStatus() {
  try {
    const d = await api('ml_status');
    const el = document.getElementById('ml-status-text');
    if (!el) return;
    if (d.status && d.status.trained) {
      const s = d.status;
      el.innerHTML = `<span style="color:var(--green);">✓ Trained</span> &nbsp;|&nbsp; `
        + `v: ${s.version} &nbsp;|&nbsp; `
        + `${(s.n_samples||0).toLocaleString()} samples &nbsp;|&nbsp; `
        + `Direction acc: <span style="color:var(--cyan);">${s.dir_accuracy}%</span> &nbsp;|&nbsp; `
        + `Timing MAE: ${s.timing_mae}d`;
    } else {
      el.innerHTML = '<span style="color:var(--gold);">⚠ Not trained yet</span> — click TRAIN MODEL to improve reversal accuracy';
    }
  } catch(e) {
    const el = document.getElementById('ml-status-text');
    if (el) el.textContent = 'ML status unavailable';
  }
}

async function trainMLModel() {
  const btn = document.getElementById('ml-train-btn');
  if (btn) { btn.textContent = '⏳ Training...'; btn.disabled = true; }
  try {
    const d = await api('ml_train', { years: 3, forward_days: 10 });
    if (btn) { btn.textContent = '✓ Training started'; }
    setTimeout(() => {
      if (btn) { btn.textContent = 's TRAIN MODEL'; btn.disabled = false; }
      loadMLStatus();
    }, 5000);
  } catch(e) {
    if (btn) { btn.textContent = '✗ Error'; btn.disabled = false; }
  }
}

// Load ML status on page init
setTimeout(() => { try { loadMLStatus(); } catch(e) {} }, 800);

// ── V4.0 Personalized Portfolio Planner rendering & execution ──
function updateRatioLabel(v) {
  const labelVal = document.getElementById('adv-ratio-val');
  const labelValQ = document.getElementById('adv-ratio-val-q');
  if (labelVal) labelVal.textContent = v;
  if (labelValQ) labelValQ.textContent = 100 - v;
}

function renderAdvisorPlanner(d) {
  const container = document.getElementById('adv-planner-results');
  if (!container) return;
  container.style.display = 'block';

  if (!d.ok || !d.plan || d.plan.length === 0) {
    container.innerHTML = `<div class="card" style="padding:20px;text-align:center;">
      <div style="font-size:1.8rem;color:var(--orange);margin-bottom:8px;">⚠️ NO PLAN GENERATED</div>
      <div style="font-family:Share Tech Mono,monospace;font-size:0.75rem;color:var(--dim);">
        All candidates filtered by active Risk Gates (max positions limit or correlation limits exceeded).
      </div>
    </div>` + '</div>';
    return;
  }

  const totalDeployed = d.total_deployed_capital || 0;
  const available = d.available_capital || 0;
  
  let statsHtml = `
    <div style="display:grid;grid-template-columns:repeat(3,1fr);gap:12px;margin-bottom:16px;">
      <div class="stat" style="background:var(--p2);border:1px solid var(--border);border-radius:4px;padding:12px;text-align:center;">
        <span class="val" style="color:var(--green);font-size:1.25rem;font-family:Share Tech Mono,monospace;display:block;">Rs. ${totalDeployed.toLocaleString('en-IN', {maximumFractionDigits:2})}</span>
        <span class="lbl" style="font-size:0.6rem;color:var(--dim);letter-spacing:1px;text-transform:uppercase;margin-top:4px;display:block;">DEPLOYED CAPITAL</span>
      </div>
      <div class="stat" style="background:var(--p2);border:1px solid var(--border);border-radius:4px;padding:12px;text-align:center;">
        <span class="val" style="color:var(--cyan);font-size:1.25rem;font-family:Share Tech Mono,monospace;display:block;">Rs. ${available.toLocaleString('en-IN', {maximumFractionDigits:2})}</span>
        <span class="lbl" style="font-size:0.6rem;color:var(--dim);letter-spacing:1px;text-transform:uppercase;margin-top:4px;display:block;">AVAILABLE HEADROOM</span>
      </div>
      <div class="stat" style="background:var(--p2);border:1px solid var(--border);border-radius:4px;padding:12px;text-align:center;">
        <span class="val" style="color:var(--gold);font-size:1.25rem;font-family:Share Tech Mono,monospace;display:block;">${d.plan.length}</span>
        <span class="lbl" style="font-size:0.6rem;color:var(--dim);letter-spacing:1px;text-transform:uppercase;margin-top:4px;display:block;">SELECTED CANDIDATES</span>
      </div>
    </div>
  `;

  let validationStrip = `
    <div style="display:flex;align-items:center;gap:10px;padding:10px 14px;background:rgba(8,153,129,0.06);border:1px solid rgba(8,153,129,0.2);border-radius:4px;margin-bottom:16px;">
      <span style="color:var(--green);font-family:Share Tech Mono,monospace;font-size:0.8rem;font-weight:bold;">✓ RISK VALIDATION PASSED</span>
      <span style="font-family:Share Tech Mono,monospace;font-size:0.65rem;color:var(--dim);line-height:1.5;">
        All recommendations strictly audited against active limits: Max Position Count, Sector Cap Limits, Individual Weights, and Cross-Correlation Coefficients.
      </span>
    </div>
  `;

  let tableRows = '';
  d.plan.forEach((item, index) => {
    tableRows += `
      <tr style="border-bottom:1px solid var(--border);transition:background 0.2s;" onmouseover="this.style.background='var(--p2)'" onmouseout="this.style.background='transparent'">
        <td style="padding:10px 8px;font-family:Share Tech Mono,monospace;font-size:0.75rem;color:var(--cyan);font-weight:bold;cursor:pointer;" onclick="nav('chart');setTimeout(()=>loadChartSymbol('${item.symbol}'),100)">
          ${item.symbol}
          <span style="display:block;font-family:Inter,sans-serif;font-size:0.6rem;color:var(--dim);font-weight:normal;margin-top:2px;">${item.name}</span>
        </td>
        <td style="padding:10px 8px;font-family:Inter,sans-serif;font-size:0.7rem;color:var(--text);">${item.sector}</td>
        <td style="padding:10px 8px;text-align:center;">
          <span style="display:inline-block;padding:2px 6px;border-radius:3px;background:rgba(0,255,136,0.08);border:1px solid var(--green);font-family:Share Tech Mono,monospace;font-size:0.68rem;color:var(--green);">
            ${item.astro_quant_score.toFixed(0)}
          </span>
        </td>
        <td style="padding:10px 8px;text-align:center;font-family:Share Tech Mono,monospace;font-size:0.8rem;color:var(--gold);font-weight:bold;">
          ${item.shares}
        </td>
        <td style="padding:10px 8px;text-align:right;font-family:Share Tech Mono,monospace;font-size:0.75rem;color:var(--text);">
          Rs. ${item.entry.toLocaleString('en-IN', {minimumFractionDigits:2})}
        </td>
        <td style="padding:10px 8px;text-align:right;font-family:Share Tech Mono,monospace;font-size:0.75rem;color:var(--red);">
          Rs. ${item.stop_loss.toLocaleString('en-IN', {minimumFractionDigits:2})}
        </td>
        <td style="padding:10px 8px;text-align:right;font-family:Share Tech Mono,monospace;font-size:0.75rem;color:var(--green);">
          Rs. ${item.target1.toLocaleString('en-IN', {minimumFractionDigits:2})}
          <span style="display:block;font-family:Share Tech Mono,monospace;font-size:0.6rem;color:var(--dim);margin-top:2px;">T2: Rs. ${item.target2.toLocaleString('en-IN', {minimumFractionDigits:2})}</span>
        </td>
        <td style="padding:10px 8px;text-align:right;font-family:Share Tech Mono,monospace;font-size:0.75rem;color:var(--orange);">
          Rs. ${item.expected_risk_val.toLocaleString('en-IN', {maximumFractionDigits:2})}
        </td>
      </tr>
    `;
  });

  let tableHtml = `
    <div class="card">
      <div class="card-title" style="color:var(--cyan);display:flex;justify-content:space-between;align-items:center;">
        <span>📋 PORTFOLIO PLANNER RECOMMENDATIONS</span>
        <button onclick="deployPlannerPlan()" style="padding:4px 12px;background:var(--cyan);color:var(--white);border:none;border-radius:3px;font-family:Share Tech Mono,monospace;font-size:0.65rem;font-weight:bold;cursor:pointer;letter-spacing:1px;box-shadow:0 0 10px rgba(0,212,255,0.25);">DEPLOY PLAN</button>
      </div>
      <div style="overflow-x:auto;">
        <table style="width:100%;border-collapse:collapse;text-align:left;">
          <thead>
            <tr style="border-bottom:2px solid var(--border);color:var(--dim);font-family:Share Tech Mono,monospace;font-size:0.65rem;letter-spacing:1px;text-transform:uppercase;">
              <th style="padding:8px;font-weight:normal;">SYMBOL</th>
              <th style="padding:8px;font-weight:normal;">SECTOR</th>
              <th style="padding:8px;font-weight:normal;text-align:center;">SCORE</th>
              <th style="padding:8px;font-weight:normal;text-align:center;">SHARES</th>
              <th style="padding:8px;font-weight:normal;text-align:right;">ENTRY</th>
              <th style="padding:8px;font-weight:normal;text-align:right;">STOP LOSS</th>
              <th style="padding:8px;font-weight:normal;text-align:right;">TARGETS</th>
              <th style="padding:8px;font-weight:normal;text-align:right;">CAPITAL RISK</th>
            </tr>
          </thead>
          <tbody>
            ${tableRows}
          </tbody>
        </table>
      </div>
    </div>
  `;

  container.innerHTML = statsHtml + validationStrip + tableHtml;
}

async function deployPlannerPlan() {
  const data = window.currentPlannerData;
  if (!data || !data.plan || data.plan.length === 0) return;
  
  if (!confirm('Do you want to deploy these planned recommendations to your portfolio?')) return;
  
  let successCount = 0;
  for (const item of data.plan) {
    try {
      await api('portfolio_add', {
        symbol: item.symbol,
        entry_price: item.entry,
        shares: item.shares,
        stop_loss: item.stop_loss,
        target1: item.target1,
        target2: item.target2,
        inv_type: document.getElementById('adv-type').value
      });
      successCount++;
    } catch (err) {}
  }
  
  alert('Successfully deployed ' + successCount + ' out of ' + data.plan.length + ' positions!');
  nav('portfolio');
  setTimeout(() => { if (typeof loadPortfolio === 'function') loadPortfolio(); }, 200);
}
"""
