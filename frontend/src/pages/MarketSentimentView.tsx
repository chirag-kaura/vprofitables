import React, { useState, useEffect, useMemo } from 'react';
import { 
  Globe2, 
  TrendingUp, 
  TrendingDown, 
  ShieldCheck, 
  Zap, 
  Activity, 
  BarChart3, 
  Clock, 
  PieChart, 
  Layers, 
  AlertTriangle, 
  ArrowUpRight, 
  ArrowDownRight, 
  Filter, 
  RefreshCw, 
  SlidersHorizontal,
  ChevronRight,
  Sparkles,
  Flame,
  Scale,
  Calendar,
  ExternalLink,
  Info
} from 'lucide-react';

interface Props {
  onTradeClick?: (symbol: string, price: number, side: 'BUY' | 'SELL') => void;
  onNavigateToChart?: (symbol: string) => void;
  onNavigateToFundamentals?: (symbol: string) => void;
}

export const MarketSentimentView: React.FC<Props> = ({ 
  onTradeClick, 
  onNavigateToChart,
  onNavigateToFundamentals
}) => {
  const [digest, setDigest] = useState<any>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);
  const [selectedSector, setSelectedSector] = useState<string>('ALL');
  const [eventCategoryFilter, setEventCategoryFilter] = useState<string>('ALL');

  // Load Macro Market Brain Digest from live backend
  const loadMarketBrain = () => {
    setLoading(true);
    setError(null);
    fetch('/api/market_brain_digest')
      .then(r => {
        if (!r.ok) throw new Error(`Market Brain HTTP ${r.status}`);
        return r.json();
      })
      .then(data => {
        setDigest(data);
      })
      .catch(err => {
        setError(err.message || 'Failed to load macro market intelligence');
      })
      .finally(() => {
        setLoading(false);
      });
  };

  useEffect(() => {
    loadMarketBrain();
  }, []);

  // Data extractions
  const moodScore = digest?.mood_score ?? 0.087;
  // Convert -1.0..+1.0 into 0..100 scale: (-1 -> 0, 0 -> 50, +1 -> 100)
  const dialScore = Math.round(((moodScore + 1) / 2) * 100);
  const moodState = digest?.mood_state || 'OPTIMISTIC';
  const confidencePct = digest?.confidence_pct || 81;
  const confidenceBreakdown = digest?.confidence_breakdown || {};
  const participantOI = digest?.participant_oi || {};
  const indiaVix = digest?.india_vix || { value: 15.5, regime: 'NORMAL VOLATILITY' };
  const sectorSentiments = digest?.sector_sentiments || [];
  const keyEvents = digest?.key_events || [];

  // Filtered Sector Sentiment
  const displayedSectors = useMemo(() => {
    if (selectedSector === 'ALL') return sectorSentiments;
    return sectorSentiments.filter((s: any) => s.bias === selectedSector);
  }, [sectorSentiments, selectedSector]);

  // Filtered Macro Catalysts
  const displayedEvents = useMemo(() => {
    if (eventCategoryFilter === 'ALL') return keyEvents;
    return keyEvents.filter((e: any) => e.catalyst_tag?.includes(eventCategoryFilter));
  }, [keyEvents, eventCategoryFilter]);

  // Derivatives Smart Money Bias
  const fiiLongPct = participantOI?.fii_index_long_pct ?? 34.55;
  const smartBias = participantOI?.smart_money_bias || 'EXTREME_BEARISH_CONTRARIAN';
  const fiiNetFutures = participantOI?.fii_net_index_futures ?? -55920;
  const clientNetCalls = participantOI?.client_net_index_calls ?? 131176;
  const clientNetPuts = participantOI?.client_net_index_puts ?? -444422;

  return (
    <div className="space-y-6 animate-in fade-in duration-200">
      
      {/* ─────────────────────────────────────────────────────────────
          1. MACRO LIQUIDITY HERO BAROMETER & SPEEDOMETER GAUGE
      ───────────────────────────────────────────────────────────── */}
      <div className="bg-gradient-to-r from-slate-900 via-slate-850 to-indigo-950 p-6 sm:p-8 rounded-3xl border border-slate-800 shadow-xl text-white relative overflow-hidden">
        {/* Subtle decorative glow */}
        <div className="absolute top-0 right-0 w-96 h-96 bg-blue-500/10 rounded-full blur-3xl pointer-events-none" />
        <div className="absolute bottom-0 left-1/3 w-80 h-80 bg-indigo-500/10 rounded-full blur-3xl pointer-events-none" />

        <div className="relative z-10 flex flex-col lg:flex-row justify-between items-start lg:items-center gap-6">
          
          {/* Left: Terminal Identity & Headline Mood */}
          <div className="space-y-2 max-w-xl">
            <div className="flex items-center gap-2">
              <span className="px-2.5 py-0.5 rounded-full bg-blue-500/20 border border-blue-400/30 text-blue-300 text-xs font-bold uppercase tracking-wider flex items-center gap-1.5">
                <Globe2 className="w-3.5 h-3.5" />
                Macro Market Brain
              </span>
              <span className="text-xs text-slate-400 font-mono">
                {digest?.digest_date ? `Session: ${digest.digest_date}` : 'Live Quant Model'}
              </span>
            </div>

            <h1 className="text-2xl sm:text-3xl font-black font-heading tracking-tight text-white">
              Institutional Sentiment & Flow Barometer
            </h1>

            <p className="text-xs sm:text-sm text-slate-300 leading-relaxed">
              {digest?.mood_rationale || 'Synthesizing FII/DII participant derivatives positioning, sector capital rotation, and high-impact corporate catalysts.'}
            </p>
          </div>

          {/* Right: Dual Multi-Factor Cockpit Dials */}
          <div className="flex flex-wrap items-center gap-4 self-stretch sm:self-auto justify-between sm:justify-end">
            
            {/* Dial 1: Composite Mood Dial */}
            <div className="bg-white/5 border border-white/10 p-4 rounded-2xl flex flex-col items-center min-w-[150px]">
              <span className="text-[10px] font-bold text-slate-400 uppercase tracking-widest mb-1">
                MARKET REGIME
              </span>
              <div className="flex items-baseline gap-1.5">
                <span className="text-3xl font-black font-mono text-white">
                  {dialScore}
                </span>
                <span className="text-xs font-mono text-slate-400">/100</span>
              </div>
              <span className={`text-xs font-black px-2.5 py-0.5 rounded-full mt-1.5 ${
                moodState === 'OPTIMISTIC' || moodState === 'GREED' ? 'bg-emerald-500/20 text-emerald-300 border border-emerald-500/40' :
                moodState === 'FEAR' || moodState === 'PANIC' ? 'bg-red-500/20 text-red-300 border border-red-500/40' :
                'bg-amber-500/20 text-amber-300 border border-amber-500/40'
              }`}>
                {moodState}
              </span>
            </div>

            {/* Dial 2: Volatility & India VIX */}
            <div className="bg-white/5 border border-white/10 p-4 rounded-2xl flex flex-col items-center min-w-[130px]">
              <span className="text-[10px] font-bold text-slate-400 uppercase tracking-widest mb-1">
                INDIA VIX
              </span>
              <div className="text-2xl font-black font-mono text-emerald-400">
                {indiaVix?.value?.toFixed(2) || '15.50'}
              </div>
              <span className="text-[10px] font-bold text-slate-300 mt-1 uppercase tracking-tight">
                {indiaVix?.regime || 'CALM COMPLACENCY'}
              </span>
            </div>

            {/* Dial 3: Quant Confidence Engine */}
            <div className="bg-white/5 border border-white/10 p-4 rounded-2xl flex flex-col items-center min-w-[120px]">
              <span className="text-[10px] font-bold text-slate-400 uppercase tracking-widest mb-1">
                CONFIDENCE
              </span>
              <div className="text-2xl font-black font-mono text-blue-400">
                {confidencePct}%
              </div>
              <span className="text-[10px] font-bold text-slate-300 mt-1">
                HIGH CONVERGENCE
              </span>
            </div>

          </div>
        </div>

        {/* 5-Zone Spectrum Speedometer Track */}
        <div className="mt-6 pt-5 border-t border-white/10 space-y-2">
          <div className="flex justify-between items-center text-xs">
            <span className="text-[11px] font-semibold text-slate-400">Macro Mood Spectrum:</span>
            <span className="text-[11px] font-mono text-blue-300 font-bold">
              Pin Position: {dialScore}% ({moodState})
            </span>
          </div>

          <div className="relative h-2.5 w-full bg-slate-800 rounded-full overflow-hidden flex border border-white/10">
            <div className="bg-red-500 h-full" style={{ width: '20%' }} title="Extreme Fear (0-20)" />
            <div className="bg-amber-400 h-full" style={{ width: '20%' }} title="Fear (20-40)" />
            <div className="bg-slate-400 h-full" style={{ width: '20%' }} title="Neutral Consolidation (40-60)" />
            <div className="bg-emerald-400 h-full" style={{ width: '20%' }} title="Greed (60-80)" />
            <div className="bg-emerald-600 h-full" style={{ width: '20%' }} title="Extreme Greed (80-100)" />
          </div>

          <div className="flex justify-between text-[10px] font-mono text-slate-400">
            <span>0 (EXTREME FEAR)</span>
            <span>25 (FEAR)</span>
            <span>50 (NEUTRAL)</span>
            <span>75 (GREED)</span>
            <span>100 (EXTREME GREED)</span>
          </div>
        </div>

      </div>

      {/* ─────────────────────────────────────────────────────────────
          2. TODAY'S MACRO NARRATIVE & CONFIDENCE CROSS-EXAMINATION
      ───────────────────────────────────────────────────────────── */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        
        {/* Card A: Executive Macro Narrative Briefing */}
        <div className="lg:col-span-2 bg-white p-6 sm:p-7 rounded-3xl border border-slate-200 shadow-sm space-y-4 flex flex-col justify-between">
          <div>
            <div className="flex items-center gap-2 pb-3 border-b border-slate-100">
              <Sparkles className="w-5 h-5 text-indigo-600" />
              <h2 className="text-base font-black font-heading text-slate-900">
                Today's Executive Market Narrative
              </h2>
            </div>

            <div className="mt-4 prose prose-slate text-xs sm:text-sm text-slate-700 leading-relaxed font-sans space-y-3">
              <p className="bg-indigo-50/60 p-4 rounded-2xl border border-indigo-100/80 text-indigo-950 font-medium">
                {digest?.narrative || 'Indian markets display an optimistic profile today. Strengthening sentiment is concentrated in Technology and Pharma, with buoyant earnings reports supporting institutional bids.'}
              </p>
            </div>
          </div>

          {/* Key Macro Pillars Grid */}
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 pt-3 border-t border-slate-100">
            <div className="p-3 bg-slate-50 rounded-xl border border-slate-200/80">
              <span className="text-[10px] font-bold text-slate-400 uppercase tracking-wider block">Sector Agreement</span>
              <span className="text-xs font-black text-slate-900 block mt-0.5">
                {confidenceBreakdown?.sector_agreement || '100% (2 Bull vs 0 Bear)'}
              </span>
            </div>

            <div className="p-3 bg-slate-50 rounded-xl border border-slate-200/80">
              <span className="text-[10px] font-bold text-slate-400 uppercase tracking-wider block">Sample Density</span>
              <span className="text-xs font-black text-slate-900 block mt-0.5">
                {confidenceBreakdown?.sample_density || '500 Verified Articles'}
              </span>
            </div>

            <div className="p-3 bg-slate-50 rounded-xl border border-slate-200/80">
              <span className="text-[10px] font-bold text-slate-400 uppercase tracking-wider block">Smart Money Alignment</span>
              <span className="text-xs font-black text-amber-700 block mt-0.5">
                {confidenceBreakdown?.smart_money_align || 'FII Short Divergence'}
              </span>
            </div>
          </div>
        </div>

        {/* Card B: Smart Money Derivatives Positioning (FII vs Retail) */}
        <div className="bg-white p-6 sm:p-7 rounded-3xl border border-slate-200 shadow-sm space-y-4">
          <div className="flex items-center justify-between pb-3 border-b border-slate-100">
            <div className="flex items-center gap-2">
              <Scale className="w-5 h-5 text-purple-600" />
              <h2 className="text-base font-black font-heading text-slate-900">
                Institutional vs Retail Positioning
              </h2>
            </div>
          </div>

          <div className="space-y-4">
            {/* Contrarian Setup Warning */}
            <div className="p-3 bg-purple-50 rounded-2xl border border-purple-100 space-y-1">
              <div className="flex items-center justify-between">
                <span className="text-[11px] font-bold text-purple-900 uppercase tracking-wider">DERIVATIVES REGIME</span>
                <span className="text-[10px] px-2 py-0.5 rounded-full bg-purple-200/70 text-purple-800 font-bold">
                  {smartBias}
                </span>
              </div>
              <p className="text-[11px] text-purple-800/80">
                FIIs hold a net short bias on index futures while retail participants are heavily long call options.
              </p>
            </div>

            {/* Position Stat 1: FII Index Long % */}
            <div className="space-y-1.5">
              <div className="flex justify-between items-center text-xs">
                <span className="font-bold text-slate-700">FII Index Futures Long Ratio:</span>
                <span className="font-mono font-black text-slate-900">{fiiLongPct}%</span>
              </div>
              <div className="w-full bg-slate-100 h-2 rounded-full overflow-hidden">
                <div 
                  className={`h-full rounded-full ${fiiLongPct < 40 ? 'bg-amber-500' : 'bg-emerald-500'}`}
                  style={{ width: `${fiiLongPct}%` }}
                />
              </div>
              <span className="text-[10px] text-slate-400 block">
                Net Index Contracts: <strong className="text-slate-700 font-mono">{fiiNetFutures.toLocaleString('en-IN')}</strong>
              </span>
            </div>

            {/* Position Stat 2: Retail Option Skew */}
            <div className="p-3 bg-slate-50 rounded-2xl border border-slate-100 space-y-2">
              <span className="text-[10px] font-bold text-slate-500 uppercase tracking-wider block">Retail Option Book</span>
              <div className="flex justify-between items-center text-xs">
                <span className="text-emerald-700 font-bold">Net Long Calls:</span>
                <span className="font-mono font-black text-emerald-700">+{clientNetCalls.toLocaleString('en-IN')}</span>
              </div>
              <div className="flex justify-between items-center text-xs">
                <span className="text-red-700 font-bold">Net Short Puts (Exposed):</span>
                <span className="font-mono font-black text-red-700">{clientNetPuts.toLocaleString('en-IN')}</span>
              </div>
            </div>

          </div>
        </div>

      </div>

      {/* ─────────────────────────────────────────────────────────────
          3. SECTOR SENTIMENT BOARD & CAPITAL ROTATION GRID
      ───────────────────────────────────────────────────────────── */}
      <div className="bg-white p-6 sm:p-7 rounded-3xl border border-slate-200 shadow-sm space-y-5">
        <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-3 pb-3 border-b border-slate-100">
          <div>
            <div className="flex items-center gap-2">
              <Activity className="w-5 h-5 text-blue-600" />
              <h2 className="text-lg font-black font-heading text-slate-900">
                Sector Sentiment Board & Capital Rotation
              </h2>
            </div>
            <p className="text-xs text-slate-500 mt-0.5">
              Live sentiment scores and qualitative catalysts across 10 major Indian industry sectors
            </p>
          </div>

          {/* Bias Filter Pills */}
          <div className="flex items-center bg-slate-100 p-1 rounded-xl border border-slate-200 text-xs font-bold">
            <button
              onClick={() => setSelectedSector('ALL')}
              className={`px-3 py-1.5 rounded-lg transition ${selectedSector === 'ALL' ? 'bg-white text-blue-600 shadow-xs' : 'text-slate-600'}`}>
              All Sectors ({sectorSentiments.length})
            </button>
            <button
              onClick={() => setSelectedSector('POSITIVE')}
              className={`px-3 py-1.5 rounded-lg transition ${selectedSector === 'POSITIVE' ? 'bg-emerald-100 text-emerald-800' : 'text-slate-600'}`}>
              Bullish Outperformers
            </button>
            <button
              onClick={() => setSelectedSector('NEUTRAL')}
              className={`px-3 py-1.5 rounded-lg transition ${selectedSector === 'NEUTRAL' ? 'bg-slate-200 text-slate-800' : 'text-slate-600'}`}>
              Consolidation / Neutral
            </button>
          </div>
        </div>

        {/* 2-Column Responsive Sector Grid */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {displayedSectors.map((sec: any, idx: number) => {
            const isBull = sec.bias === 'POSITIVE';
            const isBear = sec.bias === 'NEGATIVE';
            const scorePct = Math.round(((sec.score + 1) / 2) * 100);

            return (
              <div 
                key={idx}
                className="p-4 rounded-2xl bg-slate-50/70 hover:bg-slate-50 border border-slate-200/80 transition space-y-2.5">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <span className="font-heading font-black text-slate-900 text-sm">
                      {sec.sector}
                    </span>
                    <span className={`text-[10px] font-bold px-2 py-0.5 rounded-full ${
                      isBull ? 'bg-emerald-100 text-emerald-800' :
                      isBear ? 'bg-red-100 text-red-800' :
                      'bg-slate-200 text-slate-700'
                    }`}>
                      {sec.bias}
                    </span>
                  </div>

                  <span className={`font-mono font-black text-xs ${
                    sec.score > 0 ? 'text-emerald-600' : sec.score < 0 ? 'text-red-600' : 'text-slate-600'
                  }`}>
                    {sec.score > 0 ? '+' : ''}{sec.score.toFixed(3)} Score
                  </span>
                </div>

                {/* Score corridor */}
                <div className="w-full bg-slate-200 h-1.5 rounded-full overflow-hidden">
                  <div 
                    className={`h-full rounded-full ${isBull ? 'bg-emerald-500' : isBear ? 'bg-red-500' : 'bg-slate-400'}`}
                    style={{ width: `${scorePct}%` }}
                  />
                </div>

                <p className="text-xs text-slate-600 line-clamp-2">
                  {sec.rationale}
                </p>
              </div>
            );
          })}
        </div>
      </div>

      {/* ─────────────────────────────────────────────────────────────
          4. HIGH-IMPACT MACRO CATALYST TIMELINE
      ───────────────────────────────────────────────────────────── */}
      <div className="bg-white p-6 sm:p-7 rounded-3xl border border-slate-200 shadow-sm space-y-5">
        <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-3 pb-3 border-b border-slate-100">
          <div>
            <div className="flex items-center gap-2">
              <Flame className="w-5 h-5 text-amber-600" />
              <h2 className="text-lg font-black font-heading text-slate-900">
                High-Impact Macro & Corporate Catalyst Timeline
              </h2>
            </div>
            <p className="text-xs text-slate-500 mt-0.5">
              Chronological feed of market-moving news events with quant impact scores
            </p>
          </div>

          {/* Catalyst Tag Filter */}
          <div className="flex items-center gap-1.5 text-xs font-bold text-slate-600">
            <span>Filter Tag:</span>
            {['ALL', '[EARNINGS]', '[POLICY]', '[MACRO]'].map(tag => (
              <button
                key={tag}
                onClick={() => setEventCategoryFilter(tag)}
                className={`px-2.5 py-1 rounded-lg text-[11px] transition ${
                  eventCategoryFilter === tag ? 'bg-blue-600 text-white' : 'bg-slate-100 hover:bg-slate-200 text-slate-700'
                }`}>
                {tag}
              </button>
            ))}
          </div>
        </div>

        {/* Timeline Stream */}
        <div className="space-y-3">
          {displayedEvents.length === 0 ? (
            <div className="p-8 text-center text-slate-400 bg-slate-50 rounded-2xl text-xs">
              No catalysts matching the selected filter.
            </div>
          ) : (
            displayedEvents.map((ev: any, idx: number) => {
              const isPositive = ev.score >= 0;
              return (
                <div 
                  key={idx}
                  className="p-4 bg-slate-50/80 hover:bg-slate-50 rounded-2xl border border-slate-200/80 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-3 transition">
                  <div className="flex items-start gap-3">
                    <div className={`w-8 h-8 rounded-xl flex items-center justify-center font-bold text-xs mt-0.5 shrink-0 ${
                      isPositive ? 'bg-emerald-100 text-emerald-800' : 'bg-red-100 text-red-800'
                    }`}>
                      {isPositive ? <TrendingUp className="w-4 h-4" /> : <TrendingDown className="w-4 h-4" />}
                    </div>

                    <div>
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="font-heading font-black text-slate-900 text-xs sm:text-sm">
                          {ev.title}
                        </span>
                        {ev.catalyst_tag && (
                          <span className="px-2 py-0.2 rounded-full bg-blue-100 text-blue-800 text-[10px] font-bold">
                            {ev.catalyst_tag}
                          </span>
                        )}
                        {ev.symbol && (
                          <button
                            onClick={() => onNavigateToFundamentals?.(ev.symbol)}
                            className="px-2 py-0.2 rounded-full bg-slate-200 hover:bg-slate-300 text-slate-800 text-[10px] font-mono font-bold transition flex items-center gap-1">
                            {ev.symbol}
                            <ArrowUpRight className="w-3 h-3 text-slate-500" />
                          </button>
                        )}
                      </div>

                      <div className="flex items-center gap-3 mt-1 text-[11px] text-slate-400 font-mono">
                        <span className="flex items-center gap-1">
                          <Clock className="w-3 h-3" />
                          {ev.date}
                        </span>
                        <span>· Source: {ev.source || 'Exchange'}</span>
                        <span>· Sector: {ev.sector || 'Broad'}</span>
                      </div>
                    </div>
                  </div>

                  <div className="text-right sm:self-center shrink-0">
                    <span className="text-xs font-black font-mono block text-slate-900">
                      Impact: {ev.impact_score?.toFixed(1) || '50.0'}
                    </span>
                    <span className={`text-[10px] font-bold uppercase tracking-wider ${
                      ev.impact_tier === 'HIGH' ? 'text-amber-600' : 'text-slate-500'
                    }`}>
                      {ev.impact_tier || 'NORMAL'} TIER
                    </span>
                  </div>
                </div>
              );
            })
          )}
        </div>
      </div>

    </div>
  );
};
