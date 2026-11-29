// Technical Indicator Engine for TradingView Terminal
export interface IndicatorParam {
  id: string;
  name: string;
  type: 'number' | 'color';
  value: any;
}

export interface IndicatorConfig {
  id: string;
  name: string;
  category: 'trend' | 'momentum' | 'volatility' | 'volume';
  pane: 'overlay' | 'subpane';
  visible: boolean;
  color: string;
  lineWidth: number;
  params: Record<string, any>;
}

export interface IndicatorValue {
  time: string | number;
  value: number;
}

export interface Candle {
  time: string | number;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
}

// 1. Simple Moving Average (SMA)
export function calculateSMA(data: Candle[], period: number): IndicatorValue[] {
  const result: IndicatorValue[] = [];
  if (data.length < period) return result;
  for (let i = period - 1; i < data.length; i++) {
    let sum = 0;
    for (let j = 0; j < period; j++) sum += data[i - j].close;
    result.push({ time: data[i].time, value: sum / period });
  }
  return result;
}

// 2. Exponential Moving Average (EMA)
export function calculateEMA(data: Candle[], period: number): IndicatorValue[] {
  const result: IndicatorValue[] = [];
  if (data.length < period) return result;
  const k = 2 / (period + 1);
  let sum = 0;
  for (let i = 0; i < period; i++) sum += data[i].close;
  let prevEma = sum / period;
  result.push({ time: data[period - 1].time, value: prevEma });

  for (let i = period; i < data.length; i++) {
    prevEma = data[i].close * k + prevEma * (1 - k);
    result.push({ time: data[i].time, value: prevEma });
  }
  return result;
}

// 3. Weighted Moving Average (WMA)
export function calculateWMA(data: Candle[], period: number): IndicatorValue[] {
  const result: IndicatorValue[] = [];
  if (data.length < period) return result;
  const denom = (period * (period + 1)) / 2;
  for (let i = period - 1; i < data.length; i++) {
    let sum = 0;
    for (let j = 0; j < period; j++) {
      sum += data[i - j].close * (period - j);
    }
    result.push({ time: data[i].time, value: sum / denom });
  }
  return result;
}

// 4. Volume Weighted Average Price (VWAP)
export function calculateVWAP(data: Candle[]): IndicatorValue[] {
  const result: IndicatorValue[] = [];
  let cumVol = 0;
  let cumTypVol = 0;
  for (let i = 0; i < data.length; i++) {
    const typical = (data[i].high + data[i].low + data[i].close) / 3;
    const vol = data[i].volume || 1;
    cumVol += vol;
    cumTypVol += typical * vol;
    result.push({ time: data[i].time, value: cumTypVol / cumVol });
  }
  return result;
}

// 5. Bollinger Bands
export function calculateBollingerBands(data: Candle[], period: number = 20, mult: number = 2) {
  const upper: IndicatorValue[] = [];
  const middle: IndicatorValue[] = [];
  const lower: IndicatorValue[] = [];
  if (data.length < period) return { upper, middle, lower };

  for (let i = period - 1; i < data.length; i++) {
    let sum = 0;
    for (let j = 0; j < period; j++) sum += data[i - j].close;
    const avg = sum / period;
    let variance = 0;
    for (let j = 0; j < period; j++) variance += Math.pow(data[i - j].close - avg, 2);
    const stdDev = Math.sqrt(variance / period);

    middle.push({ time: data[i].time, value: avg });
    upper.push({ time: data[i].time, value: avg + mult * stdDev });
    lower.push({ time: data[i].time, value: avg - mult * stdDev });
  }
  return { upper, middle, lower };
}

// 6. Supertrend (period, multiplier)
export function calculateSupertrend(data: Candle[], period: number = 10, multiplier: number = 3) {
  const result: { time: string; value: number; dir: number }[] = [];
  if (data.length < period) return result;

  // Calculate True Range
  const tr: number[] = [data[0].high - data[0].low];
  for (let i = 1; i < data.length; i++) {
    tr.push(Math.max(
      data[i].high - data[i].low,
      Math.abs(data[i].high - data[i - 1].close),
      Math.abs(data[i].low - data[i - 1].close)
    ));
  }

  // ATR calculation
  let atr = tr.slice(0, period).reduce((a, b) => a + b, 0) / period;
  const atrs = [atr];
  for (let i = period; i < data.length; i++) {
    atr = (atr * (period - 1) + tr[i]) / period;
    atrs.push(atr);
  }

  let inUpTrend = true;
  for (let i = period - 1; i < data.length; i++) {
    const currAtr = atrs[i - (period - 1)];
    const hl2 = (data[i].high + data[i].low) / 2;
    const upperBand = hl2 + multiplier * currAtr;
    const lowerBand = hl2 - multiplier * currAtr;

    if (data[i].close > upperBand) inUpTrend = true;
    else if (data[i].close < lowerBand) inUpTrend = false;

    result.push({
      time: data[i].time,
      value: inUpTrend ? lowerBand : upperBand,
      dir: inUpTrend ? 1 : -1
    });
  }
  return result;
}

// 7. Relative Strength Index (RSI)
export function calculateRSI(data: Candle[], period: number = 14): IndicatorValue[] {
  const result: IndicatorValue[] = [];
  if (data.length <= period) return result;

  let avgGain = 0;
  let avgLoss = 0;
  for (let i = 1; i <= period; i++) {
    const diff = data[i].close - data[i - 1].close;
    if (diff > 0) avgGain += diff;
    else avgLoss += Math.abs(diff);
  }
  avgGain /= period;
  avgLoss /= period;

  let rs = avgLoss === 0 ? 100 : avgGain / avgLoss;
  result.push({ time: data[period].time, value: 100 - 100 / (1 + rs) });

  for (let i = period + 1; i < data.length; i++) {
    const diff = data[i].close - data[i - 1].close;
    const gain = diff > 0 ? diff : 0;
    const loss = diff < 0 ? Math.abs(diff) : 0;

    avgGain = (avgGain * (period - 1) + gain) / period;
    avgLoss = (avgLoss * (period - 1) + loss) / period;

    rs = avgLoss === 0 ? 100 : avgGain / avgLoss;
    result.push({ time: data[i].time, value: 100 - 100 / (1 + rs) });
  }
  return result;
}

// 8. Moving Average Convergence Divergence (MACD)
export function calculateMACD(data: Candle[], fast: number = 12, slow: number = 26, signalPeriod: number = 9) {
  const fastEma = calculateEMA(data, fast);
  const slowEma = calculateEMA(data, slow);

  const macdLine: IndicatorValue[] = [];
  const slowMap = new Map(slowEma.map(s => [s.time, s.value]));

  for (const f of fastEma) {
    if (slowMap.has(f.time)) {
      macdLine.push({ time: f.time, value: f.value - slowMap.get(f.time)! });
    }
  }

  // Signal Line (EMA of MACD line)
  const signalLine: IndicatorValue[] = [];
  const histogram: IndicatorValue[] = [];
  if (macdLine.length >= signalPeriod) {
    const k = 2 / (signalPeriod + 1);
    let sum = 0;
    for (let i = 0; i < signalPeriod; i++) sum += macdLine[i].value;
    let prevSig = sum / signalPeriod;
    signalLine.push({ time: macdLine[signalPeriod - 1].time, value: prevSig });
    histogram.push({ time: macdLine[signalPeriod - 1].time, value: macdLine[signalPeriod - 1].value - prevSig });

    for (let i = signalPeriod; i < macdLine.length; i++) {
      prevSig = macdLine[i].value * k + prevSig * (1 - k);
      signalLine.push({ time: macdLine[i].time, value: prevSig });
      histogram.push({ time: macdLine[i].time, value: macdLine[i].value - prevSig });
    }
  }

  return { macdLine, signalLine, histogram };
}

// 9. Average True Range (ATR)
export function calculateATR(data: Candle[], period: number = 14): IndicatorValue[] {
  const result: IndicatorValue[] = [];
  if (data.length < period) return result;

  const tr: number[] = [data[0].high - data[0].low];
  for (let i = 1; i < data.length; i++) {
    tr.push(Math.max(
      data[i].high - data[i].low,
      Math.abs(data[i].high - data[i - 1].close),
      Math.abs(data[i].low - data[i - 1].close)
    ));
  }

  let atr = tr.slice(0, period).reduce((a, b) => a + b, 0) / period;
  result.push({ time: data[period - 1].time, value: atr });

  for (let i = period; i < data.length; i++) {
    atr = (atr * (period - 1) + tr[i]) / period;
    result.push({ time: data[i].time, value: atr });
  }
  return result;
}

// 10. On-Balance Volume (OBV)
export function calculateOBV(data: Candle[]): IndicatorValue[] {
  const result: IndicatorValue[] = [];
  if (data.length === 0) return result;
  let obv = 0;
  result.push({ time: data[0].time, value: obv });

  for (let i = 1; i < data.length; i++) {
    if (data[i].close > data[i - 1].close) obv += data[i].volume || 0;
    else if (data[i].close < data[i - 1].close) obv -= data[i].volume || 0;
    result.push({ time: data[i].time, value: obv });
  }
  return result;
}

// Default Library of Configurable Indicators
export const DEFAULT_INDICATOR_LIBRARY: IndicatorConfig[] = [
  { id: 'sma_20', name: 'SMA 20', category: 'trend', pane: 'overlay', visible: true, color: '#F59E0B', lineWidth: 2, params: { period: 20 } },
  { id: 'sma_50', name: 'SMA 50', category: 'trend', pane: 'overlay', visible: true, color: '#3B82F6', lineWidth: 2, params: { period: 50 } },
  { id: 'sma_200', name: 'SMA 200', category: 'trend', pane: 'overlay', visible: false, color: '#EC4899', lineWidth: 2, params: { period: 200 } },
  { id: 'ema_9', name: 'EMA 9', category: 'trend', pane: 'overlay', visible: true, color: '#14B8A6', lineWidth: 1, params: { period: 9 } },
  { id: 'ema_21', name: 'EMA 21', category: 'trend', pane: 'overlay', visible: true, color: '#A855F7', lineWidth: 1, params: { period: 21 } },
  { id: 'vwap', name: 'VWAP', category: 'trend', pane: 'overlay', visible: true, color: '#EAB308', lineWidth: 2, params: {} },
  { id: 'bollinger', name: 'Bollinger Bands (20, 2)', category: 'volatility', pane: 'overlay', visible: true, color: '#60A5FA', lineWidth: 1, params: { period: 20, mult: 2 } },
  { id: 'supertrend', name: 'Supertrend (10, 3)', category: 'trend', pane: 'overlay', visible: false, color: '#10B981', lineWidth: 2, params: { period: 10, multiplier: 3 } },
  { id: 'rsi', name: 'RSI (14)', category: 'momentum', pane: 'subpane', visible: true, color: '#818CF8', lineWidth: 2, params: { period: 14 } },
  { id: 'macd', name: 'MACD (12, 26, 9)', category: 'momentum', pane: 'subpane', visible: true, color: '#38BDF8', lineWidth: 2, params: { fast: 12, slow: 26, signal: 9 } },
  { id: 'atr', name: 'ATR (14)', category: 'volatility', pane: 'subpane', visible: false, color: '#F97316', lineWidth: 1, params: { period: 14 } },
  { id: 'obv', name: 'OBV', category: 'volume', pane: 'subpane', visible: false, color: '#06B6D4', lineWidth: 1, params: {} },
];
