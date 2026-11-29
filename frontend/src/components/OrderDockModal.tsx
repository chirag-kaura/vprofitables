import React, { useState, useEffect } from 'react';
import { X, Sparkles, AlertCircle, ShieldAlert, CheckCircle2 } from 'lucide-react';

interface Props {
  isOpen: boolean;
  onClose: () => void;
  defaultSymbol?: string;
  defaultPrice?: number;
  defaultSide?: 'BUY' | 'SELL';
  onOrderExecuted?: () => void;
}

export const OrderDockModal: React.FC<Props> = ({
  isOpen,
  onClose,
  defaultSymbol = 'RELIANCE',
  defaultPrice = 2740.50,
  defaultSide = 'BUY',
  onOrderExecuted
}) => {
  const [side, setSide] = useState<'BUY' | 'SELL'>(defaultSide);
  const [orderType, setOrderType] = useState<'CNC' | 'MIS' | 'GTT'>('CNC');
  const [price, setPrice] = useState<number>(defaultPrice);
  const [qty, setQty] = useState<number>(1);
  const [stopLoss, setStopLoss] = useState<number>(0);
  const [target, setTarget] = useState<number>(0);
  const [isSubmitting, setIsSubmitting] = useState<boolean>(false);
  const [statusMessage, setStatusMessage] = useState<{ type: 'error' | 'success'; text: string } | null>(null);

  // Real Database Portfolio Ledger State
  const [portfolioLedger, setPortfolioLedger] = useState<{
    startingCapital: number;
    totalInvested: number;
    realizedPnl: number;
    availableCash: number;
    maxPositionPct: number;
  }>({
    startingCapital: 100000.0,
    totalInvested: 95756.6,
    realizedPnl: -841.0,
    availableCash: 3402.4,
    maxPositionPct: 15.0
  });

  // Fetch true live portfolio ledger from /api/portfolio_get
  useEffect(() => {
    if (!isOpen) return;

    fetch('/api/portfolio_get')
      .then(res => res.json())
      .then(d => {
        if (d && d.ok) {
          const invested = Number(d.total_invested || 0);
          const realized = Number(d.realized_pnl || 0);
          const starting = 100000.0;
          // Available Cash = Starting Capital - Open Deployed + Realized PnL
          const avail = Math.max(0, starting - invested + realized);
          setPortfolioLedger({
            startingCapital: starting,
            totalInvested: invested,
            realizedPnl: realized,
            availableCash: Math.round(avail * 100) / 100,
            maxPositionPct: 15.0
          });
        }
      })
      .catch(() => {});
  }, [isOpen]);

  // Dynamically calibrate Price, Quantity, SL, and Target whenever modal opens or props change
  useEffect(() => {
    if (!isOpen) return;

    const cmp = defaultPrice > 0 ? defaultPrice : 100;
    setSide(defaultSide);
    setPrice(cmp);
    setStatusMessage(null);

    // Dynamic Volatility Brackets
    if (defaultSide === 'BUY') {
      setStopLoss(Math.round(cmp * 0.982 * 100) / 100); // 1.8% SL
      setTarget(Math.round(cmp * 1.045 * 100) / 100);   // 4.5% Target
    } else {
      setStopLoss(Math.round(cmp * 1.018 * 100) / 100); // 1.8% SL
      setTarget(Math.round(cmp * 0.955 * 100) / 100);   // 4.5% Target
    }

    // Capital-bounded sizing
    // Max allowable allocation for this trade is min(availableCash, startingCapital * 15%)
    const maxAlloc = Math.min(portfolioLedger.availableCash, portfolioLedger.startingCapital * 0.15);
    const calculatedQty = cmp > 0 ? Math.floor(maxAlloc / cmp) : 0;
    
    // If affordable, set default to calculatedQty (at least 1 if cash allows, else 0)
    if (calculatedQty >= 1) {
      setQty(calculatedQty);
    } else if (portfolioLedger.availableCash >= cmp) {
      setQty(1);
    } else {
      setQty(0);
    }
  }, [isOpen, defaultSymbol, defaultPrice, defaultSide, portfolioLedger.availableCash]);

  if (!isOpen) return null;

  const totalValue = qty * price;
  const estimatedCharges = (totalValue * 0.00015) + 20;
  const isOverBudget = totalValue > portfolioLedger.availableCash;

  // Real Execution against backend /api/portfolio_add
  const handleExecute = async () => {
    if (qty <= 0) {
      setStatusMessage({ type: 'error', text: 'Order quantity must be at least 1 share.' });
      return;
    }

    if (isOverBudget) {
      setStatusMessage({
        type: 'error',
        text: `Insufficient Available Cash. Order requires ₹${totalValue.toLocaleString('en-IN', { minimumFractionDigits: 2 })} but only ₹${portfolioLedger.availableCash.toLocaleString('en-IN', { minimumFractionDigits: 2 })} is unallocated.`
      });
      return;
    }

    setIsSubmitting(true);
    setStatusMessage(null);

    try {
      const payload = {
        symbol: defaultSymbol,
        entry_price: price,
        shares: qty,
        stop_loss: stopLoss,
        target1: target,
        target2: target * 1.02,
        inv_type: orderType === 'MIS' ? 'intraday' : 'swing'
      };

      const res = await fetch('/api/portfolio_add', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      });

      const data = await res.json();

      if (data && data.ok) {
        setStatusMessage({
          type: 'success',
          text: `Order Executed! ${qty} shares of ${defaultSymbol} filled at ₹${price.toFixed(2)}. SL: ₹${stopLoss} | Target: ₹${target}.`
        });
        setTimeout(() => {
          onOrderExecuted?.();
          onClose();
        }, 1200);
      } else {
        setStatusMessage({
          type: 'error',
          text: data.error || 'Failed to execute order. Risk gate or capital validation failed.'
        });
      }
    } catch (err: any) {
      setStatusMessage({
        type: 'error',
        text: err.message || 'Error transmitting order to trading engine.'
      });
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="fixed inset-0 bg-slate-900/60 backdrop-blur-sm z-50 flex items-center justify-center p-4 animate-fadeIn">
      <div className="bg-white rounded-3xl max-w-lg w-full border border-slate-200 shadow-2xl overflow-hidden">
        
        {/* MODAL HEADER */}
        <div className="p-5 border-b border-slate-100 flex justify-between items-center bg-slate-50/70">
          <div>
            <div className="flex items-center gap-2">
              <h3 className="font-heading font-black text-xl text-slate-900 tracking-tight">{defaultSymbol}</h3>
              <span className="text-[10px] font-bold bg-blue-100 text-blue-800 px-2 py-0.5 rounded-md">NSE EQ</span>
              <span className="text-[10px] font-mono font-bold text-slate-500 bg-slate-200/80 px-2 py-0.5 rounded-md">
                CMP: ₹{defaultPrice.toFixed(2)}
              </span>
            </div>
            <p className="text-xs text-slate-500 mt-1">Institutional Order Dock &bull; Capital Risk Bounded</p>
          </div>
          <button 
            onClick={onClose} 
            className="text-slate-400 hover:text-slate-600 p-1.5 rounded-xl hover:bg-slate-200/60 transition">
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* MODAL BODY */}
        <div className="p-6 space-y-4">
          
          {/* CAPITAL AUDIT STRIP */}
          <div className="p-3 bg-slate-50 rounded-2xl border border-slate-200/80 flex items-center justify-between text-xs font-mono">
            <div>
              <span className="text-[10px] uppercase font-bold text-slate-400 block font-sans">Available Cash</span>
              <span className={`font-black text-sm ${portfolioLedger.availableCash < 5000 ? 'text-amber-700' : 'text-emerald-700'}`}>
                ₹{portfolioLedger.availableCash.toLocaleString('en-IN', { minimumFractionDigits: 2 })}
              </span>
            </div>
            <div className="text-right">
              <span className="text-[10px] uppercase font-bold text-slate-400 block font-sans">Active Exposure</span>
              <span className="font-bold text-slate-700">
                ₹{portfolioLedger.totalInvested.toLocaleString('en-IN', { minimumFractionDigits: 2 })} / ₹{portfolioLedger.startingCapital.toLocaleString('en-IN')}
              </span>
            </div>
          </div>

          {/* BUY / SELL TOGGLE */}
          <div className="grid grid-cols-2 gap-2 bg-slate-100 p-1 rounded-2xl">
            <button
              type="button"
              onClick={() => {
                setSide('BUY');
                setStopLoss(Math.round(price * 0.982 * 100) / 100);
                setTarget(Math.round(price * 1.045 * 100) / 100);
              }}
              className={`py-2 text-xs font-bold rounded-xl transition ${
                side === 'BUY' ? 'bg-emerald-600 text-white shadow-sm' : 'text-slate-600 hover:text-slate-900'
              }`}>
              BUY (LONG)
            </button>
            <button
              type="button"
              onClick={() => {
                setSide('SELL');
                setStopLoss(Math.round(price * 1.018 * 100) / 100);
                setTarget(Math.round(price * 0.955 * 100) / 100);
              }}
              className={`py-2 text-xs font-bold rounded-xl transition ${
                side === 'SELL' ? 'bg-red-600 text-white shadow-sm' : 'text-slate-600 hover:text-slate-900'
              }`}>
              SELL (SHORT)
            </button>
          </div>

          {/* PRODUCT TYPE */}
          <div className="flex gap-2">
            {(['CNC', 'MIS', 'GTT'] as const).map((t) => (
              <button
                key={t}
                type="button"
                onClick={() => setOrderType(t)}
                className={`flex-1 py-1.5 text-xs font-semibold rounded-xl border transition ${
                  orderType === t
                    ? 'border-blue-600 bg-blue-50 text-blue-700 font-bold'
                    : 'border-slate-200 text-slate-600 hover:bg-slate-50'
                }`}>
                {t === 'CNC' ? 'Delivery (CNC)' : t === 'MIS' ? 'Intraday (MIS)' : 'Smart GTT'}
              </button>
            ))}
          </div>

          {/* INPUTS ROW: QUANTITY & LIMIT PRICE */}
          <div className="grid grid-cols-2 gap-3">
            <div>
              <div className="flex justify-between items-center mb-1">
                <label className="text-xs font-bold text-slate-600">Quantity</label>
                {portfolioLedger.availableCash > 0 && price > 0 && (
                  <button
                    type="button"
                    onClick={() => {
                      const maxShares = Math.floor(portfolioLedger.availableCash / price);
                      setQty(Math.max(1, maxShares));
                    }}
                    className="text-[10px] font-bold text-blue-600 hover:underline">
                    Max ({Math.floor(portfolioLedger.availableCash / price)})
                  </button>
                )}
              </div>
              <input
                type="number"
                min="0"
                value={qty}
                onChange={(e) => setQty(Math.max(0, Number(e.target.value)))}
                className={`w-full px-3 py-2 border rounded-xl font-mono text-sm outline-none transition ${
                  isOverBudget ? 'border-red-400 bg-red-50 text-red-900' : 'border-slate-200 focus:border-blue-600'
                }`}
              />
            </div>
            <div>
              <label className="text-xs font-bold text-slate-600 block mb-1">Limit Price (₹)</label>
              <input
                type="number"
                step="0.05"
                value={price}
                onChange={(e) => {
                  const p = Number(e.target.value);
                  setPrice(p);
                  if (side === 'BUY') {
                    setStopLoss(Math.round(p * 0.982 * 100) / 100);
                    setTarget(Math.round(p * 1.045 * 100) / 100);
                  } else {
                    setStopLoss(Math.round(p * 1.018 * 100) / 100);
                    setTarget(Math.round(p * 0.955 * 100) / 100);
                  }
                }}
                className="w-full px-3 py-2 border border-slate-200 rounded-xl font-mono text-sm outline-none focus:border-blue-600"
              />
            </div>
          </div>

          {/* TARGET & STOP LOSS BRACKETS */}
          <div className="grid grid-cols-2 gap-3 bg-slate-50 p-3 rounded-2xl border border-slate-200/80">
            <div>
              <label className="text-[11px] font-bold text-red-600 block mb-1">Stop Loss (-1.8%)</label>
              <input
                type="number"
                step="0.05"
                value={stopLoss}
                onChange={(e) => setStopLoss(Number(e.target.value))}
                className="w-full px-2.5 py-1.5 border border-red-200 rounded-lg font-mono text-xs outline-none focus:border-red-500 bg-white"
              />
            </div>
            <div>
              <label className="text-[11px] font-bold text-emerald-600 block mb-1">Target (+4.5%)</label>
              <input
                type="number"
                step="0.05"
                value={target}
                onChange={(e) => setTarget(Number(e.target.value))}
                className="w-full px-2.5 py-1.5 border border-emerald-200 rounded-lg font-mono text-xs outline-none focus:border-emerald-500 bg-white"
              />
            </div>
          </div>

          {/* MARGIN & FEE SUMMARY */}
          <div className="bg-slate-50 p-3.5 rounded-2xl text-xs space-y-1.5 border border-slate-200/70">
            <div className="flex justify-between text-slate-600">
              <span>Required Capital:</span>
              <strong className={`font-mono ${isOverBudget ? 'text-red-600 font-bold' : 'text-slate-900'}`}>
                ₹{totalValue.toLocaleString('en-IN', { minimumFractionDigits: 2 })}
              </strong>
            </div>
            <div className="flex justify-between text-slate-600">
              <span>Estimated Brokerage & Taxes:</span>
              <span className="font-mono">₹{estimatedCharges.toFixed(2)}</span>
            </div>
            <div className="flex justify-between text-slate-600 pt-1 border-t border-slate-200">
              <span>Capital After Order:</span>
              <span className={`font-mono font-bold ${isOverBudget ? 'text-red-600' : 'text-slate-800'}`}>
                ₹{Math.max(0, portfolioLedger.availableCash - totalValue).toLocaleString('en-IN', { minimumFractionDigits: 2 })}
              </span>
            </div>
          </div>

          {/* OVER-BUDGET ALERT */}
          {isOverBudget && (
            <div className="p-3 bg-red-50 rounded-2xl border border-red-200 text-xs text-red-700 flex items-start gap-2">
              <ShieldAlert className="w-4 h-4 shrink-0 text-red-600 mt-0.5" />
              <span>
                <strong>Capital Safeguard Exceeded:</strong> This order exceeds your liquid balance (₹{portfolioLedger.availableCash.toFixed(2)} available). Reduce quantity or exit an existing holding to free capital.
              </span>
            </div>
          )}

          {/* NOTIFICATION FEEDBACK */}
          {statusMessage && (
            <div className={`p-3 rounded-2xl border text-xs flex items-center gap-2 ${
              statusMessage.type === 'success' 
                ? 'bg-emerald-50 border-emerald-200 text-emerald-800' 
                : 'bg-red-50 border-red-200 text-red-800'
            }`}>
              {statusMessage.type === 'success' ? (
                <CheckCircle2 className="w-4 h-4 shrink-0 text-emerald-600" />
              ) : (
                <AlertCircle className="w-4 h-4 shrink-0 text-red-600" />
              )}
              <span>{statusMessage.text}</span>
            </div>
          )}

          {/* EXECUTE BUTTON */}
          <button
            type="button"
            disabled={isSubmitting || isOverBudget || qty <= 0}
            onClick={handleExecute}
            className={`w-full py-3 rounded-2xl font-bold text-sm text-white shadow-lg transition flex items-center justify-center gap-2 ${
              isOverBudget || qty <= 0
                ? 'bg-slate-300 cursor-not-allowed text-slate-500 shadow-none'
                : side === 'BUY'
                ? 'bg-emerald-600 hover:bg-emerald-700 shadow-emerald-600/20 active:scale-98'
                : 'bg-red-600 hover:bg-red-700 shadow-red-600/20 active:scale-98'
            }`}>
            <span>
              {isSubmitting 
                ? 'Transmitting Order...' 
                : isOverBudget 
                ? 'Exceeds Available Cash' 
                : side === 'BUY' 
                ? `Execute Buy Order (₹${totalValue.toLocaleString('en-IN', { minimumFractionDigits: 2 })})`
                : `Execute Short Order (₹${totalValue.toLocaleString('en-IN', { minimumFractionDigits: 2 })})`}
            </span>
          </button>
        </div>
      </div>
    </div>
  );
};
