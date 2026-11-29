import type { MarketIndex, TradeSetup, PortfolioHolding, Level2OrderBook, GannAngleLevel, RiskMetrics } from '../types/market';

export const mockIndices: MarketIndex[] = [
  { symbol: 'NIFTY50', name: 'NIFTY 50', price: 25105.10, change: -194.25, changePercent: -0.77, isPositive: false },
  { symbol: 'BANKNIFTY', name: 'BANK NIFTY', price: 60977.10, change: -541.20, changePercent: -0.88, isPositive: false },
  { symbol: 'NIFTYIT', name: 'NIFTY IT', price: 31913.95, change: -251.05, changePercent: -0.78, isPositive: false },
  { symbol: 'NIFTYAUTO', name: 'NIFTY AUTO', price: 27932.85, change: -299.15, changePercent: -1.06, isPositive: false },
  { symbol: 'NIFTYPHARMA', name: 'NIFTY PHARMA', price: 28512.85, change: -163.60, changePercent: -0.57, isPositive: false },
  { symbol: 'NIFTYMETAL', name: 'NIFTY METAL', price: 12620.50, change: -152.00, changePercent: -1.19, isPositive: false },
  { symbol: 'INDIAVIX', name: 'INDIA VIX', price: 15.83, change: -0.79, changePercent: -4.75, isPositive: false },
];

export const mockHeroTrade: TradeSetup = {
  id: 'setup-1',
  symbol: 'RELIANCE',
  name: 'Reliance Industries Ltd',
  cmp: 1339.70,
  target: 1386.13,
  stopLoss: 1327.50,
  riskReward: '1 : 3.47',
  convictionScore: 94,
  signalPattern: 'Sq9 S/R Support + High Volatility Breakout',
  sector: 'Oil & Gas / Conglomerate',
  timeframe: 'Swing (5-15 Days)',
  action: 'BUY',
  aiThesis: 'Reliance has formed strong Gann Sq9 support at ₹1,300.19–₹1,327.50. Natal Jupiter conjunction Saturn aligns with cycle expansion into target ₹1,386.13.'
};

export const mockOpportunities: TradeSetup[] = [
  mockHeroTrade,
  {
    id: 'setup-2',
    symbol: 'CHOLAFIN',
    name: 'Cholamandalam Inv & Fin',
    cmp: 1850.00,
    target: 1942.60,
    stopLoss: 1790.08,
    riskReward: '1 : 2.10',
    convictionScore: 89,
    signalPattern: 'Gann Sq9 Harmonic Support',
    sector: 'Financial Services',
    timeframe: 'Swing',
    action: 'BUY',
    aiThesis: 'Dominant CWT Wavelet cycle resonance and planetary confluence window active with gate confirmed.'
  },
  {
    id: 'setup-3',
    symbol: 'HEROMOTOCO',
    name: 'Hero MotoCorp Ltd',
    cmp: 5385.00,
    target: 5653.46,
    stopLoss: 5229.91,
    riskReward: '1 : 2.10',
    convictionScore: 89,
    signalPattern: 'Confirmed Trigger S/R Reversal',
    sector: 'Automobile',
    timeframe: 'Swing',
    action: 'BUY',
    aiThesis: 'Gann Sq9 harmonic support at ₹5,341.92 with expanding volume and gate trigger confirmation.'
  },
  {
    id: 'setup-4',
    symbol: 'CEMPRO',
    name: 'Cemindia Projects Ltd',
    cmp: 1314.80,
    target: 1382.16,
    stopLoss: 1269.38,
    riskReward: '1 : 2.09',
    convictionScore: 89,
    signalPattern: 'Harmonic Cycle Support',
    sector: 'Construction',
    timeframe: 'Swing',
    action: 'BUY',
    aiThesis: 'Gann Sq9 harmonic support at ₹1,296.73–₹1,314.80 with CWT Wavelet turning point edge.'
  }
];

export const mockHoldings: PortfolioHolding[] = [
  {
    symbol: 'APOLLOHOSP',
    companyName: 'Apollo Hospitals Enterprise Ltd',
    qty: 1,
    avgPrice: 8604.00,
    cmp: 8526.00,
    investedValue: 8604.00,
    currentValue: 8526.00,
    unrealizedPnL: -78.00,
    unrealizedPnLPercent: -0.91,
    stopLoss: 8356.21,
    slDistancePercent: 1.99,
    isBreached: false,
    sector: 'Healthcare',
    marketCapTier: 'Large Cap'
  },
  {
    symbol: 'AFFLE',
    companyName: 'Affle 3i Ltd',
    qty: 9,
    avgPrice: 1591.00,
    cmp: 1608.20,
    investedValue: 14319.00,
    currentValue: 14473.80,
    unrealizedPnL: 154.80,
    unrealizedPnLPercent: 1.08,
    stopLoss: 1538.03,
    slDistancePercent: 4.36,
    isBreached: false,
    sector: 'Information Technology',
    marketCapTier: 'Mid Cap'
  },
  {
    symbol: 'CEMPRO',
    companyName: 'Cemindia Projects Ltd',
    qty: 11,
    avgPrice: 1325.60,
    cmp: 1314.80,
    investedValue: 14581.60,
    currentValue: 14462.80,
    unrealizedPnL: -118.80,
    unrealizedPnLPercent: -0.81,
    stopLoss: 1279.89,
    slDistancePercent: 2.65,
    isBreached: false,
    sector: 'Construction',
    marketCapTier: 'Mid Cap'
  },
  {
    symbol: 'VTL',
    companyName: 'Vardhman Textiles Ltd',
    qty: 28,
    avgPrice: 520.00,
    cmp: 528.60,
    investedValue: 14560.00,
    currentValue: 14800.80,
    unrealizedPnL: 240.80,
    unrealizedPnLPercent: 1.65,
    stopLoss: 497.84,
    slDistancePercent: 5.82,
    isBreached: false,
    sector: 'Textiles',
    marketCapTier: 'Small Cap'
  },
  {
    symbol: 'KAJARIACER',
    companyName: 'Kajaria Ceramics Ltd',
    qty: 12,
    avgPrice: 1187.50,
    cmp: 1201.90,
    investedValue: 14250.00,
    currentValue: 14422.80,
    unrealizedPnL: 172.80,
    unrealizedPnLPercent: 1.21,
    stopLoss: 1145.63,
    slDistancePercent: 4.68,
    isBreached: false,
    sector: 'Consumer Durables',
    marketCapTier: 'Mid Cap'
  },
  {
    symbol: 'TECHM',
    companyName: 'Tech Mahindra Ltd',
    qty: 8,
    avgPrice: 1815.90,
    cmp: 1764.00,
    investedValue: 14527.20,
    currentValue: 14112.00,
    unrealizedPnL: -415.20,
    unrealizedPnLPercent: -2.86,
    stopLoss: 1756.89,
    slDistancePercent: 0.40,
    isBreached: false,
    sector: 'IT',
    marketCapTier: 'Large Cap'
  },
  {
    symbol: 'BRIGADE',
    companyName: 'Brigade Enterprises Ltd',
    qty: 27,
    avgPrice: 552.40,
    cmp: 549.15,
    investedValue: 14914.80,
    currentValue: 14827.05,
    unrealizedPnL: -87.75,
    unrealizedPnLPercent: -0.59,
    stopLoss: 529.22,
    slDistancePercent: 3.63,
    isBreached: false,
    sector: 'Realty',
    marketCapTier: 'Mid Cap'
  }
];

export const mockLevel2Depth: Level2OrderBook = {
  symbol: 'HDFCBANK',
  totalBuyQty: 4850,
  totalSellQty: 2320,
  buyerRatio: 67.6,
  sellerRatio: 32.4,
  levels: [
    { bidOrders: 14, bidQty: 850, bidPrice: 1745.20, offerPrice: 1745.40, offerQty: 600, offerOrders: 8 },
    { bidOrders: 22, bidQty: 1200, bidPrice: 1745.10, offerPrice: 1745.50, offerQty: 900, offerOrders: 11 },
    { bidOrders: 31, bidQty: 1400, bidPrice: 1745.00, offerPrice: 1745.60, offerQty: 420, offerOrders: 5 },
    { bidOrders: 18, bidQty: 900, bidPrice: 1744.90, offerPrice: 1745.80, offerQty: 250, offerOrders: 4 },
    { bidOrders: 10, bidQty: 500, bidPrice: 1744.80, offerPrice: 1746.00, offerQty: 150, offerOrders: 2 }
  ]
};

export const mockGannLevels: GannAngleLevel[] = [
  { degree: 0, price: 2700.00, label: 'Pivot Base', type: 'pivot' },
  { degree: 45, price: 2720.50, label: 'Minor Support', type: 'diagonal' },
  { degree: 90, price: 2745.00, label: 'Cardinal Axis 1', type: 'cardinal' },
  { degree: 135, price: 2772.00, label: 'Harmonic Angle', type: 'diagonal' },
  { degree: 180, price: 2810.00, label: 'Major Reversal Axis', type: 'cardinal' },
  { degree: 225, price: 2835.00, label: 'Target Expansion', type: 'diagonal' },
  { degree: 270, price: 2860.00, label: 'Full Quadrant Target', type: 'cardinal' },
];

export const mockRiskMetrics: RiskMetrics = {
  var99: 14500,
  var99Percent: 1.16,
  cvar: 18200,
  portfolioBeta: 0.92,
  marginUtilizedPercent: 15.8,
  availableMargin: 842500,
  totalCapital: 1000000,
  maxDrawdownPercent: 3.4
};
