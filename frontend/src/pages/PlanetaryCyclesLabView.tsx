import React, { useState } from 'react';
import { Orbit, Calendar, Sun } from 'lucide-react';

export const PlanetaryCyclesLabView: React.FC = () => {
  const [selectedEntity, setSelectedEntity] = useState('NIFTY');

  return (
    <div className="space-y-6">
      {/* HEADER */}
      <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-4">
        <div>
          <div className="flex items-center gap-2">
            <h1 className="text-2xl font-black font-heading text-slate-900 tracking-tight">Planetary & Natal Cycles Lab</h1>
            <span className="text-[10px] bg-purple-100 text-purple-800 font-bold px-2 py-0.5 rounded-full">SPECIALIST MODULE</span>
          </div>
          <p className="text-slate-500 text-sm mt-0.5">Geocentric & heliocentric ephemeris coordinates, major astrological aspects, and IPO natal charts</p>
        </div>
        <div className="flex gap-2">
          {['NIFTY', 'BANKNIFTY', 'RELIANCE', 'TATASTEEL'].map((ent) => (
            <button
              key={ent}
              onClick={() => setSelectedEntity(ent)}
              className={`px-3 py-1.5 text-xs font-bold rounded-lg transition ${
                selectedEntity === ent ? 'bg-purple-600 text-white' : 'bg-white border border-slate-200 text-slate-700 hover:bg-slate-50'
              }`}>
              {ent}
            </button>
          ))}
        </div>
      </div>

      {/* EPHEMERIS LIVE COORDINATES */}
      <div className="bg-white p-6 rounded-2xl border border-slate-200 shadow-sm">
        <h3 className="font-heading font-black text-sm text-slate-900 mb-4 flex items-center gap-2">
          <Sun className="w-4 h-4 text-amber-500" />
          Live Geocentric Planetary Ephemeris (Asia/Kolkata)
        </h3>
        <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-6 gap-3 text-xs font-mono text-center">
          <div className="bg-slate-50 p-3 rounded-lg border border-slate-100">
            <span className="text-slate-400 block text-[10px]">SUN</span>
            <strong className="text-sm text-slate-900">Scorpio 28°14'</strong>
            <span className="text-[10px] text-emerald-600 block mt-0.5">Direct 1°00'/d</span>
          </div>
          <div className="bg-slate-50 p-3 rounded-lg border border-slate-100">
            <span className="text-slate-400 block text-[10px]">MOON</span>
            <strong className="text-sm text-slate-900">Capricorn 14°22'</strong>
            <span className="text-[10px] text-emerald-600 block mt-0.5">Waxing Gibbous</span>
          </div>
          <div className="bg-slate-50 p-3 rounded-lg border border-slate-100">
            <span className="text-slate-400 block text-[10px]">MERCURY</span>
            <strong className="text-sm text-slate-900">Sagittarius 04°12'</strong>
            <span className="text-[10px] text-emerald-600 block mt-0.5">Direct Speed High</span>
          </div>
          <div className="bg-slate-50 p-3 rounded-lg border border-slate-100">
            <span className="text-slate-400 block text-[10px]">VENUS</span>
            <strong className="text-sm text-slate-900">Sagittarius 18°50'</strong>
            <span className="text-[10px] text-emerald-600 block mt-0.5">Evening Star</span>
          </div>
          <div className="bg-slate-50 p-3 rounded-lg border border-slate-100">
            <span className="text-slate-400 block text-[10px]">JUPITER</span>
            <strong className="text-sm text-emerald-700">Taurus 18°42'</strong>
            <span className="text-[10px] text-emerald-600 block mt-0.5">Direct (Exalted)</span>
          </div>
          <div className="bg-slate-50 p-3 rounded-lg border border-slate-100">
            <span className="text-slate-400 block text-[10px]">SATURN</span>
            <strong className="text-sm text-blue-700">Pisces 12°08'</strong>
            <span className="text-[10px] text-blue-600 block mt-0.5">Direct Stationary</span>
          </div>
        </div>
      </div>

      {/* PLANETARY ASPECTS & NATAL TRANSITS */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-sm">
          <h3 className="font-heading font-black text-sm text-slate-900 mb-3 flex items-center gap-2">
            <Orbit className="w-4 h-4 text-purple-600" />
            Active Planetary Aspects (Orb &lt; 3.0°)
          </h3>
          <div className="space-y-3">
            <div className="p-3 bg-emerald-50 rounded-lg border border-emerald-200 flex justify-between items-center text-xs">
              <div>
                <strong className="text-emerald-900 block">Jupiter Trine Sun (120°)</strong>
                <span className="text-[11px] text-emerald-700">Bullish liquidity expansion & investor optimism</span>
              </div>
              <span className="font-mono font-bold text-emerald-800">Orb: 0°42' (Exact)</span>
            </div>
            <div className="p-3 bg-blue-50 rounded-lg border border-blue-200 flex justify-between items-center text-xs">
              <div>
                <strong className="text-blue-900 block">Saturn Sextile Mercury (60°)</strong>
                <span className="text-[11px] text-blue-700">Disciplined order flow & low intraday volatility</span>
              </div>
              <span className="font-mono font-bold text-blue-800">Orb: 1°14'</span>
            </div>
            <div className="p-3 bg-slate-50 rounded-lg border border-slate-200 flex justify-between items-center text-xs">
              <div>
                <strong className="text-slate-800 block">Mars Ingress into Leo (Next 48 Hours)</strong>
                <span className="text-[11px] text-slate-500">Volatile momentum shift expected in defense and automotive</span>
              </div>
              <span className="font-mono font-bold text-slate-600">Timing Point</span>
            </div>
          </div>
        </div>

        <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-sm flex flex-col justify-between">
          <div>
            <h3 className="font-heading font-black text-sm text-slate-900 mb-2 flex items-center gap-2">
              <Calendar className="w-4 h-4 text-purple-600" />
              {selectedEntity} Corporate Natal Horoscope Overlay
            </h3>
            <p className="text-xs text-slate-500 mb-4">Incorporation / IPO planetary degrees cross-referenced with live transits</p>
            <div className="space-y-2 text-xs font-mono">
              <div className="p-2.5 bg-slate-50 rounded border border-slate-100 flex justify-between">
                <span>Entity Natal Sun:</span>
                <strong>Scorpio 11°34'</strong>
              </div>
              <div className="p-2.5 bg-slate-50 rounded border border-slate-100 flex justify-between">
                <span>Entity Natal Moon:</span>
                <strong>Aries 24°10'</strong>
              </div>
              <div className="p-2.5 bg-purple-50 rounded border border-purple-200 text-purple-900 flex justify-between">
                <span>Transit Conjunction:</span>
                <strong>Transit Sun conjunct Natal Sun (Annual Peak)</strong>
              </div>
            </div>
          </div>
          <div className="p-3 bg-slate-50 rounded-lg text-xs text-slate-600 border border-slate-200 mt-4">
            <em>Disclaimer:</em> This cycle module is categorized for specialized traders studying astronomical correlation with long-term macroeconomic volatility.
          </div>
        </div>
      </div>
    </div>
  );
};
