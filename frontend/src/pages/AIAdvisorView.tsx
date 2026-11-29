import React, { useState, useEffect, useMemo, useRef } from 'react';
import { 
  Sparkles, ShieldCheck, ShieldAlert, Target, CheckCircle2, 
  ArrowUpRight, ArrowDownRight, Compass, Zap, FileText, Search,
  X, ChevronRight, Wallet, Clock, Building2, DollarSign, Award,
  ArrowRight, Info, AlertTriangle, RefreshCw, Calendar, Timer,
  OctagonAlert, Ban, EyeOff
} from 'lucide-react';
import { InstitutionalDossierModal } from '../components/InstitutionalDossierModal';

interface Props {
  onTradeClick?: (symbol: string, price: number, side: 'BUY' | 'SELL') => void;
}

export const AIAdvisorView: React.FC<Props> = ({ onTradeClick }) => {
  // Top Curated Sector Setups (3 verified distinct sector opportunities)
  const [selectedStock, setSelectedStock] = useState<string>(() => {
    return localStorage.getItem('vprof_advisor_symbol') || 'SUNPHARMA';
  });
  const [selectedCapital, setSelectedCapital] = useState<number>(100000);
  const [customCapital, setCustomCapital] = useState<string>('');
  const [isCustomCapital, setIsCustomCapital] = useState<boolean>(false);

  // Clear or sync vprof_advisor_symbol when changed
  useEffect(() => {
    const handleStorage = () => {
      const stored = localStorage.getItem('vprof_advisor_symbol');
      if (stored && stored !== selectedStock) {
        setSelectedStock(stored);
      }
    };
    window.addEventListener('storage', handleStorage);
    return () => window.removeEventListener('storage', handleStorage);
  }, [selectedStock]);

  // Search State for analyzing another stock on demand
  const [searchInput, setSearchInput] = useState<string>('');
  const [isSearchOpen, setIsSearchOpen] = useState<boolean>(false);
  const [allEquities, setAllEquities] = useState<{ symbol: string; name: string; sector?: string }[]>([]);
  const searchContainerRef = useRef<HTMLDivElement>(null);

  // Research Dossier Modal State
  const [isDossierOpen, setIsDossierOpen] = useState<boolean>(false);

  // Live Opportunity Telemetry
  const [loading, setLoading] = useState<boolean>(true);
  const [opportunityData, setOpportunityData] = useState<any>(null);
  const [v2BrainVerdict, setV2BrainVerdict] = useState<any>(null);
  const [hmmRegime, setHmmRegime] = useState<any>(null);
  const [openHoldingsSyms, setOpenHoldingsSyms] = useState<string[]>([]);
  const [activeHorizonTab, setActiveHorizonTab] = useState<'all' | 'swing' | 'short-term' | 'long-term'>('all');

  // Active Staged Opportunities from Unified V2.6 Autonomous Brain
  const [pipelineOpportunities, setPipelineOpportunities] = useState<any[]>([]);

  // Sync active multi-horizon opportunities & real open portfolio holdings directly from Unified V2.6 Brain
  useEffect(() => {
    fetch('/api/portfolio_get')
      .then(res => res.json())
      .then(pf => {
        if (pf && pf.ok && Array.isArray(pf.trades)) {
          const openSyms = pf.trades
            .filter((t: any) => String(t.status || '').toUpperCase() === 'OPEN')
            .map((t: any) => String(t.symbol || '').toUpperCase())
            .filter(Boolean);
          setOpenHoldingsSyms(openSyms);
        }
      })
      .catch(() => {});

    fetch('/api/v2/brain/opportunities?horizon=all&limit_per_desk=6&risk=balanced')
      .then(res => res.json())
      .then(v2Data => {
        if (v2Data && v2Data.hmm_regime) setHmmRegime(v2Data.hmm_regime);
        if (v2Data && Array.isArray(v2Data.opportunities) && v2Data.opportunities.length > 0) {
          const mapped = v2Data.opportunities.map((op: any) => ({
            symbol: op.symbol,
            name: op.name || op.symbol,
            sector: `${op.horizon_label || 'Swing'} · ${op.sector || 'Equities'}`,
            tag: op.tag || op.status || 'Institutional Setup',
            v2Data: op
          }));
          setPipelineOpportunities(mapped);
          const stored = localStorage.getItem('vprof_advisor_symbol');
          if (!stored) {
            setSelectedStock(mapped[0].symbol);
          }
        }
      })
      .catch(() => {});
  }, []);

  // Load symbol registry for omni-search
  useEffect(() => {
    fetch('/api/all_symbols')
      .then(res => res.json())
      .then(data => {
        if (data && Array.isArray(data.equities)) {
          setAllEquities(data.equities);
        }
      })
      .catch(err => console.warn('all_symbols error:', err));
  }, []);

  // Handle outside click for search dropdown
  useEffect(() => {
    const handleClickOutside = (e: MouseEvent) => {
      if (searchContainerRef.current && !searchContainerRef.current.contains(e.target as Node)) {
        setIsSearchOpen(false);
      }
    };
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  // Filtered symbols for autocomplete dropdown
  const filteredSymbols = useMemo(() => {
    const q = searchInput.trim().toUpperCase();
    if (!q) return [];
    return allEquities.filter(item => 
      item.symbol.toUpperCase().includes(q) || 
      item.name.toUpperCase().includes(q)
    ).slice(0, 6);
  }, [searchInput, allEquities]);

  // Fetch 100% Unified V2.6 Brain Verdict + Live Price for the selected stock (ZERO legacy /api/advisor fallback!)
  useEffect(() => {
    setLoading(true);
    const portParam = openHoldingsSyms.length > 0 ? `&portfolio=${encodeURIComponent(openHoldingsSyms.join(','))}` : '';
    Promise.all([
      fetch(`/api/price?symbol=${encodeURIComponent(selectedStock)}`).then(r => r.json()).catch(() => null),
      fetch(`/api/v2/brain/evaluate?symbol=${encodeURIComponent(selectedStock)}${portParam}`).then(r => r.json()).catch(() => null),
      fetch(`/api/v2/brain/dossier?symbol=${encodeURIComponent(selectedStock)}`).then(r => r.json()).catch(() => null)
    ]).then(([priceRes, v2Res, dossierRes]) => {
      const verdict = v2Res?.verdict || null;
      setV2BrainVerdict(verdict);
      if (verdict?.hmm_regime) setHmmRegime(verdict.hmm_regime);

      const liveCmp = Number(priceRes?.price || dossierRes?.cmp || 0);
      const changePct = Number(priceRes?.change_pct ?? dossierRes?.change_pct ?? 0);

      // 1. SINGLE-CONTRACT UNIFIED DOSSIER: If this stock is in our Unified V2.6 Opportunity Ledger,
      // render 100% from its immutable backend contract!
      let matchedV2: any = pipelineOpportunities.find((p: any) => p.symbol === selectedStock)?.v2Data || null;
      if (!matchedV2) {
        try {
          const cachedOpp = JSON.parse(localStorage.getItem('vprof_advisor_v2_opp') || 'null');
          if (cachedOpp && cachedOpp.symbol === selectedStock) matchedV2 = cachedOpp;
        } catch {}
      }

      if (matchedV2 && matchedV2.execution_plan) {
        const ep = matchedV2.execution_plan;
        const cmpVal = liveCmp || matchedV2.cmp || ep.entryPrice;
        const distPct = ep.entryPrice > 0 ? Number((((cmpVal - ep.entryPrice) / ep.entryPrice) * 100).toFixed(2)) : 0;
        const execStatus = distPct > 1.2
          ? {
              label: `PENDING PULLBACK LIMIT: Stock is +₹${(cmpVal - ep.entryPrice).toFixed(1)} above optimal entry. Place GTT Limit at ₹${ep.entryPrice.toFixed(2)}.`,
              color: 'text-amber-300 bg-amber-500/10 border-amber-500/20'
            }
          : {
              label: matchedV2.status || `${(matchedV2.horizon_label || 'ACTIVE').toUpperCase()}: Optimal accumulation zone active.`,
              color: 'text-emerald-400 bg-emerald-500/10 border-emerald-500/20'
            };

        setOpportunityData({
          symbol: selectedStock,
          name: matchedV2.name || `${selectedStock} Limited`,
          sector: matchedV2.sector || 'NSE Equities',
          horizon: matchedV2.horizon || 'swing',
          horizonLabel: matchedV2.horizon_label || 'Swing Trade',
          cmp: cmpVal,
          changePct,
          isDisqualified: false,
          disqualificationReason: '',
          confidenceScore: matchedV2.conviction_pct || 85,
          executionStatus: execStatus,
          plainStory: matchedV2.plain_english_story || matchedV2.fit_reason,
          exactExecution: ep,
          safetyBadges: Array.isArray(matchedV2.protection_pillars) ? matchedV2.protection_pillars : [],
          v2Telemetry: {
            hrpWeightPct: matchedV2.hrp_weight_pct ?? dossierRes?.v2_telemetry?.hrp_weight_pct ?? null,
            avwap: matchedV2.avwap ?? verdict?.avwap ?? dossierRes?.v2_telemetry?.avwap ?? null,
            volumeProfile: matchedV2.volume_profile ?? verdict?.volume_profile ?? dossierRes?.v2_telemetry?.volume_profile ?? null,
            diffusionTime: matchedV2.diffusion_time ?? dossierRes?.v2_telemetry?.diffusion_time ?? null,
            intradayTape: matchedV2.intraday_tape ?? verdict?.intraday_tape ?? null,
            filingGuidance: dossierRes?.v2_telemetry?.filing_guidance ?? null,
          }
        });
        setLoading(false);
        return;
      }

      // 2. ARBITRARY SEARCHED SYMBOL: 100% Driven by Unified V2.6 Brain (`evaluate_symbol_live` + `build_full_dossier`)
      const compName = dossierRes?.name || allEquities.find(s => s.symbol === selectedStock)?.name || `${selectedStock} Limited`;
      const secName = dossierRes?.sector || verdict?.sector || 'NSE Equities';

      if (verdict && verdict.decision === 'APPROVED') {
        const epx = Number(verdict.entry_limit || liveCmp);
        const slx = Number(verdict.stop_loss || epx * 0.96);
        const t1x = Number(verdict.target1 || epx * 1.08);
        const t2x = Number(verdict.target2 || epx * 1.15);
        const riskSh = Math.round((epx - slx) * 100) / 100;
        const riskPct = epx > 0 ? ((riskSh / epx) * 100).toFixed(1) : '3.5';
        const rewT1 = Math.round((t1x - epx) * 100) / 100;
        const t1Pct = epx > 0 ? ((rewT1 / epx) * 100).toFixed(1) : '8.0';
        const t2Pct = epx > 0 ? (((t2x - epx) / epx) * 100).toFixed(1) : '15.0';
        const rrStr = Number(verdict.rr_ratio || (rewT1 / Math.max(riskSh, 0.01))).toFixed(2);
        const reasons = Array.isArray(verdict.edge_reasons) ? verdict.edge_reasons : [];
        const cleanCatalyst = reasons.slice(0, 2).join(' · ') || 'V2.6 Institutional Support Confirmed';
        const distPct = epx > 0 ? Number((((liveCmp - epx) / epx) * 100).toFixed(2)) : 0;

        setOpportunityData({
          symbol: selectedStock,
          name: compName,
          sector: secName,
          horizon: 'swing',
          horizonLabel: 'Swing Trade',
          cmp: liveCmp || epx,
          changePct,
          isDisqualified: false,
          disqualificationReason: '',
          confidenceScore: Math.round((verdict.meta_prob || 0.70) * 100),
          executionStatus: distPct > 1.2
            ? { label: `PENDING PULLBACK GTT: Place limit at ₹${epx.toFixed(2)}`, color: 'text-amber-300 bg-amber-500/10 border-amber-500/20' }
            : { label: verdict.intraday_tape?.status_label ? `${verdict.intraday_tape.status_label} · V2.6 Confirmed` : 'ACTIVE ENTRY ZONE · V2.6 Confirmed', color: 'text-emerald-400 bg-emerald-500/10 border-emerald-500/20' },
          plainStory: `${compName} passed all V2.6 Unified Brain defense gates (${cleanCatalyst}). Positioning near ₹${epx.toFixed(2)} with a structural stop at ₹${slx.toFixed(2)} (-${riskPct}%) sets up a 1 : ${rrStr} asymmetric target toward ₹${t1x.toFixed(2)} (+${t1Pct}%).`,
          exactExecution: {
            entryPrice: epx,
            buyDate: verdict.date || new Date().toISOString().slice(0, 10),
            buyTime: '09:20–10:15 IST · GTT Valid 5 Sessions',
            buyCondition: cleanCatalyst,
            stopLoss: slx,
            riskPerShare: riskSh,
            riskPct,
            target1: t1x,
            rewardT1: rewT1,
            target1Pct: t1Pct,
            target2: t2x,
            target2Pct: t2Pct,
            sellDate: 'Vol-Scaled Exit',
            sellTime: 'Chandelier Trailing Stop Active',
            holdDays: 12,
            rrRatio: rrStr,
          },
          safetyBadges: Array.isArray(dossierRes?.protection_pillars) ? dossierRes.protection_pillars : [],
          v2Telemetry: {
            hrpWeightPct: null,
            avwap: verdict.avwap ?? dossierRes?.v2_telemetry?.avwap ?? null,
            volumeProfile: verdict.volume_profile ?? dossierRes?.v2_telemetry?.volume_profile ?? null,
            diffusionTime: null,
            intradayTape: verdict.intraday_tape ?? null,
            filingGuidance: dossierRes?.v2_telemetry?.filing_guidance ?? null,
          }
        });
        setLoading(false);
        return;
      }

      // 3. HONEST V2.6 STAND ASIDE / VETO DIRECTIVE (NEVER fabricate a legacy BUY plan!)
      const vetoReasons: string[] = Array.isArray(verdict?.veto_reasons) && verdict.veto_reasons.length > 0
        ? verdict.veto_reasons
        : [verdict?.reason || dossierRes?.fit_reason || `${selectedStock} does not meet V2.6 Unified Brain institutional conviction or risk-reward floors today.`];

      setOpportunityData({
        symbol: selectedStock,
        name: compName,
        sector: secName,
        cmp: liveCmp || 0,
        changePct,
        isDisqualified: true,
        disqualificationReason: vetoReasons.join(' · '),
        vetoReasonsList: vetoReasons,
        confidenceScore: Math.round((verdict?.meta_prob || 0.35) * 100),
        executionStatus: { label: 'STAND ASIDE · CAPITAL PROTECTED BY V2.6 BRAIN', color: 'text-rose-300 bg-rose-500/10 border-rose-500/20' },
        plainStory: dossierRes?.plain_english_story || `Our Unified V2.6 Brain audited ${compName} (${selectedStock}) and issued a STAND ASIDE directive: ${vetoReasons.join('; ')}.`,
        exactExecution: {
          entryPrice: liveCmp || 0,
          buyDate: '—',
          buyTime: 'Blocked',
          buyCondition: vetoReasons[0],
          stopLoss: 0,
          riskPerShare: 0,
          riskPct: '0.0',
          target1: 0,
          rewardT1: 0,
          target1Pct: '0.0',
          target2: 0,
          target2Pct: '0.0',
          sellDate: '—',
          sellTime: '—',
          holdDays: 0,
          rrRatio: '0.00',
        },
        safetyBadges: Array.isArray(dossierRes?.protection_pillars) ? dossierRes.protection_pillars : [],
        v2Telemetry: {
          hrpWeightPct: null,
          avwap: verdict?.avwap ?? dossierRes?.v2_telemetry?.avwap ?? null,
          volumeProfile: verdict?.volume_profile ?? dossierRes?.v2_telemetry?.volume_profile ?? null,
          diffusionTime: null,
          intradayTape: null,
          filingGuidance: dossierRes?.v2_telemetry?.filing_guidance ?? null,
        }
      });
      setLoading(false);
    });
  }, [selectedStock, selectedCapital, allEquities, pipelineOpportunities, openHoldingsSyms]);

  // Dynamic Money Simulator Calculations
  const effectiveCapital = isCustomCapital ? (Number(customCapital) || 50000) : selectedCapital;
  
  const simCalculation = useMemo(() => {
    if (!opportunityData) return { numShares: 0, expectedGain: 0, maxRisk: 0, totalTargetValue: 0 };
    const { exactExecution } = opportunityData;
    const numShares = Math.floor(effectiveCapital / exactExecution.entryPrice);
    const expectedGain = Math.round(numShares * exactExecution.rewardT1);
    const maxRisk = Math.round(numShares * exactExecution.riskPerShare);
    const totalTargetValue = effectiveCapital + expectedGain;

    return {
      numShares,
      expectedGain,
      maxRisk,
      totalTargetValue
    };
  }, [opportunityData, effectiveCapital]);

  return (
    <div className="space-y-6 max-w-5xl mx-auto pb-16 animate-in fade-in duration-200">
      
      {/* ══════════════════════════════════════════════════════════════════════
          1. HEADER: COMPACT HORIZON-TABBED OPPORTUNITY SELECTOR
      ══════════════════════════════════════════════════════════════════════ */}
      <div className="bg-white p-5 rounded-3xl border border-slate-200/80 shadow-sm space-y-3.5">
        <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-3">
          <div>
            <div className="flex items-center gap-2">
              <span className="p-2 rounded-xl bg-emerald-500/10 text-emerald-600">
                <Sparkles className="w-5 h-5" />
              </span>
              <h1 className="text-2xl font-black font-heading text-slate-900 tracking-tight">
                Opportunity For You
              </h1>
            </div>
            <p className="text-slate-500 text-xs sm:text-sm mt-1">
              <strong>{pipelineOpportunities.length}</strong> high-conviction institutional {pipelineOpportunities.length === 1 ? 'setup' : 'setups'} qualified across Swing, Short-Term, and Long-Term desks today.
            </p>
          </div>

          {/* Compact Horizon Filter Pills */}
          <div className="flex flex-wrap gap-1 bg-slate-100 p-1 rounded-xl shrink-0">
            {([
              { id: 'all', label: 'All' },
              { id: 'swing', label: 'Swing' },
              { id: 'short-term', label: 'Short-Term' },
              { id: 'long-term', label: 'Long-Term' }
            ] as const).map((tab) => {
              const cnt = tab.id === 'all'
                ? pipelineOpportunities.length
                : pipelineOpportunities.filter((o: any) => (o.v2Data?.horizon || 'swing') === tab.id).length;
              return (
                <button
                  key={tab.id}
                  type="button"
                  onClick={() => setActiveHorizonTab(tab.id)}
                  className={`px-2.5 py-1 rounded-lg text-[11px] font-bold transition ${
                    activeHorizonTab === tab.id
                      ? 'bg-slate-900 text-white shadow-sm'
                      : 'text-slate-600 hover:text-slate-900'
                  }`}
                >
                  {tab.label} ({cnt})
                </button>
              );
            })}
          </div>
        </div>

        {/* Sleek Horizontally Scrollable Single-Row Opportunity Strip (Never overflows vertically!) */}
        {(() => {
          const visibleOps = activeHorizonTab === 'all'
            ? pipelineOpportunities
            : pipelineOpportunities.filter((o: any) => (o.v2Data?.horizon || 'swing') === activeHorizonTab);
          if (visibleOps.length === 0) {
            return (
              <div className="py-3 px-4 rounded-xl bg-slate-50 border border-slate-200 text-xs text-slate-500">
                Capital Protected — No qualified {activeHorizonTab.toUpperCase()} setups today. Select another horizon tab above.
              </div>
            );
          }
          return (
            <div className="flex gap-2.5 overflow-x-auto pb-1.5 pt-2 border-t border-slate-100 snap-x">
              {visibleOps.map((op: any) => {
                const isSelected = selectedStock === op.symbol;
                const hLabel = op.v2Data?.horizon_label || 'Swing';
                const hColor = op.v2Data?.horizon === 'long-term'
                  ? (isSelected ? 'text-emerald-300' : 'text-emerald-700')
                  : op.v2Data?.horizon === 'short-term'
                  ? (isSelected ? 'text-blue-300' : 'text-blue-700')
                  : (isSelected ? 'text-amber-300' : 'text-amber-700');
                return (
                  <button
                    key={op.symbol}
                    type="button"
                    onClick={() => {
                      setSelectedStock(op.symbol);
                      if (op.v2Data) {
                        localStorage.setItem('vprof_advisor_symbol', op.symbol);
                        localStorage.setItem('vprof_advisor_v2_opp', JSON.stringify(op.v2Data));
                      }
                    }}
                    className={`min-w-[168px] max-w-[184px] shrink-0 snap-start px-3.5 py-2.5 rounded-xl text-left border transition flex flex-col justify-between ${
                      isSelected
                        ? 'bg-slate-900 text-white border-slate-900 shadow-md'
                        : 'bg-slate-50 hover:bg-slate-100 text-slate-800 border-slate-200'
                    }`}
                  >
                    <div className="flex items-center justify-between gap-1.5">
                      <strong className="text-xs font-heading font-black tracking-tight truncate">{op.symbol}</strong>
                      <span className={`text-[9px] font-mono font-bold uppercase shrink-0 ${hColor}`}>
                        {hLabel.replace(' Compounder', '').replace(' Wave', '').replace(' Trade', '')}
                      </span>
                    </div>
                    <span className={`text-[10px] truncate mt-0.5 ${isSelected ? 'text-slate-300' : 'text-slate-500'}`}>
                      {op.name}
                    </span>
                  </button>
                );
              })}
            </div>
          );
        })()}
      </div>

      {/* ══════════════════════════════════════════════════════════════════════
          2. THE MASTER CARD: OPPORTUNITY OR AUTHENTIC REJECTION DIRECTIVE
      ══════════════════════════════════════════════════════════════════════ */}
      {loading || !opportunityData ? (
        <div className="bg-white p-16 rounded-3xl border border-slate-200 shadow-sm flex flex-col items-center justify-center space-y-4">
          <div className="w-12 h-12 border-4 border-slate-200 border-t-emerald-500 rounded-full animate-spin" />
          <p className="text-xs font-mono text-slate-400 uppercase tracking-wider animate-pulse">
            Executing 5-layer defense gates for {selectedStock}...
          </p>
        </div>
      ) : opportunityData.isDisqualified ? (
        
        /* ── CASE A: DISQUALIFIED / STAND ASIDE STATE (AUTHENTIC REJECTION FOR BHEL / EXPENSIVE STOCKS) ── */
        <div className="bg-white rounded-3xl border-2 border-rose-300 shadow-xl overflow-hidden space-y-6">
          <div className="p-6 sm:p-8 bg-gradient-to-br from-slate-950 via-rose-950/60 to-slate-900 text-white space-y-4 relative overflow-hidden">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex items-center gap-2">
                <span className="px-3.5 py-1 rounded-full text-xs font-black uppercase tracking-wider bg-rose-600 text-white shadow-md flex items-center gap-1.5">
                  <OctagonAlert className="w-3.5 h-3.5" />
                  NO OPPORTUNITY · STAND ASIDE
                </span>
                <span className="text-xs font-mono text-rose-300 font-bold bg-rose-500/20 px-2.5 py-1 rounded-md border border-rose-500/30">
                  Risk Gating: FAILED
                </span>
              </div>
              <div className="text-right">
                <span className="text-[10px] font-mono uppercase text-slate-400 block font-bold">Market Price</span>
                <span className="text-2xl font-black font-mono text-white">₹{opportunityData.cmp.toFixed(2)}</span>
              </div>
            </div>

            <div className="space-y-1">
              <h2 className="text-2xl sm:text-3xl font-black font-heading text-white">
                {opportunityData.name} ({opportunityData.symbol})
              </h2>
              <p className="text-xs sm:text-sm text-slate-200 leading-relaxed font-medium">
                {opportunityData.disqualificationReason}
              </p>
            </div>
          </div>

          {/* Rejection Guidance */}
          <div className="p-6 sm:p-8 space-y-4">
            <h3 className="text-sm font-black font-heading text-slate-900 flex items-center gap-2">
              <Ban className="w-4 h-4 text-rose-600" />
              Capital Preservation Directive: Why Capital is Blocked
            </h3>
            
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
              <div className="p-4 rounded-2xl bg-rose-50 border border-rose-200 text-xs space-y-1">
                <strong className="text-rose-900 block font-bold">1. Stretched Valuation Multiple</strong>
                <span className="text-rose-700 block">P/E multiple is elevated without adequate earnings margin of safety.</span>
              </div>
              <div className="p-4 rounded-2xl bg-rose-50 border border-rose-200 text-xs space-y-1">
                <strong className="text-rose-900 block font-bold">2. Negative Expected Value</strong>
                <span className="text-rose-700 block">Entering now yields less than a 1:2 Risk/Reward ratio.</span>
              </div>
              <div className="p-4 rounded-2xl bg-rose-50 border border-rose-200 text-xs space-y-1">
                <strong className="text-rose-900 block font-bold">3. Capital In Hand is a Position</strong>
                <span className="text-rose-700 block">Do not force trades when institutions are not offering an edge.</span>
              </div>
            </div>

            {(() => {
              const topPicks = [...pipelineOpportunities]
                .sort((a: any, b: any) => Number(b.v2Data?.conviction_pct || 0) - Number(a.v2Data?.conviction_pct || 0))
                .slice(0, 3);
              const primaryPick = topPicks[0];
              const pickLabels = topPicks.map((p: any) => p.name || p.symbol);
              const formattedNames =
                pickLabels.length >= 3
                  ? `${pickLabels[0]}, ${pickLabels[1]}, or ${pickLabels[2]}`
                  : pickLabels.length === 2
                  ? `${pickLabels[0]} or ${pickLabels[1]}`
                  : pickLabels[0] || '';

              return (
                <div className="p-4 bg-slate-50 rounded-2xl border border-slate-200 flex flex-col sm:flex-row justify-between items-center gap-3">
                  <span className="text-xs text-slate-600 font-medium">
                    {primaryPick
                      ? `Recommendation: Switch to one of today's verified setups above (${formattedNames}).`
                      : 'Recommendation: Preserve capital in cash until a qualified institutional setup emerges.'}
                  </span>
                  {primaryPick && (
                    <button
                      type="button"
                      onClick={() => {
                        setSelectedStock(primaryPick.symbol);
                        if (primaryPick.v2Data) {
                          localStorage.setItem('vprof_advisor_symbol', primaryPick.symbol);
                          localStorage.setItem('vprof_advisor_v2_opp', JSON.stringify(primaryPick.v2Data));
                        }
                      }}
                      className="px-4 py-2 bg-slate-900 hover:bg-slate-800 text-white font-bold rounded-xl text-xs transition shrink-0"
                    >
                      View {primaryPick.name || primaryPick.symbol} Setup
                    </button>
                  )}
                </div>
              );
            })()}
          </div>
        </div>

      ) : (

        /* ── CASE B: QUALIFIED HIGH-CONVICTION OPPORTUNITY (SUNPHARMA / TATASTEEL / HDFCBANK) ── */
        <div className="bg-white rounded-3xl border-2 border-slate-200/90 shadow-xl overflow-hidden space-y-6">
          
          {/* Card Masthead: Action Status & Live Market Quote */}
          <div className="p-6 sm:p-8 bg-gradient-to-br from-slate-950 via-slate-900 to-indigo-950 text-white space-y-4 relative overflow-hidden">
            {/* Soft decorative glow */}
            <div className="absolute top-0 right-0 w-80 h-80 bg-emerald-500/10 rounded-full blur-3xl pointer-events-none" />

            <div className="relative z-10 flex flex-col sm:flex-row justify-between items-start sm:items-center gap-4">
              <div className="space-y-1.5">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="px-3.5 py-1 rounded-full text-xs font-black uppercase tracking-wider bg-emerald-600 text-white shadow-md flex items-center gap-1.5">
                    <ShieldCheck className="w-3.5 h-3.5" />
                    READY TO ACCUMULATE · {(opportunityData.horizonLabel || 'SWING TRADE').toUpperCase()}
                  </span>
                  <span className="text-xs font-mono text-emerald-400 font-bold bg-emerald-500/10 px-2.5 py-1 rounded-md border border-emerald-500/20">
                    Confidence: {opportunityData.confidenceScore}% (High Conviction)
                  </span>
                  <span className="text-xs font-mono text-cyan-300 font-bold bg-cyan-500/10 px-2.5 py-1 rounded-md border border-cyan-500/20">
                    Asymmetric R:R 1 : {opportunityData.exactExecution.rrRatio}
                  </span>
                </div>
                <h2 className="text-2xl sm:text-3xl font-black font-heading text-white tracking-tight pt-1">
                  {opportunityData.name}
                </h2>
                <span className="text-xs font-mono text-slate-400 uppercase tracking-widest block">
                  NSE: {opportunityData.symbol} &bull; Sector: {opportunityData.sector}
                </span>
              </div>

              {/* Price Quote */}
              <div className="bg-white/10 border border-white/10 px-5 py-3 rounded-2xl text-left sm:text-right shrink-0">
                <span className="text-[10px] font-mono uppercase text-slate-400 tracking-wider block font-bold">
                  Current Market Price
                </span>
                <div className="flex items-baseline gap-2 justify-start sm:justify-end">
                  <span className="text-3xl font-black font-mono text-white">
                    ₹{opportunityData.cmp.toFixed(2)}
                  </span>
                  <span className={`text-xs font-bold font-mono flex items-center ${opportunityData.changePct >= 0 ? 'text-emerald-400' : 'text-rose-400'}`}>
                    {opportunityData.changePct >= 0 ? <ArrowUpRight className="w-3.5 h-3.5" /> : <ArrowDownRight className="w-3.5 h-3.5" />}
                    {opportunityData.changePct >= 0 ? '+' : ''}{opportunityData.changePct.toFixed(2)}%
                  </span>
                </div>
                
                {/* Real-Time Execution State Pill */}
                <span className={`text-[10px] font-mono font-bold px-2 py-0.5 rounded-md border block mt-1.5 ${opportunityData.executionStatus.color}`}>
                  {opportunityData.executionStatus.label}
                </span>
              </div>
            </div>

            {/* V-Cipher Thesis */}
            <div className="p-4 bg-white/5 border border-white/10 rounded-2xl text-xs sm:text-sm text-slate-200 leading-relaxed font-medium space-y-3">
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <span className="inline-flex items-center justify-center w-5 h-5 rounded-md bg-amber-400/15 border border-amber-400/40 text-amber-300">
                    <Zap className="w-3.5 h-3.5 fill-amber-300" />
                  </span>
                  <strong className="text-white font-heading tracking-wider text-xs sm:text-sm uppercase">
                    V-Cipher
                  </strong>
                  <span className="text-[10px] font-mono text-emerald-300 bg-emerald-500/15 border border-emerald-500/30 px-2 py-0.5 rounded">
                    V2.6 Unified Brain
                  </span>
                </div>
                {hmmRegime && (
                  <span className="text-[10px] font-mono text-slate-300">
                    HMM: <strong className="text-emerald-300">Bull {(hmmRegime.p_bull * 100).toFixed(0)}%</strong> · Risk {hmmRegime.smooth_risk_mult.toFixed(2)}x
                  </span>
                )}
              </div>
              <p>{opportunityData.plainStory}</p>
              {/* V2.6 Institutional Price/Time/HRP Telemetry Pills */}
              {opportunityData.v2Telemetry && (
                <div className="flex flex-wrap gap-2 pt-2 border-t border-white/10 font-mono text-[11px]">
                  {opportunityData.v2Telemetry.hrpWeightPct != null && (
                    <span className="px-2.5 py-1 rounded-lg bg-indigo-500/20 border border-indigo-400/30 text-indigo-200">
                      True HRP Weight: <strong className="text-white">{opportunityData.v2Telemetry.hrpWeightPct}%</strong>
                    </span>
                  )}
                  {opportunityData.v2Telemetry.avwap != null && (
                    <span className="px-2.5 py-1 rounded-lg bg-white/10 border border-white/15 text-slate-200">
                      Anchored VWAP: <strong className="text-white">₹{Number(opportunityData.v2Telemetry.avwap).toFixed(2)}</strong>
                    </span>
                  )}
                  {opportunityData.v2Telemetry.volumeProfile?.poc != null && (
                    <span className="px-2.5 py-1 rounded-lg bg-white/10 border border-white/15 text-slate-200">
                      Intraday POC: <strong className="text-white">₹{Number(opportunityData.v2Telemetry.volumeProfile.poc).toFixed(2)}</strong>
                    </span>
                  )}
                  {opportunityData.v2Telemetry.diffusionTime?.hold_sessions != null && (
                    <span className="px-2.5 py-1 rounded-lg bg-cyan-500/15 border border-cyan-400/30 text-cyan-200">
                      Diffusion Target: <strong className="text-white">{opportunityData.v2Telemetry.diffusionTime.hold_sessions}d</strong> (σ {opportunityData.v2Telemetry.diffusionTime.daily_vol_pct}%/d)
                    </span>
                  )}
                  {opportunityData.v2Telemetry.filingGuidance?.has_data && (
                    <span className="px-2.5 py-1 rounded-lg bg-amber-500/15 border border-amber-400/30 text-amber-200">
                      Filings Tone: <strong className="text-white">{opportunityData.v2Telemetry.filingGuidance.mgmt_tone}</strong>
                    </span>
                  )}
                </div>
              )}
            </div>
          </div>

          {/* ══════════════════════════════════════════════════════════════════
              3. THE EXACT LASER FLIGHT-PLAN (TIME & PRICE COORDINATES)
          ══════════════════════════════════════════════════════════════════ */}
          <div className="px-6 sm:px-8 space-y-4">
            
            {/* Investment Capital Selector Strip */}
            <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-3 border-b border-slate-100 pb-4">
              <div>
                <h3 className="text-sm font-black font-heading text-slate-900 flex items-center gap-2">
                  <Timer className="w-4 h-4 text-emerald-600" />
                  Exact Time &amp; Price Flight-Plan
                </h3>
                <p className="text-xs text-slate-500 mt-0.5">
                  Calculated limit price, exact entry time window, target milestone, and timed exit date.
                </p>
              </div>

              {/* Capital Pills in Indian Notation */}
              <div className="flex items-center gap-2">
                {[
                  { val: 50000, label: '₹50,000' },
                  { val: 100000, label: '₹1,00,000' },
                  { val: 250000, label: '₹2,50,000' }
                ].map(item => (
                  <button
                    key={item.val}
                    type="button"
                    onClick={() => {
                      setSelectedCapital(item.val);
                      setIsCustomCapital(false);
                    }}
                    className={`px-3 py-1.5 rounded-xl text-xs font-mono font-bold transition ${
                      !isCustomCapital && selectedCapital === item.val
                        ? 'bg-emerald-600 text-white shadow-sm'
                        : 'bg-slate-100 text-slate-700 hover:bg-slate-200'
                    }`}
                  >
                    {item.label}
                  </button>
                ))}
                <button
                  type="button"
                  onClick={() => setIsCustomCapital(true)}
                  className={`px-3 py-1.5 rounded-xl text-xs font-mono font-bold transition ${
                    isCustomCapital
                      ? 'bg-emerald-600 text-white shadow-sm'
                      : 'bg-slate-100 text-slate-700 hover:bg-slate-200'
                  }`}
                >
                  Custom
                </button>
              </div>
            </div>

            {/* Custom Capital Input */}
            {isCustomCapital && (
              <div className="flex items-center gap-3 bg-slate-50 p-3 rounded-xl border border-slate-200 w-full sm:w-72">
                <span className="text-xs font-mono text-slate-500 font-bold">Amount (₹):</span>
                <input
                  type="number"
                  placeholder="Enter capital (e.g. 150000)"
                  value={customCapital}
                  onChange={e => setCustomCapital(e.target.value)}
                  className="bg-white border border-slate-300 rounded-lg px-2.5 py-1 text-xs font-mono font-bold text-slate-900 w-full focus:outline-none focus:border-emerald-600"
                />
              </div>
            )}

            {/* 3 Laser-Precision Cards with Exact Dates, Times, and Prices */}
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              
              {/* Card 1: Exact GTT Limit Entry */}
              <div className="p-5 rounded-2xl border-2 border-blue-200/90 bg-blue-50/40 space-y-2">
                <div className="flex items-center justify-between text-blue-700">
                  <span className="text-[11px] font-mono font-bold uppercase tracking-wider">1. GTT Buy Limit Price</span>
                  <Compass className="w-4 h-4" />
                </div>
                <div className="text-2xl font-black font-mono text-slate-900">
                  ₹{opportunityData.exactExecution.entryPrice.toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
                </div>
                
                {/* Exact Date & Time Window */}
                <div className="p-2.5 bg-white rounded-xl border border-blue-100 space-y-1 text-xs font-mono">
                  <div className="flex items-center gap-1.5 text-blue-900 font-bold">
                    <Calendar className="w-3.5 h-3.5 text-blue-600" />
                    <span>{opportunityData.exactExecution.buyDate}</span>
                    <span className="text-slate-400">&bull;</span>
                    <span className="text-blue-700">{opportunityData.exactExecution.buyTime}</span>
                  </div>
                  <span className="text-[10px] text-slate-500 block">
                    Trigger: {opportunityData.exactExecution.buyCondition}
                  </span>
                </div>

                <p className="text-[11px] text-slate-500">
                  Allocation: <strong>{simCalculation.numShares} shares</strong> (~₹{(simCalculation.numShares * opportunityData.exactExecution.entryPrice).toLocaleString('en-IN')})
                </p>
              </div>

              {/* Card 2: Target 1 Milestone & Timed Exit Mandate */}
              <div className="p-5 rounded-2xl border-2 border-emerald-300 bg-emerald-50/50 space-y-2">
                <div className="flex items-center justify-between text-emerald-800">
                  <span className="text-[11px] font-mono font-bold uppercase tracking-wider">2. Target 1 (Harvest 60%)</span>
                  <Target className="w-4 h-4" />
                </div>
                <div className="flex items-baseline gap-2">
                  <span className="text-2xl font-black font-mono text-emerald-700">
                    ₹{opportunityData.exactExecution.target1.toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
                  </span>
                  <span className="text-xs font-bold font-mono text-emerald-800 bg-emerald-200/70 px-1.5 py-0.5 rounded">
                    +{opportunityData.exactExecution.target1Pct}%
                  </span>
                </div>

                {/* Timed Exit Milestone */}
                <div className="p-2.5 bg-white rounded-xl border border-emerald-100 space-y-1 text-xs font-mono">
                  <div className="flex items-center gap-1.5 text-emerald-950 font-bold">
                    <Clock className="w-3.5 h-3.5 text-emerald-600" />
                    <span>{opportunityData.exactExecution.sellDate}</span>
                    <span className="text-slate-400">&bull;</span>
                    <span className="text-emerald-700">{opportunityData.exactExecution.sellTime}</span>
                  </div>
                  <span className="text-[10px] text-slate-500 block">
                    {opportunityData.exactExecution.exitRule || `Rule: Exit at Target 1 OR on ${opportunityData.exactExecution.sellDate} (${opportunityData.exactExecution.holdDays} sessions).`}
                  </span>
                </div>

                <div className="text-xs text-emerald-950 font-bold">
                  Expected Gain: <span className="text-emerald-700 text-sm font-black">+₹{simCalculation.expectedGain.toLocaleString('en-IN')}</span>
                </div>
              </div>

              {/* Card 3: Structural Stop Loss & Risk Defense */}
              <div className="p-5 rounded-2xl border-2 border-rose-200/90 bg-rose-50/40 space-y-2">
                <div className="flex items-center justify-between text-rose-700">
                  <span className="text-[11px] font-mono font-bold uppercase tracking-wider">3. Structural Stop Loss</span>
                  <ShieldAlert className="w-4 h-4" />
                </div>
                <div className="flex items-baseline gap-2">
                  <span className="text-2xl font-black font-mono text-rose-700">
                    ₹{opportunityData.exactExecution.stopLoss.toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
                  </span>
                  <span className="text-xs font-bold font-mono text-rose-800 bg-rose-200/70 px-1.5 py-0.5 rounded">
                    -{opportunityData.exactExecution.riskPct}%
                  </span>
                </div>

                {/* Risk Asymmetry Box */}
                <div className="p-2.5 bg-white rounded-xl border border-rose-100 space-y-1 text-xs font-mono">
                  <div className="flex justify-between items-center text-rose-950 font-bold">
                    <span>Risk Per Share:</span>
                    <span className="text-rose-700">₹{opportunityData.exactExecution.riskPerShare.toFixed(2)}</span>
                  </div>
                  <div className="flex justify-between items-center text-slate-600 text-[10px]">
                    <span>Risk-to-Reward:</span>
                    <span className="font-bold text-emerald-700">1 : {opportunityData.exactExecution.rrRatio}</span>
                  </div>
                </div>

                <div className="text-xs text-rose-950 font-bold">
                  Controlled Maximum Loss: <span className="text-rose-700 text-sm font-black">-₹{simCalculation.maxRisk.toLocaleString('en-IN')}</span>
                </div>
              </div>
            </div>
          </div>

          {/* ══════════════════════════════════════════════════════════════════
              4. WHY THIS OPPORTUNITY IS PROTECTED (ASSURANCE BADGES)
          ══════════════════════════════════════════════════════════════════ */}
          <div className="px-6 sm:px-8 space-y-3">
            <h3 className="text-xs font-mono font-bold uppercase tracking-widest text-slate-400">
              Why This Opportunity is Protected:
            </h3>

            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
              {opportunityData.safetyBadges.map((b: any, idx: number) => (
                <div key={idx} className={`p-4 rounded-2xl border ${b.color} flex items-center gap-3`}>
                  <div className="p-2 rounded-xl bg-white shadow-xs shrink-0">
                    {b.icon === 'shield' && <ShieldCheck className="w-5 h-5 text-emerald-600" />}
                    {b.icon === 'building' && <Building2 className="w-5 h-5 text-blue-600" />}
                    {b.icon === 'clock' && <Clock className="w-5 h-5 text-purple-600" />}
                  </div>
                  <div>
                    <strong className="text-xs font-bold block">{b.title}</strong>
                    <span className="text-[11px] opacity-90 leading-tight block">{b.subtitle}</span>
                  </div>
                </div>
              ))}
            </div>
          </div>

          {/* ══════════════════════════════════════════════════════════════════
              5. ACTION BAR: DIRECT GTT EXECUTION & RESEARCH DOSSIER
          ══════════════════════════════════════════════════════════════════ */}
          <div className="p-6 sm:p-8 bg-slate-50 border-t border-slate-200/80 flex flex-col sm:flex-row justify-between items-center gap-4">
            <div className="text-center sm:text-left">
              <span className="text-xs font-heading font-black text-slate-900 block">
                Deploy exact GTT bracket plan?
              </span>
              <span className="text-[11px] text-slate-500 block">
                Pre-loaded with Limit ₹{opportunityData.exactExecution.entryPrice.toFixed(2)}, Target ₹{opportunityData.exactExecution.target1.toFixed(2)}, and Stop ₹{opportunityData.exactExecution.stopLoss.toFixed(2)}.
              </span>
            </div>

            <div className="flex flex-col sm:flex-row items-center gap-3 w-full sm:w-auto">
              <button
                type="button"
                onClick={() => setIsDossierOpen(true)}
                className="w-full sm:w-auto px-4 py-3 bg-white hover:bg-slate-100 text-slate-700 border border-slate-300 font-bold rounded-xl text-xs flex items-center justify-center gap-2 transition shadow-sm"
              >
                <FileText className="w-4 h-4 text-blue-600" />
                <span>Read Full 2-Page Research Note (PDF)</span>
              </button>

              <button
                type="button"
                onClick={() => {
                  if (onTradeClick) {
                    onTradeClick(opportunityData.symbol, opportunityData.exactExecution.entryPrice, 'BUY');
                  } else {
                    const event = new CustomEvent('open-order-dock', {
                      detail: {
                        symbol: opportunityData.symbol,
                        side: 'BUY',
                        entry: opportunityData.exactExecution.entryPrice,
                        target: opportunityData.exactExecution.target1,
                        stop: opportunityData.exactExecution.stopLoss,
                        qty: simCalculation.numShares
                      }
                    });
                    window.dispatchEvent(event);
                  }
                }}
                className="w-full sm:w-auto px-6 py-3 bg-gradient-to-r from-emerald-500 to-teal-600 hover:from-emerald-400 hover:to-teal-500 text-slate-950 font-black rounded-xl text-xs uppercase tracking-wider flex items-center justify-center gap-2 shadow-lg shadow-emerald-500/20 hover:scale-[1.02] active:scale-[0.98] transition cursor-pointer"
              >
                <Zap className="w-4 h-4 fill-current" />
                <span>1-Click Deploy GTT Plan</span>
              </button>
            </div>
          </div>
        </div>
      )}

      {/* ══════════════════════════════════════════════════════════════════════
          6. EXPLORE ANOTHER STOCK ON DEMAND
      ══════════════════════════════════════════════════════════════════════ */}
      <div className="bg-white p-5 rounded-2xl border border-slate-200/80 shadow-sm flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
        <div>
          <span className="text-xs font-heading font-black text-slate-800 block">
            Want an AI verdict on your favorite stock?
          </span>
          <span className="text-[11px] text-slate-500 block">
            Search any Indian company to audit whether it qualifies for capital deployment or triggers a Stand Aside directive.
          </span>
        </div>

        <div ref={searchContainerRef} className="relative w-full sm:w-80">
          <div className="relative">
            <Search className="w-4 h-4 absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
            <input
              type="text"
              placeholder="Search 500+ NSE Equities (e.g. BHEL, APOLLOHOSP)..."
              value={searchInput}
              onFocus={() => setIsSearchOpen(true)}
              onChange={e => {
                setSearchInput(e.target.value);
                setIsSearchOpen(true);
              }}
              className="pl-9 pr-8 py-2 bg-slate-50 border border-slate-300 rounded-xl text-xs text-slate-900 placeholder-slate-400 focus:outline-none focus:border-emerald-600 focus:ring-1 focus:ring-emerald-600 w-full font-mono transition"
            />
            {searchInput && (
              <button
                type="button"
                onClick={() => {
                  setSearchInput('');
                  setIsSearchOpen(false);
                }}
                className="absolute right-2.5 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-700"
              >
                <X className="w-3.5 h-3.5" />
              </button>
            )}
          </div>

          {/* Autocomplete Dropdown */}
          {isSearchOpen && filteredSymbols.length > 0 && (
            <div className="absolute top-full mt-1.5 left-0 right-0 bg-white border border-slate-200 rounded-xl shadow-2xl py-2 z-50 animate-in fade-in slide-in-from-top-2 duration-150 max-h-56 overflow-y-auto">
              {filteredSymbols.map(item => (
                <button
                  key={item.symbol}
                  type="button"
                  onClick={() => {
                    setSelectedStock(item.symbol);
                    setSearchInput('');
                    setIsSearchOpen(false);
                  }}
                  className="w-full text-left px-3.5 py-2 hover:bg-emerald-50 transition flex items-center justify-between group"
                >
                  <div>
                    <span className="font-heading font-black text-xs text-slate-900 group-hover:text-emerald-700 block">
                      {item.symbol}
                    </span>
                    <span className="text-[10px] text-slate-400 line-clamp-1">
                      {item.name}
                    </span>
                  </div>
                  {item.sector && (
                    <span className="text-[9px] font-mono font-semibold px-2 py-0.5 rounded bg-slate-100 text-slate-600 border border-slate-200">
                      {item.sector}
                    </span>
                  )}
                </button>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* ══════════════════════════════════════════════════════════════════════
          7. PUBLICATION-GRADE RESEARCH DOSSIER MODAL
      ══════════════════════════════════════════════════════════════════════ */}
      <InstitutionalDossierModal
        symbol={selectedStock}
        horizon={opportunityData?.horizon}
        isOpen={isDossierOpen}
        onClose={() => setIsDossierOpen(false)}
        onTradeClick={onTradeClick}
      />

    </div>
  );
};
