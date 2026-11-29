// Core Financial Types for Vprofitables 2.0 Workstation

export interface MarketIndex {
  symbol: string;
  name: string;
  price: number;
  change: number;
  changePercent: number;
  isPositive: boolean;
}

export interface TradeSetup {
  id: string;
  symbol: string;
  name: string;
  cmp: number;
  target: number;
  stopLoss: number;
  riskReward: string;
  convictionScore: number;
  signalPattern: string;
  sector: string;
  timeframe: string;
  action: 'BUY' | 'SELL';
  aiThesis: string;
}

export interface PortfolioHolding {
  symbol: string;
  companyName: string;
  qty: number;
  avgPrice: number;
  cmp: number;
  investedValue: number;
  currentValue: number;
  unrealizedPnL: number;
  unrealizedPnLPercent: number;
  stopLoss: number;
  slDistancePercent: number;
  isBreached: boolean;
  sector: string;
  marketCapTier: 'Large Cap' | 'Mid Cap' | 'Small Cap';
}

export interface MarketDepthLevel {
  bidOrders: number;
  bidQty: number;
  bidPrice: number;
  offerPrice: number;
  offerQty: number;
  offerOrders: number;
}

export interface Level2OrderBook {
  symbol: string;
  totalBuyQty: number;
  totalSellQty: number;
  buyerRatio: number;
  sellerRatio: number;
  levels: MarketDepthLevel[];
}

export interface GannAngleLevel {
  degree: number;
  price: number;
  label: string;
  type: 'cardinal' | 'diagonal' | 'pivot';
}

export interface RiskMetrics {
  var99: number;
  var99Percent: number;
  cvar: number;
  portfolioBeta: number;
  marginUtilizedPercent: number;
  availableMargin: number;
  totalCapital: number;
  maxDrawdownPercent: number;
}
