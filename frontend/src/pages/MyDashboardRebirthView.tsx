import React, { useState, useEffect } from 'react';
import type { PortfolioHolding } from '../types/market';
import { 
  PieChart, ChevronRight, AlertTriangle, 
  Bookmark, Sparkles, Newspaper, ArrowRight, Zap, CheckCircle2, PlusCircle, TrendingUp, TrendingDown,
  FileText
} from 'lucide-react';
import { InstitutionalDossierModal } from '../components/InstitutionalDossierModal';

interface Props {
  holdings?: PortfolioHolding[];
  onOpenOrderModal: (symbol: string, price: number, side: 'BUY' | 'SELL') => void;
  onNavigate: (route: any) => void;
}

export const MyDashboardRebirthView: React.FC<Props> = ({ 
  onOpenOrderModal, 
  onNavigate 
}) => {
  const [marketScope, setMarketScope] = useState<'INDIAN' | 'GLOBAL'>('INDIAN');
  const [opportunityHorizon, setOpportunityHorizon] = useState<'all' | 'intraday' | 'swing' | 'short-term' | 'long-term'>('all');
  const [newsType, setNewsType] = useState<'portfolio' | 'global'>('portfolio');
  const [expandedNewsId, setExpandedNewsId] = useState<string | null>(null);

  // Dedicated Publication-Grade Dossier Modal
  const [dossierSymbol, setDossierSymbol] = useState<string | null>(null);
  const [dossierHorizon, setDossierHorizon] = useState<string | undefined>(undefined);
  const [isDossierOpen, setIsDossierOpen] = useState<boolean>(false);
  const [deskNotices, setDeskNotices] = useState<Record<string, string>>({});

  // Exact V1 Database Portfolio Figures
  const [portfolioMetrics, setPortfolioMetrics] = useState({
    marketValue: 95625.25,
    unrealizedPnL: -131.35,
    unrealizedPct: -0.14,
    invested: 95756.60,
  });

  // BENCHMARK NIFTY 50 COMPARISON METRICS
  const niftyBenchmark = {
    changePct: -0.77,
    alpha: +0.63, // Portfolio (-0.14%) vs Nifty (-0.77%) -> Outperforming by +0.63%
    status: 'Outperforming Benchmark',
  };

  const [indianIndices, setIndianIndices] = useState<Array<{ name: string; ltp: number; chgPct: number; unit: string; date?: string }>>([]);
  const [globalIndices, setGlobalIndices] = useState<Array<{ name: string; ltp: number; chgPct: number; unit: string; date?: string }>>([]);
  const [marketUpdatedAt, setMarketUpdatedAt] = useState<string>('');

  const [actionAlerts, setActionAlerts] = useState<Array<{ id: string; rank: number; type: 'danger' | 'warn' | 'success'; symbol: string; text: string; cmp: number }>>([]);

  const [portfolioInsights, setPortfolioInsights] = useState({
    positionsCount: 0,
    largestGainer: { symbol: '—', pnl: 0 },
    positionToReview: { symbol: '—', pnl: 0 }
  });

  const [watchlist, setWatchlist] = useState<any[]>([]);
  const [opportunities, setOpportunities] = useState<any[]>([]);
  const [loadingOpps, setLoadingOpps] = useState<boolean>(true);
  const [hmmRegime, setHmmRegime] = useState<{ p_bull: number; p_chop: number; p_crisis: number; smooth_risk_mult: number } | null>(null);
  const [killSwitchActive, setKillSwitchActive] = useState<boolean>(false);
  const [globalCredit, setGlobalCredit] = useState<Record<string, { value: number; chg_5d_pct: number }>>({});

  const [portfolioNews, setPortfolioNews] = useState<any[]>([]);
  const [globalNews, setGlobalNews] = useState<any[]>([]);

  // LIVE FETCH LOGIC
  useEffect(() => {
    // 1. Fetch LIVE Indian & Global market context + V2.6 HMM Regime & Global Credit Contagion
    fetch('/api/v2/market_context')
      .then(res => res.json())
      .then(d => {
        if (!d || d.status !== 'success') return;
        if (Array.isArray(d.indian) && d.indian.length > 0) setIndianIndices(d.indian);
        if (Array.isArray(d.global) && d.global.length > 0) setGlobalIndices(d.global);
        if (d.updated_at) setMarketUpdatedAt(d.updated_at);
        if (d.hmm_regime) setHmmRegime(d.hmm_regime);
        if (d.global_credit) setGlobalCredit(d.global_credit);
      })
      .catch(() => {});

    // 2. Fetch live Multi-Horizon Opportunities directly from Unified V2.6 Autonomous Brain
    setLoadingOpps(true);
    fetch('/api/v2/brain/opportunities?horizon=all&limit_per_desk=6&risk=balanced')
      .then(res => res.json())
      .then(v2Data => {
        if (v2Data && Array.isArray(v2Data.opportunities)) {
          setOpportunities(v2Data.opportunities);
        }
        if (v2Data && v2Data.desk_notices) {
          setDeskNotices(v2Data.desk_notices);
        }
        if (v2Data && v2Data.hmm_regime) {
          setHmmRegime(v2Data.hmm_regime);
        }
        if (v2Data && (v2Data.kill_switch_active || v2Data.user_risk_settings?.kill_switch)) {
          setKillSwitchActive(true);
        }
      })
      .catch(() => {})
      .finally(() => setLoadingOpps(false));

    // 3. Fetch live portfolio summary, holdings, watchlist & news
    fetch('/api/dashboard_home_data')
      .then(res => res.json())
      .then(d => {
        if (!d || !d.ok) return;

        // Portfolio sync
        if (d.portfolio) {
          const pf = d.portfolio;
          const positions = pf.positions || [];
          const mv = Number(pf.total_exposure || positions.reduce((a: any, p: any) => a + Number(p.cmp || p.entry_price || 0) * Number(p.shares || 0), 0));
          const inv = Number(pf.total_invested || 0);
          const pnl = Number(pf.unrealized_pnl || (mv - inv));
          const pct = inv ? (pnl / inv) * 100 : 0;

          setPortfolioMetrics({
            marketValue: mv || 0,
            unrealizedPnL: pnl || 0,
            unrealizedPct: pct || 0,
            invested: inv || 0,
          });

          // Compute exact live insights and disciplined (zero-panic) action alerts
          if (positions.length > 0) {
            let maxGainer = positions[0];
            let maxLoser = positions[0];
            positions.forEach((p: any) => {
              if (Number(p.unrealized_pnl || 0) > Number(maxGainer.unrealized_pnl || 0)) maxGainer = p;
              if (Number(p.unrealized_pnl || 0) < Number(maxLoser.unrealized_pnl || 0)) maxLoser = p;
            });
            setPortfolioInsights({
              positionsCount: positions.length,
              largestGainer: { symbol: maxGainer.symbol, pnl: Number(maxGainer.unrealized_pnl || 0) },
              positionToReview: { symbol: maxLoser.symbol, pnl: Number(maxLoser.unrealized_pnl || 0) }
            });

            // Disciplined Institutional Action Alerts (ZERO unnecessary panic):
            // 1. Stop breached (CMP <= SL) -> Critical
            // 2. Stop within <= 2.0% -> Warning (healthy 5%+ stops do NOT trigger alerts!)
            // 3. Target 1 reached (>= 99% of T1) -> Calm positive harvest action
            // 4. Portfolio drawdown <= -3.0% -> Portfolio risk review (NEVER alert on gains!)
            const realAlerts: Array<{ id: string; rank: number; type: 'danger' | 'warn' | 'success'; symbol: string; text: string; cmp: number }> = [];
            positions.forEach((p: any) => {
              const cmp = Number(p.cmp || 0);
              const sl = Number(p.stop_loss || 0);
              const t1 = Number(p.target_1 || p.target || 0);
              if (cmp > 0 && sl > 0) {
                const distPct = ((cmp - sl) / cmp) * 100;
                if (distPct <= 0) {
                  realAlerts.push({
                    id: `al-breach-${p.symbol}`,
                    rank: 0,
                    type: 'danger',
                    symbol: p.symbol,
                    text: `Stop breached · CMP ₹${cmp.toFixed(2)} below stop ₹${sl.toFixed(2)}`,
                    cmp,
                  });
                } else if (distPct <= 2.0) {
                  realAlerts.push({
                    id: `al-near-${p.symbol}`,
                    rank: 1,
                    type: 'warn',
                    symbol: p.symbol,
                    text: `Within ${distPct.toFixed(2)}% of structural stop ₹${sl.toFixed(2)}`,
                    cmp,
                  });
                }
              }
              if (cmp > 0 && t1 > 0 && cmp >= t1 * 0.99) {
                realAlerts.push({
                  id: `al-t1-${p.symbol}`,
                  rank: 2,
                  type: 'success',
                  symbol: p.symbol,
                  text: `Target 1 (₹${t1.toFixed(2)}) reached · Harvest 50% & trail stop to cost`,
                  cmp,
                });
              }
            });

            if (pct <= -3.0) {
              realAlerts.push({
                id: 'al-pf-dd',
                rank: 1,
                type: 'danger',
                symbol: 'Portfolio Drawdown',
                text: `Unrealized drawdown is ${pct.toFixed(2)}% — review exposure`,
                cmp: 0,
              });
            }

            realAlerts.sort((a, b) => a.rank - b.rank);
            setActionAlerts(realAlerts);
          } else {
            setActionAlerts([]);
          }
        }

        // Live Watchlist sync from database
        if (d.watchlist && d.watchlist.items && d.watchlist.items.length > 0) {
          const wl = d.watchlist.items.map((w: any) => {
            const price = Number(w.price || 0);
            const pct = Number(w.change_pct || 0);
            const chg = pct ? (price - (price / (1 + pct / 100))) : 0;
            return {
              symbol: w.symbol,
              name: w.name || w.symbol,
              price: price,
              change_pct: pct,
              ltp: price,
              change: chg,
              pct: pct
            };
          });
          setWatchlist(wl);
        }

        // Live News sync from database (market.news)
        if (d.market && Array.isArray(d.market.news) && d.market.news.length > 0) {
          const heldSymbols = new Set((d.portfolio?.positions || []).map((p: any) => String(p.symbol || '').toUpperCase()));
          
          const formatStory = (n: any, idx: number) => {
            const sc = Number(n.score || 0);
            const sentiment = sc >= 0.1 ? 'BULLISH' : sc <= -0.1 ? 'BEARISH' : 'NEUTRAL';
            return {
              id: `news-${idx}-${n.symbol}`,
              symbol: n.symbol || 'MARKET',
              source: n.source || 'Media Wire',
              time: n.published_at || '',
              title: n.title,
              sentiment: sentiment as 'BULLISH' | 'BEARISH' | 'NEUTRAL',
              category: n.impact_label || (sentiment === 'BULLISH' ? 'Positive Catalyst' : sentiment === 'BEARISH' ? 'Downside Risk' : 'Market Event'),
              why_it_matters: n.why_it_matters || n.snippet || 'Key operational or price development.',
              quant_check: n.quant_check || 'Price action tracked against key moving averages and support levels.'
            };
          };

          const pNews = d.market.news.filter((n: any) => heldSymbols.has(String(n.symbol || '').toUpperCase()));
          const finalPortfolioNews = pNews.length > 0 ? pNews : d.market.news;
          setPortfolioNews(finalPortfolioNews.slice(0, 10).map(formatStory));

          // Global / Market news
          const gNews = d.market.news.slice(0, 12).map(formatStory);
          setGlobalNews(gNews);
        }
      })
      .catch(() => {});
  }, []);

  const toggleNewsIntel = (id: string) => {
    setExpandedNewsId(expandedNewsId === id ? null : id);
  };

  const filteredOpportunities = opportunityHorizon === 'all' 
    ? opportunities 
    : opportunities.filter(o => o.horizon.toLowerCase() === opportunityHorizon.toLowerCase());

  return (
    <div className="space-y-6">
      
      {/* HEADER */}
      <div>
        <h1 className="text-2xl font-black font-heading text-slate-900 tracking-tight">
          Dashboard
        </h1>
      </div>

      {/* TOP 2-COLUMN GRID: PORTFOLIO WITH BENCHMARK COMPARISON (LEFT) & MARKET CONTEXT (RIGHT) */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        
        {/* SECTION 1: PORTFOLIO WITH NIFTY 50 BENCHMARK COMPARISON */}
        <div className="bg-white p-6 rounded-2xl border border-slate-200 shadow-sm flex flex-col justify-between space-y-4">
          <div>
            <div className="flex justify-between items-center border-b border-slate-100 pb-3 mb-4">
              <div className="flex items-center gap-2">
                <PieChart className="w-5 h-5 text-blue-600" />
                <h2 className="font-heading font-black text-base text-slate-900">Portfolio</h2>
              </div>
              <button
                onClick={() => onNavigate('demat-portfolio')}
                className="text-xs font-bold text-blue-600 hover:text-blue-700 bg-blue-50 px-3 py-1.5 rounded-lg flex items-center gap-1 transition">
                View positions <ChevronRight className="w-3.5 h-3.5" />
              </button>
            </div>

            <div className="grid grid-cols-3 gap-3">
              <div className="p-3 bg-slate-50 rounded-xl border border-slate-100">
                <span className="text-[10px] font-bold text-slate-400 uppercase tracking-wider block">Market value</span>
                <div className="text-lg font-black font-mono text-slate-900 mt-0.5">
                  ₹{portfolioMetrics.marketValue.toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
                </div>
              </div>
              <div className="p-3 bg-slate-50 rounded-xl border border-slate-100">
                <span className="text-[10px] font-bold text-slate-400 uppercase tracking-wider block">Unrealized P&L</span>
                <div className={`text-lg font-black font-mono mt-0.5 ${portfolioMetrics.unrealizedPnL >= 0 ? 'text-emerald-600' : 'text-red-600'}`}>
                  {portfolioMetrics.unrealizedPnL >= 0 ? '+' : '−'}₹{Math.abs(portfolioMetrics.unrealizedPnL).toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
                </div>
                <span className={`text-[10px] font-bold ${portfolioMetrics.unrealizedPnL >= 0 ? 'text-emerald-600' : 'text-red-600'}`}>
                  ({portfolioMetrics.unrealizedPct >= 0 ? '+' : '−'}{Math.abs(portfolioMetrics.unrealizedPct).toFixed(2)}%)
                </span>
              </div>
              <div className="p-3 bg-slate-50 rounded-xl border border-slate-100">
                <span className="text-[10px] font-bold text-slate-400 uppercase tracking-wider block">Invested</span>
                <div className="text-lg font-black font-mono text-slate-900 mt-0.5">
                  ₹{portfolioMetrics.invested.toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
                </div>
              </div>
            </div>
          </div>
        </div>

        {/* SECTION 2: MARKET CONTEXT (INDIAN / GLOBAL) */}
        <div className="bg-white p-6 rounded-2xl border border-slate-200 shadow-sm space-y-4">
          <div className="flex justify-between items-center border-b border-slate-100 pb-3">
            <div className="flex items-center gap-2 flex-wrap">
              <h2 className="font-heading font-black text-base text-slate-900">Market context</h2>
              <button 
                onClick={() => onNavigate('market-command')}
                className="text-xs font-bold text-blue-600 hover:underline">
                Market Overview →
              </button>
              {marketUpdatedAt && (
                <span className="text-[10px] font-mono text-slate-400">· Live {marketUpdatedAt}</span>
              )}
            </div>
            
            <div className="flex items-center gap-1 bg-slate-100 p-1 rounded-xl">
              <button
                onClick={() => setMarketScope('INDIAN')}
                className={`px-3 py-1 text-xs font-bold rounded-lg transition ${
                  marketScope === 'INDIAN' ? 'bg-blue-600 text-white shadow-sm' : 'text-slate-600 hover:text-slate-900'
                }`}>
                INDIAN
              </button>
              <button
                onClick={() => setMarketScope('GLOBAL')}
                className={`px-3 py-1 text-xs font-bold rounded-lg transition ${
                  marketScope === 'GLOBAL' ? 'bg-blue-600 text-white shadow-sm' : 'text-slate-600 hover:text-slate-900'
                }`}>
                GLOBAL
              </button>
            </div>
          </div>

          {marketScope === 'INDIAN' ? (
            <div className="grid grid-cols-2 sm:grid-cols-3 gap-2 font-mono text-xs">
              {indianIndices.map(idx => (
                <div key={idx.name} className="p-2.5 bg-slate-50/70 rounded-lg border border-slate-200 flex flex-col justify-between">
                  <span className="text-[11px] text-slate-600 font-sans font-bold">{idx.name}</span>
                  <div className="mt-1 flex items-baseline justify-between">
                    <strong className="text-slate-900 font-mono text-xs">
                      {idx.ltp.toLocaleString('en-IN', { minimumFractionDigits: 2 })}
                    </strong>
                    <span className={`text-[10px] font-bold ${idx.chgPct >= 0 ? 'text-emerald-600' : 'text-red-600'}`}>
                      {idx.chgPct >= 0 ? '+' : ''}{idx.chgPct.toFixed(2)}%
                    </span>
                  </div>
                </div>
              ))}
            </div>
          ) : (
            <div className="grid grid-cols-2 sm:grid-cols-3 gap-2 font-mono text-xs">
              {globalIndices.map(g => (
                <div key={g.name} className="p-2.5 bg-slate-50/70 rounded-lg border border-slate-200 flex flex-col justify-between">
                  <span className="text-[11px] text-slate-600 font-sans font-bold">{g.name}</span>
                  <div className="mt-1 flex items-baseline justify-between">
                    <strong className="text-slate-900 font-mono text-xs">
                      {g.ltp.toLocaleString('en-IN', { minimumFractionDigits: 2 })}
                    </strong>
                    <span className={`text-[10px] font-bold ${g.chgPct >= 0 ? 'text-emerald-600' : 'text-red-600'}`}>
                      {g.chgPct >= 0 ? '+' : ''}{g.chgPct.toFixed(2)}%
                    </span>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* HERO OPPORTUNITY BANNER (DYNAMIC #1 HIGHEST-CONVICTION PICK FROM UNIFIED AUTONOMOUS BRAIN) */}
      {(() => {
        if (loadingOpps) {
          return (
            <div className="bg-slate-50 border border-slate-200 rounded-2xl p-6 text-xs font-mono text-slate-500">
              Selecting top institutional setup from Unified Autonomous Brain...
            </div>
          );
        }
        const bestOp = [...opportunities].sort((a, b) => {
          const convDiff = Number(b.conviction_pct || 0) - Number(a.conviction_pct || 0);
          if (convDiff !== 0) return convDiff;
          return Number(b.rr || 0) - Number(a.rr || 0);
        })[0];

        if (!bestOp) {
          return (
            <div className={`${killSwitchActive ? 'bg-rose-50 border-rose-300' : 'bg-slate-50 border-slate-200'} border rounded-2xl p-6 flex items-center justify-between gap-4`}>
              <div className="flex items-center gap-4">
                <div className={`w-11 h-11 rounded-xl ${killSwitchActive ? 'bg-rose-600 text-white' : 'bg-slate-200 text-slate-700'} flex items-center justify-center shrink-0`}>
                  {killSwitchActive ? <AlertTriangle className="w-5 h-5" /> : <CheckCircle2 className="w-5 h-5" />}
                </div>
                <div>
                  <h2 className="font-heading font-black text-base text-slate-900">
                    {killSwitchActive ? 'Capital Kill-Switch Active — Deployments Paused' : 'Capital Protected — Cash Is a Position Today'}
                  </h2>
                  <p className="text-xs text-slate-600 mt-0.5">
                    {killSwitchActive
                      ? 'V2 Autonomous Brain has halted all new entries because your Shield Risk Kill-Switch is enabled.'
                      : 'No symbol cleared all institutional conviction and risk-reward floors across Swing, Short-Term, and Long-Term desks today.'}
                  </p>
                </div>
              </div>
              {killSwitchActive && (
                <button
                  onClick={() => onNavigate('shield-risk-engine')}
                  className="bg-rose-600 hover:bg-rose-700 text-white font-bold text-xs px-4 py-2.5 rounded-xl shrink-0 transition"
                >
                  Manage Kill-Switch
                </button>
              )}
            </div>
          );
        }

        const ep = bestOp.execution_plan || {};
        const entryPx = Number(ep.entryPrice ?? bestOp.entry ?? 0);
        const targetPx = Number(ep.target1 ?? bestOp.target1 ?? 0);
        const stopPx = Number(ep.stopLoss ?? bestOp.stop_loss ?? 0);
        const targetPct = ep.target1Pct != null
          ? Number(ep.target1Pct)
          : entryPx > 0 ? ((targetPx - entryPx) / entryPx) * 100 : 0;
        const stopPct = ep.riskPct != null
          ? Number(ep.riskPct)
          : entryPx > 0 ? ((entryPx - stopPx) / entryPx) * 100 : 0;
        const rrVal = ep.rrRatio ?? bestOp.rr ?? '2.00';
        const convVal = Number(bestOp.conviction_pct ?? 85);
        const thesisText = bestOp.plain_english_story || bestOp.fit_reason || '';
        const hyCredit = globalCredit?.US_HY_CREDIT_HEALTH;
        const cuAu = globalCredit?.COPPER_GOLD_RATIO;

        return (
          <div className="space-y-3">
            {/* V2.6 UNIFIED BRAIN LIVE REGIME & CREDIT TELEMETRY STRIP */}
            {hmmRegime && (
              <div className="bg-slate-900 text-white rounded-xl px-4 py-2.5 flex flex-wrap items-center justify-between gap-3 text-xs">
                <div className="flex flex-wrap items-center gap-2.5">
                  <span className="px-2 py-0.5 rounded bg-emerald-500/20 text-emerald-300 border border-emerald-500/30 font-mono font-bold text-[10px]">
                    V2.6 UNIFIED BRAIN
                  </span>
                  <span className="font-mono text-slate-300">
                    HMM Regime:{' '}
                    <strong className={hmmRegime.p_bull >= 0.55 ? 'text-emerald-400' : hmmRegime.p_crisis >= 0.35 ? 'text-rose-400' : 'text-amber-300'}>
                      {hmmRegime.p_bull >= 0.55 ? `BULL ${(hmmRegime.p_bull * 100).toFixed(0)}%` : hmmRegime.p_crisis >= 0.35 ? `CRISIS ${(hmmRegime.p_crisis * 100).toFixed(0)}%` : `CHOP ${(hmmRegime.p_chop * 100).toFixed(0)}%`}
                    </strong>
                    {' '}· Risk Budget <strong className="text-white">{hmmRegime.smooth_risk_mult.toFixed(2)}x</strong>
                  </span>
                </div>
                <div className="flex flex-wrap items-center gap-3 font-mono text-[11px] text-slate-300">
                  {hyCredit && (
                    <span>US Credit (HYG/IEF): <strong className={hyCredit.chg_5d_pct >= 0 ? 'text-emerald-400' : 'text-rose-400'}>{hyCredit.chg_5d_pct >= 0 ? '+' : ''}{hyCredit.chg_5d_pct}%</strong></span>
                  )}
                  {cuAu && (
                    <span>Cu/Au: <strong className={cuAu.chg_5d_pct >= 0 ? 'text-emerald-400' : 'text-amber-300'}>{cuAu.chg_5d_pct >= 0 ? '+' : ''}{cuAu.chg_5d_pct}%</strong></span>
                  )}
                  <button
                    onClick={() => onNavigate('shield-risk-engine')}
                    className="text-[10px] font-bold px-2 py-0.5 rounded bg-white/10 hover:bg-white/20 text-white transition"
                  >
                    Shield & HRP →
                  </button>
                </div>
              </div>
            )}

          <div className="bg-gradient-to-r from-white via-emerald-50/30 to-emerald-50/60 border-2 border-emerald-300 rounded-2xl p-6 shadow-sm flex flex-col md:flex-row justify-between items-start md:items-center gap-4">
            <div className="flex items-start md:items-center gap-4">
              <div className="w-12 h-12 rounded-xl bg-emerald-100 text-emerald-700 flex items-center justify-center shrink-0">
                <Zap className="w-6 h-6" />
              </div>
              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <h2 className="font-heading font-black text-xl text-slate-900">{bestOp.symbol}</h2>
                  <span className="text-xs text-slate-500">({bestOp.name || bestOp.symbol})</span>
                  <span className="text-[11px] bg-emerald-600 text-white font-bold px-2.5 py-0.5 rounded-full flex items-center gap-1">
                    <Sparkles className="w-3 h-3" /> {convVal}% Conviction · {bestOp.horizon_label || bestOp.horizon}
                  </span>
                  {bestOp.hrp_weight_pct != null && (
                    <span className="text-[10px] font-mono font-bold bg-indigo-100 text-indigo-800 px-2 py-0.5 rounded-full">
                      HRP {bestOp.hrp_weight_pct}%
                    </span>
                  )}
                  {ep.holdDays != null && (
                    <span className="text-[10px] font-mono font-bold bg-slate-100 text-slate-700 px-2 py-0.5 rounded-full">
                      ~{ep.holdDays}d Diffusion ({ep.sellDate})
                    </span>
                  )}
                </div>
                <div className="flex flex-wrap gap-4 text-xs text-slate-500 mt-1.5 font-mono">
                  <span>Entry: <strong className="text-slate-900">₹{entryPx.toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}</strong></span>
                  <span>Target: <strong className="text-emerald-600">₹{targetPx.toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })} (+{targetPct.toFixed(1)}%)</strong></span>
                  <span>SL: <strong className="text-red-600">₹{stopPx.toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })} (-{stopPct.toFixed(1)}%)</strong></span>
                  <span>R:R: <strong className="text-blue-600">1 : {rrVal}</strong></span>
                  {bestOp.avwap != null && <span>AVWAP: <strong className="text-indigo-700">₹{Number(bestOp.avwap).toFixed(2)}</strong></span>}
                </div>
                <p className="text-xs text-slate-600 mt-2 max-w-2xl leading-relaxed">{thesisText}</p>
              </div>
            </div>
            <div className="flex flex-wrap sm:flex-nowrap items-center gap-2 shrink-0">
              <button
                onClick={() => {
                  localStorage.setItem('vprof_advisor_symbol', bestOp.symbol);
                  localStorage.setItem('vprof_advisor_v2_opp', JSON.stringify(bestOp));
                  onNavigate('ai-advisor');
                }}
                className="bg-white border border-slate-200 hover:bg-slate-50 text-slate-800 font-bold text-xs px-4 py-3 rounded-xl flex items-center gap-1.5 transition shadow-sm">
                <Sparkles className="w-3.5 h-3.5 text-emerald-600" /> Advisor Plan
              </button>
              <button
                onClick={() => onOpenOrderModal(bestOp.symbol, entryPx, 'BUY')}
                className="bg-emerald-600 hover:bg-emerald-700 text-white font-bold text-sm px-6 py-3 rounded-xl flex items-center gap-2 shadow-lg shadow-emerald-600/20 shrink-0 transition">
                <PlusCircle className="w-4 h-4" /> Execute Trade Now
              </button>
            </div>
          </div>
          </div>
        );
      })()}

      {/* SECTION 4: ACTION REQUIRED & SECTION 6: PORTFOLIO INSIGHTS */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        
        {/* SECTION 4: ACTION REQUIRED (DISCIPLINED RISK & TARGET MONITOR) */}
        <div className="bg-white p-6 rounded-2xl border border-slate-200 shadow-sm space-y-4">
          <div className="flex items-center justify-between border-b border-slate-100 pb-3">
            <div className="flex items-center gap-2">
              {actionAlerts.length === 0 ? (
                <CheckCircle2 className="w-5 h-5 text-emerald-600" />
              ) : (
                <AlertTriangle className="w-5 h-5 text-amber-500" />
              )}
              <h2 className="font-heading font-black text-base text-slate-900">Action required</h2>
            </div>
            {actionAlerts.length === 0 ? (
              <span className="text-[11px] font-bold text-emerald-700 bg-emerald-50 border border-emerald-200 px-2.5 py-1 rounded-lg">
                All Clear · 0 Alerts
              </span>
            ) : (
              <span className="text-[11px] font-bold text-amber-700 bg-amber-50 border border-amber-200 px-2.5 py-1 rounded-lg">
                {actionAlerts.length} {actionAlerts.length === 1 ? 'Action' : 'Actions'} Active
              </span>
            )}
          </div>

          {actionAlerts.length === 0 ? (
            <div className="p-4 bg-emerald-50/60 border border-emerald-200 rounded-xl flex items-start gap-3">
              <CheckCircle2 className="w-5 h-5 text-emerald-600 shrink-0 mt-0.5" />
              <div>
                <strong className="text-xs font-bold text-emerald-950 block">All Open Positions Protected</strong>
                <span className="text-xs text-emerald-800/90 leading-relaxed">
                  Every active position is trading safely above its structural stop loss (more than 2% buffer). No immediate intervention required.
                </span>
              </div>
            </div>
          ) : (
            <div className="space-y-3">
              {actionAlerts.map((al) => {
                const isDanger = al.type === 'danger';
                const isSuccess = al.type === 'success';
                return (
                  <div
                    key={al.id}
                    className={`p-3.5 rounded-xl flex justify-between items-center border ${
                      isDanger
                        ? 'bg-rose-50/70 border-rose-200'
                        : isSuccess
                        ? 'bg-emerald-50/70 border-emerald-200'
                        : 'bg-amber-50/60 border-amber-200'
                    }`}
                  >
                    <div>
                      <strong className="text-xs font-bold text-slate-900 block">{al.symbol}</strong>
                      <span className="text-xs text-slate-600">{al.text}</span>
                    </div>
                    <button
                      onClick={() => onNavigate('demat-portfolio')}
                      className={`${
                        isDanger
                          ? 'bg-rose-600 hover:bg-rose-700'
                          : isSuccess
                          ? 'bg-emerald-600 hover:bg-emerald-700'
                          : 'bg-amber-600 hover:bg-amber-700'
                      } text-white font-bold text-xs px-3 py-1.5 rounded-lg transition shrink-0 ml-2 shadow-sm flex items-center gap-1`}
                    >
                      Review position <ChevronRight className="w-3.5 h-3.5" />
                    </button>
                  </div>
                );
              })}
            </div>
          )}
        </div>

        {/* SECTION 6: YOUR PORTFOLIO INSIGHT */}
        <div className="bg-white p-6 rounded-2xl border border-slate-200 shadow-sm space-y-4">
          <div className="flex items-center justify-between border-b border-slate-100 pb-3">
            <div className="flex items-center gap-2">
              <Sparkles className="w-5 h-5 text-blue-600" />
              <h2 className="font-heading font-black text-base text-slate-900">Your portfolio insight</h2>
            </div>
            <span className="text-xs text-slate-400 font-mono">Real-time Analytics</span>
          </div>

          <div className="space-y-2.5 text-xs text-slate-700">
            <div className="p-3 bg-slate-50 rounded-xl border border-slate-100">
              Your portfolio has {portfolioInsights.positionsCount} open positions and unrealized P&L of{' '}
              <strong className={`font-mono font-bold ${portfolioMetrics.unrealizedPnL >= 0 ? 'text-emerald-600' : 'text-red-600'}`}>
                {portfolioMetrics.unrealizedPnL >= 0 ? '+' : '−'}₹{Math.abs(portfolioMetrics.unrealizedPnL).toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
              </strong>.
            </div>
            <div className="p-3 bg-emerald-50/60 rounded-xl border border-emerald-100">
              Largest positive contributor: <strong className="text-slate-900 font-bold">{portfolioInsights.largestGainer.symbol}</strong> (+₹{portfolioInsights.largestGainer.pnl.toFixed(2)}).
            </div>
            <div className="p-3 bg-amber-50/60 rounded-xl border border-amber-100">
              Position to review: <strong className="text-slate-900 font-bold">{portfolioInsights.positionToReview.symbol}</strong> ({portfolioInsights.positionToReview.pnl < 0 ? '−' : '+'}₹{Math.abs(portfolioInsights.positionToReview.pnl).toFixed(2)}).
            </div>
          </div>
        </div>

      </div>

      {/* SECTION 5: OPPORTUNITIES FOR YOU */}
      <div className="bg-white p-6 rounded-2xl border border-slate-200 shadow-sm space-y-4">
        <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-4 border-b border-slate-100 pb-3">
          <div>
            <h2 className="font-heading font-black text-base text-slate-900">Opportunities for you</h2>
            <p className="text-xs text-slate-500">Current tracked setups checked against your portfolio</p>
          </div>

          {/* HORIZON FILTER BUTTONS (3 Dedicated Native Desks) */}
          <div className="flex flex-wrap gap-1 bg-slate-100 p-1 rounded-xl">
            {(['all', 'swing', 'short-term', 'long-term'] as const).map((h) => (
              <button
                key={h}
                onClick={() => setOpportunityHorizon(h)}
                className={`px-3 py-1 text-xs font-bold rounded-lg uppercase transition ${
                  opportunityHorizon === h ? 'bg-blue-600 text-white shadow-sm' : 'text-slate-600 hover:text-slate-900'
                }`}>
                {h}
              </button>
            ))}
          </div>
        </div>

        {loadingOpps ? (
          <div className="p-6 rounded-xl bg-slate-50 border border-slate-200 text-center text-xs text-slate-500 font-mono">
            Syncing live institutional setups from Unified Autonomous Brain...
          </div>
        ) : filteredOpportunities.length === 0 ? (
          <div className="p-6 rounded-xl bg-slate-50 border border-slate-200 text-center space-y-1.5">
            <div className="text-sm font-bold text-slate-800">
              Capital Protected — No Qualified {opportunityHorizon.toUpperCase()} Setups Today
            </div>
            <p className="text-xs text-slate-500 max-w-xl mx-auto">
              {deskNotices[opportunityHorizon] || 'Our Autonomous Brain only surfaces setups that pass strict institutional conviction and risk-reward floors. Check another horizon tab or wait for the next clean reset.'}
            </p>
          </div>
        ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {filteredOpportunities.map((op) => (
            <div key={op.id} className="p-4 bg-slate-50 rounded-xl border border-slate-200 flex flex-col justify-between space-y-3">
              <div>
                <div className="flex justify-between items-start">
                  <div>
                    <strong className="font-heading font-black text-sm text-slate-900">{op.symbol}</strong>
                    <span className="text-xs text-slate-400 block">{op.horizon_label} · {op.status_label}</span>
                  </div>
                  <span className="text-[10px] font-bold bg-blue-100 text-blue-800 uppercase px-2 py-0.5 rounded">
                    {op.horizon}
                  </span>
                </div>
                <p className="text-xs text-slate-600 mt-2">{op.fit_reason}</p>
                <div className="flex flex-wrap gap-x-4 gap-y-1 text-xs font-mono mt-2 text-slate-500">
                  <span>Entry: <strong className="text-slate-900">₹{op.entry.toFixed(2)}</strong></span>
                  <span>Target: <strong className="text-emerald-600">₹{op.target1.toFixed(2)}</strong></span>
                  <span>Stop: <strong className="text-red-600">₹{op.stop_loss.toFixed(2)}</strong></span>
                  <span>R/R: <strong className="text-blue-600 font-bold">{op.rr}</strong></span>
                </div>
                <div className="flex flex-wrap items-center gap-1.5 mt-2">
                  {op.hrp_weight_pct != null && (
                    <span className="text-[10px] font-mono font-bold bg-indigo-50 text-indigo-700 border border-indigo-200 px-1.5 py-0.5 rounded">
                      HRP {op.hrp_weight_pct}%
                    </span>
                  )}
                  {op.execution_plan?.holdDays != null && (
                    <span className="text-[10px] font-mono font-semibold bg-white text-slate-600 border border-slate-200 px-1.5 py-0.5 rounded">
                      ~{op.execution_plan.holdDays}d ({op.execution_plan.sellDate})
                    </span>
                  )}
                  {op.avwap != null && (
                    <span className="text-[10px] font-mono font-semibold bg-white text-slate-600 border border-slate-200 px-1.5 py-0.5 rounded">
                      AVWAP ₹{Number(op.avwap).toFixed(0)}
                    </span>
                  )}
                  {op.volume_profile?.poc != null && (
                    <span className="text-[10px] font-mono font-semibold bg-white text-slate-600 border border-slate-200 px-1.5 py-0.5 rounded">
                      POC ₹{Number(op.volume_profile.poc).toFixed(0)}
                    </span>
                  )}
                </div>
              </div>

              <div className="flex flex-wrap sm:flex-nowrap gap-2 pt-1 border-t border-slate-200/60">
                <button
                  onClick={() => onOpenOrderModal(op.symbol, op.entry, 'BUY')}
                  className="flex-1 bg-emerald-600 hover:bg-emerald-700 text-white font-bold text-xs py-2 rounded-lg transition flex items-center justify-center gap-1.5 shadow-sm">
                  Deploy Setup <ArrowRight className="w-3.5 h-3.5" />
                </button>
                <button
                  onClick={() => {
                    localStorage.setItem('vprof_advisor_symbol', op.symbol);
                    localStorage.setItem('vprof_advisor_v2_opp', JSON.stringify(op));
                    onNavigate('ai-advisor');
                  }}
                  className="bg-white border border-slate-200 hover:bg-slate-50 text-slate-700 font-bold text-xs px-3 py-2 rounded-lg transition flex items-center gap-1">
                  <Sparkles className="w-3.5 h-3.5 text-emerald-600" />
                  Advisor Plan
                </button>
                <button
                  onClick={() => {
                    setDossierSymbol(op.symbol);
                    setDossierHorizon(op.horizon);
                    setIsDossierOpen(true);
                  }}
                  className="bg-blue-50 border border-blue-200 hover:bg-blue-100 text-blue-700 font-bold text-xs px-3 py-2 rounded-lg transition flex items-center gap-1 shadow-sm">
                  <FileText className="w-3.5 h-3.5 text-blue-600" />
                  2-Page Dossier
                </button>
              </div>
            </div>
          ))}
        </div>
        )}
      </div>

      {/* SECTION 7: WATCHLIST & SECTION 8: RELEVANT NEWS WITH BEARISH / BULLISH PILLS */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        
        {/* WATCHLIST */}
        <div className="bg-white p-6 rounded-2xl border border-slate-200 shadow-sm space-y-4">
          <div className="flex justify-between items-center border-b border-slate-100 pb-3">
            <div className="flex items-center gap-2">
              <Bookmark className="w-5 h-5 text-blue-600" />
              <div>
                <h2 className="font-heading font-black text-base text-slate-900">Watchlist</h2>
                <p className="text-xs text-slate-500">Your saved symbols</p>
              </div>
            </div>
            <button 
              onClick={() => onNavigate('living-watchlist')}
              className="text-xs font-bold text-blue-600 hover:underline">
              Explore markets →
            </button>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs font-mono">
              <thead className="bg-slate-50 text-[10px] font-bold text-slate-400 uppercase tracking-wider border-b border-slate-200">
                <tr>
                  <th className="p-2.5">Symbol</th>
                  <th className="p-2.5">Last</th>
                  <th className="p-2.5">Chg</th>
                  <th className="p-2.5">Chg%</th>
                  <th className="p-2.5">Trade</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {watchlist.map((w) => (
                  <tr key={w.symbol} className="hover:bg-slate-50/50">
                    <td className="p-2.5 font-bold text-slate-900">{w.symbol}</td>
                    <td className="p-2.5">₹{w.ltp.toFixed(2)}</td>
                    <td className={`p-2.5 ${w.change >= 0 ? 'text-emerald-600' : 'text-red-600'}`}>
                      {w.change >= 0 ? '+' : ''}₹{w.change.toFixed(2)}
                    </td>
                    <td className={`p-2.5 font-bold ${w.pct >= 0 ? 'text-emerald-600' : 'text-red-600'}`}>
                      {w.pct >= 0 ? '+' : ''}{w.pct.toFixed(2)}%
                    </td>
                    <td className="p-2.5">
                      <button
                        onClick={() => onOpenOrderModal(w.symbol, w.ltp, 'BUY')}
                        className="bg-emerald-50 text-emerald-700 hover:bg-emerald-100 border border-emerald-200 px-2.5 py-1 rounded-md font-bold transition">
                        Trade
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        {/* RELEVANT NEWS WITH BEARISH / BULLISH / NEUTRAL PILLS & ACCORDION ANALYSIS */}
        <div className="bg-white p-6 rounded-2xl border border-slate-200 shadow-sm space-y-4">
          <div className="flex justify-between items-center border-b border-slate-100 pb-3">
            <div className="flex items-center gap-2">
              <Newspaper className="w-5 h-5 text-blue-600" />
              <h2 className="font-heading font-black text-base text-slate-900">Relevant news</h2>
            </div>

            {/* NEWS TOGGLE: PORTFOLIO NEWS VS GLOBAL NEWS */}
            <div className="flex items-center gap-1 bg-slate-100 p-1 rounded-xl">
              <button
                onClick={() => setNewsType('portfolio')}
                className={`px-2.5 py-1 text-xs font-bold rounded-lg transition ${
                  newsType === 'portfolio' ? 'bg-blue-600 text-white shadow-sm' : 'text-slate-600 hover:text-slate-900'
                }`}>
                Portfolio News
              </button>
              <button
                onClick={() => setNewsType('global')}
                className={`px-2.5 py-1 text-xs font-bold rounded-lg transition ${
                  newsType === 'global' ? 'bg-blue-600 text-white shadow-sm' : 'text-slate-600 hover:text-slate-900'
                }`}>
                Global News
              </button>
            </div>
          </div>

          <div className="space-y-3">
            {(newsType === 'portfolio' ? portfolioNews : globalNews).length === 0 ? (
              <div className="p-6 text-center text-xs text-slate-500 font-medium">
                Syncing live verified market intelligence...
              </div>
            ) : (
              (newsType === 'portfolio' ? portfolioNews : globalNews).map((n) => {
              const isExpanded = expandedNewsId === n.id;

              return (
                <div 
                  key={n.id} 
                  className="p-3.5 bg-slate-50 hover:bg-slate-50/80 rounded-xl border border-slate-200 transition cursor-pointer"
                  onClick={() => toggleNewsIntel(n.id)}>
                  
                  {/* NEWS ITEM HEADER ROW */}
                  <div className="flex justify-between items-start gap-2">
                    <div className="flex-1 min-w-0">
                      <div className="flex items-center gap-2 mb-1 flex-wrap">
                        <span className="text-[10px] font-mono font-bold bg-slate-200 text-slate-800 px-2 py-0.5 rounded">
                          {n.symbol}
                        </span>
                        <span className="text-[10px] text-slate-500 font-medium">
                          {n.category}
                        </span>
                        <span className="text-[10px] text-slate-400">
                          {n.source} · {n.time}
                        </span>
                      </div>
                      <h3 className="text-xs text-slate-900 font-bold leading-snug">
                        {n.title}
                      </h3>
                    </div>

                    <div className="flex flex-col items-end shrink-0 ml-2">
                      <span className={`text-[10px] font-bold px-2.5 py-0.5 rounded uppercase tracking-wider ${
                        n.sentiment === 'BULLISH' 
                          ? 'bg-emerald-100 text-emerald-800 border border-emerald-200' 
                          : n.sentiment === 'BEARISH' 
                          ? 'bg-red-100 text-red-800 border border-red-200' 
                          : 'bg-slate-200 text-slate-700 border border-slate-300'
                      }`}>
                        {n.sentiment}
                      </span>
                      <button 
                        className="text-[10px] font-bold text-blue-600 hover:text-blue-800 mt-1.5 flex items-center gap-0.5"
                        onClick={(e) => {
                          e.stopPropagation();
                          toggleNewsIntel(n.id);
                        }}>
                        {isExpanded ? (
                          <>▲ COLLAPSE</>
                        ) : (
                          <>▼ ANALYSIS</>
                        )}
                      </button>
                    </div>
                  </div>

                  {/* EXPANDABLE V1 QUANT INTELLIGENCE SECTION */}
                  {isExpanded && (
                    <div className="mt-3.5 pt-3 border-t border-slate-200/80 space-y-2.5 animate-fadeIn">
                      
                      {/* WHY IT MATTERS */}
                      <div className="p-2.5 bg-amber-50/70 border border-amber-200/70 rounded-lg">
                        <div className="flex items-center gap-1.5 text-[11px] font-black font-heading text-amber-900 mb-1">
                          <Zap className="w-3.5 h-3.5 text-amber-600" />
                          <span>WHY IT MATTERS</span>
                        </div>
                        <p className="text-xs text-amber-950 leading-relaxed font-sans">
                          {n.why_it_matters}
                        </p>
                      </div>

                      {/* VPROFITABLES QUANT CHECK */}
                      <div className="p-2.5 bg-blue-50/70 border border-blue-200/70 rounded-lg">
                        <div className="flex items-center gap-1.5 text-[11px] font-black font-heading text-blue-900 mb-1">
                          <CheckCircle2 className="w-3.5 h-3.5 text-blue-600" />
                          <span>VPROFITABLES QUANT CHECK</span>
                        </div>
                        <p className="text-xs text-blue-950 leading-relaxed font-sans">
                          {n.quant_check}
                        </p>
                      </div>

                    </div>
                  )}

                </div>
              );
            }))}
          </div>
        </div>

      </div>

      {/* PUBLICATION-GRADE RESEARCH DOSSIER MODAL */}
      <InstitutionalDossierModal
        symbol={dossierSymbol || 'HEROMOTOCO'}
        horizon={dossierHorizon}
        isOpen={isDossierOpen}
        onClose={() => setIsDossierOpen(false)}
        onTradeClick={(sym, px, side) => {
          setIsDossierOpen(false);
          onOpenOrderModal(sym, px, side || 'BUY');
        }}
      />
    </div>
  );
};
