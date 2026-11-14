"""Personal portfolio dashboard page."""

HTML = r"""
<div class="page" id="page-my_dashboard">
  <header class="mydash-header">
    <div><span class="mydash-kicker">YOUR ACCOUNT</span><h1 id="md-greeting">Dashboard</h1><p id="md-subtitle">Portfolio, risk and relevant market opportunities.</p></div>
    <div id="md-updated" class="mydash-updated">Loading your latest saved data…</div>
  </header>

  <div id="md-loading" class="loading"><div class="spinner"></div>LOADING YOUR DASHBOARD…</div>
  <main id="md-content" style="display:none">
    <section class="mydash-top-grid">
      <article class="card mydash-card mydash-portfolio">
        <div class="mydash-card-head"><h2>Portfolio</h2><button class="btn btn-sm" onclick="nav('portfolio')">View positions</button></div>
        <div class="mydash-metrics">
          <div><span>Market value</span><strong id="md-value">—</strong></div>
          <div><span>Unrealized P&amp;L</span><strong id="md-pnl">—</strong></div>
          <div><span>Invested</span><strong id="md-invested">—</strong></div>
        </div>
        <div id="md-portfolio-asof" class="mydash-muted"></div>
      </article>
      <article class="card mydash-card">
        <div class="mydash-card-head">
          <div><h2>Market context</h2><p>Market sentiment and macro indicators</p></div>
          <div style="display:flex;align-items:center;gap:8px;">
            <div class="mydash-filter" style="margin-bottom:0;" role="group" aria-label="Market scope">
              <button id="md-tab-indian" class="active" onclick="mdSetMarketScope('indian',this)">INDIAN</button>
              <button id="md-tab-global" onclick="mdSetMarketScope('global',this)">GLOBAL</button>
            </div>
            <a href="#overview" onclick="nav('overview');return false;">Market Overview →</a>
          </div>
        </div>
        <div id="md-market-sentiment"></div>
        <div id="md-market-indices" class="mydash-indices"></div>
        <!-- Sector Macro Bias & Confluence Grid -->
        <div style="margin-top:14px;border-top:1px solid var(--border);padding-top:12px;">
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;">
            <div style="font-family:'JetBrains Mono',monospace;font-size:0.65rem;color:var(--cyan);font-weight:700;letter-spacing:1px;display:flex;align-items:center;gap:6px;">
              <span>📊</span> SECTOR MACRO BIAS & CONFLUENCE
            </div>
            <span id="md-macro-asof" style="font-size:0.6rem;color:var(--dim);">Live Macro Correlations</span>
          </div>
          <div id="md-sector-grid" class="mydash-indices" style="grid-template-columns:repeat(auto-fit, minmax(210px, 1fr));"></div>
        </div>
      </article>
    </section>

    <section class="card mydash-card mydash-actions">
      <div class="mydash-card-head"><div><h2>Action required</h2><p>Position checks ordered by urgency</p></div></div>
      <div id="md-alerts" class="mydash-stack"></div>
    </section>

    <section class="mydash-two-col">
      <article class="card mydash-card">
        <div class="mydash-card-head"><div><h2>Watchlist</h2><p>Your saved symbols</p></div><a href="#overview" onclick="nav('overview');return false;">Explore markets →</a></div>
        <div class="mydash-search-wrap">
          <input id="md-symbol-query" type="search" role="combobox" aria-autocomplete="list" aria-expanded="false" aria-controls="md-symbol-suggestions" placeholder="Search by symbol or company name" autocomplete="off">
          <button class="btn btn-sm" onclick="mdAddSelectedSymbol()">Add</button>
          <div id="md-symbol-suggestions" class="mydash-suggestions" role="listbox" hidden></div>
        </div>
        <div class="mydash-watchlist-wrap">
          <table class="mydash-watchlist-table" aria-label="Your watchlist">
            <thead><tr><th>Symbol</th><th>Last</th><th>Chg</th><th>Chg%</th><th></th></tr></thead>
            <tbody id="md-watchlist"></tbody>
          </table>
        </div>
      </article>
      <article class="card mydash-card">
        <div class="mydash-card-head"><div><h2>Opportunities for you</h2><p>Current tracked setups checked against your portfolio</p></div></div>
        <div class="mydash-filter" role="group" aria-label="Filter opportunities by investment horizon">
          <button class="active" data-horizon="all" onclick="mdSetHorizon('all',this)">All</button>
          <button data-horizon="intraday" onclick="mdSetHorizon('intraday',this)">Intraday</button>
          <button data-horizon="swing" onclick="mdSetHorizon('swing',this)">Swing</button>
          <button data-horizon="short" onclick="mdSetHorizon('short',this)">Short-term</button>
          <button data-horizon="long" onclick="mdSetHorizon('long',this)">Long-term</button>
        </div>
        <div id="md-opportunities" class="mydash-stack"></div>
      </article>
    </section>

    <section class="mydash-two-col">
      <article class="card mydash-card"><div class="mydash-card-head"><h2>Your portfolio insight</h2></div><div id="md-insight" class="mydash-insight"></div></article>
      <article class="card mydash-card"><div class="mydash-card-head"><div><h2>Relevant news</h2><p>Stories matched to your holdings</p></div><button class="mydash-link-button" onclick="mdToggleNews()">Market news</button></div><div id="md-news" class="mydash-stack"></div></article>
    </section>
  </main>
</div>
<style>
.mydash-watchlist-wrap{overflow:auto}.mydash-watchlist-table{width:100%;border-collapse:collapse;font-size:.74rem;white-space:nowrap}.mydash-watchlist-table th{padding:8px 7px;text-align:right;color:var(--dim);font-size:.65rem;font-weight:600;border-bottom:1px solid var(--border)}.mydash-watchlist-table th:first-child,.mydash-watchlist-table td:first-child{text-align:left}.mydash-watchlist-table td{padding:9px 7px;text-align:right;border-bottom:1px solid var(--border);font-family:'JetBrains Mono',monospace}.mydash-watchlist-table tr[data-symbol]{cursor:pointer}.mydash-watchlist-table tr[data-symbol]:hover{background:var(--p2)}.mydash-watchlist-symbol{font-family:Inter,sans-serif!important;color:var(--white);font-weight:700}.mydash-watchlist-remove{border:0;background:transparent;color:var(--dim);cursor:pointer;font:inherit}.mydash-watchlist-remove:hover{color:var(--red)}
.mydash-header{display:flex;justify-content:space-between;align-items:flex-end;gap:20px;margin:16px 0 20px}.mydash-header h1{font-size:1.55rem;margin:3px 0 4px;color:var(--white)}.mydash-header p,.mydash-card-head p{margin:0;color:var(--dim);font-size:.76rem}.mydash-kicker{font-size:.62rem;letter-spacing:.12em;color:var(--cyan);font-weight:700}.mydash-updated,.mydash-muted{font-size:.68rem;color:var(--dim)}.mydash-top-grid,.mydash-two-col{display:grid;grid-template-columns:1.15fr 1fr;gap:16px;margin-bottom:16px}.mydash-card{padding:18px;min-width:0}.mydash-card-head{display:flex;justify-content:space-between;align-items:center;gap:12px;margin-bottom:15px}.mydash-card-head h2{font-size:1rem;margin:0 0 4px;color:var(--white)}.mydash-card-head a,.mydash-link-button{border:0;background:transparent;color:var(--cyan);text-decoration:none;font-size:.72rem;white-space:nowrap;cursor:pointer}.mydash-metrics{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px;margin:18px 0 12px}.mydash-metrics>div{display:flex;flex-direction:column;gap:6px}.mydash-metrics span{font-size:.68rem;color:var(--dim)}.mydash-metrics strong{font:700 1.04rem 'JetBrains Mono',monospace;color:var(--white)}.mydash-indices{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px}.mydash-index{padding:10px;background:var(--p2);border:1px solid var(--border);border-radius:6px}.mydash-index b{display:block;font-size:.75rem;color:var(--text)}.mydash-index strong{display:block;font:700 .82rem 'JetBrains Mono',monospace;margin-top:6px}.mydash-index small{font-size:.65rem;color:var(--dim)}.mydash-sentiment{display:grid;grid-template-columns:auto 1fr;gap:3px 10px;align-items:center;padding:10px 11px;margin:-3px 0 10px;background:var(--p2);border:1px solid var(--border);border-radius:6px}.mydash-sentiment strong{font:700 .9rem 'JetBrains Mono',monospace}.mydash-sentiment small{grid-column:2;color:var(--dim);font-size:.64rem}.mydash-sentiment-bar{grid-column:1/-1;height:4px;background:linear-gradient(90deg,var(--red),var(--gold),var(--green));border-radius:5px;position:relative;margin-top:5px}.mydash-sentiment-bar i{position:absolute;top:-2px;width:2px;height:8px;background:white}.mydash-stack{display:flex;flex-direction:column;gap:8px}.mydash-row{display:flex;justify-content:space-between;align-items:center;gap:14px;padding:11px 12px;background:var(--p2);border:1px solid var(--border);border-radius:6px;font-size:.76rem}.mydash-row-main{min-width:0}.mydash-row-main strong{color:var(--white)}.mydash-row-main p{margin:4px 0 0;color:var(--dim);font-size:.68rem;line-height:1.45}.mydash-row-actions{display:flex;align-items:center;gap:6px;flex-shrink:0}.mydash-cta{border:1px solid var(--cyan);background:rgba(0,212,255,.08);color:var(--cyan);border-radius:4px;padding:6px 9px;font-size:.66rem;cursor:pointer}.mydash-cta.danger{border-color:var(--red);color:var(--red);background:rgba(239,68,68,.08)}.mydash-remove{border:0;background:transparent;color:var(--dim);cursor:pointer}.mydash-two-col{grid-template-columns:1fr 1fr}.mydash-search-wrap{position:relative;display:flex;gap:6px;margin-bottom:12px}.mydash-search-wrap input{flex:1;min-width:0;padding:9px 10px;background:var(--p2);border:1px solid var(--border);border-radius:5px;color:var(--white)}.mydash-suggestions{position:absolute;top:42px;left:0;right:50px;z-index:20;background:var(--panel);border:1px solid var(--border);border-radius:5px;max-height:250px;overflow:auto;box-shadow:0 12px 28px rgba(0,0,0,.38)}.mydash-suggestion{display:flex;justify-content:space-between;width:100%;padding:9px 11px;border:0;background:transparent;color:var(--text);text-align:left;cursor:pointer}.mydash-suggestion:hover,.mydash-suggestion[aria-selected=true]{background:var(--p2)}.mydash-suggestion small{color:var(--dim)}.mydash-filter{display:flex;gap:5px;overflow:auto;margin-bottom:12px}.mydash-filter button{white-space:nowrap;padding:6px 9px;border:1px solid var(--border);background:transparent;color:var(--dim);border-radius:4px;font-size:.66rem;cursor:pointer}.mydash-filter button.active{border-color:var(--cyan);color:var(--cyan);background:rgba(0,212,255,.08)}.mydash-insight{display:grid;gap:9px}.mydash-insight-item{padding:11px;background:var(--p2);border-left:3px solid var(--cyan);border-radius:4px;font-size:.76rem;line-height:1.5}.mydash-empty{color:var(--dim);padding:14px 0;font-size:.76rem}.mydash-danger{border-left:3px solid var(--red)}.mydash-warn{border-left:3px solid var(--gold)}
@media(max-width:850px){.mydash-top-grid,.mydash-two-col{grid-template-columns:1fr}.mydash-header{align-items:flex-start;flex-direction:column}.mydash-metrics{grid-template-columns:1fr 1fr}}
@media(max-width:480px){.mydash-card{padding:14px}.mydash-metrics{grid-template-columns:1fr}.mydash-row{align-items:flex-start;flex-direction:column}.mydash-row-actions{width:100%;justify-content:flex-end}}
</style>
"""

JS = r"""
var _mdData = null;
var _mdHorizon = 'all';
var _mdMarketNews = false;
var _mdSearchTimer = null;
var _mdSuggestions = [];
var _mdActiveSuggestion = -1;
function mdEsc(v){return String(v==null?'':v).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));}
function mdMoney(v){return '₹'+Number(v||0).toLocaleString('en-IN',{minimumFractionDigits:2,maximumFractionDigits:2});}
function mdLoad(){
 const loading=document.getElementById('md-loading'), content=document.getElementById('md-content');
 if(loading) loading.style.display='flex'; if(content) content.style.display='none';
 api('dashboard_home_data',{}).then(d=>{if(!d||!d.ok)throw new Error(d?.error||'Dashboard data unavailable');_mdData=d;mdRender();if(loading)loading.style.display='none';if(content)content.style.display='block';}).catch(e=>{if(loading)loading.innerHTML='<div class="err">Dashboard could not load: '+mdEsc(e.message)+' <button class="btn btn-sm" onclick="mdLoad()">Retry</button></div>';});
}
function mdRender(){if(!_mdData)return;const user=_mdData.user||{};const name=(user.display_name||'').trim().split(/\s+/)[0];const g=document.getElementById('md-greeting');if(g)g.textContent=name?'Good day, '+name:'Your dashboard';
 const meta=(_mdData.market||{}).meta||{};const updated=document.getElementById('md-updated');if(updated)updated.textContent=meta.trade_date?`Market data through ${meta.trade_date}${meta.fallback?` · prior validated session (${meta.coverage_pct}% coverage)`:` · ${meta.coverage_pct||'—'}% coverage`}`:'Market data time unavailable';
 const pf=_mdData.portfolio||{};const positions=pf.positions||[];const marketValue=Number(pf.total_exposure||positions.reduce((a,p)=>a+Number(p.cmp||p.entry_price||0)*Number(p.shares||0),0));const value=document.getElementById('md-value'), pnl=document.getElementById('md-pnl'), invested=document.getElementById('md-invested');if(value)value.textContent=mdMoney(marketValue);if(pnl){const n=Number(pf.unrealized_pnl||0),basis=Number(pf.total_invested||0),pct=basis?Math.abs(n/basis*100):0;pnl.textContent=(n>=0?'+':'−')+mdMoney(Math.abs(n))+` (${n>=0?'+':'−'}${pct.toFixed(2)}%)`;pnl.style.color=n>=0?'var(--green)':'var(--red)';}if(invested)invested.textContent=mdMoney(pf.total_invested||0);const pAs=document.getElementById('md-portfolio-asof');if(pAs)pAs.textContent=positions.length?`Valuation based on the latest saved price for each holding.`:'No positions are connected to this portfolio.';
 mdRenderMarkets((_mdData.market||{}).indices||[],(_mdData.market||{}).market_sentiment);mdRenderWatchlist((_mdData.watchlist||{}).items||[]);mdRenderAlerts(positions,Number(pf.total_exposure||marketValue),Number(pf.total_invested||0),Number(pf.unrealized_pnl||0));mdRenderOpportunities((_mdData.opportunities||{}).items||[]);mdRenderInsight(positions,Number(pf.unrealized_pnl||0));mdRenderNews((_mdData.market||{}).news||[],positions);
}

var _mdMarketScope = 'indian';

function mdSetMarketScope(scope, el) {
  _mdMarketScope = scope;
  document.querySelectorAll('#md-tab-indian, #md-tab-global').forEach(b => b.classList.toggle('active', b === el));
  const macro = (_mdData?.macro_context) || {};
  const activeSentiment = scope === 'global' ? (macro.global_sentiment || _mdData?.market?.market_sentiment) : (macro.indian_sentiment || _mdData?.market?.market_sentiment);
  mdRenderMarkets((_mdData?.market?.indices)||[], activeSentiment);
}

function mdRenderMarkets(rows,sentiment){
  const c = document.getElementById('md-market-indices');
  if(!c) return;

  const macro = (_mdData?.macro_context) || {};
  const s = sentiment || (_mdMarketScope === 'global' ? (macro.global_sentiment || _mdData?.market?.market_sentiment) : (macro.indian_sentiment || _mdData?.market?.market_sentiment)) || {};
  const score = Number(s.score);
  const label = s.label || 'Sentiment unavailable';
  const color = score >= 58 ? 'var(--green)' : score <= 42 ? 'var(--red)' : 'var(--gold)';
  const details = s.details ? `<div style="font-size:0.65rem;color:var(--dim);margin-top:3px;font-family:'JetBrains Mono',monospace;">${mdEsc(s.details)}</div>` : '';
  const scopeTitle = _mdMarketScope === 'global' ? 'Global Macro Sentiment' : 'Indian Market Sentiment';
  
  const sentimentEl = document.getElementById('md-market-sentiment');
  if (sentimentEl) {
    sentimentEl.innerHTML = Number.isFinite(score)
      ? `<div class="mydash-sentiment" title="Macro Risk-On/Risk-Off, index direction, institutional FII flow and breadth"><strong style="color:${color}">${scopeTitle} · ${score}/100</strong><span style="color:${color};font-size:.74rem;font-weight:700">${mdEsc(label)}</span><small>Composite signal · ${mdEsc(s.as_of||'latest validated snapshot')}</small>${details}<div class="mydash-sentiment-bar"><i style="left:${Math.max(0,Math.min(100,score))}%"></i></div></div>`
      : '<div class="mydash-sentiment"><strong>Market sentiment</strong><span>Unavailable</span><small>No validated sentiment score is available for this snapshot.</small></div>';
  }

  if (_mdMarketScope === 'global') {
    const gList = macro.global_indicators || [];
    if (gList.length) {
      c.innerHTML = gList.map(x => {
        const col = x.change_pct >= 0 ? 'var(--green)' : 'var(--red)';
        return `<div class="mydash-index">
          <b>${mdEsc(x.name)}</b>
          <strong style="color:${col};">${Number(x.value).toLocaleString('en-IN', {minimumFractionDigits:2})} <small>${x.change_pct>=0?'+':''}${Number(x.change_pct).toFixed(2)}%</small></strong>
          <small style="color:var(--dim);">${mdEsc(x.unit || '')}</small>
        </div>`;
      }).join('');
    } else {
      c.innerHTML = '<div class="mydash-empty">Global snapshot syncing...</div>';
    }
  } else {
    const iList = macro.indian_indicators || [];
    if (iList.length) {
      c.innerHTML = iList.map(x => {
        const col = x.change_pct >= 0 ? 'var(--green)' : 'var(--red)';
        return `<div class="mydash-index">
          <b>${mdEsc(x.name)}</b>
          <strong style="color:${col};">${Number(x.value).toLocaleString('en-IN', {minimumFractionDigits:2})} <small>${x.change_pct>=0?'+':''}${Number(x.change_pct).toFixed(2)}%</small></strong>
          <small style="color:var(--dim);">${mdEsc(x.unit || '')}</small>
        </div>`;
      }).join('');
    } else {
      const names = {NIFTY50:'NIFTY 50',BANKNIFTY:'BANK NIFTY',NIFTYIT:'NIFTY IT',NIFTYPHARMA:'NIFTY PHARMA',NIFTYAUTO:'NIFTY AUTO'};
      c.innerHTML = rows.slice(0,5).map(x => `<div class="mydash-index"><b>${mdEsc(names[x.symbol]||x.symbol)}</b><strong style="color:${Number(x.chgPct)>=0?'var(--green)':'var(--red)'}">${Number(x.ltp).toLocaleString('en-IN',{minimumFractionDigits:2})} <small>${Number(x.chgPct)>=0?'+':''}${Number(x.chgPct).toFixed(2)}%</small></strong></div>`).join('') || '<div class="mydash-empty">No index snapshot is available.</div>';
    }
  }

  // Render Sector Macro Bias & Confluence Grid
  const secEl = document.getElementById('md-sector-grid');
  if (secEl && macro.sector_outlook) {
    const asofEl = document.getElementById('md-macro-asof');
    if (asofEl && macro.as_of) asofEl.textContent = macro.as_of;

    secEl.innerHTML = macro.sector_outlook.map(s => {
      const bias = s.bias || 'NEUTRAL';
      const bCol = bias === 'BULLISH' ? 'var(--green)' : (bias === 'BEARISH' ? 'var(--red)' : 'var(--gold)');
      const bBg = bias === 'BULLISH' ? 'rgba(0,255,136,0.1)' : (bias === 'BEARISH' ? 'rgba(255,51,85,0.1)' : 'rgba(255,204,0,0.1)');
      const bBrd = bias === 'BULLISH' ? 'rgba(0,255,136,0.3)' : (bias === 'BEARISH' ? 'rgba(255,51,85,0.3)' : 'rgba(255,204,0,0.3)');

      return `
        <div class="mydash-index" style="padding:10px 12px;background:var(--p2);border:1px solid var(--border);border-radius:6px;">
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:4px;">
            <b style="font-size:0.75rem;color:var(--white);">${mdEsc(s.sector)}</b>
            <span style="font-family:'JetBrains Mono',monospace;font-size:0.6rem;font-weight:700;color:${bCol};background:${bBg};border:1px solid ${bBrd};padding:1px 6px;border-radius:3px;">
              ${bias}
            </span>
          </div>
          <div style="font-size:0.65rem;color:var(--dim);line-height:1.4;margin:4px 0 6px;">
            ${mdEsc(s.driver)}
          </div>
          <div style="display:flex;justify-content:space-between;align-items:center;font-size:0.62rem;border-top:1px solid rgba(255,255,255,0.04);padding-top:5px;">
            <div style="display:flex;gap:4px;">
              ${(s.stocks || []).map(stk => `<span style="background:rgba(255,255,255,0.06);color:var(--text);padding:1px 5px;border-radius:2px;font-family:'JetBrains Mono',monospace;font-weight:600;">${mdEsc(stk)}</span>`).join('')}
            </div>
            <span style="color:var(--cyan);font-size:0.58rem;font-weight:500;">${mdEsc(s.quant_confluence || '')}</span>
          </div>
        </div>`;
    }).join('');
  }
}
function mdOldRenderMarkets_placeholder(){
const c=document.getElementById('md-market-indices');if(!c)return;const names={NIFTY50:'NIFTY 50',BANKNIFTY:'BANK NIFTY',NIFTYIT:'NIFTY IT',NIFTYPHARMA:'NIFTY PHARMA',NIFTYAUTO:'NIFTY AUTO'};const s=sentiment||{};const score=Number(s.score);const label=s.label||'Sentiment unavailable';const color=score>=58?'var(--green)':score<=42?'var(--red)':'var(--gold)';const sentimentEl=document.getElementById('md-market-sentiment');if(sentimentEl)sentimentEl.innerHTML=Number.isFinite(score)?`<div class="mydash-sentiment" title="Market Brain, index direction and market breadth"><strong style="color:${color}">Market sentiment · ${score}/100</strong><span style="color:${color};font-size:.74rem;font-weight:700">${mdEsc(label)}</span><small>Composite signal · ${mdEsc(s.as_of||'latest validated snapshot')}</small><div class="mydash-sentiment-bar"><i style="left:${Math.max(0,Math.min(100,score))}%"></i></div></div>`:'<div class="mydash-sentiment"><strong>Market sentiment</strong><span>Unavailable</span><small>No validated sentiment score is available for this snapshot.</small></div>';c.innerHTML=rows.slice(0,5).map(x=>`<div class="mydash-index"><b>${mdEsc(names[x.symbol]||x.symbol)}</b><strong style="color:${Number(x.chgPct)>=0?'var(--green)':'var(--red)'}">${Number(x.ltp).toLocaleString('en-IN',{minimumFractionDigits:2})} <small>${Number(x.chgPct)>=0?'+':''}${Number(x.chgPct).toFixed(2)}%</small></strong></div>`).join('')||'<div class="mydash-empty">No index snapshot is available.</div>';}
function mdRenderAlerts(positions,total,pfInv,pnl){const c=document.getElementById('md-alerts');if(!c)return;const items=[];for(const p of positions){const cmp=Number(p.cmp||p.entry_price||0),sl=Number(p.stop_loss||0),qty=Number(p.shares||0);const side=String(p.position_side||p.direction||'long').toLowerCase()==='short'?'short':'long';const weight=total>0?cmp*qty/total*100:0;if(sl>0&&cmp>0){const crossed=side==='short'?cmp>=sl:cmp<=sl;const d=side==='short'?(sl-cmp)/cmp*100:(cmp-sl)/cmp*100;if(crossed)items.push({rank:0,cls:'mydash-danger',symbol:p.symbol,text:`${side} stop crossed · price ${mdMoney(cmp)}, stop ${mdMoney(sl)}`,id:p.id});else if(d<=2.5)items.push({rank:1,cls:'mydash-warn',symbol:p.symbol,text:`Stop nearby · ${d.toFixed(1)}% from ${side} stop ${mdMoney(sl)}`,id:p.id});}if(weight>20)items.push({rank:2,cls:'mydash-warn',symbol:p.symbol,text:`Concentration · ${weight.toFixed(1)}% of portfolio value`,id:p.id});}if(pfInv>0&&pnl/pfInv<-.05)items.push({rank:1,cls:'mydash-danger',symbol:'Portfolio',text:`Unrealized loss is ${Math.abs(pnl/pfInv*100).toFixed(1)}% of invested value`,id:''});items.sort((a,b)=>a.rank-b.rank);c.innerHTML=items.length?items.map(a=>`<div class="mydash-row ${a.cls}"><div class="mydash-row-main"><strong>${mdEsc(a.symbol)}</strong><p>${mdEsc(a.text)}</p></div><div class="mydash-row-actions"><button class="mydash-cta ${a.rank===0?'danger':''}" onclick="mdReviewPosition('${mdEsc(a.id)}','${mdEsc(a.symbol)}')">Review position</button></div></div>`).join(''):'<div class="mydash-empty">No stop or concentration alerts were found in the latest saved portfolio data.</div>';}
function mdReviewPosition(id,sym){window._pendingPortfolioReview={id,symbol:sym};nav('portfolio');const apply=()=>{const q=document.getElementById('ptf-search');if(!q){setTimeout(apply,120);return;}if(window._pendingPortfolioReview){setTimeout(apply,120);return;}q.value=sym;if(typeof ptfFilterHoldings==='function')ptfFilterHoldings();q.focus();const rows=[...document.querySelectorAll('#ptf-list > div')];const hit=rows.find(x=>x.textContent.includes(sym));if(hit){hit.scrollIntoView({behavior:'smooth',block:'center'});hit.style.outline='2px solid var(--gold)';}};setTimeout(apply,180);}
function mdRenderWatchlist(items){const c=document.getElementById('md-watchlist');if(!c)return;c.innerHTML=items.length?items.map(x=>{const last=x.price==null?null:Number(x.price),pct=x.change_pct==null?null:Number(x.change_pct),chg=last==null||pct==null||!Number.isFinite(last)||!Number.isFinite(pct)?null:last*pct/(100+pct),color=pct==null?'var(--dim)':pct>0?'var(--green)':pct<0?'var(--red)':'var(--dim)';return `<tr data-symbol="${mdEsc(x.symbol)}" onclick="openSymbolChart('${mdEsc(x.symbol)}')"><td class="mydash-watchlist-symbol" title="${mdEsc(x.name||x.symbol)}">${mdEsc(x.symbol)}</td><td>${last==null?'—':mdMoney(last)}</td><td style="color:${color}">${chg==null?'—':`${chg>=0?'+':''}${mdMoney(chg)}`}</td><td style="color:${color}">${pct==null?'—':`${pct>=0?'+':''}${pct.toFixed(2)}%`}</td><td><button class="mydash-watchlist-remove" aria-label="Remove ${mdEsc(x.symbol)}" onclick="event.stopPropagation();mdRemoveSymbol('${mdEsc(x.symbol)}')">×</button></td></tr>`;}).join(''):'<tr><td colspan="5" class="mydash-empty">Your watchlist is empty. Search for a symbol or company above.</td></tr>';}
function mdRenderOpportunities(items){const c=document.getElementById('md-opportunities');if(!c)return;const filtered=items.filter(x=>_mdHorizon==='all'||x.horizon===_mdHorizon);c.innerHTML=filtered.length?filtered.slice(0,12).map(x=>{const e=Number(x.entry),sl=Number(x.stop_loss),t=Number(x.target1);const rr=e>0&&sl>0?Math.abs(t-e)/Math.abs(e-sl):null;return `<div class="mydash-row"><div class="mydash-row-main"><strong>${mdEsc(x.symbol)} · ${mdEsc(x.horizon_label||x.horizon)} · ${mdEsc(x.status_label||x.status)}</strong><p>${mdEsc(x.fit_reason||'Tracked setup')} · Entry ${e>0?mdMoney(e):'—'} · Stop ${sl>0?mdMoney(sl):'—'} · Target ${t>0?mdMoney(t):'—'}${rr==null?'':` · R/R ${rr.toFixed(2)}`} · ${Number(x.checkpoints_passed||0)}/4 checks${x.pillar_scores ? ` · <span style='color:var(--gold);font-weight:600;'>4-Pillars [P1:${x.pillar_scores.structure>0?'+1':x.pillar_scores.structure<0?'-1':'0'} P2:${x.pillar_scores.derivatives>0?'+1':x.pillar_scores.derivatives<0?'-1':'0'} P3:${x.pillar_scores.smart_money>0?'+1':x.pillar_scores.smart_money<0?'-1':'0'} P4:${x.pillar_scores.macro_sentiment>0?'+1':x.pillar_scores.macro_sentiment<0?'-1':'0'}]</span>` : ''}</p></div><div class="mydash-row-actions"><button class="mydash-cta" onclick="openAdvisorReport('${mdEsc(x.symbol)}','${mdEsc(x.horizon)}')">Open analysis</button></div></div>`;}).join(''):'<div class="mydash-empty">No current setups match this horizon and portfolio. Stale or incomplete setups are hidden.</div>';}
function mdSetHorizon(h,el){_mdHorizon=h;document.querySelectorAll('.mydash-filter button').forEach(b=>b.classList.toggle('active',b===el));mdRenderOpportunities((_mdData?.opportunities?.items)||[]);}
function mdRenderInsight(positions,pnl){const c=document.getElementById('md-insight');if(!c)return;if(!positions.length){c.innerHTML='<div class="mydash-insight-item">Add positions to receive a summary tied to your portfolio.</div>';return;}const sorted=[...positions].sort((a,b)=>Number(b.unrealized_pnl||0)-Number(a.unrealized_pnl||0));const top=sorted[0],worst=sorted[sorted.length-1];const things=[`Your portfolio has ${positions.length} open ${positions.length===1?'position':'positions'} and unrealized P&amp;L of <strong style="color:${pnl>=0?'var(--green)':'var(--red)'}">${mdMoney(pnl)}</strong>.`,`Largest positive contributor: <strong>${mdEsc(top.symbol)}</strong> (${mdMoney(top.unrealized_pnl||0)}).`,`Position to review: <strong>${mdEsc(worst.symbol)}</strong> (${mdMoney(worst.unrealized_pnl||0)}).`];c.innerHTML=things.map(t=>`<div class="mydash-insight-item">${t}</div>`).join('');}
window.toggleDashNewsIntel = function(id) {
  const el = document.getElementById(id);
  const ch = document.getElementById(id + '-chevron');
  if (!el) return;
  const isHidden = window.getComputedStyle(el).display === 'none';
  if (isHidden) {
    el.style.display = 'block';
    if (ch) ch.textContent = '▲ COLLAPSE';
  } else {
    el.style.display = 'none';
    if (ch) ch.textContent = '▼ ANALYSIS';
  }
};

function mdRenderNews(rows, positions) {
  const c = document.getElementById('md-news');
  if (!c) return;

  const held = new Set(positions.map(p => String(p.symbol || '').toUpperCase()));
  let relevant = _mdMarketNews ? rows.slice(0, 8) : rows.filter(n => held.has(String(n.symbol || '').toUpperCase())).slice(0, 8);
  if (!relevant.length && !_mdMarketNews && rows.length) {
    relevant = rows.slice(0, 8);
  }

  if (!relevant.length) {
    c.innerHTML = '<div class="mydash-empty">No tracked stories found for your universe.</div>';
    return;
  }

  c.innerHTML = relevant.map((n, idx) => {
    const cardId = `dash-news-${idx}`;
    const sc = Number(n.score);
    const col = sc >= 0.1 ? 'var(--green)' : (sc <= -0.1 ? 'var(--red)' : 'var(--gold)');
    const whatHappened = n.what_happened || n.snippet || n.title;
    const whyItMatters = n.why_it_matters || 'Direct operational and earnings catalyst for this company.';
    const quantCheck = n.quant_check || 'Price action being tracked relative to key moving averages and support levels.';
    const impactLabel = n.impact_label || (sc >= 0.1 ? 'Positive Catalyst' : (sc <= -0.1 ? 'Downside Risk' : 'Market Event'));
    const badgeColor = sc >= 0.1 ? 'rgba(0,255,136,0.15)' : (sc <= -0.1 ? 'rgba(255,77,106,0.15)' : 'rgba(255,184,0,0.15)');
    const badgeBorder = sc >= 0.1 ? 'rgba(0,255,136,0.3)' : (sc <= -0.1 ? 'rgba(255,77,106,0.3)' : 'rgba(255,184,0,0.3)');
    const badgeTextColor = sc >= 0.1 ? 'var(--green)' : (sc <= -0.1 ? 'var(--red)' : 'var(--gold)');
    const volRatio = Number(n.vol_ratio || 1.0);

    return `
      <div class="mydash-row" style="flex-direction:column;align-items:stretch;padding:12px;cursor:pointer;" onclick="toggleDashNewsIntel('${cardId}')">
        <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:12px;">
          <div class="mydash-row-main" style="flex:1;">
            <div style="display:flex;align-items:center;gap:6px;margin-bottom:4px;flex-wrap:wrap;">
              <span style="font-family:'JetBrains Mono',monospace;font-size:0.62rem;font-weight:700;background:rgba(0,212,255,0.1);color:var(--cyan);padding:1px 6px;border-radius:3px;border:1px solid rgba(0,212,255,0.25);">
                ${mdEsc(n.symbol || 'MARKET')}
              </span>
              <span style="font-family:'JetBrains Mono',monospace;font-size:0.58rem;font-weight:600;background:${badgeColor};color:${badgeTextColor};padding:1px 6px;border-radius:3px;border:1px solid ${badgeBorder};">
                ${mdEsc(impactLabel)}
              </span>
              ${volRatio > 1.2 ? `
              <span style="font-family:'JetBrains Mono',monospace;font-size:0.58rem;font-weight:600;background:rgba(157,78,221,0.15);color:#d08aff;padding:1px 6px;border-radius:3px;border:1px solid rgba(157,78,221,0.3);">
                VOL ${volRatio.toFixed(1)}x
              </span>` : ''}
              <span style="font-size:0.62rem;color:var(--dim);">${mdEsc(n.source || 'Media')} · ${mdEsc(n.published_at || '')}</span>
            </div>
            <strong style="font-size:0.78rem;line-height:1.45;color:var(--white);">${mdEsc(n.title)}</strong>
          </div>
          <div style="display:flex;align-items:center;gap:6px;flex-shrink:0;">
            ${Number.isFinite(sc) ? `<span style="font-family:'JetBrains Mono',monospace;font-size:0.65rem;font-weight:700;color:${col};">${sc>=0?'+':''}${sc.toFixed(2)}</span>` : ''}
            <span id="${cardId}-chevron" style="color:var(--cyan);font-size:0.6rem;background:rgba(0,212,255,0.08);padding:2px 7px;border-radius:3px;border:1px solid rgba(0,212,255,0.2);">▼ ANALYSIS</span>
          </div>
        </div>

        <!-- Embedded Intelligence Drawer -->
        <div id="${cardId}" style="display:none;margin-top:10px;padding-top:10px;border-top:1px solid var(--border);" onclick="event.stopPropagation();">
          <div style="display:grid;grid-template-columns:1fr;gap:7px;font-size:0.71rem;line-height:1.5;">
            
            <div style="background:rgba(0,0,0,0.25);padding:7px 10px;border-radius:4px;border-left:2px solid var(--cyan);">
              <div style="font-family:'JetBrains Mono',monospace;font-size:0.6rem;color:var(--cyan);font-weight:700;letter-spacing:1px;margin-bottom:2px;">
                📍 WHAT HAPPENED
              </div>
              <div style="color:var(--text);">${mdEsc(whatHappened)}</div>
            </div>

            <div style="background:rgba(0,0,0,0.25);padding:7px 10px;border-radius:4px;border-left:2px solid var(--gold);">
              <div style="font-family:'JetBrains Mono',monospace;font-size:0.6rem;color:var(--gold);font-weight:700;letter-spacing:1px;margin-bottom:2px;">
                ⚡ WHY IT MATTERS
              </div>
              <div style="color:var(--text);">${mdEsc(whyItMatters)}</div>
            </div>

            <div style="background:rgba(0,212,255,0.05);padding:7px 10px;border-radius:4px;border:1px solid rgba(0,212,255,0.25);">
              <div style="font-family:'JetBrains Mono',monospace;font-size:0.6rem;color:var(--cyan);font-weight:700;letter-spacing:1px;margin-bottom:2px;">
                💡 VPROFITABLES QUANT CHECK
              </div>
              <div style="color:var(--white);font-weight:500;">${mdEsc(quantCheck)}</div>
            </div>

          </div>
        </div>
      </div>`;
  }).join('');
}
function mdToggleNews(){_mdMarketNews=!_mdMarketNews;const b=document.querySelector('.mydash-link-button');if(b)b.textContent=_mdMarketNews?'Portfolio news':'Market news';mdRenderNews((_mdData?.market?.news)||[],(_mdData?.portfolio?.positions)||[]);}
function mdSearchInit(){const input=document.getElementById('md-symbol-query');if(!input||input.dataset.bound)return;input.dataset.bound='1';const list=document.getElementById('md-symbol-suggestions');input.addEventListener('input',()=>{clearTimeout(_mdSearchTimer);const q=input.value.trim();if(q.length<2){list.hidden=true;input.setAttribute('aria-expanded','false');return;}_mdSearchTimer=setTimeout(async()=>{try{const d=await api('symbol_search',{q});_mdSuggestions=d.items||[];_mdActiveSuggestion=-1;mdRenderSuggestions();}catch(_){list.innerHTML='<div class="mydash-empty">Symbol search is unavailable.</div>';list.hidden=false;}},180);});input.addEventListener('keydown',e=>{if(e.key==='ArrowDown'||e.key==='ArrowUp'){e.preventDefault();_mdActiveSuggestion=Math.max(0,Math.min(_mdSuggestions.length-1,_mdActiveSuggestion+(e.key==='ArrowDown'?1:-1)));mdRenderSuggestions();}else if(e.key==='Enter'){e.preventDefault();if(_mdActiveSuggestion>=0&&_mdSuggestions[_mdActiveSuggestion])input.value=_mdSuggestions[_mdActiveSuggestion].symbol;mdAddSelectedSymbol();}else if(e.key==='Escape'){list.hidden=true;input.setAttribute('aria-expanded','false');}});document.addEventListener('click',e=>{if(!e.target.closest('.mydash-search-wrap')){list.hidden=true;input.setAttribute('aria-expanded','false');}});}
function mdRenderSuggestions(){const c=document.getElementById('md-symbol-suggestions'),i=document.getElementById('md-symbol-query');if(!c)return;c.innerHTML=_mdSuggestions.map((s,n)=>`<button class="mydash-suggestion" role="option" aria-selected="${n===_mdActiveSuggestion}" onclick="mdChooseSuggestion('${mdEsc(s.symbol)}')"><strong>${mdEsc(s.symbol)}</strong><small>${mdEsc(s.name||'')} · ${mdEsc(s.exchange||'')}</small></button>`).join('')||'<div class="mydash-empty">No matching instruments.</div>';c.hidden=false;if(i)i.setAttribute('aria-expanded','true');}
function mdChooseSuggestion(sym){const i=document.getElementById('md-symbol-query');if(i)i.value=sym;const l=document.getElementById('md-symbol-suggestions');if(l)l.hidden=true;if(i)i.setAttribute('aria-expanded','false');}
async function mdAddSelectedSymbol(){const i=document.getElementById('md-symbol-query'),sym=(i?.value||'').trim().toUpperCase();if(!sym)return;const found=_mdSuggestions.find(x=>x.symbol===sym);if(_mdSuggestions.length&&!found){alert('Choose a symbol from the suggestions.');return;}const r=await api('watchlist_add',{symbol:sym});if(r&&r.ok){if(i)i.value='';_mdSuggestions=[];const d=await api('watchlist_get',{});_mdData.watchlist=d;mdRenderWatchlist(d.items||[]);}else alert(r?.error||'Could not add this symbol.');}
async function mdRemoveSymbol(sym){const r=await api('watchlist_remove',{symbol:sym});if(r&&r.ok){const d=await api('watchlist_get',{});_mdData.watchlist=d;mdRenderWatchlist(d.items||[]);}}
function openAdvisorReport(symbol,horizon){window._pendingAdvisorReport={symbol,horizon};nav('advisor');}
document.addEventListener('DOMContentLoaded',mdSearchInit);
"""
