import React, { useState } from 'react';
import type { GannAngleLevel } from '../types/market';
import { Grid as GridIcon, Calculator } from 'lucide-react';

interface Props {
  levels: GannAngleLevel[];
  onTradeClick: (symbol: string, price: number, side: 'BUY' | 'SELL') => void;
}

export const GannSquareOfNineView: React.FC<Props> = ({ levels, onTradeClick }) => {
  const [basePrice, setBasePrice] = useState(2700);

  return (
    <div className="space-y-6">
      
      {/* HEADER */}
      <div>
        <h1 className="text-2xl font-black font-heading text-slate-900 tracking-tight">Gann Square of Nine & Geometric Levels</h1>
        <p className="text-slate-500 text-sm mt-0.5">Mathematical price-to-degree cardinal and diagonal harmonic pivots</p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        
        {/* MATRIX GRID */}
        <div className="lg:col-span-2 bg-white p-6 rounded-xl border border-slate-200 shadow-sm">
          <div className="flex items-center justify-between mb-4">
            <div className="flex items-center gap-2">
              <GridIcon className="w-4 h-4 text-blue-600" />
              <h2 className="font-heading font-black text-sm text-slate-900">Dynamic Spiral Matrix (Base: ₹{basePrice})</h2>
            </div>
            <span className="text-xs text-slate-400">Calculated in 45° & 90° Cardinal Steps</span>
          </div>

          <div className="grid grid-cols-5 gap-2.5 font-mono text-xs font-bold text-center">
            <div className="bg-emerald-100 text-emerald-900 p-3 rounded-lg border border-emerald-300">₹2,810 (180°)</div>
            <div className="bg-slate-50 text-slate-700 p-3 rounded-lg border border-slate-200">₹2,795</div>
            <div className="bg-amber-100 text-amber-900 p-3 rounded-lg border border-amber-300">₹2,772 (90°)</div>
            <div className="bg-slate-50 text-slate-700 p-3 rounded-lg border border-slate-200">₹2,758</div>
            <div className="bg-slate-50 text-slate-700 p-3 rounded-lg border border-slate-200">₹2,780</div>
            
            <div className="bg-slate-50 text-slate-700 p-3 rounded-lg border border-slate-200">₹2,765</div>
            <div className="bg-amber-100 text-amber-900 p-3 rounded-lg border border-amber-300">₹2,745 (90°)</div>
            <div className="bg-slate-50 text-slate-700 p-3 rounded-lg border border-slate-200">₹2,730</div>
            <div className="bg-amber-50 text-amber-900 p-3 rounded-lg border border-amber-200">₹2,720 (45°)</div>
            <div className="bg-slate-50 text-slate-700 p-3 rounded-lg border border-slate-200">₹2,790</div>

            <div className="bg-slate-50 text-slate-700 p-3 rounded-lg border border-slate-200">₹2,740</div>
            <div className="bg-slate-50 text-slate-700 p-3 rounded-lg border border-slate-200">₹2,710</div>
            <div className="bg-blue-100 text-blue-900 p-3 rounded-lg border-2 border-blue-500 shadow-sm">₹{basePrice} PIVOT</div>
            <div className="bg-slate-50 text-slate-700 p-3 rounded-lg border border-slate-200">₹2,705</div>
            <div className="bg-emerald-100 text-emerald-900 p-3 rounded-lg border border-emerald-300">₹2,825 (180°)</div>

            <div className="bg-slate-50 text-slate-700 p-3 rounded-lg border border-slate-200">₹2,725</div>
            <div className="bg-amber-100 text-amber-900 p-3 rounded-lg border border-amber-300">₹2,690 (90°)</div>
            <div className="bg-slate-50 text-slate-700 p-3 rounded-lg border border-slate-200">₹2,680</div>
            <div className="bg-amber-50 text-amber-900 p-3 rounded-lg border border-amber-200">₹2,670 (45°)</div>
            <div className="bg-slate-50 text-slate-700 p-3 rounded-lg border border-slate-200">₹2,840</div>

            <div className="bg-emerald-100 text-emerald-900 p-3 rounded-lg border border-emerald-300">₹2,650 (180°)</div>
            <div className="bg-slate-50 text-slate-700 p-3 rounded-lg border border-slate-200">₹2,640</div>
            <div className="bg-amber-100 text-amber-900 p-3 rounded-lg border border-amber-300">₹2,630 (90°)</div>
            <div className="bg-slate-50 text-slate-700 p-3 rounded-lg border border-slate-200">₹2,610</div>
            <div className="bg-emerald-100 text-emerald-900 p-3 rounded-lg border border-emerald-300">₹2,860 (360°)</div>
          </div>

          <div className="flex gap-4 text-xs font-semibold mt-6 pt-4 border-t border-slate-100 text-slate-600">
            <span className="flex items-center gap-1.5"><span className="w-3 h-3 rounded bg-blue-100 border border-blue-500"></span> Base Pivot</span>
            <span className="flex items-center gap-1.5"><span className="w-3 h-3 rounded bg-amber-100 border border-amber-300"></span> 90° Cardinal Axis</span>
            <span className="flex items-center gap-1.5"><span className="w-3 h-3 rounded bg-emerald-100 border border-emerald-300"></span> 180° / 360° Major Target</span>
          </div>
        </div>

        {/* RECALCULATOR CARD */}
        <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-sm flex flex-col justify-between">
          <div>
            <div className="flex items-center gap-2 mb-4">
              <Calculator className="w-4 h-4 text-blue-600" />
              <h3 className="font-heading font-black text-sm text-slate-900">Gann Pivot Recalculator</h3>
            </div>

            <div className="space-y-4">
              <div>
                <label className="text-xs font-bold text-slate-500 block mb-1">Base Price / 52W Low</label>
                <input
                  type="number"
                  value={basePrice}
                  onChange={(e) => setBasePrice(Number(e.target.value))}
                  className="w-full px-3 py-2 border border-slate-200 rounded-lg font-mono text-sm outline-none focus:border-blue-600"
                />
              </div>
              <div>
                <label className="text-xs font-bold text-slate-500 block mb-1">Degree Angle Increment</label>
                <select className="w-full px-3 py-2 border border-slate-200 rounded-lg font-mono text-xs outline-none focus:border-blue-600 bg-white">
                  <option>45° (Minor Geometric Steps)</option>
                  <option selected>90° (Quarter Cardinal Axis)</option>
                  <option>180° (Major Directional Reversal)</option>
                  <option>360° (Full Master Cycle Rotation)</option>
                </select>
              </div>
            </div>

            {/* KEY LEVELS LIST */}
            <div className="mt-6 space-y-2">
              <span className="text-[11px] font-bold text-slate-400 uppercase tracking-wider block">Generated Target Angles</span>
              {levels.map((lvl) => (
                <div key={lvl.degree} className="flex justify-between items-center text-xs p-2 rounded bg-slate-50 font-mono">
                  <span>{lvl.degree}° - {lvl.label}</span>
                  <div className="flex items-center gap-2">
                    <strong className="text-slate-900">₹{lvl.price.toFixed(2)}</strong>
                    <button
                      onClick={() => onTradeClick('RELIANCE', lvl.price, 'BUY')}
                      className="text-[10px] bg-emerald-100 text-emerald-800 font-bold px-2 py-0.5 rounded hover:bg-emerald-200 transition">
                      Set Order
                    </button>
                  </div>
                </div>
              ))}
            </div>
          </div>

          <button
            onClick={() => alert(`Recalculated full Gann Spiral for ₹${basePrice}!`)}
            className="w-full mt-6 bg-blue-600 hover:bg-blue-700 text-white font-bold text-xs py-2.5 rounded-lg shadow transition">
            Apply Gann Calculations
          </button>
        </div>

      </div>

    </div>
  );
};
