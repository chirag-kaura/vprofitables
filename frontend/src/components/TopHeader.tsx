import React from 'react';
import type { MarketIndex } from '../types/market';
import { TrendingUp, TrendingDown, Zap, Menu, ChevronLeft } from 'lucide-react';

interface Props {
  indices: MarketIndex[];
  onQuickTrade: (symbol?: string, price?: number) => void;
  isSidebarOpen?: boolean;
  onToggleSidebar?: () => void;
}

export const TopHeader: React.FC<Props> = ({ 
  indices, 
  onQuickTrade,
  isSidebarOpen = true,
  onToggleSidebar 
}) => {
  // Duplicate list to achieve continuous infinite marquee loop
  const tickerItems = indices.length > 0 ? [...indices, ...indices] : [];

  return (
    <header className="bg-white border-b border-slate-200 px-3 sm:px-5 py-2 flex items-center justify-between sticky top-0 z-40 shadow-sm overflow-hidden select-none">
      <div className="flex items-center gap-3 min-w-0 flex-1 overflow-hidden">
        {onToggleSidebar && (
          <button
            onClick={onToggleSidebar}
            title={isSidebarOpen ? "Collapse sidebar" : "Expand sidebar"}
            className="p-1.5 hover:bg-slate-100 rounded-lg text-slate-600 transition flex items-center justify-center shrink-0 z-10 bg-white">
            {isSidebarOpen ? (
              <ChevronLeft className="w-5 h-5" />
            ) : (
              <Menu className="w-5 h-5" />
            )}
          </button>
        )}

        {/* CONTINUOUS MOVING TICKER CONTAINER */}
        <div className="relative flex-1 overflow-hidden mask-gradient-x">
          <div className="animate-ticker items-center gap-6 py-0.5">
            {tickerItems.map((item, idx) => (
              <div 
                key={`${item.symbol}-${idx}`} 
                onClick={() => onQuickTrade(item.symbol, item.price)}
                className="flex items-center gap-2 whitespace-nowrap cursor-pointer hover:bg-slate-100/80 px-2 py-1 rounded-md transition"
                title={`${item.name || item.symbol} · Click to Trade`}>
                <span className="font-bold text-slate-800 text-[11px] tracking-tight">{item.symbol}</span>
                <span className="font-mono font-bold text-slate-900 text-xs">
                  ₹{item.price.toLocaleString('en-IN', { minimumFractionDigits: item.price < 50 ? 2 : 2 })}
                </span>
                <span className={`font-mono text-[10px] font-bold px-1.5 py-0.2 rounded flex items-center gap-0.5 ${
                  item.isPositive ? 'bg-emerald-50 text-emerald-700' : 'bg-red-50 text-red-700'
                }`}>
                  {item.isPositive ? <TrendingUp className="w-2.5 h-2.5" /> : <TrendingDown className="w-2.5 h-2.5" />}
                  {item.isPositive ? '+' : ''}{item.changePercent.toFixed(2)}%
                </span>
              </div>
            ))}
          </div>
        </div>
      </div>

      <div className="flex items-center gap-3 shrink-0 ml-3 z-10 bg-white pl-2">
        <button 
          onClick={() => onQuickTrade()}
          className="bg-emerald-600 hover:bg-emerald-700 text-white font-semibold text-xs px-3.5 py-1.5 rounded-lg flex items-center gap-1.5 shadow-sm shadow-emerald-600/20 transition">
          <Zap className="w-3.5 h-3.5" /> 1-Click Trade
        </button>
      </div>
    </header>
  );
};
