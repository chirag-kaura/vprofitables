import React, { useState, useEffect } from 'react';
import {
  ShieldCheck, AlertTriangle, Lock, RefreshCw, Activity,
  Layers, Flame, CheckCircle2, Ban
} from 'lucide-react';

interface Props {
  metrics?: any;
  onEmergencyHedge?: () => void;
}

export const ShieldRiskEngineView: React.FC<Props> = () => {
  const [health, setHealth] = useState<any>(null);
  const [tailHedge, setTailHedge] = useState<any>(null);
  const [bearPod, setBearPod] = useState<any>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [togglingKill, setTogglingKill] = useState<boolean>(false);

  const loadRiskTelemetry = () => {
    setLoading(true);
    Promise.all([
      fetch('/api/v2/advisor/portfolio_health?risk=balanced').then(r => r.json()).catch(() => null),
      fetch('/api/v2/brain/tail_hedge').then(r => r.json()).catch(() => null),
      fetch('/api/v2/brain/bear_pod').then(r => r.json()).catch(() => null),
    ]).then(([hData, thData, bpData]) => {
      if (hData && hData.status === 'success') setHealth(hData);
      if (thData && thData.status === 'success') setTailHedge(thData);
      if (bpData && bpData.status === 'success') setBearPod(bpData);
    }).finally(() => setLoading(false));
  };

  useEffect(() => {
    loadRiskTelemetry();
  }, []);

  const handleToggleKillSwitch = async () => {
    setTogglingKill(true);
    try {
      const nextState = health?.user_risk_settings?.kill_switch ? '0' : '1';
      const res = await fetch(`/api/v2/risk/kill_switch?enabled=${nextState}`);
      const d = await res.json();
      if (d && d.status === 'success') {
        setHealth((prev: any) => prev ? { ...prev, user_risk_settings: d.user_risk_settings } : prev);
      }
    } catch {}
    setTogglingKill(false);
  };

  const summary = health?.portfolio_summary || {};
  const hmm = health?.hmm_regime || { p_bull: 0.5, p_chop: 0.35, p_crisis: 0.15, smooth_risk_mult: 0.9 };
  const riskSettings = health?.user_risk_settings || { capital: 100000, max_risk_pct: 1.5, max_positions: 7, kill_switch: false };
  const killActive = Boolean(riskSettings.kill_switch);
  const corrSyms: string[] = health?.correlation_matrix?.symbols || [];
  const corrVals: Record<string, Record<string, number>> = health?.correlation_matrix?.values || {};
  const holdings: any[] = health?.holdings || [];
  const stressTests: any[] = health?.stress_tests || [];

  const getCorrColor = (v: number, same: boolean) => {
    if (same) return 'bg-slate-800 text-white font-bold';
    if (v >= 0.72) return 'bg-rose-100 text-rose-800 font-bold';
    if (v >= 0.45) return 'bg-amber-50 text-amber-800';
    if (v <= 0.10) return 'bg-emerald-50 text-emerald-800';
    return 'bg-slate-50 text-slate-700';
  };

  return (
    <div className="space-y-6">
      {/* HEADER */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <span className="px-2 py-0.5 rounded bg-slate-900 text-emerald-400 font-mono text-[10px] font-bold">
              V2.6 UNIFIED BRAIN · PHASE 4 RISK GOVERNOR
            </span>
            {killActive && (
              <span className="px-2 py-0.5 rounded bg-rose-600 text-white font-mono text-[10px] font-bold animate-pulse">
                KILL-SWITCH ACTIVE
              </span>
            )}
          </div>
          <h1 className="text-2xl font-black font-heading text-slate-900 tracking-tight">
            Shield Risk Engine, True scipy HRP & Tail-Hedge Governance
          </h1>
          <p className="text-slate-500 text-sm mt-0.5">
            Live 99% Historical CVaR, Ward-linkage HRP Optimal Weights, Continuous HMM Regime, Options IVP Tail-Hedge & V2 Kill-Switch
          </p>
        </div>
        <button
          onClick={loadRiskTelemetry}
          disabled={loading}
          className="px-4 py-2 rounded-xl bg-white border border-slate-200 hover:bg-slate-50 text-xs font-bold text-slate-700 flex items-center gap-2 shadow-sm shrink-0"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} /> Refresh Audit
        </button>
      </div>

      {/* TOP 4 INSTITUTIONAL RISK CARDS */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-5">
        {/* 1. CVAR / VAR 99% */}
        <div className="bg-white p-5 rounded-2xl border border-slate-200 shadow-sm">
          <div className="flex justify-between items-start mb-2">
            <span className="text-[11px] font-bold text-slate-400 uppercase tracking-wider">1-Day Historical VaR / CVaR (99%)</span>
            <AlertTriangle className="w-4 h-4 text-rose-500" />
          </div>
          <div className="text-2xl font-black font-mono text-rose-600 mt-1">
            ₹{Number(summary.var99_inr || 0).toLocaleString('en-IN')}
          </div>
          <p className="text-xs font-semibold text-slate-600 mt-1">
            {summary.var99_pct || 0}% Daily VaR · {summary.open_positions || 0} Active Holdings
          </p>
          <div className="mt-3 pt-3 border-t border-slate-100 text-xs text-slate-500 flex justify-between">
            <span>Expected Shortfall (CVaR):</span>
            <strong className="text-slate-900 font-mono">₹{Number(summary.cvar99_inr || 0).toLocaleString('en-IN')} ({summary.cvar99_pct || 0}%)</strong>
          </div>
        </div>

        {/* 2. CONTINUOUS HMM REGIME & BETA */}
        <div className="bg-white p-5 rounded-2xl border border-slate-200 shadow-sm">
          <div className="flex justify-between items-start mb-2">
            <span className="text-[11px] font-bold text-slate-400 uppercase tracking-wider">Continuous HMM Regime & Beta</span>
            <Activity className="w-4 h-4 text-indigo-600" />
          </div>
          <div className="flex items-baseline gap-2 mt-1">
            <span className="text-2xl font-black font-mono text-slate-900">
              {hmm.p_bull >= 0.55 ? 'BULL' : hmm.p_crisis >= 0.35 ? 'CRISIS' : 'CHOP'}
            </span>
            <span className="text-xs font-mono font-bold text-emerald-600">
              {(Math.max(hmm.p_bull, hmm.p_chop, hmm.p_crisis) * 100).toFixed(0)}% Prob
            </span>
          </div>
          <p className="text-xs text-slate-500 mt-1 font-mono">
            Bull {(hmm.p_bull * 100).toFixed(0)}% · Chop {(hmm.p_chop * 100).toFixed(0)}% · Crisis {(hmm.p_crisis * 100).toFixed(0)}%
          </p>
          <div className="mt-3 pt-3 border-t border-slate-100 text-xs text-slate-500 flex justify-between">
            <span>1Y Portfolio Beta: <strong className="text-slate-900 font-mono">{summary.portfolio_beta_1y ?? 1.0}</strong></span>
            <span>Risk Mult: <strong className="text-indigo-700 font-mono">{hmm.smooth_risk_mult}x</strong></span>
          </div>
        </div>

        {/* 3. CONVEX TAIL-HEDGE SHIELD */}
        <div className="bg-white p-5 rounded-2xl border border-slate-200 shadow-sm">
          <div className="flex justify-between items-start mb-2">
            <span className="text-[11px] font-bold text-slate-400 uppercase tracking-wider">Options IVP Tail-Hedge Shield</span>
            <ShieldCheck className="w-4 h-4 text-emerald-600" />
          </div>
          <div className="text-lg font-black font-heading text-slate-900 mt-1">
            {(tailHedge?.posture || 'NORMAL_RISK_BUDGET').replace(/_/g, ' ')}
          </div>
          <p className="text-xs text-slate-600 mt-1 font-mono">
            India VIX: <strong>{tailHedge?.india_vix ?? '—'}</strong> · IVP: <strong>{tailHedge?.vix_iv_percentile_1y ?? '—'}%</strong>
          </p>
          <div className="mt-3 pt-3 border-t border-slate-100 text-[11px] text-slate-600 leading-snug">
            {tailHedge?.guidance || 'Loading live VIX IV percentile shield...'}
          </div>
        </div>

        {/* 4. CAPITAL KILL-SWITCH (LIVE SQLITE BINDING) */}
        <div className={`p-5 rounded-2xl border shadow-sm flex flex-col justify-between ${killActive ? 'bg-rose-50 border-rose-300' : 'bg-white border-slate-200'}`}>
          <div>
            <div className="flex justify-between items-start mb-2">
              <span className="text-[11px] font-bold text-slate-500 uppercase tracking-wider">V2 Autonomous Kill-Switch</span>
              <Lock className={`w-4 h-4 ${killActive ? 'text-rose-600' : 'text-blue-600'}`} />
            </div>
            <div className={`text-xl font-black font-heading mt-1 ${killActive ? 'text-rose-700' : 'text-emerald-700'}`}>
              {killActive ? 'DEPLOYMENTS HALTED' : 'LIVE & ARMED'}
            </div>
            <p className="text-[11px] text-slate-600 mt-1">
              Max Risk: <strong>{riskSettings.max_risk_pct}%</strong> · Max Positions: <strong>{riskSettings.max_positions}</strong> · Sector Cap: <strong>{riskSettings.max_sector_pct}%</strong>
            </p>
          </div>

          <button
            onClick={handleToggleKillSwitch}
            disabled={togglingKill}
            className={`w-full mt-4 font-bold text-xs py-2.5 rounded-xl shadow-sm flex items-center justify-center gap-2 transition ${
              killActive
                ? 'bg-emerald-600 hover:bg-emerald-700 text-white'
                : 'bg-rose-600 hover:bg-rose-700 text-white'
            }`}
          >
            {killActive ? (
              <><CheckCircle2 className="w-4 h-4" /> Resume V2 Autonomous Brain</>
            ) : (
              <><Ban className="w-4 h-4" /> Engage V2 Capital Kill-Switch</>
            )}
          </button>
        </div>
      </div>

      {/* ROW 1B: ALL-WEATHER BEAR-MARKET HEDGE POD + LIQUIDBEES IDLE-CASH SWEEP */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        {/* ALL-WEATHER BEAR-MARKET POD */}
        <div className={`lg:col-span-2 p-6 rounded-2xl border shadow-sm space-y-4 ${bearPod?.is_active ? 'bg-rose-950 text-white border-rose-800' : 'bg-slate-900 text-white border-slate-800'}`}>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <span className={`px-2 py-0.5 rounded font-mono text-[10px] font-bold uppercase ${bearPod?.is_active ? 'bg-rose-500 text-white' : 'bg-emerald-500/20 text-emerald-300 border border-emerald-500/30'}`}>
                {bearPod?.is_active ? 'BEAR-MARKET POD ACTIVE' : 'ALL-WEATHER BEAR POD · STANDBY'}
              </span>
              <h3 className="font-heading font-black text-base text-white mt-1">
                NIFTY Bear Put Spread & Market-Neutral Short Leg Playbook
              </h3>
            </div>
            <span className="text-xs font-mono text-slate-300">
              Trigger: <strong className="text-amber-300">{bearPod?.trigger_reason || 'Checking HMM Crisis...'}</strong>
            </span>
          </div>

          {bearPod?.bear_put_spread && (
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 font-mono text-xs">
              <div className="bg-white/5 border border-white/10 rounded-xl p-3.5 space-y-1">
                <span className="text-[10px] text-slate-400 uppercase block">Defined-Risk NIFTY Bear Put Spread</span>
                <strong className="text-sm text-amber-300 block">
                  Buy {bearPod.bear_put_spread.buy_put_strike} PE / Sell {bearPod.bear_put_spread.sell_put_strike} PE
                </strong>
                <span className="text-[11px] text-slate-300 block">{bearPod.bear_put_spread.execution_note}</span>
              </div>
              <div className="bg-white/5 border border-white/10 rounded-xl p-3.5 space-y-1">
                <span className="text-[10px] text-slate-400 uppercase block">Beta-Adjusted Short-Futures Hedge</span>
                <strong className="text-sm text-cyan-300 block">
                  Notional ₹{Number(bearPod.short_futures_hedge?.beta_adjusted_notional_inr || 0).toLocaleString('en-IN')}
                </strong>
                <span className="text-[11px] text-slate-300 block">{bearPod.short_futures_hedge?.exit_rule}</span>
              </div>
            </div>
          )}

          {Array.isArray(bearPod?.market_neutral_short_legs) && bearPod.market_neutral_short_legs.length > 0 && (
            <div className="pt-2 border-t border-white/10">
              <span className="text-[10px] font-mono uppercase text-slate-400 block mb-2">
                Weakest Stage-4 Breakdown Laggards (Market-Neutral Short Pair Candidates)
              </span>
              <div className="flex flex-wrap gap-2 font-mono text-[11px]">
                {bearPod.market_neutral_short_legs.map((sl: any) => (
                  <span key={sl.symbol} className="px-2.5 py-1 rounded-lg bg-rose-500/15 border border-rose-500/30 text-rose-200">
                    <strong>{sl.symbol}</strong> ₹{sl.cmp} ({sl.rs_vs_nifty_20d}% RS)
                  </span>
                ))}
              </div>
            </div>
          )}
        </div>

        {/* LIQUIDBEES IDLE-CASH SWEEP & POST-TAX VALUE */}
        <div className="bg-white p-6 rounded-2xl border border-slate-200 shadow-sm flex flex-col justify-between space-y-3">
          <div>
            <span className="px-2 py-0.5 rounded bg-emerald-50 text-emerald-700 border border-emerald-200 font-mono text-[10px] font-bold">
              LIQUIDBEES / T-BILL SWEEP (6.5% P.A.)
            </span>
            <h3 className="font-heading font-black text-base text-slate-900 mt-2">
              Idle-Cash Yield & Post-Tax Equity
            </h3>
            <div className="mt-3 space-y-2 text-xs font-mono">
              <div className="flex justify-between">
                <span className="text-slate-500">Idle Unallocated Cash:</span>
                <strong className="text-slate-900">₹{Number(health?.liquid_sweep_opportunity?.idle_cash_inr || 0).toLocaleString('en-IN')}</strong>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-500">Projected Yield (6.5%):</span>
                <strong className="text-emerald-600">+₹{Number(health?.liquid_sweep_opportunity?.projected_annual_yield_inr || 0).toLocaleString('en-IN')}/yr</strong>
              </div>
              <div className="flex justify-between pt-2 border-t border-slate-100">
                <span className="text-slate-500">Est. Post-Tax Equity:</span>
                <strong className="text-indigo-700">₹{Number(summary.post_tax_equity_value || summary.equity_market_value || 0).toLocaleString('en-IN')}</strong>
              </div>
            </div>
          </div>
          <p className="text-[11px] text-slate-600 bg-slate-50 p-3 rounded-xl border border-slate-200">
            {health?.liquid_sweep_opportunity?.note || 'Sweep idle capital into LIQUIDBEES or 91-Day T-Bills so waiting in cash earns 6.5% p.a.'}
          </p>
        </div>
      </div>

      {/* ROW 2: TRUE SCIPY HRP WEIGHTS AUDIT + ALADDIN 4-SCENARIO CRASH STRESS TESTER */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* TRUE SCIPY HRP DENDROGRAM OPTIMAL WEIGHTS */}
        <div className="bg-white p-6 rounded-2xl border border-slate-200 shadow-sm space-y-4">
          <div className="flex items-center justify-between">
            <div>
              <h3 className="font-heading font-black text-sm text-slate-900 flex items-center gap-2">
                <Layers className="w-4 h-4 text-indigo-600" /> True scipy HRP Optimal vs Actual Weights
              </h3>
              <p className="text-xs text-slate-500">Ward-linkage hierarchical risk parity across your live open holdings</p>
            </div>
            <span className="text-[10px] font-mono font-bold px-2 py-0.5 rounded bg-indigo-50 text-indigo-700 border border-indigo-200">
              LÓPEZ DE PRADO HRP
            </span>
          </div>

          {holdings.length === 0 ? (
            <div className="p-6 text-center text-xs text-slate-500 bg-slate-50 rounded-xl border border-slate-200">
              No open holdings found in database. Open positions will automatically receive live scipy HRP optimal allocation targets here.
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-xs">
                <thead>
                  <tr className="text-left text-[10px] font-bold text-slate-400 uppercase border-b border-slate-100">
                    <th className="py-2">Symbol</th>
                    <th className="py-2 text-right">Actual %</th>
                    <th className="py-2 text-right">HRP Optimal %</th>
                    <th className="py-2 text-right">Drift</th>
                    <th className="py-2 text-right">Beta</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 font-mono">
                  {holdings.map((h: any) => {
                    const drift = Number(h.weight_drift_pct || 0);
                    return (
                      <tr key={h.symbol} className="hover:bg-slate-50">
                        <td className="py-2.5 font-sans">
                          <strong className="text-slate-900">{h.symbol}</strong>
                          <span className="block text-[10px] text-slate-400">{h.sector}</span>
                        </td>
                        <td className="py-2.5 text-right font-bold text-slate-800">{h.actual_weight_pct}%</td>
                        <td className="py-2.5 text-right font-bold text-indigo-700">{h.hrp_optimal_weight_pct}%</td>
                        <td className={`py-2.5 text-right font-bold ${Math.abs(drift) > 8 ? 'text-rose-600' : 'text-emerald-600'}`}>
                          {drift > 0 ? `+${drift}%` : `${drift}%`}
                        </td>
                        <td className="py-2.5 text-right text-slate-600">{h.beta_1y}</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </div>

        {/* ALADDIN 4-SCENARIO CRASH STRESS TESTER */}
        <div className="bg-white p-6 rounded-2xl border border-slate-200 shadow-sm space-y-4">
          <div className="flex items-center justify-between">
            <div>
              <h3 className="font-heading font-black text-sm text-slate-900 flex items-center gap-2">
                <Flame className="w-4 h-4 text-rose-500" /> Institutional Crash Stress Scenarios
              </h3>
              <p className="text-xs text-slate-500">Real 1Y Beta & Sector shock transmission across open portfolio</p>
            </div>
            <span className="text-[10px] font-mono font-bold px-2 py-0.5 rounded bg-rose-50 text-rose-700 border border-rose-200">
              LIVE STRESS ENGINE
            </span>
          </div>

          <div className="space-y-3">
            {stressTests.map((st: any) => (
              <div key={st.scenario} className="p-3.5 rounded-xl bg-slate-50 border border-slate-200 flex items-center justify-between gap-3">
                <span className="text-xs font-bold text-slate-800">{st.scenario}</span>
                <div className="text-right font-mono shrink-0">
                  <span className={`text-sm font-black ${st.impact_inr < 0 ? 'text-rose-600' : 'text-emerald-600'}`}>
                    {st.impact_inr < 0 ? '-' : '+'}₹{Math.abs(Number(st.impact_inr || 0)).toLocaleString('en-IN')}
                  </span>
                  <span className="block text-[10px] text-slate-500">({st.impact_pct}%)</span>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* LIVE 60-DAY CROSS-ASSET CORRELATION MATRIX */}
      <div className="bg-white p-6 rounded-2xl border border-slate-200 shadow-sm">
        <div className="flex items-center justify-between mb-3">
          <div>
            <h3 className="font-heading font-black text-sm text-slate-900">Live 60-Day Portfolio Cross-Asset Correlation Matrix</h3>
            <p className="text-xs text-slate-500">V2.6 Brain automatically vetoes new trades with &gt; 0.72 correlation to your existing holdings</p>
          </div>
          <span className="text-[10px] font-mono text-slate-500">Threshold: ≤ 0.72</span>
        </div>

        {corrSyms.length === 0 ? (
          <div className="p-4 bg-slate-50 rounded-xl text-xs text-slate-500">
            No multi-holding correlation matrix available yet.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="text-center font-mono text-xs border-separate border-spacing-1">
              <thead>
                <tr>
                  <th className="bg-slate-100 px-3 py-2 font-bold text-slate-600 rounded">ASSET</th>
                  {corrSyms.map((s) => (
                    <th key={s} className="bg-slate-100 px-3 py-2 font-bold text-slate-700 rounded">{s}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {corrSyms.map((rSym) => (
                  <tr key={rSym}>
                    <td className="bg-slate-100 px-3 py-2 font-bold text-slate-700 rounded text-left">{rSym}</td>
                    {corrSyms.map((cSym) => {
                      const val = corrVals[rSym]?.[cSym] ?? 0;
                      return (
                        <td key={cSym} className={`px-3 py-2 rounded ${getCorrColor(val, rSym === cSym)}`}>
                          {val.toFixed(2)}
                        </td>
                      );
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
};
