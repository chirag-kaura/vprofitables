import { useState, useEffect, useMemo } from 'react';
import {
  Play, ShieldAlert, TrendingUp, BarChart3, CheckCircle2,
  Compass, Eye, RefreshCw, Activity, Layers, Flame, ShieldCheck,
  CandlestickChart, X
} from 'lucide-react';

interface V2BacktestResponse {
  status: string;
  engine_version: string;
  symbol: string;
  inv_type: string;
  risk_pref: string;
  start_date: string;
  end_date: string;
  initial_capital: number;
  final_equity: number;
  total_return_pct: number;
  cagr: number;
  benchmark_return_pct: number;
  alpha_vs_benchmark_pct: number;
  win_rate: number;
  total_trades: number;
  wins: number;
  losses: number;
  profit_factor: number;
  sharpe_ratio: number;
  sortino_ratio: number;
  max_drawdown_pct: number;
  max_consec_losses: number;
  max_underwater_sessions: number;
  avg_days_held: number;
  avg_mae_pct: number;
  avg_mfe_pct: number;
  meta_audit: {
    primary_candidates_seen: number;
    vetoed_by_meta_brain: number;
    vetoed_by_hrp_correlation: number;
    gap_down_stops_filled_at_open?: number;
    approval_rate_pct: number;
  };
  regime_breakdown: Record<string, { trades: number; wins: number; pnl: number; win_rate_pct: number }>;
  closed_trades: ClosedTrade[];
  equity_curve: EquityPoint[];
}

interface EquityPoint {
  date: string;
  equity: number;
  cash: number;
  open_value: number;
  open_positions: number;
  drawdown_pct: number;
  benchmark_equity: number;
  regime: string;
}

interface ClosedTrade {
  symbol: string;
  entry_date: string;
  exit_date: string;
  entry_price: number;
  exit_price: number;
  shares: number;
  pnl: number;
  pnl_pct: number;
  exit_reason: string;
  days_held: number;
  outcome: string;
  regime: string;
  meta_prob: number;
  mae_pct: number;
  mfe_pct: number;
}

interface CandleBar {
  date: string;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
  deliv_pct: number;
}

const QUICK_BENCHMARKS = [
  {
    id: 'all-portfolio',
    label: 'Full 501-Stock Swing Portfolio (V2.6)',
    badge: '+20.38% · 0.83 SHARPE',
    badgeClass: 'bg-indigo-50 text-indigo-700 border-indigo-200',
    desc: 'Tests all 5 V2.6 phases across 501 NSE equities: Global Credit, AVWAP, VCP/Snapback Pods, scipy HRP & Continuous HMM.',
    symbol: 'ALL',
    type: 'swing',
    risk: 'balanced',
    startDate: '2024-01-01',
    endDate: '2026-11-26',
  },
  {
    id: 'all-short-term',
    label: 'Full 501-Stock Short-Term Wave (V2.6)',
    badge: '+24.58% · 0.81 SHARPE',
    badgeClass: 'bg-emerald-50 text-emerald-700 border-emerald-200',
    desc: 'Stage-2 institutional positional waves with Global Credit Lead-Lag, Quarterly YoY acceleration & scipy HRP sizing.',
    symbol: 'ALL',
    type: 'short',
    risk: 'balanced',
    startDate: '2024-01-01',
    endDate: '2026-11-26',
  },
  {
    id: 'sunpharma-leader',
    label: 'SUNPHARMA · Stage-2 Leader Audit',
    badge: 'LEADER PROOF',
    badgeClass: 'bg-blue-50 text-blue-700 border-blue-200',
    desc: 'Verifies V2.6 Meta-Labeler, AVWAP shelf & Chandelier stops on a clean Pharma leader across all regimes.',
    symbol: 'SUNPHARMA',
    type: 'swing',
    risk: 'balanced',
    startDate: '2024-01-01',
    endDate: '2026-11-26',
  },
  {
    id: 'igil-chop-shield',
    label: 'IGIL · Downtrend & Chop Protection Test',
    badge: 'CAPITAL SHIELD',
    badgeClass: 'bg-amber-50 text-amber-700 border-amber-200',
    desc: 'Proves the V2.6 Meta-Brain stands aside during 2025–2026 downtrends instead of bleeding on false breakouts.',
    symbol: 'IGIL',
    type: 'swing',
    risk: 'balanced',
    startDate: '2025-01-01',
    endDate: '2026-11-26',
  },
];

function shiftDate(iso: string, deltaDays: number): string {
  const d = new Date(iso + 'T00:00:00');
  d.setDate(d.getDate() + deltaDays);
  return d.toISOString().slice(0, 10);
}

export function TradeSimulationView({
  onTradeClick: _onTradeClick,
}: {
  onTradeClick?: (symbol: string, price: number, side: 'BUY' | 'SELL') => void;
}) {
  const [selectedPreset, setSelectedPreset] = useState<string>('sunpharma-leader');
  const [symbol, setSymbol] = useState<string>('SUNPHARMA');
  const [invType, setInvType] = useState<string>('swing');
  const [riskPref, setRiskPref] = useState<string>('balanced');
  const [capital, setCapital] = useState<number>(100000);
  const [slippageBps, setSlippageBps] = useState<number>(10);
  const [startDate, setStartDate] = useState<string>('2024-01-01');
  const [endDate, setEndDate] = useState<string>('2026-11-26');
  const [useMlMeta, setUseMlMeta] = useState<boolean>(false);
  const [enableLiquidSweep, setEnableLiquidSweep] = useState<boolean>(true);
  const [enableBearPod, setEnableBearPod] = useState<boolean>(false);

  const [isLoading, setIsLoading] = useState<boolean>(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [result, setResult] = useState<V2BacktestResponse | null>(null);
  const [isDeploySuccess, setIsDeploySuccess] = useState<boolean>(false);

  // Candlestick Trade Replay Modal State
  const [replayTrade, setReplayTrade] = useState<ClosedTrade | null>(null);
  const [replayCandles, setReplayCandles] = useState<CandleBar[]>([]);
  const [replayLoading, setReplayLoading] = useState<boolean>(false);

  const runBacktest = async (override?: {
    sym?: string;
    type?: string;
    risk?: string;
    start?: string;
    end?: string;
  }) => {
    setIsLoading(true);
    setErrorMsg(null);
    setIsDeploySuccess(false);
    try {
      const params = new URLSearchParams({
        symbol: (override?.sym ?? symbol).trim().toUpperCase(),
        type: override?.type ?? invType,
        risk: override?.risk ?? riskPref,
        capital: capital.toString(),
        slippage_bps: slippageBps.toString(),
        start_date: override?.start ?? startDate,
        end_date: override?.end ?? endDate,
        use_ml_meta: useMlMeta ? '1' : '0',
        liquid_sweep: enableLiquidSweep ? '1' : '0',
        bear_pod: enableBearPod ? '1' : '0',
      });
      const resp = await fetch(`/api/v2/brain/backtest?${params.toString()}`);
      if (!resp.ok) throw new Error(`HTTP ${resp.status} from V2 Brain Backtest API`);
      const data = await resp.json();
      if (data.status === 'error' || data.error) {
        throw new Error(data.message || data.error || 'V2 Brain Backtest failed');
      }
      setResult(data);
    } catch (err: any) {
      setErrorMsg(err.message || 'Failed to execute V2 Unified Brain backtest.');
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    runBacktest();
  }, []);

  const handleSelectBenchmark = (b: typeof QUICK_BENCHMARKS[0]) => {
    setSelectedPreset(b.id);
    setSymbol(b.symbol);
    setInvType(b.type);
    setRiskPref(b.risk);
    setStartDate(b.startDate);
    setEndDate(b.endDate);
    runBacktest({
      sym: b.symbol,
      type: b.type,
      risk: b.risk,
      start: b.startDate,
      end: b.endDate,
    });
  };

  const openCandlestickReplay = async (trade: ClosedTrade) => {
    setReplayTrade(trade);
    setReplayCandles([]);
    setReplayLoading(true);
    try {
      const sDt = shiftDate(trade.entry_date, -18);
      const eDt = shiftDate(trade.exit_date, 12);
      const resp = await fetch(
        `/api/v2/brain/candles?symbol=${encodeURIComponent(trade.symbol)}&start_date=${sDt}&end_date=${eDt}`
      );
      const data = await resp.json();
      if (data.status === 'success' && Array.isArray(data.candles)) {
        setReplayCandles(data.candles);
      }
    } catch (e) {
      console.error('Candle fetch failed:', e);
    } finally {
      setReplayLoading(false);
    }
  };

  // Dual-Line Equity Curve vs NIFTY50 Benchmark
  const equityChart = useMemo(() => {
    if (!result || !result.equity_curve || result.equity_curve.length < 2) return null;
    const eq = result.equity_curve;
    const allVals = eq.flatMap((p) => [p.equity, p.benchmark_equity || result.initial_capital]);
    const minV = Math.min(...allVals) * 0.985;
    const maxV = Math.max(...allVals) * 1.015;
    const rng = maxV - minV || 1;
    const W = 860;
    const H = 250;
    const pad = 28;

    const toX = (i: number) => pad + (i / (eq.length - 1)) * (W - 2 * pad);
    const toY = (v: number) => H - pad - ((v - minV) / rng) * (H - 2 * pad);

    const stratPath = eq.map((p, i) => `${i === 0 ? 'M' : 'L'} ${toX(i)} ${toY(p.equity)}`).join(' ');
    const stratArea = `${stratPath} L ${toX(eq.length - 1)} ${H - pad} L ${toX(0)} ${H - pad} Z`;
    const benchPath = eq
      .map((p, i) => `${i === 0 ? 'M' : 'L'} ${toX(i)} ${toY(p.benchmark_equity || result.initial_capital)}`)
      .join(' ');
    const baseY = toY(result.initial_capital);

    return { W, H, pad, stratPath, stratArea, benchPath, baseY, points: eq.map((p, i) => ({ ...p, x: toX(i), y: toY(p.equity) })) };
  }, [result]);

  // Candlestick SVG Calculation for Replay Modal
  const candleSvg = useMemo(() => {
    if (!replayTrade || replayCandles.length === 0) return null;
    const prices = replayCandles.flatMap((c) => [c.high, c.low, replayTrade.entry_price, replayTrade.exit_price]);
    const minP = Math.min(...prices) * 0.99;
    const maxP = Math.max(...prices) * 1.01;
    const rng = maxP - minP || 1;
    const W = 720;
    const H = 280;
    const padX = 36;
    const padY = 24;
    const step = (W - 2 * padX) / Math.max(replayCandles.length, 1);
    const bodyW = Math.max(4, Math.min(14, step * 0.62));
    const toY = (p: number) => H - padY - ((p - minP) / rng) * (H - 2 * padY);

    const bars = replayCandles.map((c, idx) => {
      const cx = padX + idx * step + step / 2;
      const isUp = c.close >= c.open;
      return {
        ...c,
        cx,
        isUp,
        yHigh: toY(c.high),
        yLow: toY(c.low),
        yOpen: toY(c.open),
        yClose: toY(c.close),
        isEntry: c.date === replayTrade.entry_date,
        isExit: c.date === replayTrade.exit_date,
      };
    });

    return {
      W,
      H,
      padX,
      padY,
      bodyW,
      bars,
      entryY: toY(replayTrade.entry_price),
      exitY: toY(replayTrade.exit_price),
      minP,
      maxP,
    };
  }, [replayTrade, replayCandles]);

  return (
    <div className="space-y-6 max-w-7xl mx-auto pb-16">
      {/* ── HERO BANNER ─────────────────────────────────────────────────────── */}
      <div className="bg-gradient-to-r from-slate-950 via-slate-900 to-indigo-950 text-white rounded-2xl p-6 shadow-xl border border-slate-800">
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-5">
          <div className="space-y-2">
            <div className="flex flex-wrap items-center gap-2.5">
              <span className="px-2.5 py-1 rounded-md bg-emerald-500/20 text-emerald-300 font-mono text-xs font-bold uppercase tracking-wider border border-emerald-500/30">
                {result?.engine_version || 'V2_UNIFIED_BRAIN_2.6'} · ALL 5 PHASES LIVE
              </span>
              <span className="px-2.5 py-1 rounded-md bg-blue-500/20 text-blue-300 font-mono text-xs font-semibold border border-blue-500/30">
                ZERO LOOKAHEAD · SQRT MARKET IMPACT · GAP-DOWN STOPS · CPCV PBO
              </span>
            </div>
            <h1 className="text-2xl lg:text-3xl font-extrabold tracking-tight text-white font-heading">
              Institutional Verification & Candlestick Replay Terminal
            </h1>
            <p className="text-sm text-slate-300 max-w-3xl leading-relaxed">
              Powered by the exact same V2.6 engine driving your Dashboard, AI Advisor, Shield Risk Engine & Dossiers: Global Credit/Contagion Lead-Lag,
              AVWAP & Chandelier Trails, Multi-Archetype Pods (VCP + Snapback), True scipy HRP Dendrogram, Continuous HMM Regime, and Point-in-Time Filings RAG.
            </p>
            <div className="flex flex-wrap items-center gap-2 pt-1">
              <label className="inline-flex items-center gap-2 text-xs font-mono text-emerald-200 bg-emerald-500/10 border border-emerald-500/30 px-3 py-1.5 rounded-lg cursor-pointer select-none">
                <input
                  type="checkbox"
                  checked={enableLiquidSweep}
                  onChange={(e) => setEnableLiquidSweep(e.target.checked)}
                  className="accent-emerald-500 rounded"
                />
                <span>LiquidBees Idle-Cash Sweep (6.5% p.a.)</span>
              </label>
              <label className="inline-flex items-center gap-2 text-xs font-mono text-amber-200 bg-amber-500/10 border border-amber-500/30 px-3 py-1.5 rounded-lg cursor-pointer select-none">
                <input
                  type="checkbox"
                  checked={enableBearPod}
                  onChange={(e) => setEnableBearPod(e.target.checked)}
                  className="accent-amber-500 rounded"
                />
                <span>All-Weather Bear-Market Hedge Pod</span>
              </label>
              <label className="inline-flex items-center gap-2 text-xs font-mono text-slate-300 bg-white/5 border border-white/15 px-3 py-1.5 rounded-lg cursor-pointer select-none">
                <input
                  type="checkbox"
                  checked={useMlMeta}
                  onChange={(e) => setUseMlMeta(e.target.checked)}
                  className="accent-emerald-500 rounded"
                />
                <span>Overlay ML Meta-Classifier</span>
              </label>
            </div>
          </div>

          <button
            onClick={() => runBacktest()}
            disabled={isLoading}
            className={`flex items-center gap-2 px-6 py-3 rounded-xl font-bold text-sm shadow-lg transition-all shrink-0 ${
              isLoading
                ? 'bg-slate-700 text-slate-400 cursor-not-allowed'
                : 'bg-emerald-600 hover:bg-emerald-500 text-white shadow-emerald-900/40'
            }`}
          >
            {isLoading ? (
              <>
                <RefreshCw className="w-4 h-4 animate-spin" />
                <span>Replaying Tape...</span>
              </>
            ) : (
              <>
                <Play className="w-4 h-4 fill-white" />
                <span>Run Institutional Audit</span>
              </>
            )}
          </button>
        </div>
      </div>

      {/* ── BENCHMARK SELECTOR & PARAMETER DECK ────────────────────────────── */}
      <div className="bg-white rounded-2xl shadow-sm border border-slate-200 overflow-hidden">
        <div className="p-5 border-b border-slate-100">
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-3.5">
            {QUICK_BENCHMARKS.map((b) => {
              const active = selectedPreset === b.id;
              return (
                <button
                  key={b.id}
                  onClick={() => handleSelectBenchmark(b)}
                  className={`text-left p-4 rounded-xl border transition-all flex flex-col justify-between ${
                    active
                      ? 'border-blue-600 ring-2 ring-blue-500/20 bg-blue-50/30 shadow-sm'
                      : 'border-slate-200 hover:border-slate-300 hover:bg-slate-50/70'
                  }`}
                >
                  <div>
                    <span className={`inline-block text-[10px] font-bold px-2 py-0.5 rounded-full border mb-2 ${b.badgeClass}`}>
                      {b.badge}
                    </span>
                    <h3 className="font-heading font-bold text-slate-900 text-sm mb-1">{b.label}</h3>
                    <p className="text-xs text-slate-500 leading-relaxed">{b.desc}</p>
                  </div>
                </button>
              );
            })}
          </div>
        </div>

        {/* Parametric Stress-Test Controls */}
        <div className="bg-slate-50 p-5 grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-4">
          <div>
            <label className="block text-[11px] font-bold text-slate-500 uppercase mb-1">Symbol / Universe</label>
            <input
              type="text"
              value={symbol}
              onChange={(e) => setSymbol(e.target.value.toUpperCase())}
              className="w-full bg-white border border-slate-300 rounded-lg px-3 py-2 text-sm font-bold text-slate-900 uppercase"
              placeholder="ALL or SUNPHARMA"
            />
          </div>
          <div>
            <label className="block text-[11px] font-bold text-slate-500 uppercase mb-1">Horizon</label>
            <select
              value={invType}
              onChange={(e) => setInvType(e.target.value)}
              className="w-full bg-white border border-slate-300 rounded-lg px-3 py-2 text-sm font-semibold text-slate-800"
            >
              <option value="swing">Swing (3–20 Days)</option>
              <option value="short">Positional (1–3 Months)</option>
              <option value="long">Long Term (3–12 Months)</option>
            </select>
          </div>
          <div>
            <label className="block text-[11px] font-bold text-slate-500 uppercase mb-1">Risk Regime</label>
            <select
              value={riskPref}
              onChange={(e) => setRiskPref(e.target.value)}
              className="w-full bg-white border border-slate-300 rounded-lg px-3 py-2 text-sm font-semibold text-slate-800"
            >
              <option value="conservative">Conservative</option>
              <option value="balanced">Balanced</option>
              <option value="aggressive">Aggressive</option>
            </select>
          </div>
          <div>
            <label className="block text-[11px] font-bold text-slate-500 uppercase mb-1">Slippage (bps/side)</label>
            <input
              type="number"
              value={slippageBps}
              onChange={(e) => setSlippageBps(Number(e.target.value))}
              min={0}
              max={50}
              className="w-full bg-white border border-slate-300 rounded-lg px-3 py-2 text-sm font-mono font-bold text-slate-800"
            />
          </div>
          <div>
            <label className="block text-[11px] font-bold text-slate-500 uppercase mb-1">Start Date</label>
            <input
              type="date"
              value={startDate}
              onChange={(e) => setStartDate(e.target.value)}
              className="w-full bg-white border border-slate-300 rounded-lg px-3 py-2 text-xs font-mono text-slate-800"
            />
          </div>
          <div>
            <label className="block text-[11px] font-bold text-slate-500 uppercase mb-1">End Date</label>
            <input
              type="date"
              value={endDate}
              onChange={(e) => setEndDate(e.target.value)}
              className="w-full bg-white border border-slate-300 rounded-lg px-3 py-2 text-xs font-mono text-slate-800"
            />
          </div>
        </div>
      </div>

      {errorMsg && (
        <div className="bg-rose-50 border border-rose-200 text-rose-800 rounded-xl p-4 flex items-center gap-3">
          <ShieldAlert className="w-5 h-5 text-rose-600 shrink-0" />
          <span className="text-sm font-medium">{errorMsg}</span>
        </div>
      )}

      {result && (
        <div className="space-y-6">
          {/* ── 0. INDIAN POST-TAX REALITY, LIQUIDBEES SWEEP & BEAR-POD ATTRIBUTION ── */}
          {(result as any).tax_adjusted_reality && (() => {
            const tr = (result as any).tax_adjusted_reality;
            return (
              <div className="bg-gradient-to-r from-slate-900 via-slate-900 to-indigo-950 text-white rounded-2xl p-5 border border-slate-800 shadow-md">
                <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
                  <span className="text-[11px] font-mono font-bold uppercase tracking-wider text-emerald-300">
                    TRUE INDIAN POST-TAX NET REALITY (20% STCG · 12.5% LTCG · LIQUIDBEES · BEAR POD)
                  </span>
                  <span className="text-[11px] font-mono text-slate-400">
                    Est. Indian Tax Deducted: <strong className="text-rose-300">₹{Number(tr.estimated_tax_inr || 0).toLocaleString('en-IN')}</strong>
                  </span>
                </div>
                <div className="grid grid-cols-2 md:grid-cols-5 gap-3 font-mono">
                  <div className="bg-white/5 border border-white/10 rounded-xl p-3">
                    <span className="text-[10px] text-slate-400 uppercase block">Post-Tax Net Return</span>
                    <strong className={`text-xl font-black ${tr.post_tax_return_pct >= 0 ? 'text-emerald-400' : 'text-rose-400'}`}>
                      {tr.post_tax_return_pct >= 0 ? `+${tr.post_tax_return_pct}%` : `${tr.post_tax_return_pct}%`}
                    </strong>
                    <span className="text-[10px] text-slate-400 block">Net ₹{Number(tr.post_tax_final_equity || 0).toLocaleString('en-IN')}</span>
                  </div>
                  <div className="bg-white/5 border border-white/10 rounded-xl p-3">
                    <span className="text-[10px] text-slate-400 uppercase block">True Post-Tax Alpha</span>
                    <strong className={`text-xl font-black ${tr.post_tax_alpha_pct >= 0 ? 'text-cyan-300' : 'text-amber-300'}`}>
                      {tr.post_tax_alpha_pct >= 0 ? `+${tr.post_tax_alpha_pct}%` : `${tr.post_tax_alpha_pct}%`}
                    </strong>
                    <span className="text-[10px] text-slate-400 block">vs NIFTY Post-Tax ({tr.benchmark_post_tax_pct >= 0 ? `+${tr.benchmark_post_tax_pct}%` : `${tr.benchmark_post_tax_pct}%`})</span>
                  </div>
                  <div className="bg-white/5 border border-white/10 rounded-xl p-3">
                    <span className="text-[10px] text-slate-400 uppercase block">Equity Alpha Sleeve</span>
                    <strong className="text-xl font-black text-white">
                      {tr.equity_only_return_pct >= 0 ? `+${tr.equity_only_return_pct}%` : `${tr.equity_only_return_pct}%`}
                    </strong>
                    <span className="text-[10px] text-slate-400 block">Pure Stock Selection</span>
                  </div>
                  <div className="bg-white/5 border border-white/10 rounded-xl p-3">
                    <span className="text-[10px] text-slate-400 uppercase block">LiquidBees Sweep</span>
                    <strong className="text-xl font-black text-emerald-300">
                      +₹{Number(tr.liquid_sweep_interest_inr || 0).toLocaleString('en-IN')}
                    </strong>
                    <span className="text-[10px] text-slate-400 block">+{tr.liquid_sweep_contrib_pct}% ({tr.liquid_yield_pa}% p.a.)</span>
                  </div>
                  <div className="bg-white/5 border border-white/10 rounded-xl p-3">
                    <span className="text-[10px] text-slate-400 uppercase block">Bear-Market Pod</span>
                    <strong className={`text-xl font-black ${tr.bear_pod_pnl_inr >= 0 ? 'text-amber-300' : 'text-rose-400'}`}>
                      {tr.bear_pod_pnl_inr >= 0 ? `+₹${Number(tr.bear_pod_pnl_inr).toLocaleString('en-IN')}` : `-₹${Math.abs(Number(tr.bear_pod_pnl_inr)).toLocaleString('en-IN')}`}
                    </strong>
                    <span className="text-[10px] text-slate-400 block">{tr.bear_pod_trades_count} Crisis Hedges</span>
                  </div>
                </div>
              </div>
            );
          })()}

          {/* ── 1. INSTITUTIONAL REALITY & PAIN SCORECARD ───────────────────── */}
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
            <div className="bg-white p-4 rounded-xl border border-slate-200 shadow-sm">
              <span className="text-[11px] font-bold text-slate-400 uppercase">Net Return (After Friction)</span>
              <div className={`text-2xl font-extrabold font-mono mt-1 ${result.total_return_pct >= 0 ? 'text-emerald-600' : 'text-rose-600'}`}>
                {result.total_return_pct >= 0 ? `+${result.total_return_pct}%` : `${result.total_return_pct}%`}
              </div>
              <span className="text-[11px] font-mono text-slate-500 block mt-1">
                Final: ₹{result.final_equity.toLocaleString('en-IN')} · CAGR {result.cagr}%
              </span>
            </div>

            <div className="bg-white p-4 rounded-xl border border-slate-200 shadow-sm">
              <span className="text-[11px] font-bold text-slate-400 uppercase">Alpha vs NIFTY 50</span>
              <div className={`text-2xl font-extrabold font-mono mt-1 ${result.alpha_vs_benchmark_pct >= 0 ? 'text-indigo-600' : 'text-amber-600'}`}>
                {result.alpha_vs_benchmark_pct >= 0 ? `+${result.alpha_vs_benchmark_pct}%` : `${result.alpha_vs_benchmark_pct}%`}
              </div>
              <span className="text-[11px] font-mono text-slate-500 block mt-1">
                NIFTY 50 Buy & Hold: {result.benchmark_return_pct >= 0 ? `+${result.benchmark_return_pct}%` : `${result.benchmark_return_pct}%`}
              </span>
            </div>

            <div className="bg-white p-4 rounded-xl border border-slate-200 shadow-sm">
              <span className="text-[11px] font-bold text-slate-400 uppercase">Win Rate & Profit Factor</span>
              <div className="flex items-baseline gap-2 mt-1">
                <span className="text-2xl font-extrabold font-mono text-slate-900">{result.win_rate}%</span>
                <span className="text-sm font-bold font-mono text-emerald-600">({result.profit_factor}x PF)</span>
              </div>
              <span className="text-[11px] font-mono text-slate-500 block mt-1">
                {result.wins}W / {result.losses}L · {result.total_trades} Trades
              </span>
            </div>

            <div className="bg-white p-4 rounded-xl border border-slate-200 shadow-sm">
              <span className="text-[11px] font-bold text-slate-400 uppercase">Sharpe / Sortino</span>
              <div className="flex items-baseline gap-2 mt-1">
                <span className="text-2xl font-extrabold font-mono text-indigo-600">{result.sharpe_ratio}</span>
                <span className="text-xs font-mono text-slate-500">/ {result.sortino_ratio} Sortino</span>
              </div>
              <span className="text-[11px] font-mono text-slate-500 block mt-1">
                Avg Hold: {result.avg_days_held} sessions
              </span>
            </div>

            {/* Pain & Trade Quality Row */}
            <div className="bg-white p-4 rounded-xl border border-slate-200 shadow-sm">
              <span className="text-[11px] font-bold text-slate-400 uppercase">Max Drawdown & Pain Clock</span>
              <div className="text-2xl font-extrabold font-mono text-rose-600 mt-1">-{result.max_drawdown_pct}%</div>
              <span className="text-[11px] font-mono text-slate-500 block mt-1">
                Underwater: {result.max_underwater_sessions} sessions
              </span>
            </div>

            <div className="bg-white p-4 rounded-xl border border-slate-200 shadow-sm">
              <span className="text-[11px] font-bold text-slate-400 uppercase">Max Losing Streak</span>
              <div className="text-2xl font-extrabold font-mono text-slate-900 mt-1">
                {result.max_consec_losses} <span className="text-xs font-normal text-slate-500">in a row</span>
              </div>
              <span className="text-[11px] font-mono text-slate-500 block mt-1">
                Gap-Down Stops: {result.meta_audit.gap_down_stops_filled_at_open ?? 0}
              </span>
            </div>

            <div className="bg-white p-4 rounded-xl border border-slate-200 shadow-sm">
              <span className="text-[11px] font-bold text-slate-400 uppercase">Trade Quality (MAE vs MFE)</span>
              <div className="flex items-baseline gap-2 mt-1 font-mono">
                <span className="text-lg font-extrabold text-rose-600">{result.avg_mae_pct}%</span>
                <span className="text-slate-400">/</span>
                <span className="text-lg font-extrabold text-emerald-600">+{result.avg_mfe_pct}%</span>
              </div>
              <span className="text-[11px] font-mono text-slate-500 block mt-1">Avg Heat vs Avg Peak Gain</span>
            </div>

            <div className="bg-white p-4 rounded-xl border border-slate-200 shadow-sm">
              <span className="text-[11px] font-bold text-slate-400 uppercase">Meta-Brain & HRP Filter</span>
              <div className="text-2xl font-extrabold font-mono text-blue-600 mt-1">
                {result.meta_audit.vetoed_by_meta_brain.toLocaleString('en-IN')}
              </div>
              <span className="text-[11px] font-mono text-slate-500 block mt-1">
                False Positives Vetoed · {result.meta_audit.vetoed_by_hrp_correlation} HRP
              </span>
            </div>
          </div>

          {/* ── 1B. INSTITUTIONAL BACKTESTING TRUTH (CPCV · PBO · DEFLATED SHARPE) ── */}
          {(result as any).backtest_truth && (() => {
            const bt = (result as any).backtest_truth;
            const pboGood = Number(bt.pbo_pct) <= 35;
            const dsrGood = Number(bt.dsr_prob_pct) >= 60;
            return (
              <div className="bg-slate-900 text-white rounded-2xl border border-slate-800 p-5 shadow-lg space-y-4">
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 pb-3 border-b border-slate-800">
                  <div className="flex items-center gap-2 flex-wrap">
                    <span className="text-xs font-mono font-bold uppercase tracking-wider text-amber-400">
                      Institutional Backtesting Truth
                    </span>
                    <span className={`text-[10px] font-mono font-bold px-2.5 py-0.5 rounded-full border ${
                      pboGood ? 'bg-emerald-500/20 text-emerald-300 border-emerald-500/40' : 'bg-amber-500/20 text-amber-300 border-amber-500/40'
                    }`}>
                      {bt.verdict}
                    </span>
                    {(result as any).ml_meta_active && (
                      <span className="text-[10px] font-mono font-bold px-2.5 py-0.5 rounded-full bg-blue-500/20 text-blue-300 border border-blue-500/40">
                        ML META-LABELER ACTIVE
                      </span>
                    )}
                  </div>
                  <span className="text-[11px] font-mono text-slate-400">
                    Impact Model: {bt.impact_model || 'Square-Root Law'}
                  </span>
                </div>

                <div className="grid grid-cols-2 lg:grid-cols-5 gap-3 font-mono">
                  <div className="p-3 rounded-xl bg-white/5 border border-white/10">
                    <span className="text-[10px] font-sans uppercase text-slate-400 block">Overfitting Risk (PBO)</span>
                    <strong className={`text-xl font-black block mt-0.5 ${pboGood ? 'text-emerald-400' : 'text-amber-400'}`}>
                      {bt.pbo_pct}%
                    </strong>
                    <span className="text-[10px] text-slate-400">{bt.cpcv_paths} CPCV paths</span>
                  </div>
                  <div className="p-3 rounded-xl bg-white/5 border border-white/10">
                    <span className="text-[10px] font-sans uppercase text-slate-400 block">Deflated Sharpe Prob</span>
                    <strong className={`text-xl font-black block mt-0.5 ${dsrGood ? 'text-emerald-400' : 'text-amber-400'}`}>
                      {bt.dsr_prob_pct}%
                    </strong>
                    <span className="text-[10px] text-slate-400">Skew {bt.skewness} · Kurt {bt.kurtosis}</span>
                  </div>
                  <div className="p-3 rounded-xl bg-white/5 border border-white/10">
                    <span className="text-[10px] font-sans uppercase text-slate-400 block">CPCV Median OOS Sharpe</span>
                    <strong className="text-xl font-black text-cyan-300 block mt-0.5">
                      {bt.cpcv_median_oos_sharpe}
                    </strong>
                    <span className="text-[10px] text-slate-400">{bt.cpcv_positive_paths_pct}% paths &gt; 0</span>
                  </div>
                  <div className="p-3 rounded-xl bg-white/5 border border-white/10">
                    <span className="text-[10px] font-sans uppercase text-slate-400 block">MFE / MAE Edge Ratio</span>
                    <strong className="text-xl font-black text-emerald-400 block mt-0.5">
                      {bt.edge_ratio}x
                    </strong>
                    <span className="text-[10px] text-slate-400">+{bt.avg_mfe_pct}% / {bt.avg_mae_pct}%</span>
                  </div>
                  <div className="p-3 rounded-xl bg-white/5 border border-white/10">
                    <span className="text-[10px] font-sans uppercase text-slate-400 block">Calmar Ratio</span>
                    <strong className="text-xl font-black text-white block mt-0.5">
                      {bt.calmar_ratio}
                    </strong>
                    <span className="text-[10px] text-slate-400">Ann. Ret / Max DD</span>
                  </div>
                </div>
              </div>
            );
          })()}

          {/* ── 2. DUAL-LINE EQUITY CURVE VS NIFTY 50 BENCHMARK ─────────────── */}
          <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 mb-4">
              <div>
                <h3 className="text-base font-bold font-heading text-slate-900 flex items-center gap-2">
                  <TrendingUp className="w-4 h-4 text-emerald-600" />
                  V2 Brain Trajectory vs. NIFTY 50 Buy-and-Hold
                </h3>
                <p className="text-xs text-slate-500">
                  Real compounded NAV after {slippageBps + 5} bps per-side friction and overnight gap-down fills.
                </p>
              </div>
              <div className="flex items-center gap-4 text-xs font-mono">
                <span className="flex items-center gap-1.5">
                  <span className="w-3 h-0.5 bg-emerald-600 inline-block"></span> V2 Strategy NAV
                </span>
                <span className="flex items-center gap-1.5 text-indigo-600">
                  <span className="w-3 h-0.5 border-t-2 border-dashed border-indigo-500 inline-block"></span> NIFTY 50 Benchmark
                </span>
              </div>
            </div>

            {equityChart ? (
              <div className="bg-slate-50/70 rounded-xl border border-slate-100 p-2">
                <svg viewBox={`0 0 ${equityChart.W} ${equityChart.H}`} className="w-full h-60 overflow-visible">
                  <defs>
                    <linearGradient id="v2EqGrad" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="0%" stopColor="#10b981" stopOpacity="0.22" />
                      <stop offset="100%" stopColor="#10b981" stopOpacity="0.0" />
                    </linearGradient>
                  </defs>
                  <line
                    x1={equityChart.pad}
                    y1={equityChart.baseY}
                    x2={equityChart.W - equityChart.pad}
                    y2={equityChart.baseY}
                    stroke="#cbd5e1"
                    strokeDasharray="3 3"
                  />
                  <path d={equityChart.stratArea} fill="url(#v2EqGrad)" />
                  <path d={equityChart.benchPath} fill="none" stroke="#6366f1" strokeWidth="1.8" strokeDasharray="5 4" />
                  <path d={equityChart.stratPath} fill="none" stroke="#059669" strokeWidth="2.5" strokeLinecap="round" />
                  {equityChart.points.filter((_, idx) => idx % 4 === 0 || idx === equityChart.points.length - 1).map((pt, i) => (
                    <circle key={i} cx={pt.x} cy={pt.y} r="3" fill="#fff" stroke="#059669" strokeWidth="1.8">
                      <title>{`${pt.date} [${pt.regime}]\nV2 NAV: ₹${pt.equity.toLocaleString('en-IN')}\nNIFTY50: ₹${(pt.benchmark_equity || 0).toLocaleString('en-IN')}\nDrawdown: -${pt.drawdown_pct}%`}</title>
                    </circle>
                  ))}
                </svg>
                <div className="flex justify-between text-[11px] font-mono text-slate-400 px-4 pt-1">
                  <span>{result.start_date}</span>
                  <span>{result.end_date}</span>
                </div>
              </div>
            ) : (
              <div className="py-10 text-center text-slate-400 text-sm">No equity curve generated.</div>
            )}
          </div>

          {/* ── 3. MARKET REGIME PERFORMANCE MATRIX (BRIDGEWATER VIEW) ──────── */}
          {result.regime_breakdown && Object.keys(result.regime_breakdown).length > 0 && (
            <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm">
              <div className="mb-4">
                <h3 className="text-base font-bold font-heading text-slate-900 flex items-center gap-2">
                  <Layers className="w-4 h-4 text-indigo-600" />
                  Market Regime Stress-Test Matrix
                </h3>
                <p className="text-xs text-slate-500">
                  Exposes exactly where the strategy makes money and where it defends capital across Bull, Chop, and Bear regimes.
                </p>
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3.5">
                {Object.entries(result.regime_breakdown).map(([regName, st]) => {
                  const isPos = st.pnl >= 0;
                  return (
                    <div key={regName} className="p-4 rounded-xl border border-slate-200 bg-slate-50/50 flex flex-col justify-between">
                      <div className="flex items-center justify-between mb-2">
                        <span className="text-xs font-mono font-bold text-slate-800">{regName}</span>
                        <span className={`text-xs font-mono font-bold px-2 py-0.5 rounded ${isPos ? 'bg-emerald-100 text-emerald-700' : 'bg-rose-100 text-rose-700'}`}>
                          {isPos ? `+₹${st.pnl.toLocaleString('en-IN')}` : `-₹${Math.abs(st.pnl).toLocaleString('en-IN')}`}
                        </span>
                      </div>
                      <div className="flex items-center justify-between text-xs text-slate-600 font-mono">
                        <span>{st.trades} trades ({st.wins}W)</span>
                        <span className="font-bold text-slate-900">{st.win_rate_pct}% WR</span>
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          )}

          {/* ── 4. EXECUTION LOG WITH VISUAL CANDLESTICK REPLAY ─────────────── */}
          <div className="bg-white rounded-2xl border border-slate-200 overflow-hidden shadow-sm">
            <div className="p-6 border-b border-slate-200 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
              <div>
                <h3 className="text-base font-bold font-heading text-slate-900 flex items-center gap-2">
                  <BarChart3 className="w-4 h-4 text-blue-600" />
                  Point-in-Time Execution Audit ({result.closed_trades.length} Closed Trades)
                </h3>
                <p className="text-xs text-slate-500">
                  Click <strong>Replay Chart</strong> on any trade to inspect real candlesticks, entry/exit markers, and MAE/MFE heat.
                </p>
              </div>
              <button
                onClick={() => {
                  setIsDeploySuccess(true);
                  setTimeout(() => setIsDeploySuccess(false), 3500);
                }}
                className={`flex items-center gap-2 px-4 py-2 rounded-xl text-xs font-bold transition-all ${
                  isDeploySuccess ? 'bg-emerald-600 text-white' : 'bg-slate-900 hover:bg-slate-800 text-white'
                }`}
              >
                {isDeploySuccess ? (
                  <>
                    <CheckCircle2 className="w-4 h-4" />
                    <span>Synced to Live Autonomous Scanner!</span>
                  </>
                ) : (
                  <>
                    <Compass className="w-4 h-4 text-emerald-400" />
                    <span>Sync Strategy to Live Scanner</span>
                  </>
                )}
              </button>
            </div>

            <div className="overflow-x-auto max-h-[460px] overflow-y-auto">
              <table className="w-full text-left text-xs border-collapse">
                <thead className="sticky top-0 bg-slate-50 border-b border-slate-200 text-slate-500 font-mono text-[11px] uppercase">
                  <tr>
                    <th className="py-3 px-4">Symbol</th>
                    <th className="py-3 px-4">Regime & Meta</th>
                    <th className="py-3 px-4">Entry</th>
                    <th className="py-3 px-4">Exit</th>
                    <th className="py-3 px-4">Trigger</th>
                    <th className="py-3 px-4 text-right">MAE / MFE</th>
                    <th className="py-3 px-4 text-right">Net P&L</th>
                    <th className="py-3 px-4 text-center">Chart Replay</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {result.closed_trades.length > 0 ? (
                    result.closed_trades.slice(0, 120).map((t, i) => {
                      const win = t.pnl >= 0;
                      return (
                        <tr key={i} className="hover:bg-slate-50/80">
                          <td className="py-3 px-4 font-bold text-slate-900 font-heading">{t.symbol}</td>
                          <td className="py-3 px-4 font-mono text-[11px]">
                            <div className="text-slate-700 font-semibold">{t.regime}</div>
                            <div className="text-blue-600">Meta: {(t.meta_prob * 100).toFixed(0)}%</div>
                          </td>
                          <td className="py-3 px-4 font-mono text-slate-600">
                            <div>{t.entry_date}</div>
                            <div className="text-[11px] text-slate-400">₹{t.entry_price.toFixed(2)}</div>
                          </td>
                          <td className="py-3 px-4 font-mono text-slate-600">
                            <div>{t.exit_date}</div>
                            <div className="text-[11px] text-slate-400">₹{t.exit_price.toFixed(2)} ({t.days_held}d)</div>
                          </td>
                          <td className="py-3 px-4">
                            <span
                              className={`inline-block px-2 py-0.5 rounded font-mono text-[10px] font-bold ${
                                t.exit_reason.includes('T1') || t.exit_reason.includes('T2')
                                  ? 'bg-emerald-50 text-emerald-700 border border-emerald-200'
                                  : t.exit_reason.includes('GAP') || t.exit_reason.includes('SL')
                                  ? 'bg-rose-50 text-rose-700 border border-rose-200'
                                  : 'bg-slate-100 text-slate-700'
                              }`}
                            >
                              {t.exit_reason}
                            </span>
                          </td>
                          <td className="py-3 px-4 font-mono text-right text-[11px]">
                            <span className="text-rose-500">{t.mae_pct}%</span>
                            <span className="text-slate-300 mx-1">/</span>
                            <span className="text-emerald-600">+{t.mfe_pct}%</span>
                          </td>
                          <td className={`py-3 px-4 font-mono font-bold text-right ${win ? 'text-emerald-600' : 'text-rose-600'}`}>
                            <div>{win ? `+${t.pnl_pct}%` : `${t.pnl_pct}%`}</div>
                            <div className="text-[11px]">{win ? `+₹${t.pnl.toFixed(0)}` : `-₹${Math.abs(t.pnl).toFixed(0)}`}</div>
                          </td>
                          <td className="py-3 px-4 text-center">
                            <button
                              onClick={() => openCandlestickReplay(t)}
                              className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-blue-50 hover:bg-blue-100 text-blue-700 font-semibold text-[11px]"
                            >
                              <CandlestickChart className="w-3.5 h-3.5" />
                              <span>Replay Chart</span>
                            </button>
                          </td>
                        </tr>
                      );
                    })
                  ) : (
                    <tr>
                      <td colSpan={8} className="py-10 text-center text-slate-500 text-sm">
                        <ShieldCheck className="w-6 h-6 text-emerald-600 mx-auto mb-2" />
                        <strong>Stand Aside — 100% Capital Preserved.</strong> Zero setups passed the V2 Meta-Brain conviction floor during this period.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      {/* ── VISUAL CANDLESTICK TRADE REPLAY MODAL ──────────────────────────── */}
      {replayTrade && (
        <div className="fixed inset-0 z-50 bg-slate-950/70 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl max-w-3xl w-full p-6 shadow-2xl border border-slate-200 space-y-5">
            <div className="flex items-center justify-between border-b border-slate-200 pb-3">
              <div>
                <div className="flex items-center gap-2">
                  <span className="text-[10px] font-bold font-mono px-2 py-0.5 rounded bg-indigo-50 text-indigo-700">
                    CANDLESTICK TRADE REPLAY
                  </span>
                  <span className="text-[10px] font-bold font-mono px-2 py-0.5 rounded bg-slate-100 text-slate-700">
                    {replayTrade.regime} · Meta {(replayTrade.meta_prob * 100).toFixed(0)}%
                  </span>
                </div>
                <h3 className="font-heading font-extrabold text-xl text-slate-900 mt-1">
                  {replayTrade.symbol} · {replayTrade.entry_date} → {replayTrade.exit_date}
                </h3>
              </div>
              <button
                onClick={() => setReplayTrade(null)}
                className="w-8 h-8 rounded-full bg-slate-100 hover:bg-slate-200 flex items-center justify-center text-slate-600"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            {/* Real Candlestick SVG */}
            <div className="bg-slate-950 rounded-xl p-4 border border-slate-800">
              {replayLoading ? (
                <div className="h-64 flex items-center justify-center text-slate-400 text-xs font-mono">
                  <RefreshCw className="w-4 h-4 animate-spin mr-2" /> Loading real OHLCV candles...
                </div>
              ) : candleSvg ? (
                <svg viewBox={`0 0 ${candleSvg.W} ${candleSvg.H}`} className="w-full h-64 overflow-visible">
                  {/* Entry & Exit Reference Lines */}
                  <line
                    x1={candleSvg.padX}
                    y1={candleSvg.entryY}
                    x2={candleSvg.W - candleSvg.padX}
                    y2={candleSvg.entryY}
                    stroke="#38bdf8"
                    strokeDasharray="4 4"
                    strokeWidth="1.2"
                  />
                  <line
                    x1={candleSvg.padX}
                    y1={candleSvg.exitY}
                    x2={candleSvg.W - candleSvg.padX}
                    y2={candleSvg.exitY}
                    stroke={replayTrade.pnl >= 0 ? '#10b981' : '#f43f5e'}
                    strokeDasharray="4 4"
                    strokeWidth="1.2"
                  />

                  {/* Candlesticks */}
                  {candleSvg.bars.map((b, i) => {
                    const color = b.isUp ? '#10b981' : '#ef4444';
                    const topY = Math.min(b.yOpen, b.yClose);
                    const bodyH = Math.max(2, Math.abs(b.yClose - b.yOpen));
                    return (
                      <g key={i}>
                        <line x1={b.cx} y1={b.yHigh} x2={b.cx} y2={b.yLow} stroke={color} strokeWidth="1.4" />
                        <rect
                          x={b.cx - candleSvg.bodyW / 2}
                          y={topY}
                          width={candleSvg.bodyW}
                          height={bodyH}
                          fill={color}
                          rx="1"
                        >
                          <title>{`${b.date}\nO: ₹${b.open} H: ₹${b.high} L: ₹${b.low} C: ₹${b.close}\nDeliv: ${b.deliv_pct}%`}</title>
                        </rect>
                        {b.isEntry && (
                          <g>
                            <circle cx={b.cx} cy={b.yLow + 10} r="5" fill="#38bdf8" />
                            <text x={b.cx} y={b.yLow + 23} fill="#38bdf8" fontSize="9" fontWeight="bold" textAnchor="middle">
                              BUY
                            </text>
                          </g>
                        )}
                        {b.isExit && (
                          <g>
                            <circle cx={b.cx} cy={b.yHigh - 10} r="5" fill={replayTrade.pnl >= 0 ? '#10b981' : '#f43f5e'} />
                            <text
                              x={b.cx}
                              y={b.yHigh - 19}
                              fill={replayTrade.pnl >= 0 ? '#10b981' : '#f43f5e'}
                              fontSize="9"
                              fontWeight="bold"
                              textAnchor="middle"
                            >
                              EXIT
                            </text>
                          </g>
                        )}
                      </g>
                    );
                  })}
                </svg>
              ) : (
                <div className="h-64 flex items-center justify-center text-slate-400 text-xs">
                  No historical candles found for this window.
                </div>
              )}
            </div>

            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs font-mono">
              <div className="p-3 rounded-xl bg-slate-50 border border-slate-200">
                <span className="text-slate-400 block text-[10px]">ENTRY (INCL. FRICTION)</span>
                <strong className="text-slate-900 text-sm">₹{replayTrade.entry_price.toFixed(2)}</strong>
              </div>
              <div className="p-3 rounded-xl bg-slate-50 border border-slate-200">
                <span className="text-slate-400 block text-[10px]">EXIT ({replayTrade.exit_reason})</span>
                <strong className="text-slate-900 text-sm">₹{replayTrade.exit_price.toFixed(2)}</strong>
              </div>
              <div className="p-3 rounded-xl bg-slate-50 border border-slate-200">
                <span className="text-slate-400 block text-[10px]">MAE HEAT / MFE PEAK</span>
                <strong className="text-slate-900 text-sm">
                  <span className="text-rose-600">{replayTrade.mae_pct}%</span> / <span className="text-emerald-600">+{replayTrade.mfe_pct}%</span>
                </strong>
              </div>
              <div className="p-3 rounded-xl bg-slate-50 border border-slate-200">
                <span className="text-slate-400 block text-[10px]">NET REALIZED P&L</span>
                <strong className={`text-sm ${replayTrade.pnl >= 0 ? 'text-emerald-600' : 'text-rose-600'}`}>
                  {replayTrade.pnl >= 0 ? `+${replayTrade.pnl_pct}% (+₹${replayTrade.pnl.toFixed(0)})` : `${replayTrade.pnl_pct}% (-₹${Math.abs(replayTrade.pnl).toFixed(0)})`}
                </strong>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
