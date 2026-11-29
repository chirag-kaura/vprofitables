import React, { useState, useEffect } from 'react';
import {
  Radar, Sparkles, RefreshCw, PlusCircle, FileText, ArrowRight,
  CheckCircle2, AlertTriangle, Layers, Activity
} from 'lucide-react';
import { InstitutionalDossierModal } from '../components/InstitutionalDossierModal';

interface Props {
  onTradeClick: (symbol: string, price: number, side: 'BUY' | 'SELL') => void;
  onNavigate: (route: any) => void;
}

export const V2AlphaRadarView: React.FC<Props> = ({ onTradeClick, onNavigate }) => {
  const [opportunities, setOpportunities] = useState<any[]>([]);
  const [hmmRegime, setHmmRegime] = useState<any>(null);
  const [killSwitch, setKillSwitch] = useState<boolean>(false);
  const [loading, setLoading] = useState<boolean>(true);
  const [syncingFeeds, setSyncingFeeds] = useState<boolean>(false);
  const [syncMsg, setSyncMsg] = useState<string | null>(null);
  const [horizonFilter, setHorizonFilter] = useState<'all' | 'swing' | 'short-term' | 'long-term'>('all');
  const [dossierSym, setDossierSym] = useState<string | null>(null);
  const [dossierHor, setDossierHor] = useState<string | undefined>(undefined);
  const [isDossierOpen, setIsDossierOpen] = useState<boolean>(false);

  const fetchRadar = () => {
    setLoading(true);
    fetch('/api/v2/brain/opportunities?horizon=all&limit_per_desk=6&risk=balanced')
      .then(r => r.json())
      .then(d => {
        if (d && Array.isArray(d.opportunities)) setOpportunities(d.opportunities);
        if (d && d.hmm_regime) setHmmRegime(d.hmm_regime);
        setKillSwitch(Boolean(d?.kill_switch_active || d?.user_risk_settings?.kill_switch));
      })
      .catch(() => {})
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    fetchRadar();
  }, []);

  const handleSyncAlphaFeeds = async () => {
    setSyncingFeeds(true);
    setSyncMsg(null);
    try {
      const r = await fetch('/api/v2/alpha/sync');
      const d = await r.json();
      if (d && d.status === 'success') {
        const ragCnt = d.phase5_filings_rag?.total_rag_extractions ?? 0;
        const annCnt = d.phase1_free_alpha?.nse_corp_announcements?.inserted ?? 0;
        setSyncMsg(`Synced V2 Free Alpha Feeds (${annCnt} NSE catalysts · ${ragCnt} filings tones)`);
        fetchRadar();
      }
    } catch {
      setSyncMsg('Feed sync failed — check backend connection.');
    }
    setSyncingFeeds(false);
  };

  const filtered = horizonFilter === 'all'
    ? opportunities
    : opportunities.filter(o => (o.horizon || '').toLowerCase() === horizonFilter);

  return (
    <div className="space-y-6">
      {/* MASTHEAD */}
      <div className="bg-gradient-to-r from-slate-950 via-slate-900 to-indigo-950 text-white rounded-2xl p-6 border border-slate-800 shadow-lg flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div className="space-y-1.5">
          <div className="flex flex-wrap items-center gap-2">
            <span className="px-2.5 py-0.5 rounded bg-emerald-500/20 text-emerald-300 border border-emerald-500/30 font-mono text-[10px] font-bold">
              V2_UNIFIED_BRAIN_2.6 · LIVE ALPHA RADAR
            </span>
            {hmmRegime && (
              <span className="px-2.5 py-0.5 rounded bg-white/10 text-slate-200 border border-white/15 font-mono text-[10px] font-bold flex items-center gap-1">
                <Activity className="w-3 h-3 text-emerald-400" />
                HMM Bull {(hmmRegime.p_bull * 100).toFixed(0)}% · Risk {hmmRegime.smooth_risk_mult}x
              </span>
            )}
          </div>
          <h1 className="text-2xl font-black font-heading tracking-tight flex items-center gap-2">
            <Radar className="w-6 h-6 text-emerald-400" /> V2 Multi-Desk Alpha Scanner
          </h1>
          <p className="text-xs sm:text-sm text-slate-300 max-w-2xl">
            Live scan across 501 NSE equities combining Global Credit Lead-Lag, AVWAP/Intraday POC liquidity pools, VCP & Snapback Pods, True scipy HRP weights, and Point-in-Time Filings RAG.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2 shrink-0">
          <button
            onClick={handleSyncAlphaFeeds}
            disabled={syncingFeeds}
            className="px-4 py-2.5 rounded-xl bg-white/10 hover:bg-white/20 border border-white/15 text-white text-xs font-bold flex items-center gap-2 transition"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${syncingFeeds ? 'animate-spin' : ''}`} />
            {syncingFeeds ? 'Syncing NSE & Macro...' : 'Sync Free Alpha Feeds'}
          </button>
          <button
            onClick={fetchRadar}
            disabled={loading}
            className="px-4 py-2.5 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-bold flex items-center gap-2 transition shadow-md"
          >
            <Sparkles className="w-3.5 h-3.5" /> Rescan Universe
          </button>
        </div>
      </div>

      {syncMsg && (
        <div className="p-3 rounded-xl bg-emerald-50 border border-emerald-200 text-emerald-800 text-xs font-semibold flex items-center gap-2">
          <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" /> {syncMsg}
        </div>
      )}

      {killSwitch && (
        <div className="p-4 rounded-xl bg-rose-50 border border-rose-300 text-rose-800 text-xs font-bold flex items-center justify-between gap-3">
          <span className="flex items-center gap-2">
            <AlertTriangle className="w-4 h-4 text-rose-600" /> Capital Kill-Switch is ACTIVE — V2 Unified Brain has halted all new setups.
          </span>
          <button
            onClick={() => onNavigate('shield-risk-engine')}
            className="px-3 py-1.5 rounded-lg bg-rose-600 text-white text-xs font-bold"
          >
            Open Shield Risk Engine
          </button>
        </div>
      )}

      {/* HORIZON FILTER BAR */}
      <div className="flex flex-wrap items-center justify-between gap-3 bg-white p-4 rounded-2xl border border-slate-200 shadow-sm">
        <div className="flex flex-wrap gap-1.5">
          {(['all', 'swing', 'short-term', 'long-term'] as const).map(h => {
            const cnt = h === 'all' ? opportunities.length : opportunities.filter(o => o.horizon === h).length;
            return (
              <button
                key={h}
                onClick={() => setHorizonFilter(h)}
                className={`px-3.5 py-1.5 rounded-xl text-xs font-bold uppercase transition ${
                  horizonFilter === h ? 'bg-slate-900 text-white shadow-sm' : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
                }`}
              >
                {h} ({cnt})
              </button>
            );
          })}
        </div>
        <div className="text-xs font-mono text-slate-500 flex items-center gap-1.5">
          <Layers className="w-3.5 h-3.5 text-indigo-600" />
          HRP Portfolio Weights sum to 100% across qualified ledger
        </div>
      </div>

      {/* LIVE OPPORTUNITY TABLE */}
      <div className="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden">
        {loading ? (
          <div className="p-12 text-center text-xs font-mono text-slate-500">
            Scanning 501 NSE equities through V2.6 Unified Autonomous Brain...
          </div>
        ) : filtered.length === 0 ? (
          <div className="p-12 text-center text-sm text-slate-500">
            No qualified setups in this horizon today — capital preserved.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-xs">
              <thead className="bg-slate-50 border-b border-slate-200 text-[10px] font-bold text-slate-500 uppercase">
                <tr>
                  <th className="py-3 px-4 text-left">Symbol / Desk</th>
                  <th className="py-3 px-3 text-right">Entry / CMP</th>
                  <th className="py-3 px-3 text-right">Stop / Target 1</th>
                  <th className="py-3 px-3 text-center">R:R / Conv</th>
                  <th className="py-3 px-3 text-center">HRP / Diffusion</th>
                  <th className="py-3 px-3 text-right">AVWAP / POC</th>
                  <th className="py-3 px-4 text-left">V2.6 Institutional Catalyst</th>
                  <th className="py-3 px-4 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {filtered.map(op => {
                  const ep = op.execution_plan || {};
                  return (
                    <tr key={op.id} className="hover:bg-slate-50/80 transition">
                      <td className="py-3 px-4">
                        <strong className="text-sm font-heading font-black text-slate-900 block">{op.symbol}</strong>
                        <span className="text-[10px] font-bold uppercase text-blue-700 bg-blue-50 px-1.5 py-0.5 rounded">
                          {op.horizon_label}
                        </span>
                      </td>
                      <td className="py-3 px-3 text-right font-mono">
                        <strong className="text-slate-900 block">₹{Number(op.entry).toFixed(2)}</strong>
                        <span className="text-[10px] text-slate-400">CMP ₹{Number(op.cmp).toFixed(2)}</span>
                      </td>
                      <td className="py-3 px-3 text-right font-mono">
                        <span className="text-rose-600 block">SL ₹{Number(op.stop_loss).toFixed(2)}</span>
                        <span className="text-emerald-600 font-bold">T1 ₹{Number(op.target1).toFixed(2)}</span>
                      </td>
                      <td className="py-3 px-3 text-center font-mono">
                        <strong className="text-blue-700 block">1 : {op.rr}</strong>
                        <span className="text-[10px] text-emerald-700 font-bold">{op.conviction_pct}%</span>
                      </td>
                      <td className="py-3 px-3 text-center font-mono">
                        <span className="inline-block px-2 py-0.5 rounded bg-indigo-50 text-indigo-700 font-bold text-[10px]">
                          HRP {op.hrp_weight_pct ?? '—'}%
                        </span>
                        <span className="block text-[10px] text-slate-500 mt-0.5">
                          ~{ep.holdDays ?? '—'}d ({ep.sellDate ?? '—'})
                        </span>
                      </td>
                      <td className="py-3 px-3 text-right font-mono text-[11px]">
                        <span className="block text-slate-700">AVWAP {op.avwap ? `₹${Number(op.avwap).toFixed(0)}` : '—'}</span>
                        <span className="block text-slate-400">POC {op.volume_profile?.poc ? `₹${Number(op.volume_profile.poc).toFixed(0)}` : '—'}</span>
                      </td>
                      <td className="py-3 px-4 max-w-xs">
                        <p className="text-[11px] text-slate-700 line-clamp-2">{op.fit_reason}</p>
                        <span className="text-[10px] font-mono text-emerald-700 font-semibold">{op.status_label}</span>
                      </td>
                      <td className="py-3 px-4 text-right">
                        <div className="flex items-center justify-end gap-1.5">
                          <button
                            onClick={() => {
                              setDossierSym(op.symbol);
                              setDossierHor(op.horizon);
                              setIsDossierOpen(true);
                            }}
                            className="p-1.5 rounded-lg bg-slate-100 hover:bg-slate-200 text-slate-700"
                            title="2-Page Research Dossier"
                          >
                            <FileText className="w-3.5 h-3.5" />
                          </button>
                          <button
                            onClick={() => {
                              localStorage.setItem('vprof_advisor_symbol', op.symbol);
                              localStorage.setItem('vprof_advisor_v2_opp', JSON.stringify(op));
                              onNavigate('ai-advisor');
                            }}
                            className="p-1.5 rounded-lg bg-blue-50 hover:bg-blue-100 text-blue-700"
                            title="Open in AI Advisor"
                          >
                            <ArrowRight className="w-3.5 h-3.5" />
                          </button>
                          <button
                            onClick={() => onTradeClick(op.symbol, Number(op.entry), 'BUY')}
                            className="px-2.5 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white font-bold text-[11px] flex items-center gap-1"
                          >
                            <PlusCircle className="w-3 h-3" /> Buy
                          </button>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <InstitutionalDossierModal
        isOpen={isDossierOpen}
        symbol={dossierSym || undefined}
        horizon={dossierHor}
        onClose={() => setIsDossierOpen(false)}
        onTradeClick={(sym: string, px: number, side?: 'BUY' | 'SELL') => {
          setIsDossierOpen(false);
          onTradeClick(sym, px, side || 'BUY');
        }}
      />
    </div>
  );
};
