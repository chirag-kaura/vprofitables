import React from 'react';
import { Award, Skull, Calendar as CalIcon } from 'lucide-react';

export const AnalyticsJournalView: React.FC = () => {
  return (
    <div className="space-y-6">
      {/* HEADER */}
      <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-4">
        <div>
          <h1 className="text-2xl font-black font-heading text-slate-900 tracking-tight">Trading Journal & P&L Analytics</h1>
          <p className="text-slate-500 text-sm mt-0.5">Visual monthly win/loss heat calendar, expectancy statistics, and best vs worst trade audit</p>
        </div>
        <div className="flex gap-2 text-xs font-mono">
          <span className="px-3 py-1.5 bg-emerald-50 text-emerald-700 font-bold rounded-lg border border-emerald-200">Win Rate: 71.4%</span>
          <span className="px-3 py-1.5 bg-blue-50 text-blue-700 font-bold rounded-lg border border-blue-200">Profit Factor: 2.64</span>
        </div>
      </div>

      {/* MONTHLY P&L HEAT CALENDAR */}
      <div className="bg-white p-6 rounded-2xl border border-slate-200 shadow-sm">
        <div className="flex justify-between items-center mb-4">
          <div className="flex items-center gap-2">
            <CalIcon className="w-4 h-4 text-blue-600" />
            <h3 className="font-heading font-black text-sm text-slate-900">November 2026 P&L Heat Calendar (22 Trading Sessions)</h3>
          </div>
          <span className="text-xs font-mono font-bold text-emerald-600">Net Month Gain: +₹2,48,930.00</span>
        </div>

        {/* 4x5 CALENDAR TILES */}
        <div className="grid grid-cols-5 sm:grid-cols-7 gap-2.5 font-mono text-center text-xs">
          {[
            { d: 1, pnl: 4500, win: true },
            { d: 2, pnl: 8200, win: true },
            { d: 3, pnl: -2100, win: false },
            { d: 4, pnl: 14500, win: true },
            { d: 5, pnl: 6400, win: true },
            { d: 8, pnl: -4200, win: false },
            { d: 9, pnl: 18200, win: true },
            { d: 10, pnl: 11000, win: true },
            { d: 11, pnl: 9400, win: true },
            { d: 12, pnl: -1800, win: false },
            { d: 15, pnl: 22400, win: true },
            { d: 16, pnl: 15100, win: true },
            { d: 17, pnl: -3500, win: false },
            { d: 18, pnl: 19800, win: true },
          ].map((item) => (
            <div
              key={item.d}
              className={`p-3 rounded-xl border flex flex-col justify-between transition hover:scale-105 ${
                item.win
                  ? 'bg-emerald-50/80 border-emerald-200 text-emerald-900'
                  : 'bg-red-50/80 border-red-200 text-red-900'
              }`}>
              <span className="text-[10px] text-slate-400 font-bold">Nov {item.d}</span>
              <strong className="text-xs font-bold mt-1">
                {item.win ? '+' : ''}₹{item.pnl.toLocaleString('en-IN')}
              </strong>
            </div>
          ))}
        </div>
      </div>

      {/* BEST 5 TRADES VS WORST 5 TRADES */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-sm">
          <div className="flex items-center gap-2 mb-3">
            <Award className="w-4 h-4 text-emerald-600" />
            <h3 className="font-heading font-black text-sm text-slate-900">Top 3 Most Profitable Trades</h3>
          </div>
          <div className="space-y-2 text-xs font-mono">
            <div className="p-3 bg-emerald-50/60 rounded-lg flex justify-between items-center">
              <div>
                <strong className="text-emerald-950 font-bold block">TATASTEEL (Flag Breakout)</strong>
                <span className="text-[10px] text-slate-500">1,500 Shares &bull; 4 Days Hold</span>
              </div>
              <strong className="text-emerald-700 text-sm font-bold">+₹42,500 (+9.4%)</strong>
            </div>
            <div className="p-3 bg-emerald-50/60 rounded-lg flex justify-between items-center">
              <div>
                <strong className="text-emerald-950 font-bold block">RELIANCE (Base Breakout)</strong>
                <span className="text-[10px] text-slate-500">200 Shares &bull; 8 Days Hold</span>
              </div>
              <strong className="text-emerald-700 text-sm font-bold">+₹34,800 (+6.4%)</strong>
            </div>
            <div className="p-3 bg-emerald-50/60 rounded-lg flex justify-between items-center">
              <div>
                <strong className="text-emerald-950 font-bold block">HDFCBANK (Support Bounce)</strong>
                <span className="text-[10px] text-slate-500">300 Shares &bull; 2 Days Hold</span>
              </div>
              <strong className="text-emerald-700 text-sm font-bold">+₹28,200 (+5.4%)</strong>
            </div>
          </div>
        </div>

        <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-sm">
          <div className="flex items-center gap-2 mb-3">
            <Skull className="w-4 h-4 text-red-600" />
            <h3 className="font-heading font-black text-sm text-slate-900">Disciplined Losses (Protected by SL)</h3>
          </div>
          <div className="space-y-2 text-xs font-mono">
            <div className="p-3 bg-red-50/60 rounded-lg flex justify-between items-center">
              <div>
                <strong className="text-red-950 font-bold block">INFY (Earnings Gap Down)</strong>
                <span className="text-[10px] text-slate-500">Exited exactly at Stop-Loss</span>
              </div>
              <strong className="text-red-600 text-sm font-bold">-₹4,200 (-1.1%)</strong>
            </div>
            <div className="p-3 bg-red-50/60 rounded-lg flex justify-between items-center">
              <div>
                <strong className="text-red-950 font-bold block">WIPRO (False Breakout)</strong>
                <span className="text-[10px] text-slate-500">Trailing Stop Executed</span>
              </div>
              <strong className="text-red-600 text-sm font-bold">-₹3,500 (-0.8%)</strong>
            </div>
            <div className="p-3 bg-red-50/60 rounded-lg flex justify-between items-center">
              <div>
                <strong className="text-red-950 font-bold block">AXISBANK (Intraday Shakeout)</strong>
                <span className="text-[10px] text-slate-500">1.5x ATR Risk Limit Respected</span>
              </div>
              <strong className="text-red-600 text-sm font-bold">-₹2,100 (-0.6%)</strong>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
