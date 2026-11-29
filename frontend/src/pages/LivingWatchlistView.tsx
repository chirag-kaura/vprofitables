import React from 'react';
import type { Level2OrderBook } from '../types/market';
import { Bookmark, Plus, Bell } from 'lucide-react';

interface Props {
  depth: Level2OrderBook;
  onTradeClick: (symbol: string, price: number, side: 'BUY' | 'SELL') => void;
}

export const LivingWatchlistView: React.FC<Props> = ({ depth, onTradeClick }) => {
  const watchlistItems = [
    { symbol: 'HDFCBANK', name: 'HDFC Bank Ltd', ltp: 1745.20, change: 23.40, pct: 1.35, high: 1752.00, low: 1720.00, vol: '1.4 Cr' },
    { symbol: 'RELIANCE', name: 'Reliance Industries', ltp: 2740.50, change: 18.20, pct: 0.67, high: 2755.00, low: 2712.00, vol: '84 L' },
    { symbol: 'TCS', name: 'Tata Consultancy Services', ltp: 4120.00, change: -17.50, pct: -0.42, high: 4140.00, low: 4105.00, vol: '32 L' },
    { symbol: 'INFY', name: 'Infosys Ltd', ltp: 1862.00, change: 14.80, pct: 0.80, high: 1870.00, low: 1842.00, vol: '62 L' },
    { symbol: 'TATASTEEL', name: 'Tata Steel Ltd', ltp: 148.60, change: 4.10, pct: 2.84, high: 150.20, low: 144.10, vol: '4.8 Cr' },
  ];

  return (
    <div className="space-y-6">
      
      {/* HEADER */}
      <div className="flex justify-between items-start">
        <div>
          <h1 className="text-2xl font-black font-heading text-slate-900 tracking-tight">Living Watchlist & Level-2 Market Depth</h1>
          <p className="text-slate-500 text-sm mt-0.5">Real-time buyer/seller order queues, price alerts, and instant 1-click execution</p>
        </div>
        <button className="bg-blue-600 hover:bg-blue-700 text-white text-xs font-bold px-3.5 py-2 rounded-lg flex items-center gap-1.5 shadow-sm transition">
          <Plus className="w-3.5 h-3.5" /> Add Symbol
        </button>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        
        {/* WATCHLIST TABLE */}
        <div className="lg:col-span-2 bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
          <div className="p-4 border-b border-slate-200 flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Bookmark className="w-4 h-4 text-blue-600" />
              <span className="font-heading font-black text-sm text-slate-900">Priority Watchlist (Nifty 50 Active)</span>
            </div>
            <span className="text-xs text-slate-400">Live Tick Stream Active</span>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="bg-slate-50 text-[11px] font-bold text-slate-400 uppercase tracking-wider border-b border-slate-200">
                <tr>
                  <th className="p-4">Instrument</th>
                  <th className="p-4">LTP (₹)</th>
                  <th className="p-4">Change</th>
                  <th className="p-4">Day High / Low</th>
                  <th className="p-4">Volume</th>
                  <th className="p-4">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {watchlistItems.map((item) => (
                  <tr key={item.symbol} className="hover:bg-slate-50/50 transition">
                    <td className="p-4">
                      <strong className="block font-bold text-slate-900">{item.symbol}</strong>
                      <span className="text-xs text-slate-400">{item.name}</span>
                    </td>
                    <td className="p-4 font-mono font-bold text-slate-900">₹{item.ltp.toFixed(2)}</td>
                    <td className="p-4 font-mono">
                      <span className={`text-xs font-bold px-1.5 py-0.5 rounded ${
                        item.pct >= 0 ? 'bg-emerald-50 text-emerald-700' : 'bg-red-50 text-red-700'
                      }`}>
                        {item.pct >= 0 ? '+' : ''}{item.pct.toFixed(2)}%
                      </span>
                    </td>
                    <td className="p-4 font-mono text-xs text-slate-600">
                      ₹{item.high.toFixed(0)} / ₹{item.low.toFixed(0)}
                    </td>
                    <td className="p-4 font-mono text-xs text-slate-500">{item.vol}</td>
                    <td className="p-4 flex items-center gap-2">
                      <button
                        onClick={() => onTradeClick(item.symbol, item.ltp, 'BUY')}
                        className="bg-emerald-50 hover:bg-emerald-100 text-emerald-700 border border-emerald-200 text-xs font-bold px-3 py-1.5 rounded-lg transition">
                        Trade
                      </button>
                      <button 
                        onClick={() => alert(`Price alert armed for ${item.symbol} at ₹${item.ltp}`)}
                        className="p-1.5 text-slate-400 hover:text-slate-600 rounded-lg hover:bg-slate-100 transition">
                        <Bell className="w-4 h-4" />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        {/* LEVEL-2 MARKET DEPTH */}
        <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-sm flex flex-col justify-between">
          <div>
            <div className="flex justify-between items-center mb-3">
              <h3 className="font-heading font-black text-sm text-slate-900">Level-2 Depth ({depth.symbol})</h3>
              <span className="text-[11px] bg-slate-100 px-2 py-0.5 rounded font-mono font-bold text-slate-600">5-Depth Order Book</span>
            </div>

            {/* BUY/SELL BALANCE BAR */}
            <div className="w-full bg-slate-100 h-2.5 rounded-full overflow-hidden flex mb-2">
              <div className="bg-emerald-500 h-full" style={{ width: `${depth.buyerRatio}%` }}></div>
              <div className="bg-red-500 h-full" style={{ width: `${depth.sellerRatio}%` }}></div>
            </div>
            <div className="flex justify-between text-[11px] font-semibold text-slate-500 mb-4">
              <span className="text-emerald-700">{depth.buyerRatio}% Buyers ({depth.totalBuyQty} Qty)</span>
              <span className="text-red-700">{depth.sellerRatio}% Sellers ({depth.totalSellQty} Qty)</span>
            </div>

            {/* DEPTH TABLE */}
            <div className="grid grid-cols-2 gap-3 text-xs font-mono">
              <div className="space-y-1.5">
                <div className="text-[10px] font-bold text-emerald-700 border-b border-emerald-100 pb-1 flex justify-between">
                  <span>BID ORDERS</span>
                  <span>BID PRICE</span>
                </div>
                {depth.levels.map((lvl, idx) => (
                  <div key={idx} className="flex justify-between text-slate-700">
                    <span className="text-slate-400">{lvl.bidQty} ({lvl.bidOrders})</span>
                    <span className="font-bold text-emerald-600">₹{lvl.bidPrice.toFixed(2)}</span>
                  </div>
                ))}
              </div>

              <div className="space-y-1.5">
                <div className="text-[10px] font-bold text-red-700 border-b border-red-100 pb-1 flex justify-between">
                  <span>OFFER PRICE</span>
                  <span>OFFER ORDERS</span>
                </div>
                {depth.levels.map((lvl, idx) => (
                  <div key={idx} className="flex justify-between text-slate-700">
                    <span className="font-bold text-red-600">₹{lvl.offerPrice.toFixed(2)}</span>
                    <span className="text-slate-400">{lvl.offerQty} ({lvl.offerOrders})</span>
                  </div>
                ))}
              </div>
            </div>
          </div>

          <button
            onClick={() => onTradeClick(depth.symbol, depth.levels[0].bidPrice, 'BUY')}
            className="w-full mt-6 bg-emerald-600 hover:bg-emerald-700 text-white font-bold text-xs py-2.5 rounded-lg shadow transition">
            1-Click Buy Top Bid (₹{depth.levels[0].bidPrice.toFixed(2)})
          </button>
        </div>

      </div>

    </div>
  );
};
