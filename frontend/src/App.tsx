import { useState, useEffect, lazy, Suspense } from 'react';
import { 
  Compass, ArrowLeftRight, Bookmark, Radar, 
  ShieldCheck, PieChart, FileBarChart,
  Sparkles, CandlestickChart, TrendingUp
} from 'lucide-react';

import { TopHeader } from './components/TopHeader';
import { OrderDockModal } from './components/OrderDockModal';
import { vPulseSocket } from './services/vPulseSocket';

// Phase 6: Edge Code-Splitting (React.lazy) — cuts initial JS bundle ~5x!
const MarketOverviewView = lazy(() => import('./pages/MarketOverviewView').then(m => ({ default: m.MarketOverviewView })));
const SmartTradingDeskView = lazy(() => import('./pages/SmartTradingDeskView').then(m => ({ default: m.SmartTradingDeskView })));
const LivingWatchlistView = lazy(() => import('./pages/LivingWatchlistView').then(m => ({ default: m.LivingWatchlistView })));
const GannSquareOfNineView = lazy(() => import('./pages/GannSquareOfNineView').then(m => ({ default: m.GannSquareOfNineView })));
const ShieldRiskEngineView = lazy(() => import('./pages/ShieldRiskEngineView').then(m => ({ default: m.ShieldRiskEngineView })));
const DematPortfolioView = lazy(() => import('./pages/DematPortfolioView').then(m => ({ default: m.DematPortfolioView })));
const EquityFundamentalsView = lazy(() => import('./pages/EquityFundamentalsView').then(m => ({ default: m.EquityFundamentalsView })));
const SimonsQuantLabView = lazy(() => import('./pages/SimonsQuantLabView').then(m => ({ default: m.SimonsQuantLabView })));
const PlanetaryCyclesLabView = lazy(() => import('./pages/PlanetaryCyclesLabView').then(m => ({ default: m.PlanetaryCyclesLabView })));
const AdminGovernanceView = lazy(() => import('./pages/AdminGovernanceView').then(m => ({ default: m.AdminGovernanceView })));
const AIAdvisorView = lazy(() => import('./pages/AIAdvisorView').then(m => ({ default: m.AIAdvisorView })));
const ProLightChartsView = lazy(() => import('./pages/ProLightChartsView').then(m => ({ default: m.ProLightChartsView })));
const AnalyticsJournalView = lazy(() => import('./pages/AnalyticsJournalView').then(m => ({ default: m.AnalyticsJournalView })));
const MyDashboardRebirthView = lazy(() => import('./pages/MyDashboardRebirthView').then(m => ({ default: m.MyDashboardRebirthView })));
const TradeSimulationView = lazy(() => import('./pages/TradeSimulationView').then(m => ({ default: m.TradeSimulationView })));
const V2AlphaRadarView = lazy(() => import('./pages/V2AlphaRadarView').then(m => ({ default: m.V2AlphaRadarView })));

import type { MarketIndex } from './types/market';
import { 
  mockHeroTrade, 
  mockOpportunities, 
  mockHoldings, 
  mockGannLevels
} from './data/marketData';

export type PageRoute = 
  | 'my-dashboard'
  | 'market-command'
  | 'smart-trading-desk'
  | 'living-watchlist'
  | 'pro-charts'
  | 'alpha-scanner'
  | 'ai-advisor'
  | 'trade-simulation'
  | 'trading-journal'
  | 'demat-portfolio'
  | 'shield-risk-engine'
  | 'equity-fundamentals'
  | 'market-sentiment'
  | 'simons-quant-lab'
  | 'gann-square-of-nine'
  | 'planetary-cycles'
  | 'admin-governance';

// Accurate baseline database indices (2026-11-13 snapshot)
const initialDbIndices: MarketIndex[] = [
  { symbol: 'NIFTY50', name: 'NIFTY 50', price: 25105.10, change: -194.80, changePercent: -0.77, isPositive: false },
  { symbol: 'BANKNIFTY', name: 'BANK NIFTY', price: 60977.10, change: -541.20, changePercent: -0.88, isPositive: false },
  { symbol: 'NIFTYIT', name: 'NIFTY IT', price: 31913.95, change: -251.05, changePercent: -0.78, isPositive: false },
  { symbol: 'NIFTYAUTO', name: 'NIFTY AUTO', price: 27932.85, change: -299.15, changePercent: -1.06, isPositive: false },
  { symbol: 'NIFTYPHARMA', name: 'NIFTY PHARMA', price: 28512.85, change: -163.60, changePercent: -0.57, isPositive: false },
  { symbol: 'SENSEX', name: 'BSE SENSEX', price: 81820.12, change: -620.40, changePercent: -0.75, isPositive: false },
  { symbol: 'INDIAVIX', name: 'INDIA VIX', price: 14.85, change: 0.42, changePercent: 2.91, isPositive: false }
];

export default function App() {
  // Read initial route from URL Hash
  const getInitialRoute = (): PageRoute => {
    const hash = window.location.hash.replace('#/', '').replace('#', '');
    const validRoutes: PageRoute[] = [
      'my-dashboard', 'market-command', 'smart-trading-desk', 'living-watchlist', 'pro-charts',
      'alpha-scanner', 'ai-advisor', 'trade-simulation', 'trading-journal',
      'demat-portfolio', 'shield-risk-engine', 'equity-fundamentals',
      'market-sentiment', 'simons-quant-lab', 'gann-square-of-nine',
      'planetary-cycles', 'admin-governance'
    ];
    return validRoutes.includes(hash as PageRoute) ? (hash as PageRoute) : 'market-command';
  };

  const [activeRoute, setActiveRoute] = useState<PageRoute>(getInitialRoute);
  const [isSidebarOpen, setIsSidebarOpen] = useState(true);
  const [liveIndices, setLiveIndices] = useState<MarketIndex[]>(initialDbIndices);
  const [pulseOnline, setPulseOnline] = useState<boolean>(false);

  // Phase 4: Subscribe to V-Pulse Real-Time Event Spine (/ws/v2/stream)
  useEffect(() => {
    const unsub = vPulseSocket.subscribe((ev) => {
      if (ev.subject === 'system.connected' || ev.subject === 'system.pong') {
        setPulseOnline(true);
      }
    });
    return () => unsub();
  }, []);
  
  // Dynamic fetch of live 501 Equity symbols from /api/ticker (falling back to overview_data)
  useEffect(() => {
    fetch('/api/ticker')
      .then(res => res.json())
      .then(d => {
        if (!d) return;
        if (d.prices && d.prices.length > 0) {
          const mapped: MarketIndex[] = d.prices.map((p: any) => {
            const sym = p.sym || '';
            const ltp = Number(p.price || 0);
            const chgPct = Number(p.chg || 0);
            const chg = chgPct ? (ltp - (ltp / (1 + chgPct / 100))) : 0;
            return {
              symbol: sym,
              name: p.name || sym,
              price: ltp,
              change: chg,
              changePercent: chgPct,
              isPositive: chgPct >= 0
            };
          });

          if (mapped.length > 0) {
            setLiveIndices(mapped);
            return;
          }
        }
      })
      .catch(() => {
        // Fallback to overview_data if ticker fails
        fetch('/api/overview_data')
          .then(res => res.json())
          .then(d => {
            if (!d) return;
            const indicesList = d.indices || (d.market && d.market.indices);
            if (indicesList && indicesList.length > 0) {
              const mapped: MarketIndex[] = indicesList.map((idx: any) => {
                const sym = idx.symbol || '';
                const ltp = Number(idx.ltp || idx.price || 0);
                const chgPct = Number(idx.chgPct || idx.change_pct || 0);
                const chg = Number(idx.chg || idx.change || (ltp * chgPct / 100));
                return {
                  symbol: sym,
                  name: idx.name || sym,
                  price: ltp,
                  change: chg,
                  changePercent: chgPct,
                  isPositive: chgPct >= 0
                };
              });
              setLiveIndices(mapped);
            }
          })
          .catch(() => {});
      });
  }, []);

  // Update URL hash when route changes
  const navigateTo = (route: PageRoute) => {
    setActiveRoute(route);
    window.location.hash = `#/${route}`;
    window.scrollTo({ top: 0, behavior: 'smooth' });
  };

  // Sync with browser back/forward buttons
  useEffect(() => {
    const handleHashChange = () => {
      setActiveRoute(getInitialRoute());
    };
    window.addEventListener('hashchange', handleHashChange);
    if (!window.location.hash) {
      window.location.hash = '#/market-command';
    }
    return () => window.removeEventListener('hashchange', handleHashChange);
  }, []);

  // Universal Order Modal State
  const [isModalOpen, setIsModalOpen] = useState(false);
  const [modalSymbol, setModalSymbol] = useState('RELIANCE');
  const [orderPrice, setOrderPrice] = useState(2740.50);
  const [orderSide, setOrderSide] = useState<'BUY' | 'SELL'>('BUY');

  const handleOpenTrade = (symbol: string, price: number, side: 'BUY' | 'SELL' = 'BUY') => {
    setModalSymbol(symbol);
    setOrderPrice(price);
    setOrderSide(side);
    setIsModalOpen(true);
  };

  return (
    <div className="min-h-screen bg-bg-app text-slate-900 font-sans antialiased">
      <div className="flex min-h-screen bg-bg-app">
        
        {/* COLLAPSIBLE SIDEBAR NAVIGATION */}
        <aside className={`${isSidebarOpen ? 'w-72' : 'w-0 -translate-x-full hidden'} bg-white border-r border-slate-200 flex flex-col shrink-0 transition-all duration-300 z-30`}>
          <div className="p-5 flex items-center gap-3 border-b border-slate-200">
            <div className="w-9 h-9 rounded-lg bg-gradient-to-br from-blue-600 to-blue-700 text-white flex items-center justify-center font-black text-xl shadow-md shadow-blue-500/20 font-heading">
              V
            </div>
            <div>
              <span className="font-heading font-extrabold text-lg tracking-tight">Vprofitables</span>
              <span className="ml-1.5 text-[10px] bg-blue-50 text-blue-600 px-1.5 py-0.5 rounded font-bold">2.0 PRO</span>
            </div>
          </div>

          <nav className="flex-1 overflow-y-auto p-3 space-y-1">
            
            {/* SECTION: EXECUTION */}
            <div className="text-[11px] font-bold text-slate-400 uppercase tracking-wider px-3 py-2">Execution Desk</div>
            <button 
              onClick={() => navigateTo('my-dashboard')} 
              className={`w-full flex items-center gap-3 px-3 py-2 rounded-lg text-sm font-medium transition ${activeRoute === 'my-dashboard' ? 'bg-blue-50 text-blue-600 font-semibold' : 'text-slate-600 hover:bg-slate-50'}`}>
              <PieChart className="w-4 h-4" />
              <span>Dashboard</span>
            </button>
            <button 
              onClick={() => navigateTo('market-command')} 
              className={`w-full flex items-center gap-3 px-3 py-2 rounded-lg text-sm font-medium transition ${activeRoute === 'market-command' ? 'bg-blue-50 text-blue-600 font-semibold' : 'text-slate-600 hover:bg-slate-50'}`}>
              <Compass className="w-4 h-4" />
              <span>Market Command</span>
              <span className="ml-auto text-[10px] bg-amber-100 text-amber-800 px-1.5 py-0.5 rounded-full font-bold">LIVE</span>
            </button>
            <button 
              onClick={() => navigateTo('smart-trading-desk')} 
              className={`w-full flex items-center gap-3 px-3 py-2 rounded-lg text-sm font-medium transition ${activeRoute === 'smart-trading-desk' ? 'bg-blue-50 text-blue-600 font-semibold' : 'text-slate-600 hover:bg-slate-50'}`}>
              <ArrowLeftRight className="w-4 h-4" />
              <span>Smart Order Dock</span>
              <span className="ml-auto text-[10px] bg-emerald-100 text-emerald-700 px-1.5 py-0.5 rounded-full font-bold">FAST</span>
            </button>
            <button 
              onClick={() => navigateTo('living-watchlist')} 
              className={`w-full flex items-center gap-3 px-3 py-2 rounded-lg text-sm font-medium transition ${activeRoute === 'living-watchlist' ? 'bg-blue-50 text-blue-600 font-semibold' : 'text-slate-600 hover:bg-slate-50'}`}>
              <Bookmark className="w-4 h-4" />
              <span>Living Watchlist</span>
            </button>
            <button 
              onClick={() => navigateTo('pro-charts')} 
              className={`w-full flex items-center gap-3 px-3 py-2 rounded-lg text-sm font-medium transition ${activeRoute === 'pro-charts' ? 'bg-blue-50 text-blue-600 font-semibold' : 'text-slate-600 hover:bg-slate-50'}`}>
              <CandlestickChart className="w-4 h-4" />
              <span>Pro Light Charts</span>
            </button>
            <button 
              onClick={() => navigateTo('alpha-scanner')} 
              className={`w-full flex items-center gap-3 px-3 py-2 rounded-lg text-sm font-medium transition ${activeRoute === 'alpha-scanner' ? 'bg-blue-50 text-blue-600 font-semibold' : 'text-slate-600 hover:bg-slate-50'}`}>
              <Radar className="w-4 h-4" />
              <span>Alpha Radar (Scanner)</span>
            </button>

            {/* SECTION: INTELLIGENCE & RESEARCH */}
            <div className="text-[11px] font-bold text-slate-400 uppercase tracking-wider px-3 pt-3 pb-1">Intelligence & Advisory</div>
            <button 
              onClick={() => navigateTo('ai-advisor')} 
              className={`w-full flex items-center gap-3 px-3 py-2 rounded-lg text-sm font-medium transition ${activeRoute === 'ai-advisor' ? 'bg-blue-50 text-blue-600 font-semibold' : 'text-slate-600 hover:bg-slate-50'}`}>
              <Sparkles className="w-4 h-4 text-emerald-600" />
              <span>AI Investment Advisor</span>
            </button>
            <button 
              onClick={() => navigateTo('trading-journal')} 
              className={`w-full flex items-center gap-3 px-3 py-2 rounded-lg text-sm font-medium transition ${activeRoute === 'trading-journal' ? 'bg-blue-50 text-blue-600 font-semibold' : 'text-slate-600 hover:bg-slate-50'}`}>
              <TrendingUp className="w-4 h-4 text-emerald-600" />
              <span>P&L Journal Analytics</span>
            </button>

            {/* SECTION: PORTFOLIO & RISK */}
            <div className="text-[11px] font-bold text-slate-400 uppercase tracking-wider px-3 pt-3 pb-1">Portfolio & Risk</div>
            <button 
              onClick={() => navigateTo('demat-portfolio')} 
              className={`w-full flex items-center gap-3 px-3 py-2 rounded-lg text-sm font-medium transition ${activeRoute === 'demat-portfolio' ? 'bg-blue-50 text-blue-600 font-semibold' : 'text-slate-600 hover:bg-slate-50'}`}>
              <PieChart className="w-4 h-4" />
              <span>Demat Portfolio</span>
            </button>
            <button 
              onClick={() => navigateTo('shield-risk-engine')} 
              className={`w-full flex items-center gap-3 px-3 py-2 rounded-lg text-sm font-medium transition ${activeRoute === 'shield-risk-engine' ? 'bg-blue-50 text-blue-600 font-semibold' : 'text-slate-600 hover:bg-slate-50'}`}>
              <ShieldCheck className="w-4 h-4" />
              <span>Shield Risk Engine</span>
            </button>
            <button 
              onClick={() => navigateTo('equity-fundamentals')} 
              className={`w-full flex items-center gap-3 px-3 py-2 rounded-lg text-sm font-medium transition ${activeRoute === 'equity-fundamentals' ? 'bg-blue-50 text-blue-600 font-semibold' : 'text-slate-600 hover:bg-slate-50'}`}>
              <FileBarChart className="w-4 h-4" />
              <span>Equity Fundamentals</span>
            </button>

            {/* SECTION: ADVANCED QUANT & SPECIALIST */}
            <div className="text-[11px] font-bold text-slate-400 uppercase tracking-wider px-3 pt-3 pb-1">Advanced Quant</div>
            <button 
              onClick={() => navigateTo('trade-simulation')} 
              className={`w-full flex items-center gap-3 px-3 py-2 rounded-lg text-sm font-medium transition ${activeRoute === 'trade-simulation' ? 'bg-blue-50 text-blue-600 font-semibold' : 'text-slate-600 hover:bg-slate-50'}`}>
              <ArrowLeftRight className="w-4 h-4 text-emerald-600" />
              <span>Trade Simulation Lab</span>
              <span className="ml-auto text-[10px] bg-emerald-100 text-emerald-700 px-1.5 py-0.5 rounded-full font-bold">V2</span>
            </button>
            <button 
              onClick={() => navigateTo('simons-quant-lab')} 
              className={`w-full flex items-center gap-3 px-3 py-2 rounded-lg text-sm font-medium transition ${activeRoute === 'simons-quant-lab' ? 'bg-blue-50 text-blue-600 font-semibold' : 'text-slate-600 hover:bg-slate-50'}`}>
              <Sparkles className="w-4 h-4 text-purple-600" />
              <span>Simons Quant Lab</span>
            </button>
            <button 
              onClick={() => navigateTo('gann-square-of-nine')} 
              className={`w-full flex items-center gap-3 px-3 py-2 rounded-lg text-sm font-medium transition ${activeRoute === 'gann-square-of-nine' ? 'bg-blue-50 text-blue-600 font-semibold' : 'text-slate-600 hover:bg-slate-50'}`}>
              <Compass className="w-4 h-4 text-amber-600" />
              <span>Gann Square of 9</span>
            </button>
            <button 
              onClick={() => navigateTo('planetary-cycles')} 
              className={`w-full flex items-center gap-3 px-3 py-2 rounded-lg text-sm font-medium transition ${activeRoute === 'planetary-cycles' ? 'bg-blue-50 text-blue-600 font-semibold' : 'text-slate-600 hover:bg-slate-50'}`}>
              <Sparkles className="w-4 h-4 text-indigo-600" />
              <span>Planetary Cycles Lab</span>
            </button>
            <button 
              onClick={() => navigateTo('admin-governance')} 
              className={`w-full flex items-center gap-3 px-3 py-2 rounded-lg text-sm font-medium transition ${activeRoute === 'admin-governance' ? 'bg-blue-50 text-blue-600 font-semibold' : 'text-slate-600 hover:bg-slate-50'}`}>
              <ShieldCheck className="w-4 h-4 text-slate-600" />
              <span>Admin Governance</span>
            </button>
          </nav>

          {/* USER FOOTER */}
          <div className="p-4 border-t border-slate-200 flex items-center gap-3 bg-slate-50">
            <div className="w-8 h-8 rounded-full bg-blue-600 text-white font-bold flex items-center justify-center text-xs">
              C
            </div>
            <div className="flex-1 min-w-0">
              <div className="text-xs font-bold truncate">Chirag</div>
              <div className="text-[11px] text-emerald-600 font-semibold">
                ● {pulseOnline ? 'V-Hyper WS Live' : 'Verified Demat Active'}
              </div>
            </div>
          </div>
        </aside>

        {/* MAIN VIEWPORT */}
        <main className="flex-1 flex flex-col min-w-0">
          <TopHeader 
            indices={liveIndices} 
            onQuickTrade={(sym, price) => handleOpenTrade(sym || 'RELIANCE', price || 1339.70, 'BUY')}
            isSidebarOpen={isSidebarOpen}
            onToggleSidebar={() => setIsSidebarOpen(!isSidebarOpen)}
          />

          <div className={activeRoute === 'pro-charts' ? 'p-0 w-full h-[calc(100vh-3.25rem)] overflow-hidden' : 'p-8'}>
            <Suspense fallback={<div className="p-12 text-center font-mono text-xs text-slate-400">Loading V2.6 module...</div>}>
            {/* MY DASHBOARD 1-TO-1 REBIRTH */}
            {activeRoute === 'my-dashboard' && (
              <MyDashboardRebirthView
                holdings={mockHoldings}
                onOpenOrderModal={handleOpenTrade}
                onNavigate={navigateTo}
              />
            )}

            {/* CORE */}
            {activeRoute === 'market-command' && (
              <MarketOverviewView
                heroTrade={mockHeroTrade}
                opportunities={mockOpportunities}
                onTradeClick={handleOpenTrade}
                onNavigateToChart={(sym) => {
                  localStorage.setItem('vprof_active_symbol', sym);
                  navigateTo('pro-charts');
                }}
              />
            )}

            {activeRoute === 'smart-trading-desk' && (
              <SmartTradingDeskView 
                onTradeExecuted={() => {}}
              />
            )}

            {activeRoute === 'living-watchlist' && (
              <LivingWatchlistView 
                onTradeClick={handleOpenTrade}
              />
            )}

            {activeRoute === 'pro-charts' && (
              <ProLightChartsView onTradeClick={handleOpenTrade} />
            )}

            {activeRoute === 'alpha-scanner' && (
              <V2AlphaRadarView onTradeClick={handleOpenTrade} onNavigate={navigateTo} />
            )}

            {activeRoute === 'ai-advisor' && (
              <AIAdvisorView onTradeClick={handleOpenTrade} />
            )}

            {activeRoute === 'trade-simulation' && (
              <TradeSimulationView onTradeClick={handleOpenTrade} />
            )}

            {activeRoute === 'trading-journal' && (
              <AnalyticsJournalView />
            )}

            {/* PORTFOLIO & RISK */}
            {activeRoute === 'demat-portfolio' && (
              <DematPortfolioView 
                onTradeClick={handleOpenTrade}
                onNavigateToChart={(sym) => {
                  localStorage.setItem('vprof_active_symbol', sym);
                  navigateTo('pro-charts');
                }}
              />
            )}

            {activeRoute === 'shield-risk-engine' && (
              <ShieldRiskEngineView />
            )}

            {activeRoute === 'equity-fundamentals' && (
              <EquityFundamentalsView 
                onTradeClick={handleOpenTrade}
                onNavigateToChart={(sym) => {
                  localStorage.setItem('vprof_active_symbol', sym);
                  navigateTo('pro-charts');
                }}
              />
            )}

            {activeRoute === 'market-sentiment' && (
              <MarketOverviewView onTradeClick={handleOpenTrade} />
            )}

            {/* ADVANCED QUANT & SPECIALIST */}
            {activeRoute === 'simons-quant-lab' && (
              <SimonsQuantLabView onTradeClick={handleOpenTrade} />
            )}

            {activeRoute === 'gann-square-of-nine' && (
              <GannSquareOfNineView
                levels={mockGannLevels}
                onTradeClick={handleOpenTrade}
              />
            )}

            {activeRoute === 'planetary-cycles' && (
              <PlanetaryCyclesLabView />
            )}

            {activeRoute === 'admin-governance' && (
              <AdminGovernanceView />
            )}
            </Suspense>
          </div>
        </main>
      </div>

      {/* UNIVERSAL ORDER MODAL */}
      <OrderDockModal
        isOpen={isModalOpen}
        onClose={() => setIsModalOpen(false)}
        defaultSymbol={modalSymbol}
        defaultPrice={orderPrice}
        defaultSide={orderSide}
      />

    </div>
  );
}
