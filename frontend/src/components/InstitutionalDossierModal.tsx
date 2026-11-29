import React, { useState, useEffect } from 'react';
import {
  X, Download, Building2, ShieldCheck, ShieldAlert,
  Target, Compass, Clock, FileText, RefreshCw, AlertTriangle, ArrowRight
} from 'lucide-react';

interface Props {
  symbol?: string;
  horizon?: string;
  isOpen: boolean;
  onClose: () => void;
  onTradeClick?: (symbol: string, price: number, side?: 'BUY' | 'SELL') => void;
}

export const InstitutionalDossierModal: React.FC<Props> = ({
  symbol = 'HEROMOTOCO',
  horizon,
  isOpen,
  onClose,
  onTradeClick
}) => {
  const [loading, setLoading] = useState(true);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [dossier, setDossier] = useState<any>(null);

  useEffect(() => {
    if (!isOpen || !symbol) return;
    setLoading(true);
    setErrorMsg(null);
    const params = new URLSearchParams({ symbol: symbol.toUpperCase() });
    if (horizon) params.set('horizon', horizon);

    fetch(`/api/v2/brain/dossier?${params.toString()}`)
      .then((r) => r.json())
      .then((data) => {
        if (!data || data.status === 'error') {
          throw new Error(data?.message || `Failed to load Dossier for ${symbol}`);
        }
        setDossier(data);
      })
      .catch((err: any) => {
        setErrorMsg(err.message || 'Unable to generate Unified Research Dossier.');
      })
      .finally(() => setLoading(false));
  }, [isOpen, symbol, horizon]);

  if (!isOpen) return null;

  const isApproved = dossier?.verdict_status === 'APPROVED';
  const ep = dossier?.execution_plan;

  return (
    <div className="fixed inset-0 z-50 bg-slate-950/75 backdrop-blur-sm flex items-center justify-center p-3 sm:p-6 overflow-y-auto print:bg-white print:p-0">
      <div className="bg-white rounded-2xl max-w-5xl w-full max-h-[92vh] overflow-y-auto shadow-2xl border border-slate-200 print:shadow-none print:border-0 print:max-h-none">
        
        {/* ── MODAL TOP UTILITY BAR (HIDDEN ON PRINT) ───────────────────────── */}
        <div className="sticky top-0 z-20 bg-[#0B1220] text-white px-6 py-3.5 flex items-center justify-between border-b-2 border-[#C8A253] print:hidden">
          <div className="flex items-center gap-3">
            {/* Bespoke VPROFITABLES Vector Crest */}
            <svg width="28" height="28" viewBox="0 0 32 32" fill="none" xmlns="http://www.w3.org/2000/svg" className="shrink-0">
              <polygon points="9,2 23,2 30,9 30,23 23,30 9,30 2,23 2,9" fill="#162238" stroke="#C8A253" strokeWidth="1.6" />
              <polygon points="7,9 11.2,9 16,21.8 16,25.5" fill="#FFFFFF" />
              <polygon points="16,25.5 16,21.8 21.2,9 25.4,9" fill="#C8A253" />
              <polygon points="24,5 26.2,7.2 24,9.4 21.8,7.2" fill="#10B981" />
            </svg>
            <div className="flex items-center gap-2.5">
              <span className="font-sans text-sm font-black tracking-[0.14em] uppercase text-white">
                VPROFITABLES
              </span>
              <span className="text-[#C8A253]/70 text-xs">|</span>
              <span className="font-mono text-[11px] font-semibold tracking-wider uppercase text-slate-300">
                Institutional Research Dossier
              </span>
            </div>
          </div>
          <div className="flex items-center gap-2">
            {dossier && (
              <a
                href={`/api/v2/brain/dossier_pdf?symbol=${encodeURIComponent(dossier.symbol)}${dossier.horizon ? `&horizon=${encodeURIComponent(dossier.horizon)}` : ''}`}
                download={`Institutional_Research_Dossier_${dossier.symbol}.pdf`}
                className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-xs font-bold text-white transition shadow-sm"
              >
                <Download className="w-3.5 h-3.5" />
                <span>Download PDF</span>
              </a>
            )}
            <button
              onClick={onClose}
              className="w-8 h-8 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-300 flex items-center justify-center"
            >
              <X className="w-4 h-4" />
            </button>
          </div>
        </div>

        {/* ── LOADING / ERROR STATES ────────────────────────────────────────── */}
        {loading && (
          <div className="py-24 flex flex-col items-center justify-center gap-3 text-slate-500">
            <RefreshCw className="w-6 h-6 animate-spin text-blue-600" />
            <span className="text-xs font-mono font-semibold">
              Compiling Single-Contract 2-Page Dossier for {symbol}...
            </span>
          </div>
        )}

        {!loading && errorMsg && (
          <div className="p-8 text-center space-y-2">
            <AlertTriangle className="w-8 h-8 text-rose-500 mx-auto" />
            <div className="font-bold text-slate-900">{errorMsg}</div>
          </div>
        )}

        {/* ── DOSSIER BODY (PAGE 1 + PAGE 2) ────────────────────────────────── */}
        {!loading && dossier && (
          <div className="p-6 sm:p-8 space-y-8 text-slate-900">
            
            {/* ════════════════════════════════════════════════════════════════
                PAGE 1: EXECUTIVE CONVICTION & EXECUTION FLIGHT PLAN
               ════════════════════════════════════════════════════════════════ */}
            <section className="space-y-6">
              {/* Executive Masthead */}
              <div className="flex flex-col md:flex-row md:items-start justify-between gap-4 pb-5 border-b-2 border-slate-900">
                <div>
                  <div className="flex flex-wrap items-center gap-2 mb-1.5">
                    <span className={`text-[10px] font-mono font-bold uppercase px-2.5 py-0.5 rounded-full ${
                      isApproved ? 'bg-emerald-600 text-white' : 'bg-rose-600 text-white'
                    }`}>
                      {dossier.rating_label}
                    </span>
                    <span className="text-[11px] font-mono text-slate-500">
                      NSE: {dossier.symbol} · {dossier.sector}
                    </span>
                  </div>
                  <h2 className="text-2xl sm:text-3xl font-black font-heading tracking-tight text-slate-950">
                    {dossier.name}
                  </h2>
                  <p className="text-xs text-slate-500 font-mono mt-1">
                    Audit Date: {dossier.as_of_date} · Desk: {dossier.horizon_label} · Conviction: {dossier.conviction_pct}%
                  </p>
                </div>

                <div className="md:text-right bg-slate-50 px-4 py-3 rounded-xl border border-slate-200 shrink-0">
                  <span className="text-[10px] font-mono uppercase text-slate-400 block">Current Market Price</span>
                  <div className="text-2xl font-black font-mono text-slate-950">
                    ₹{Number(dossier.cmp).toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
                  </div>
                  <span className={`text-xs font-mono font-bold ${dossier.change_pct >= 0 ? 'text-emerald-600' : 'text-rose-600'}`}>
                    {dossier.change_pct >= 0 ? `+${dossier.change_pct}%` : `${dossier.change_pct}%`} (Last Close)
                  </span>
                </div>
              </div>

              {/* V2.6 Unified Brain Telemetry Bar (AVWAP, Intraday POC, True HRP, Diffusion, Filings Tone) */}
              {dossier.v2_telemetry && (
                <div className="flex flex-wrap items-center gap-2 bg-slate-900 text-slate-200 px-4 py-2.5 rounded-xl font-mono text-[11px]">
                  <span className="px-2 py-0.5 rounded bg-emerald-500/20 text-emerald-300 border border-emerald-500/30 font-bold text-[10px]">
                    {dossier.engine_version || 'V2_UNIFIED_BRAIN_2.6'}
                  </span>
                  {dossier.v2_telemetry.hrp_weight_pct != null && (
                    <span>HRP Weight: <strong className="text-indigo-300">{dossier.v2_telemetry.hrp_weight_pct}%</strong></span>
                  )}
                  {dossier.v2_telemetry.avwap != null && (
                    <span>· AVWAP: <strong className="text-white">₹{Number(dossier.v2_telemetry.avwap).toFixed(2)}</strong></span>
                  )}
                  {dossier.v2_telemetry.volume_profile?.poc != null && (
                    <span>· Intraday POC: <strong className="text-white">₹{Number(dossier.v2_telemetry.volume_profile.poc).toFixed(2)}</strong></span>
                  )}
                  {dossier.v2_telemetry.diffusion_time?.hold_sessions != null && (
                    <span>· Diffusion: <strong className="text-cyan-300">{dossier.v2_telemetry.diffusion_time.hold_sessions}d</strong></span>
                  )}
                  {dossier.v2_telemetry.filing_guidance?.has_data && (
                    <span>· Filings Tone: <strong className="text-amber-300">{dossier.v2_telemetry.filing_guidance.mgmt_tone}</strong></span>
                  )}
                </div>
              )}

              {/* 3-Box Flight Plan (100% Identical to Dashboard & AI Advisor) */}
              {ep ? (
                <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                  {/* Box 1: Buy Limit */}
                  <div className="p-4 rounded-xl bg-blue-50/50 border-2 border-blue-200 space-y-1.5">
                    <div className="flex items-center justify-between text-blue-700 text-[11px] font-mono font-bold uppercase">
                      <span>1. GTT Buy Limit Price</span>
                      <Compass className="w-4 h-4" />
                    </div>
                    <div className="text-2xl font-black font-mono text-slate-950">
                      ₹{Number(ep.entryPrice).toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
                    </div>
                    <div className="text-[11px] font-mono text-blue-900 font-semibold">
                      {ep.buyDate} · {ep.buyTime}
                    </div>
                    <p className="text-[11px] text-slate-600 leading-snug pt-1">{ep.buyCondition}</p>
                  </div>

                  {/* Box 2: Target 1 & Horizon */}
                  <div className="p-4 rounded-xl bg-emerald-50/50 border-2 border-emerald-200 space-y-1.5">
                    <div className="flex items-center justify-between text-emerald-700 text-[11px] font-mono font-bold uppercase">
                      <span>2. Target 1 & Horizon</span>
                      <Target className="w-4 h-4" />
                    </div>
                    <div className="flex items-baseline gap-2">
                      <span className="text-2xl font-black font-mono text-emerald-700">
                        ₹{Number(ep.target1).toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
                      </span>
                      <span className="text-xs font-mono font-bold bg-emerald-200/70 text-emerald-900 px-1.5 py-0.5 rounded">
                        +{ep.target1Pct}%
                      </span>
                    </div>
                    <div className="text-[11px] font-mono text-emerald-900 font-semibold">
                      {ep.sellDate} · {ep.sellTime}
                    </div>
                    <p className="text-[11px] text-slate-600 leading-snug pt-1">
                      Target 2 Runner: <strong>₹{Number(ep.target2).toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}</strong> (+{ep.target2Pct}%)
                    </p>
                  </div>

                  {/* Box 3: Structural Stop Loss */}
                  <div className="p-4 rounded-xl bg-rose-50/50 border-2 border-rose-200 space-y-1.5">
                    <div className="flex items-center justify-between text-rose-700 text-[11px] font-mono font-bold uppercase">
                      <span>3. Structural Stop Loss</span>
                      <ShieldAlert className="w-4 h-4" />
                    </div>
                    <div className="flex items-baseline gap-2">
                      <span className="text-2xl font-black font-mono text-rose-700">
                        ₹{Number(ep.stopLoss).toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
                      </span>
                      <span className="text-xs font-mono font-bold bg-rose-200/70 text-rose-900 px-1.5 py-0.5 rounded">
                        -{ep.riskPct}%
                      </span>
                    </div>
                    <div className="text-[11px] font-mono text-slate-700 font-semibold">
                      Risk-to-Reward: <strong className="text-blue-700">1 : {ep.rrRatio}</strong>
                    </div>
                    <p className="text-[11px] text-slate-600 leading-snug pt-1">
                      Risk per share: ₹{Number(ep.riskPerShare).toFixed(2)}
                    </p>
                  </div>
                </div>
              ) : (
                <div className="p-5 rounded-xl bg-rose-50 border border-rose-200 text-rose-900 text-sm">
                  <strong>Capital Preservation Directive:</strong> {dossier.fit_reason}
                </div>
              )}

              {/* Executive Thesis */}
              <div className="p-5 rounded-xl bg-slate-50 border border-slate-200 border-l-4 border-l-[#C8A253] space-y-1.5">
                <span className="text-[10px] font-mono font-bold uppercase tracking-wider text-slate-500">
                  Executive Thesis
                </span>
                <p className="text-sm text-slate-800 leading-relaxed font-medium">
                  {dossier.plain_english_story}
                </p>
              </div>

              {/* 3 Real DB-Audited Protection Pillars */}
              {Array.isArray(dossier.protection_pillars) && dossier.protection_pillars.length > 0 && (
                <div className="space-y-2.5">
                  <h3 className="text-xs font-mono font-bold uppercase tracking-wider text-slate-500">
                    Why This Opportunity Is Protected
                  </h3>
                  <div className="grid grid-cols-1 md:grid-cols-3 gap-3.5">
                    {dossier.protection_pillars.map((p: any, idx: number) => (
                      <div key={idx} className={`p-4 rounded-xl border ${p.color || 'bg-slate-50 border-slate-200 text-slate-800'}`}>
                        <div className="flex items-center gap-2 font-bold text-xs mb-1">
                          {p.icon === 'shield' ? <ShieldCheck className="w-4 h-4 shrink-0" /> :
                           p.icon === 'building' ? <Building2 className="w-4 h-4 shrink-0" /> :
                           <Clock className="w-4 h-4 shrink-0" />}
                          <span>{p.title}</span>
                        </div>
                        <p className="text-xs opacity-90">{p.subtitle}</p>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </section>

            {/* PAGE BREAK FOR PRINT */}
            <hr className="border-t-2 border-dashed border-slate-200 print:break-before-page" />

            {/* ════════════════════════════════════════════════════════════════
                PAGE 2: FORENSIC FINANCIALS, INSTITUTIONAL FLOW & RISK RULES
               ════════════════════════════════════════════════════════════════ */}
            <section className="space-y-6">
              <div className="flex items-center justify-between border-b border-slate-200 pb-2">
                <h3 className="text-base font-black font-heading text-slate-900">
                  Forensic Financial, Ownership & Risk Audit
                </h3>
                <span className="text-[10px] font-mono text-slate-400 uppercase">
                  Source: NSE Bhavcopy · Audited Annuals · SEBI Shareholding
                </span>
              </div>

              {/* 5-Year Audited Financials Table */}
              <div>
                <h4 className="text-xs font-mono font-bold uppercase text-slate-500 mb-2">
                  5-Year Audited Financial Trajectory (₹ Crores)
                </h4>
                {dossier.financials_5y && dossier.financials_5y.length > 0 ? (
                  <div className="overflow-x-auto rounded-xl border border-slate-200">
                    <table className="w-full text-left text-xs font-mono">
                      <thead className="bg-slate-50 border-b border-slate-200 text-slate-500 text-[10px] uppercase">
                        <tr>
                          <th className="py-2.5 px-3">Fiscal Period</th>
                          <th className="py-2.5 px-3 text-right">Revenue (₹ Cr)</th>
                          <th className="py-2.5 px-3 text-right">Net Profit (₹ Cr)</th>
                          <th className="py-2.5 px-3 text-right">OPM %</th>
                          <th className="py-2.5 px-3 text-right">ROE %</th>
                          <th className="py-2.5 px-3 text-right">{dossier.is_financial ? 'Net NPA %' : 'Debt / Equity'}</th>
                          <th className="py-2.5 px-3 text-right">OCF / PAT</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100">
                        {dossier.financials_5y.map((f: any, idx: number) => (
                          <tr key={idx} className="hover:bg-slate-50">
                            <td className="py-2.5 px-3 font-bold text-slate-800">{f.period}</td>
                            <td className="py-2.5 px-3 text-right">₹{Number(f.sales_cr).toLocaleString('en-IN')}</td>
                            <td className="py-2.5 px-3 text-right font-bold text-emerald-700">₹{Number(f.net_profit_cr).toLocaleString('en-IN')}</td>
                            <td className="py-2.5 px-3 text-right">{f.opm_pct}%</td>
                            <td className="py-2.5 px-3 text-right font-bold text-blue-700">{f.roe_pct != null ? `${f.roe_pct}%` : '—'}</td>
                            <td className="py-2.5 px-3 text-right">
                              {dossier.is_financial
                                ? (f.net_npa_pct != null ? `${f.net_npa_pct}%` : '—')
                                : (f.debt_to_equity != null ? `${f.debt_to_equity}x` : '—')}
                            </td>
                            <td className="py-2.5 px-3 text-right">{f.ocf_to_pat != null ? `${f.ocf_to_pat}x` : '—'}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                ) : (
                  <p className="text-xs text-slate-400 italic">Historical 5-year annual filings not available for this newly listed issuer.</p>
                )}
              </div>

              {/* 4-Quarter Institutional Shareholding + Smart Money Tape */}
              <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
                <div>
                  <h4 className="text-xs font-mono font-bold uppercase text-slate-500 mb-2">
                    4-Quarter Institutional Sponsorship (SEBI Filings)
                  </h4>
                  {dossier.shareholding_4q && dossier.shareholding_4q.length > 0 ? (
                    <div className="overflow-x-auto rounded-xl border border-slate-200">
                      <table className="w-full text-left text-xs font-mono">
                        <thead className="bg-slate-50 border-b border-slate-200 text-slate-500 text-[10px] uppercase">
                          <tr>
                            <th className="py-2 px-3">Quarter</th>
                            <th className="py-2 px-3 text-right">Promoter</th>
                            <th className="py-2 px-3 text-right">FII</th>
                            <th className="py-2 px-3 text-right">DII</th>
                            <th className="py-2 px-3 text-right">Pledged</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-slate-100">
                          {dossier.shareholding_4q.map((s: any, idx: number) => (
                            <tr key={idx}>
                              <td className="py-2 px-3 font-bold text-slate-800">{s.period}</td>
                              <td className="py-2 px-3 text-right">{s.promoter_pct}%</td>
                              <td className="py-2 px-3 text-right text-blue-700 font-semibold">{s.fii_pct}%</td>
                              <td className="py-2 px-3 text-right text-emerald-700 font-semibold">{s.dii_pct}%</td>
                              <td className={`py-2 px-3 text-right font-bold ${s.pledged_pct > 10 ? 'text-rose-600' : 'text-slate-500'}`}>
                                {s.pledged_pct}%
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  ) : (
                    <p className="text-xs text-slate-400 italic">Quarterly shareholding snapshot not available.</p>
                  )}
                </div>

                {/* Risk Rules & Smart Money Custody */}
                <div className="space-y-3">
                  <h4 className="text-xs font-mono font-bold uppercase text-slate-500">
                    Smart Money Custody & Risk Invalidation Rules
                  </h4>
                  <div className="grid grid-cols-2 gap-3 font-mono text-xs">
                    <div className="p-3 rounded-xl bg-slate-50 border border-slate-200">
                      <span className="text-[10px] text-slate-400 block uppercase">20d Avg Delivery Custody</span>
                      <strong className="text-base text-slate-900">{dossier.smart_money?.avg_deliv_20d_pct ?? 50}%</strong>
                    </div>
                    <div className="p-3 rounded-xl bg-slate-50 border border-slate-200">
                      <span className="text-[10px] text-slate-400 block uppercase">30d Net Block Deals</span>
                      <strong className={`text-base ${(dossier.smart_money?.bulk_30d_net_cr ?? 0) >= 0 ? 'text-emerald-700' : 'text-rose-600'}`}>
                        {(dossier.smart_money?.bulk_30d_net_cr ?? 0) >= 0 ? `+₹${dossier.smart_money?.bulk_30d_net_cr} Cr` : `-₹${Math.abs(dossier.smart_money?.bulk_30d_net_cr)} Cr`}
                      </strong>
                    </div>
                  </div>
                  <ul className="p-4 rounded-xl bg-amber-50/60 border border-amber-200 space-y-1.5 text-xs text-slate-800 list-disc pl-6">
                    {(dossier.risk_rules || []).map((rule: string, i: number) => (
                      <li key={i}>{rule}</li>
                    ))}
                  </ul>
                </div>
              </div>

              {/* Institutional Disclaimer */}
              <div className="p-4 rounded-xl bg-slate-100/80 border border-slate-200 border-t-2 border-t-[#C8A253] space-y-1">
                <div className="text-[10px] font-mono font-bold uppercase tracking-wider text-slate-800">
                  Vprofitables — Important Disclosure &amp; Risk Disclaimer
                </div>
                <p className="text-[11px] text-slate-500 leading-relaxed">
                  This Institutional Research Dossier is automatically compiled and distributed by Vprofitables for systematic equity research, quantitative screening, and educational decision-support purposes only. It does not constitute personalized investment advice or a solicitation to buy or sell any security under SEBI (Investment Advisers) Regulations, 2013. Investments in equity securities are subject to market, liquidity, and gap risks; past performance is not indicative of future results. Investors must independently verify GTT limit prices, structural stop-losses, and position sizing with their personal risk mandate prior to placing any order.
                </p>
              </div>

              {/* Action Footer (Hidden on Print) */}
              {isApproved && ep && onTradeClick && (
                <div className="pt-4 border-t border-slate-200 flex items-center justify-between print:hidden">
                  <span className="text-xs font-bold text-slate-800">Vprofitables</span>
                  <button
                    onClick={() => {
                      onTradeClick(dossier.symbol, ep.entryPrice, 'BUY');
                      onClose();
                    }}
                    className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white font-bold text-xs shadow-md transition"
                  >
                    <span>Deploy GTT Limit at ₹{Number(ep.entryPrice).toLocaleString('en-IN')}</span>
                    <ArrowRight className="w-4 h-4" />
                  </button>
                </div>
              )}
            </section>
          </div>
        )}
      </div>
    </div>
  );
};
