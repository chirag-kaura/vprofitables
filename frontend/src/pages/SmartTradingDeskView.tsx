import React, { useState } from 'react';
import type { PortfolioHolding } from '../types/market';
import { ArrowLeftRight, CheckCircle2 } from 'lucide-react';

interface Props {
  holdings: PortfolioHolding[];
  onOpenOrderModal: (symbol: string, price: number, side: 'BUY' | 'SELL') => void;
}

export const SmartTradingDeskView: React.FC<Props> = ({ holdings, onOpenOrderModal }) => {
  const [activeTab, setActiveTab] = useState<'positions' | 'orders' | 'gtt'>('positions');

  return (
    <div className="space-y-6">
      
      {/* HEADER */}
      <div>
        <h1 className="text-2xl font-black font-heading text-slate-900 tracking-tight">Smart Order Desk & Trade Simulation</h1>
        <p className="text-slate-500 text-sm mt-0.5">Live order execution, multi-broker webhook triggers, and active position ledger</p>
      </div>

      {/* BROKER CONNECT STATUS STRIP */}
      <div className="bg-white p-4 rounded-xl border border-slate-200 shadow-sm flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <span className="w-2.5 h-2.5 rounded-full bg-emerald-500 inline-block animate-pulse"></span>
          <span className="text-xs font-bold text-slate-800">SIMULATED PAPER DESK: ACTIVE</span>
          <span className="text-xs text-slate-400">|</span>
          <span className="text-xs text-slate-500 font-mono">Margin: ₹8,42,500 Available</span>
        </div>
        <div className="flex items-center gap-2">
          <button className="text-xs font-semibold px-3 py-1.5 rounded-lg border border-slate-200 hover:bg-slate-50 text-slate-700 transition">
            Zerodha Kite (WebHook)
          </button>
          <button className="text-xs font-semibold px-3 py-1.5 rounded-lg border border-slate-200 hover:bg-slate-50 text-slate-700 transition">
            Dhan API
          </button>
          <button className="text-xs font-semibold px-3 py-1.5 rounded-lg bg-blue-50 text-blue-700 font-bold border border-blue-200">
            Paper Trading Desk
          </button>
        </div>
      </div>

      {/* POSITIONS & ORDERS TABLE */}
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
        
        {/* SUBTABS */}
        <div className="p-4 border-b border-slate-200 flex items-center justify-between">
          <div className="flex gap-2">
            <button
              onClick={() => setActiveTab('positions')}
              className={`px-3 py-1.5 text-xs font-bold rounded-lg transition ${
                activeTab === 'positions' ? 'bg-blue-600 text-white' : 'text-slate-600 hover:bg-slate-100'
              }`}>
              Open Positions ({holdings.length})
            </button>
            <button
              onClick={() => setActiveTab('orders')}
              className={`px-3 py-1.5 text-xs font-bold rounded-lg transition ${
                activeTab === 'orders' ? 'bg-blue-600 text-white' : 'text-slate-600 hover:bg-slate-100'
              }`}>
              Executed Orders (14)
            </button>
            <button
              onClick={() => setActiveTab('gtt')}
              className={`px-3 py-1.5 text-xs font-bold rounded-lg transition ${
                activeTab === 'gtt' ? 'bg-blue-600 text-white' : 'text-slate-600 hover:bg-slate-100'
              }`}>
              Smart GTT Triggers (3)
            </button>
          </div>
          <button 
            onClick={() => onOpenOrderModal('RELIANCE', 2740.50, 'BUY')}
            className="bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-bold px-3 py-1.5 rounded-lg flex items-center gap-1.5 shadow-sm transition">
            <ArrowLeftRight className="w-3.5 h-3.5" /> New Order
          </button>
        </div>

        {/* DATA TABLE */}
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="bg-slate-50 text-[11px] font-bold text-slate-400 uppercase tracking-wider border-b border-slate-200">
              <tr>
                <th className="p-4">Instrument</th>
                <th className="p-4">Qty</th>
                <th className="p-4">Avg Buy</th>
                <th className="p-4">LTP</th>
                <th className="p-4">Unrealized P&L</th>
                <th className="p-4">Stop Loss Status</th>
                <th className="p-4">Quick Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {holdings.map((h) => (
                <tr key={h.symbol} className="hover:bg-slate-50/50 transition">
                  <td className="p-4">
                    <strong className="block font-bold text-slate-900">{h.symbol}</strong>
                    <span className="text-xs text-slate-400">{h.companyName}</span>
                  </td>
                  <td className="p-4 font-mono font-bold text-slate-900">{h.qty}</td>
                  <td className="p-4 font-mono text-slate-600">₹{h.avgPrice.toFixed(2)}</td>
                  <td className="p-4 font-mono font-bold text-slate-900">₹{h.cmp.toFixed(2)}</td>
                  <td className="p-4 font-mono">
                    <span className="font-bold text-emerald-600">+₹{h.unrealizedPnL.toLocaleString('en-IN')}</span>
                    <span className="text-xs text-emerald-600 ml-1.5">(+{h.unrealizedPnLPercent.toFixed(2)}%)</span>
                  </td>
                  <td className="p-4">
                    <span className="text-xs bg-emerald-50 text-emerald-700 border border-emerald-200 px-2 py-0.5 rounded-full font-semibold flex items-center gap-1 w-fit">
                      <CheckCircle2 className="w-3 h-3" /> Safe ({h.slDistancePercent}% buffer)
                    </span>
                  </td>
                  <td className="p-4 flex items-center gap-2">
                    <button
                      onClick={() => onOpenOrderModal(h.symbol, h.cmp, 'SELL')}
                      className="bg-red-50 hover:bg-red-100 text-red-700 border border-red-200 text-xs font-bold px-3 py-1.5 rounded-lg transition">
                      Square Off
                    </button>
                    <button
                      onClick={() => alert(`Partially closed 50% of ${h.symbol} position!`)}
                      className="bg-slate-100 hover:bg-slate-200 text-slate-700 text-xs font-semibold px-2.5 py-1.5 rounded-lg transition">
                      50% Part
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

      </div>

    </div>
  );
};
