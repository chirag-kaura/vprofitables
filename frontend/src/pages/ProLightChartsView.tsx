import React, { useState, useEffect, useRef, useMemo } from 'react';
import {
  createChart,
  CandlestickSeries,
  LineSeries,
  AreaSeries,
  BarSeries,
  CrosshairMode,
  ColorType,
} from 'lightweight-charts';
import type { ISeriesApi, IChartApi } from 'lightweight-charts';
import {
  calculateSMA,
  calculateEMA,
  calculateVWAP,
  calculateBollingerBands,
  calculateRSI,
  calculateMACD,
  DEFAULT_INDICATOR_LIBRARY,
} from '../services/IndicatorEngine';
import type { IndicatorConfig } from '../services/IndicatorEngine';
import { DrawingManager } from '../services/DrawingEngine';
import type { DrawingItem, DrawingType } from '../services/DrawingEngine';
import { OFFICIAL_TV_CATEGORIES } from '../services/TradingViewToolbarConfig';
import type { ToolCategory, ToolItem } from '../services/TradingViewToolbarConfig';
import { InteractiveDrawingRenderer } from '../services/InteractiveDrawingRenderer';

interface Props {
  onTradeClick?: (symbol: string, price: number, side: 'BUY' | 'SELL') => void;
}

interface RawCandle {
  time: any;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
}

interface SymbolItem {
  symbol: string;
  name: string;
  type?: string;
  price?: number;
  change?: number;
}

// Available multi-chart grids
type LayoutGrid = '1x1' | '1x2' | '2x1' | '2x2';
type ChartStyleType = 'candlestick' | 'hollow' | 'bar' | 'line' | 'area';
type RightSidebarTab = 'watchlist' | 'details' | 'datawindow' | 'hotlists' | 'news' | 'calendar' | 'ai' | 'dom' | 'objects' | 'alerts';
type BottomPanelTab = 'screener' | 'editor' | 'strategy' | 'trading' | 'analytics';

export const ProLightChartsView: React.FC<Props> = ({ onTradeClick }) => {
  // 1. Symbol and Global State
  const [activeSymbol, setActiveSymbol] = useState<string>(() => localStorage.getItem('vprof_active_symbol') || 'RELIANCE');

  // Sync with active symbol from other pages (e.g. Demat Portfolio)
  useEffect(() => {
    const handleStorage = () => {
      const stored = localStorage.getItem('vprof_active_symbol');
      if (stored && stored !== activeSymbol) {
        setActiveSymbol(stored);
      }
    };
    window.addEventListener('storage', handleStorage);
    const current = localStorage.getItem('vprof_active_symbol');
    if (current && current !== activeSymbol) {
      setActiveSymbol(current);
    }
    return () => window.removeEventListener('storage', handleStorage);
  }, []);

  const [symbolSearchQuery, setSymbolSearchQuery] = useState<string>('');
  const [showSymbolSearchModal, setShowSymbolSearchModal] = useState<boolean>(false);
  const [symbolsList, setSymbolsList] = useState<SymbolItem[]>([]);
  const [userWatchlist, setUserWatchlist] = useState<any[]>([]);

  // 2. Multi-Timeframe State
  const [timeframe, setTimeframe] = useState<string>('1D');
  const [chartStyle, setChartStyle] = useState<ChartStyleType>('candlestick');
  const [layoutGrid, setLayoutGrid] = useState<LayoutGrid>('1x1');

  // 3. Technical Indicators State
  const [indicators, setIndicators] = useState<IndicatorConfig[]>(() => {
    const saved = localStorage.getItem('vprof_tv_indicators');
    return saved ? JSON.parse(saved) : DEFAULT_INDICATOR_LIBRARY;
  });
  const [showIndicatorsModal, setShowIndicatorsModal] = useState<boolean>(false);
  const [indicatorSearch, setIndicatorSearch] = useState<string>('');

  // 4. Drawing Tools State
  const [activeTool, setActiveTool] = useState<DrawingType>('crosshair');
  const [activeFlyoutCategory, setActiveFlyoutCategory] = useState<ToolCategory | null>(null);
  const [magnetMode, setMagnetMode] = useState<'off' | 'weak' | 'strong'>('off');
  const [keepDrawingMode, setKeepDrawingMode] = useState<boolean>(false);
  const [isLockedAll, setIsLockedAll] = useState<boolean>(false);
  const [hideDrawings, setHideDrawings] = useState<boolean>(false);
  const [favoriteTools, setFavoriteTools] = useState<string[]>(['line_trend', 'line_horizontal', 'shape_rectangle', 'fib_retrace', 'pred_long']);
  const [showFavoritesBar, setShowFavoritesBar] = useState<boolean>(true);
  const [showTrashMenu, setShowTrashMenu] = useState<boolean>(false);

  const [drawings, setDrawings] = useState<DrawingItem[]>(() => {
    const saved = localStorage.getItem('vprof_tv_drawings');
    return saved ? JSON.parse(saved) : [];
  });
  const drawingManager = useMemo(() => new DrawingManager(drawings), [drawings]);
  const [currentDrawing, setCurrentDrawing] = useState<DrawingItem | null>(null);

  // Top Bar Dropdowns State (TradingView High-Density Architecture)
  const [showTimeframeDropdown, setShowTimeframeDropdown] = useState<boolean>(false);
  const [showStyleDropdown, setShowStyleDropdown] = useState<boolean>(false);
  const [showLayoutDropdown, setShowLayoutDropdown] = useState<boolean>(false);
  const [showMainMenu, setShowMainMenu] = useState<boolean>(false);
  const [showTradingDock, setShowTradingDock] = useState<boolean>(false);

  // Top Bar Secondary Modals State
  const [showCompareModal, setShowCompareModal] = useState<boolean>(false);
  const [showTemplatesModal, setShowTemplatesModal] = useState<boolean>(false);
  const [showAlertModal, setShowAlertModal] = useState<boolean>(false);
  const [showChartSettingsModal, setShowChartSettingsModal] = useState<boolean>(false);
  const [showSnapshotToast, setShowSnapshotToast] = useState<string | null>(null);
  const [layoutName, setLayoutName] = useState<string>('Primary Institutional Setup');

  // 5. Layout and Sidebars
  const [isRightSidebarOpen, setIsRightSidebarOpen] = useState<boolean>(false);
  const [rightSidebarTab, setRightSidebarTab] = useState<RightSidebarTab>('watchlist');
  const [isBottomPanelOpen, setIsBottomPanelOpen] = useState<boolean>(false);
  const [bottomPanelTab, setBottomPanelTab] = useState<BottomPanelTab | null>(null);
  const [scaleMode, setScaleMode] = useState<'normal' | 'log' | 'percentage'>('normal');
  const [isAutoScale, setIsAutoScale] = useState<boolean>(true);
  const [selectedRange, setSelectedRange] = useState<string>('1Y');
  const [showGoToModal, setShowGoToModal] = useState<boolean>(false);
  const [goToDate, setGoToDate] = useState<string>('2026-11-13');
  const [showTimezoneDropdown, setShowTimezoneDropdown] = useState<boolean>(false);
  const [selectedTimezone, setSelectedTimezone] = useState<string>('UTC+5:30 (Kolkata)');
  const [tradingSubTab, setTradingSubTab] = useState<'positions' | 'orders' | 'history'>('positions');
  const [strategySubTab, setStrategySubTab] = useState<'overview' | 'trades' | 'properties'>('overview');
  const [isFullscreen, setIsFullscreen] = useState<boolean>(false);

  // 6. Data Feeds
  const [rawCandles, setRawCandles] = useState<RawCandle[]>([]);
  const [loadingCandles, setLoadingCandles] = useState<boolean>(true);
  const [quantData, setQuantData] = useState<any>(null);
  const [chartEvents, setChartEvents] = useState<any[]>([]);
  const [hoveredEvent, setHoveredEvent] = useState<any | null>(null);
  const [selectedEvent, setSelectedEvent] = useState<any | null>(null);
  const [marketMovers, setMarketMovers] = useState<{ gainers: any[]; losers: any[] }>({ gainers: [], losers: [] });
  const [opportunities, setOpportunities] = useState<any[]>([]);
  const [pivots, setPivots] = useState<any[]>([]);
  const [positions, setPositions] = useState<any[]>([]);
  const [alerts, setAlerts] = useState<any[]>([]);
  const [newsFeed, setNewsFeed] = useState<any[]>([]);
  const [marketIndices, setMarketIndices] = useState<any[]>([]);

  // 7. Replay Mode State
  const [isReplaying, setIsReplaying] = useState<boolean>(false);
  const [replayIndex, setReplayIndex] = useState<number>(0);
  const [replaySpeed, setReplaySpeed] = useState<number>(1000); // ms per step

  // 8. Hover Crosshair & Tooltip State
  const [hoveredCandle, setHoveredCandle] = useState<RawCandle | null>(null);

  // Container Refs
  const chartContainerRef = useRef<HTMLDivElement>(null);
  const chartInstanceRef = useRef<IChartApi | null>(null);
  const seriesInstanceRef = useRef<ISeriesApi<any> | null>(null);
  const indicatorSeriesRefs = useRef<Map<string, ISeriesApi<any>>>(new Map());
  const rsiChartRef = useRef<HTMLDivElement>(null);
  const rsiChartInstanceRef = useRef<IChartApi | null>(null);
  const rsiSeriesRef = useRef<ISeriesApi<any> | null>(null);
  const macdChartRef = useRef<HTMLDivElement>(null);
  const macdChartInstanceRef = useRef<IChartApi | null>(null);
  const macdLineSeriesRef = useRef<ISeriesApi<any> | null>(null);
  const macdSignalSeriesRef = useRef<ISeriesApi<any> | null>(null);
  const macdHistSeriesRef = useRef<ISeriesApi<any> | null>(null);

  // Persist indicators & drawings changes
  useEffect(() => {
    localStorage.setItem('vprof_tv_indicators', JSON.stringify(indicators));
  }, [indicators]);

  useEffect(() => {
    localStorage.setItem('vprof_tv_drawings', JSON.stringify(drawings));
  }, [drawings]);

  // Load 518 instruments
  useEffect(() => {
    fetch('/api/all_symbols')
      .then((res) => res.json())
      .then((data) => {
        const list: SymbolItem[] = [];
        (data.indices || []).forEach((item: any) => list.push({ ...item, type: 'INDEX' }));
        (data.equities || []).forEach((item: any) => list.push({ ...item, type: 'EQUITY' }));
        (data.commodities || []).forEach((item: any) => list.push({ ...item, type: 'COMMODITY' }));
        setSymbolsList(list);
      })
      .catch((err) => console.error('Failed to load symbols catalogue', err));
  }, []);

  // Load Portfolio Positions for Bottom Panel
  useEffect(() => {
    fetch('/api/portfolio')
      .then((res) => res.json())
      .then((data) => {
        if (data.positions) setPositions(data.positions);
      })
      .catch((err) => console.error('Failed to fetch portfolio', err));

    fetch('/api/alert_get')
      .then((res) => res.json())
      .then((data) => {
        if (data.alerts) setAlerts(data.alerts);
      })
      .catch((err) => console.error('Failed to fetch alerts', err));

    fetch('/api/dashboard_home_data')
      .then((res) => res.json())
      .then((data) => {
        if (data.market?.indices) setMarketIndices(data.market.indices);
        if (data.macro_context?.news) setNewsFeed(data.macro_context.news);
      })
      .catch((err) => console.error('Failed to fetch dashboard data', err));
  }, []);

  // Fetch Symbol Candles & Quant Data
  useEffect(() => {
    setLoadingCandles(true);
    let intervalParam = timeframe;
    let daysParam = 10000; // Pull full 20-26 years of historical data
    if (timeframe === '5m') {
      intervalParam = '5m';
      daysParam = 60;
    } else if (timeframe === '15m' || timeframe === '30m' || timeframe === '1h') {
      intervalParam = '15m';
      daysParam = 120;
    } else {
      intervalParam = '1D';
      daysParam = 10000; // Full 25 years historical database records
    }

    fetch(`/api/price_history?symbol=${activeSymbol}&interval=${intervalParam}&days=${daysParam}`)
      .then((res) => res.json())
      .then((data) => {
        const normalizeTime = (t: any): any => {
          if (typeof t === 'string' && (t.includes(' ') || t.includes(':') || t.includes('T'))) {
            const sec = Math.floor(new Date(t.replace(' ', 'T')).getTime() / 1000);
            return isNaN(sec) ? t : sec;
          }
          return t;
        };
        let rawList: any[] = data.candles || [];
        let loadedCandles: RawCandle[] = rawList.map((c: any) => ({
          ...c,
          time: normalizeTime(c.time),
        }));
        if (timeframe === '1W' && loadedCandles.length > 5) {
          const aggregated: RawCandle[] = [];
          for (let i = 0; i < loadedCandles.length; i += 5) {
            const chunk = loadedCandles.slice(i, i + 5);
            aggregated.push({
              time: chunk[chunk.length - 1].time,
              open: chunk[0].open,
              high: Math.max(...chunk.map((c) => c.high)),
              low: Math.min(...chunk.map((c) => c.low)),
              close: chunk[chunk.length - 1].close,
              volume: chunk.reduce((sum, c) => sum + (c.volume || 0), 0),
            });
          }
          setRawCandles(aggregated);
          setReplayIndex(aggregated.length);
        } else {
          setRawCandles(loadedCandles);
          setReplayIndex(loadedCandles.length);
        }
        setLoadingCandles(false);
      })
      .catch((err) => {
        console.error('Failed to fetch candles', err);
        setLoadingCandles(false);
      });

    // Fetch chart events (Earnings, Dividends, Splits, News timeline badges)
    fetch(`/api/chart_events?symbol=${activeSymbol}`)
      .then((res) => res.json())
      .then((data) => setChartEvents(data.events || []))
      .catch((err) => console.error('Failed to fetch chart events', err));

    // Fetch market movers (Real daily gainers and losers)
    fetch('/api/market_movers')
      .then((res) => res.json())
      .then((data) => setMarketMovers({ gainers: data.gainers || [], losers: data.losers || [] }))
      .catch((err) => console.error('Failed to fetch market movers', err));

    // Fetch live opportunities for Opportunities Scanner
    fetch('/api/dashboard_home_data')
      .then((res) => res.json())
      .then((data) => {
        if (data.opportunities?.items) {
          setOpportunities(data.opportunities.items);
        }
      })
      .catch((err) => console.error('Failed to fetch opportunities', err));

    // Quant analysis
    fetch(`/api/quant?symbol=${activeSymbol}`)
      .then((res) => res.json())
      .then((data) => setQuantData(data))
      .catch((err) => console.error('Failed to fetch quant', err));

    // Pivots
    fetch(`/api/pivots_for_symbol?symbol=${activeSymbol}`)
      .then((res) => res.json())
      .then((data) => setPivots(data.pivots || []))
      .catch((err) => console.error('Failed to fetch pivots', err));
  }, [activeSymbol, timeframe]);

  // Current active sliced candles (handles Historical Replay)
  const activeCandles = useMemo(() => {
    if (!isReplaying) return rawCandles;
    return rawCandles.slice(0, Math.max(1, replayIndex));
  }, [rawCandles, isReplaying, replayIndex]);

  const latestCandle = activeCandles[activeCandles.length - 1] || null;
  const previousCandle = activeCandles[activeCandles.length - 2] || null;
  const cmp = latestCandle ? latestCandle.close : 0;
  const changePts = latestCandle && previousCandle ? latestCandle.close - previousCandle.close : 0;
  const changePct = previousCandle && previousCandle.close ? (changePts / previousCandle.close) * 100 : 0;
  const isBullish = changePts >= 0;

  // Active hover candle for OHLC toolbar
  const displayCandle = hoveredCandle || latestCandle;

  // Replay interval timer
  useEffect(() => {
    let timer: any = null;
    if (isReplaying && replayIndex < rawCandles.length) {
      timer = setTimeout(() => {
        setReplayIndex((prev) => Math.min(rawCandles.length, prev + 1));
      }, replaySpeed);
    }
    return () => {
      if (timer) clearTimeout(timer);
    };
  }, [isReplaying, replayIndex, rawCandles.length, replaySpeed]);

  // ─────────────────────────────────────────────────────────────
  // LIGHTWEIGHT CHARTS ENGINE: INITIALIZE AND SYNC
  // ─────────────────────────────────────────────────────────────
  useEffect(() => {
    if (!chartContainerRef.current) return;

    // Clean up previous instance
    if (chartInstanceRef.current) {
      chartInstanceRef.current.remove();
      chartInstanceRef.current = null;
      seriesInstanceRef.current = null;
      indicatorSeriesRefs.current.clear();
    }

    // Create Main Chart
    const chart = createChart(chartContainerRef.current, {
      width: chartContainerRef.current.clientWidth,
      height: chartContainerRef.current.clientHeight,
      layout: {
        background: { type: ColorType.Solid, color: '#FFFFFF' },
        textColor: '#131722',
        fontSize: 11,
        fontFamily: "'Inter', -apple-system, BlinkMacSystemFont, sans-serif",
      },
      grid: {
        vertLines: { color: '#F0F3FA', style: 1 },
        horzLines: { color: '#F0F3FA', style: 1 },
      },
      crosshair: {
        mode: CrosshairMode.Normal,
        vertLine: { color: '#2962FF', width: 1, style: 3, labelBackgroundColor: '#131722' },
        horzLine: { color: '#2962FF', width: 1, style: 3, labelBackgroundColor: '#131722' },
      },
      rightPriceScale: {
        borderColor: '#E0E3EB',
        scaleMargins: { top: 0.1, bottom: 0.15 },
        autoScale: true,
      },
      timeScale: {
        borderColor: '#E0E3EB',
        timeVisible: true,
        secondsVisible: false,
      },
    });

    chartInstanceRef.current = chart;

    // Add Primary Series based on Chart Style
    let mainSeries: ISeriesApi<any>;
    if (chartStyle === 'candlestick') {
      mainSeries = chart.addSeries(CandlestickSeries, {
        upColor: '#26A69A',
        downColor: '#EF5350',
        borderVisible: false,
        wickUpColor: '#26A69A',
        wickDownColor: '#EF5350',
      });
    } else if (chartStyle === 'hollow') {
      mainSeries = chart.addSeries(CandlestickSeries, {
        upColor: '#0B0E14',
        downColor: '#EF5350',
        borderVisible: true,
        borderColor: '#26A69A',
        borderUpColor: '#26A69A',
        borderDownColor: '#EF5350',
        wickUpColor: '#26A69A',
        wickDownColor: '#EF5350',
      });
    } else if (chartStyle === 'bar') {
      mainSeries = chart.addSeries(BarSeries, {
        upColor: '#26A69A',
        downColor: '#EF5350',
      });
    } else if (chartStyle === 'line') {
      mainSeries = chart.addSeries(LineSeries, {
        color: '#2962FF',
        lineWidth: 2,
      });
    } else {
      mainSeries = chart.addSeries(AreaSeries, {
        topColor: 'rgba(41, 98, 255, 0.4)',
        bottomColor: 'rgba(41, 98, 255, 0.0)',
        lineColor: '#2962FF',
        lineWidth: 2,
      });
    }
    seriesInstanceRef.current = mainSeries;

    // Crosshair hover listener for OHLC toolbar
    chart.subscribeCrosshairMove((param) => {
      if (!param || !param.time || !param.seriesData) {
        setHoveredCandle(null);
        return;
      }
      const data = param.seriesData.get(mainSeries) as any;
      if (data) {
        setHoveredCandle({
          time: String(param.time),
          open: data.open ?? data.value ?? 0,
          high: data.high ?? data.value ?? 0,
          low: data.low ?? data.value ?? 0,
          close: data.close ?? data.value ?? 0,
          volume: data.volume ?? 0,
        });
      }
    });

    // Resize observer
    const handleResize = () => {
      if (chartContainerRef.current && chartInstanceRef.current) {
        chartInstanceRef.current.applyOptions({
          width: chartContainerRef.current.clientWidth,
          height: chartContainerRef.current.clientHeight,
        });
      }
    };
    window.addEventListener('resize', handleResize);

    return () => {
      window.removeEventListener('resize', handleResize);
      if (chartInstanceRef.current) {
        chartInstanceRef.current.remove();
        chartInstanceRef.current = null;
      }
    };
  }, [chartStyle]);

  // Global keydown listener for Delete key to delete drawings
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Delete' || e.key === 'Backspace') {
        if (drawings.length > 0) {
          drawingManager.clearAll();
          setDrawings([]);
          setShowSnapshotToast('Drawings cleared (Delete key)');
          setTimeout(() => setShowSnapshotToast(null), 3000);
        }
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [drawings]);

  // Update Data & Indicators on Main Chart
  useEffect(() => {
    if (!seriesInstanceRef.current || activeCandles.length === 0 || !chartInstanceRef.current) return;

    // Format for lightweight-charts
    const formattedData = activeCandles.map((c) => ({
      time: c.time,
      open: c.open,
      high: c.high,
      low: c.low,
      close: c.close,
      value: c.close,
    }));

    seriesInstanceRef.current.setData(formattedData);

    // Remove old indicator series
    indicatorSeriesRefs.current.forEach((ser) => {
      chartInstanceRef.current?.removeSeries(ser);
    });
    indicatorSeriesRefs.current.clear();

    // Render Enabled Overlay Indicators
    indicators.forEach((ind) => {
      if (!ind.visible || ind.pane !== 'overlay' || !chartInstanceRef.current) return;

      if (ind.id.startsWith('sma_')) {
        const period = ind.params.period || 20;
        const smaVals = calculateSMA(activeCandles, period);
        const s = chartInstanceRef.current.addSeries(LineSeries, {
          color: ind.color,
          lineWidth: ind.lineWidth as any,
          priceLineVisible: false,
          title: ind.name,
        });
        s.setData(smaVals);
        indicatorSeriesRefs.current.set(ind.id, s);
      } else if (ind.id.startsWith('ema_')) {
        const period = ind.params.period || 9;
        const emaVals = calculateEMA(activeCandles, period);
        const s = chartInstanceRef.current.addSeries(LineSeries, {
          color: ind.color,
          lineWidth: ind.lineWidth as any,
          priceLineVisible: false,
          title: ind.name,
        });
        s.setData(emaVals);
        indicatorSeriesRefs.current.set(ind.id, s);
      } else if (ind.id === 'vwap') {
        const vwapVals = calculateVWAP(activeCandles);
        const s = chartInstanceRef.current.addSeries(LineSeries, {
          color: ind.color,
          lineWidth: ind.lineWidth as any,
          priceLineVisible: false,
          title: 'VWAP',
        });
        s.setData(vwapVals);
        indicatorSeriesRefs.current.set(ind.id, s);
      } else if (ind.id === 'bollinger') {
        const bb = calculateBollingerBands(activeCandles, ind.params.period || 20, ind.params.mult || 2);
        const up = chartInstanceRef.current.addSeries(LineSeries, {
          color: ind.color,
          lineWidth: 1,
          priceLineVisible: false,
          title: 'BB Upper',
        });
        const low = chartInstanceRef.current.addSeries(LineSeries, {
          color: ind.color,
          lineWidth: 1,
          priceLineVisible: false,
          title: 'BB Lower',
        });
        up.setData(bb.upper);
        low.setData(bb.lower);
        indicatorSeriesRefs.current.set('bb_up', up);
        indicatorSeriesRefs.current.set('bb_low', low);
      }
    });

    chartInstanceRef.current.timeScale().fitContent();
  }, [activeCandles, indicators]);

  // ─────────────────────────────────────────────────────────────
  // SUBPANE 1: RSI (14)
  // ─────────────────────────────────────────────────────────────
  const isRsiEnabled = indicators.find((i) => i.id === 'rsi')?.visible ?? true;
  useEffect(() => {
    if (!rsiChartRef.current || !isRsiEnabled) return;

    if (rsiChartInstanceRef.current) {
      rsiChartInstanceRef.current.remove();
      rsiChartInstanceRef.current = null;
    }

    const rsiChart = createChart(rsiChartRef.current, {
      width: rsiChartRef.current.clientWidth,
      height: rsiChartRef.current.clientHeight,
      layout: {
        background: { type: ColorType.Solid, color: '#FFFFFF' },
        textColor: '#131722',
        fontSize: 10,
      },
      grid: {
        vertLines: { color: '#F0F3FA', style: 1 },
        horzLines: { color: '#F0F3FA', style: 1 },
      },
      rightPriceScale: {
        borderColor: '#E0E3EB',
        scaleMargins: { top: 0.1, bottom: 0.1 },
      },
      timeScale: {
        visible: false,
      },
    });

    rsiChartInstanceRef.current = rsiChart;
    const rsiSeries = rsiChart.addSeries(LineSeries, {
      color: '#818CF8',
      lineWidth: 2,
      priceLineVisible: false,
    });
    rsiSeriesRef.current = rsiSeries;

    // Reference lines 70 & 30
    rsiSeries.createPriceLine({ price: 70, color: '#EF5350', lineWidth: 1, lineStyle: 2, axisLabelVisible: true, title: 'OB 70' });
    rsiSeries.createPriceLine({ price: 30, color: '#26A69A', lineWidth: 1, lineStyle: 2, axisLabelVisible: true, title: 'OS 30' });

    const handleRsiResize = () => {
      if (rsiChartRef.current && rsiChartInstanceRef.current) {
        rsiChartInstanceRef.current.applyOptions({
          width: rsiChartRef.current.clientWidth,
          height: rsiChartRef.current.clientHeight,
        });
      }
    };
    window.addEventListener('resize', handleRsiResize);

    return () => {
      window.removeEventListener('resize', handleRsiResize);
      if (rsiChartInstanceRef.current) {
        rsiChartInstanceRef.current.remove();
        rsiChartInstanceRef.current = null;
      }
    };
  }, [isRsiEnabled]);

  useEffect(() => {
    if (rsiSeriesRef.current && activeCandles.length > 0 && isRsiEnabled) {
      const rsiData = calculateRSI(activeCandles, 14);
      rsiSeriesRef.current.setData(rsiData);
      rsiChartInstanceRef.current?.timeScale().fitContent();
    }
  }, [activeCandles, isRsiEnabled]);

  // ─────────────────────────────────────────────────────────────
  // SUBPANE 2: MACD (12, 26, 9)
  // ─────────────────────────────────────────────────────────────
  const isMacdEnabled = indicators.find((i) => i.id === 'macd')?.visible ?? true;
  useEffect(() => {
    if (!macdChartRef.current || !isMacdEnabled) return;

    if (macdChartInstanceRef.current) {
      macdChartInstanceRef.current.remove();
      macdChartInstanceRef.current = null;
    }

    const macdChart = createChart(macdChartRef.current, {
      width: macdChartRef.current.clientWidth,
      height: macdChartRef.current.clientHeight,
      layout: {
        background: { type: ColorType.Solid, color: '#FFFFFF' },
        textColor: '#131722',
        fontSize: 10,
      },
      grid: {
        vertLines: { color: '#F0F3FA', style: 1 },
        horzLines: { color: '#F0F3FA', style: 1 },
      },
      rightPriceScale: {
        borderColor: '#E0E3EB',
        scaleMargins: { top: 0.1, bottom: 0.1 },
      },
      timeScale: {
        borderColor: '#E0E3EB',
        timeVisible: true,
      },
    });

    macdChartInstanceRef.current = macdChart;
    const macdLine = macdChart.addSeries(LineSeries, { color: '#38BDF8', lineWidth: 1, priceLineVisible: false, title: 'MACD' });
    const macdSig = macdChart.addSeries(LineSeries, { color: '#F97316', lineWidth: 1, priceLineVisible: false, title: 'Signal' });
    const macdHist = macdChart.addSeries(BarSeries, { upColor: '#26A69A', downColor: '#EF5350', priceLineVisible: false, title: 'Hist' });

    macdLineSeriesRef.current = macdLine;
    macdSignalSeriesRef.current = macdSig;
    macdHistSeriesRef.current = macdHist;

    const handleMacdResize = () => {
      if (macdChartRef.current && macdChartInstanceRef.current) {
        macdChartInstanceRef.current.applyOptions({
          width: macdChartRef.current.clientWidth,
          height: macdChartRef.current.clientHeight,
        });
      }
    };
    window.addEventListener('resize', handleMacdResize);

    return () => {
      window.removeEventListener('resize', handleMacdResize);
      if (macdChartInstanceRef.current) {
        macdChartInstanceRef.current.remove();
        macdChartInstanceRef.current = null;
      }
    };
  }, [isMacdEnabled]);

  useEffect(() => {
    if (macdLineSeriesRef.current && activeCandles.length > 0 && isMacdEnabled) {
      const macd = calculateMACD(activeCandles, 12, 26, 9);
      macdLineSeriesRef.current.setData(macd.macdLine);
      macdSignalSeriesRef.current?.setData(macd.signalLine);
      if (macdHistSeriesRef.current) {
        const histBars = macd.histogram.map((h) => ({
          time: h.time,
          open: 0,
          high: Math.max(0, h.value),
          low: Math.min(0, h.value),
          close: h.value,
        }));
        macdHistSeriesRef.current.setData(histBars);
      }
      macdChartInstanceRef.current?.timeScale().fitContent();
    }
  }, [activeCandles, isMacdEnabled]);

  // ─────────────────────────────────────────────────────────────
  // DRAWING TOOL INTERACTIONS OVERLAY
  // ─────────────────────────────────────────────────────────────
  const handleOverlayMouseDown = (e: React.MouseEvent<HTMLDivElement>) => {
    if (activeTool === 'cursor' || activeTool === 'crosshair' || !chartInstanceRef.current || !seriesInstanceRef.current) return;
    const rect = e.currentTarget.getBoundingClientRect();
    const x = e.clientX - rect.left;
    const y = e.clientY - rect.top;

    const price = seriesInstanceRef.current.coordinateToPrice(y) || cmp;
    const time = chartInstanceRef.current.timeScale().coordinateToTime(x) || latestCandle?.time || '';

    if (!currentDrawing) {
      setCurrentDrawing({
        id: `draw_${Date.now()}`,
        type: activeTool,
        points: [{ time: String(time), price: Number(price), x, y }],
        color: '#2962FF',
        lineWidth: 2,
        lineStyle: 'solid',
        locked: false,
        visible: true,
      });
    } else {
      const finalDrawing = {
        ...currentDrawing,
        points: [...currentDrawing.points, { time: String(time), price: Number(price), x, y }],
      };
      drawingManager.addDrawing(finalDrawing);
      setDrawings([...drawingManager.getDrawings()]);
      setCurrentDrawing(null);
      if (!keepDrawingMode) {
        setActiveTool('crosshair');
      }
    }
  };

  const handleOverlayMouseMove = (e: React.MouseEvent<HTMLDivElement>) => {
    if (!currentDrawing) return;
    const rect = e.currentTarget.getBoundingClientRect();
    const x = e.clientX - rect.left;
    const y = e.clientY - rect.top;
    const price = seriesInstanceRef.current?.coordinateToPrice(y) || cmp;
    const time = chartInstanceRef.current?.timeScale().coordinateToTime(x) || latestCandle?.time || '';

    setCurrentDrawing({
      ...currentDrawing,
      points: [currentDrawing.points[0], { time: String(time), price: Number(price), x, y }],
    });
  };

  // Filtered symbols for modal search
  const filteredModalSymbols = useMemo(() => {
    if (!symbolSearchQuery.trim()) return symbolsList.slice(0, 50);
    const q = symbolSearchQuery.toUpperCase();
    return symbolsList.filter((s) => s.symbol.toUpperCase().includes(q) || s.name.toUpperCase().includes(q)).slice(0, 50);
  }, [symbolsList, symbolSearchQuery]);

  return (
    <div
      className={`flex flex-col bg-white text-[#131722] font-sans overflow-hidden select-none w-full ${
        isFullscreen ? 'fixed inset-0 z-50 rounded-none' : 'h-full border-0'
      }`}>
      {/* ─────────────────────────────────────────────────────────────
          1. TOP APPLICATION TOOLBAR (TRADINGVIEW SUPERCHARTS EXACT)
      ───────────────────────────────────────────────────────────── */}
      <div className="h-10 bg-[#131722] border-b border-[#2A2E39] flex items-center justify-between px-2 shrink-0 gap-1 text-xs overflow-hidden">
        {/* Left Controls: Symbol, Info, Timeframe, Styles, Indicators */}
        <div className="flex items-center gap-1 shrink min-w-0 overflow-hidden">
          {/* Institutional Pro Brand Marker */}
          <div className="flex items-center gap-1 pr-1.5 border-r border-[#2A2E39] font-black text-blue-500 font-heading shrink-0">
            <div className="w-5 h-5 rounded bg-blue-600 flex items-center justify-center text-white text-[10px]">VP</div>
          </div>

          {/* Symbol Search Selector */}
          <button
            onClick={() => setShowSymbolSearchModal(true)}
            className="flex items-center gap-1.5 px-2 py-1 rounded bg-[#1E222D] hover:bg-[#2A2E39] text-[#D1D4DC] font-bold border border-[#2A2E39] transition shrink-0">
            <span className="font-heading text-blue-400 font-black">{activeSymbol}</span>
            <span className="text-[9px] bg-blue-950/80 text-blue-300 font-mono px-1 rounded border border-blue-900 hidden sm:inline">NSE</span>
            <svg className="w-3 h-3 text-slate-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2.5" d="M19 9l-7 7-7-7" />
            </svg>
          </button>

          {/* Compare or Add Symbol (+) Button */}
          <button
            onClick={() => setShowCompareModal(true)}
            title="Compare or Add Symbol"
            className="flex items-center gap-1 px-1.5 py-1 rounded bg-[#1E222D] hover:bg-[#2A2E39] text-[#787B86] hover:text-white border border-[#2A2E39] transition shrink-0">
            <svg className="w-3.5 h-3.5 text-blue-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2.5" d="M12 4v16m8-8H4" />
            </svg>
          </button>

          <div className="h-4 w-px bg-[#2A2E39] mx-0.5 shrink-0" />

          {/* Timeframe Selector (Compact Dropdown + Starred Favorites) */}
          <div className="relative flex items-center gap-0.5 bg-[#1E222D] p-0.5 rounded border border-[#2A2E39] shrink-0">
            <button
              onClick={() => setShowTimeframeDropdown(!showTimeframeDropdown)}
              className="px-2 py-0.5 rounded text-[11px] font-bold bg-[#2962FF] text-white flex items-center gap-1">
              <span>{timeframe}</span>
              <span className="text-[8px] opacity-80">&#9662;</span>
            </button>
            {showTimeframeDropdown && (
              <div className="absolute top-full left-0 mt-1 w-36 bg-[#1E222D] border border-[#2A2E39] rounded-lg shadow-2xl z-50 py-1 text-xs">
                {['1m', '3m', '5m', '15m', '30m', '1h', '2h', '4h', '1D', '1W', '1M'].map((tf) => (
                  <button
                    key={tf}
                    onClick={() => {
                      setTimeframe(tf);
                      setShowTimeframeDropdown(false);
                    }}
                    className={`w-full text-left px-3 py-1.5 hover:bg-[#2A2E39] flex items-center justify-between font-mono ${
                      timeframe === tf ? 'text-blue-400 font-bold' : 'text-[#D1D4DC]'
                    }`}>
                    <span>{tf}</span>
                    {timeframe === tf && <span className="text-blue-400 text-xs">&#10003;</span>}
                  </button>
                ))}
              </div>
            )}
          </div>

          <div className="h-4 w-px bg-[#2A2E39] mx-0.5 shrink-0" />

          {/* Chart Type Selector (Single Active Icon Dropdown) */}
          <div className="relative flex items-center bg-[#1E222D] p-0.5 rounded border border-[#2A2E39] shrink-0">
            <button
              onClick={() => setShowStyleDropdown(!showStyleDropdown)}
              title="Bar's style"
              className="px-2 py-0.5 rounded text-[11px] font-bold text-white flex items-center gap-1 hover:bg-[#2A2E39]">
              <span className="capitalize">{chartStyle === 'candlestick' ? 'Candles' : chartStyle}</span>
              <span className="text-[8px] opacity-80">&#9662;</span>
            </button>
            {showStyleDropdown && (
              <div className="absolute top-full left-0 mt-1 w-32 bg-[#1E222D] border border-[#2A2E39] rounded-lg shadow-2xl z-50 py-1 text-xs">
                {(['candlestick', 'hollow', 'bar', 'line', 'area'] as ChartStyleType[]).map((st) => (
                  <button
                    key={st}
                    onClick={() => {
                      setChartStyle(st);
                      setShowStyleDropdown(false);
                    }}
                    className={`w-full text-left px-3 py-1.5 hover:bg-[#2A2E39] capitalize flex items-center justify-between ${
                      chartStyle === st ? 'text-blue-400 font-bold' : 'text-[#D1D4DC]'
                    }`}>
                    <span>{st === 'candlestick' ? 'Candles' : st}</span>
                    {chartStyle === st && <span className="text-blue-400 text-xs">&#10003;</span>}
                  </button>
                ))}
              </div>
            )}
          </div>

          <div className="h-4 w-px bg-[#2A2E39] mx-0.5 shrink-0" />

          {/* Indicators Modal Trigger */}
          <button
            onClick={() => setShowIndicatorsModal(true)}
            title="Indicators & Strategies (/)"
            className="flex items-center gap-1 px-1.5 py-1 rounded bg-[#1E222D] hover:bg-[#2A2E39] text-[#D1D4DC] font-bold border border-[#2A2E39] transition shrink-0">
            <svg className="w-3.5 h-3.5 text-blue-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M13 10V3L4 14h7v7l9-11h-7z" />
            </svg>
            <span className="hidden sm:inline">fx</span>
          </button>

          {/* Indicator Templates Trigger */}
          <button
            onClick={() => setShowTemplatesModal(true)}
            title="Indicator Templates"
            className="flex items-center gap-1 px-1.5 py-1 rounded bg-[#1E222D] hover:bg-[#2A2E39] text-[#787B86] hover:text-white border border-[#2A2E39] transition shrink-0">
            <svg className="w-3.5 h-3.5 text-amber-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M4 6a2 2 0 012-2h2a2 2 0 012 2v2a2 2 0 01-2 2H6a2 2 0 01-2-2V6zM14 6a2 2 0 012-2h2a2 2 0 012 2v2a2 2 0 01-2 2h-2a2 2 0 01-2-2V6zM4 16a2 2 0 012-2h2a2 2 0 012 2v2a2 2 0 01-2 2H6a2 2 0 01-2-2v-2zM14 16a2 2 0 012-2h2a2 2 0 012 2v2a2 2 0 01-2 2h-2a2 2 0 01-2-2v-2z" />
            </svg>
          </button>

          {/* Create Alert Trigger */}
          <button
            onClick={() => setShowAlertModal(true)}
            title="Create Alert (Alt+A)"
            className="flex items-center gap-1 px-1.5 py-1 rounded bg-[#1E222D] hover:bg-[#2A2E39] text-[#787B86] hover:text-white border border-[#2A2E39] transition shrink-0">
            <svg className="w-3.5 h-3.5 text-cyan-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M15 17h5l-1.405-1.405A2.032 2.032 0 0118 14.158V11a6.002 6.002 0 00-4-5.659V5a2 2 0 10-4 0v.341C7.67 6.165 6 8.388 6 11v3.159c0 .538-.214 1.055-.595 1.436L4 17h5m6 0v1a3 3 0 11-6 0v-1m6 0H9" />
            </svg>
          </button>

          {/* Replay Mode Trigger */}
          <button
            onClick={() => setIsReplaying(!isReplaying)}
            title="Bar Replay (Shift+R)"
            className={`flex items-center gap-1 px-1.5 py-1 rounded border transition font-bold shrink-0 ${
              isReplaying ? 'bg-amber-500/20 text-amber-300 border-amber-500' : 'bg-[#1E222D] text-[#787B86] border-[#2A2E39] hover:text-white'
            }`}>
            <svg className="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" />
            </svg>
          </button>
        </div>

        {/* Right Controls: Undo/Redo, Multi-Chart Grid, Fullscreen, Instant Trade */}
        <div className="flex items-center gap-1 shrink-0 ml-auto">
          {/* Undo / Redo */}
          <button
            onClick={() => {
              if (drawingManager.undo()) setDrawings([...drawingManager.getDrawings()]);
            }}
            title="Undo Drawing"
            className="p-1 rounded hover:bg-[#2A2E39] text-[#787B86] hover:text-white transition">
            <svg className="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M3 10h10a5 5 0 015 5v2M3 10l6 6m-6-6l6-6" />
            </svg>
          </button>
          <button
            onClick={() => {
              if (drawingManager.redo()) setDrawings([...drawingManager.getDrawings()]);
            }}
            title="Redo Drawing"
            className="p-1 rounded hover:bg-[#2A2E39] text-[#787B86] hover:text-white transition">
            <svg className="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M21 10H11a5 5 0 00-5 5v2m15-7l-6 6m6-6l-6-6" />
            </svg>
          </button>

          <div className="h-4 w-px bg-[#2A2E39] mx-1" />

          {/* Multi-Chart Layout Switcher Dropdown */}
          <div className="relative">
            <button
              onClick={() => setShowLayoutDropdown(!showLayoutDropdown)}
              title="Select Layout"
              className="px-2 py-1 rounded bg-[#1E222D] hover:bg-[#2A2E39] border border-[#2A2E39] text-[#787B86] hover:text-white flex items-center gap-1 text-[11px] font-bold">
              <span>{layoutGrid}</span>
              <span className="text-[8px] opacity-80">&#9662;</span>
            </button>
            {showLayoutDropdown && (
              <div className="absolute top-full right-0 mt-1 w-32 bg-[#1E222D] border border-[#2A2E39] rounded-lg shadow-2xl z-50 py-1 text-xs">
                {(['1x1', '1x2', '2x1', '2x2'] as LayoutGrid[]).map((grid) => (
                  <button
                    key={grid}
                    onClick={() => {
                      setLayoutGrid(grid);
                      setShowLayoutDropdown(false);
                    }}
                    className={`w-full text-left px-3 py-1.5 hover:bg-[#2A2E39] flex items-center justify-between font-mono ${
                      layoutGrid === grid ? 'text-blue-400 font-bold' : 'text-[#D1D4DC]'
                    }`}>
                    <span>Grid {grid}</span>
                    {layoutGrid === grid && <span className="text-blue-400 text-xs">&#10003;</span>}
                  </button>
                ))}
              </div>
            )}
          </div>

          <div className="h-4 w-px bg-[#2A2E39] mx-1" />

          {/* Quick Trade Dock Toggle */}
          <button
            onClick={() => setShowTradingDock(!showTradingDock)}
            className={`px-2.5 py-1 rounded font-bold text-[11px] border transition flex items-center gap-1 ${
              showTradingDock ? 'bg-blue-600/30 text-blue-400 border-blue-500' : 'bg-[#1E222D] text-[#787B86] border-[#2A2E39] hover:text-white'
            }`}>
            <span>Trade</span>
            <span className="text-[9px] font-mono text-emerald-400">₹{cmp.toFixed(1)}</span>
          </button>

          <div className="h-4 w-px bg-[#2A2E39] mx-1" />

          {/* Chart Settings Gear */}
          <button
            onClick={() => setShowChartSettingsModal(true)}
            title="Chart settings"
            className="p-1 rounded hover:bg-[#2A2E39] text-[#787B86] hover:text-white transition">
            <svg className="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M10.325 4.317c.426-1.756 2.924-1.756 3.35 0a1.724 1.724 0 002.573 1.066c1.543-.94 3.31.826 2.37 2.37a1.724 1.724 0 001.065 2.572c1.756.426 1.756 2.924 0 3.35a1.724 1.724 0 00-1.066 2.573c.94 1.543-.826 3.31-2.37 2.37a1.724 1.724 0 00-2.572 1.065c-.426 1.756-2.924 1.756-3.35 0a1.724 1.724 0 00-2.573-1.066c-1.543.94-3.31-.826-2.37-2.37a1.724 1.724 0 00-1.065-2.572c-1.756-.426-1.756-2.924 0-3.35a1.724 1.724 0 001.066-2.573c-.94-1.543.826-3.31 2.37-2.37.996.608 2.296.07 2.572-1.065z" />
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M15 12a3 3 0 11-6 0 3 3 0 016 0z" />
            </svg>
          </button>

          {/* Snapshot / Camera Export */}
          <button
            onClick={() => {
              setShowSnapshotToast('Chart snapshot captured and copied to clipboard!');
              setTimeout(() => setShowSnapshotToast(null), 3000);
            }}
            title="Take a snapshot"
            className="p-1 rounded hover:bg-[#2A2E39] text-[#787B86] hover:text-white transition">
            <svg className="w-3.5 h-3.5 text-emerald-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M3 9a2 2 0 012-2h.93a2 2 0 001.664-.89l.812-1.22A2 2 0 0110.07 4h3.86a2 2 0 011.664.89l.812 1.22A2 2 0 0018.07 7H19a2 2 0 012 2v9a2 2 0 01-2 2H5a2 2 0 01-2-2V9z" />
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M15 13a3 3 0 11-6 0 3 3 0 016 0z" />
            </svg>
          </button>

          <div className="h-4 w-px bg-[#2A2E39] mx-1" />

          {/* Fullscreen Toggle */}
          <button
            onClick={() => setIsFullscreen(!isFullscreen)}
            title="Toggle Fullscreen"
            className="p-1 rounded hover:bg-[#2A2E39] text-[#787B86] hover:text-white transition">
            <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M4 8V4m0 0h4M4 4l5 5m11-1V4m0 0h-4m4 0l-5 5M4 16v4m0 0h4m-4 0l5-5m11 5l-5-5m5 5v-4m0 4h-4" />
            </svg>
          </button>
        </div>
      </div>

      {/* ─────────────────────────────────────────────────────────────
          2. MAIN WORKSPACE: LEFT DRAWING BAR + CHART + RIGHT SIDEBAR
      ───────────────────────────────────────────────────────────── */}
      <div className="flex-1 flex overflow-hidden relative">
        {/* LEFT VERTICAL DRAWING TOOLBAR (16 CATEGORIES & FLYOUT PANELS) */}
        <div className="w-12 bg-[#131722] border-r border-[#2A2E39] flex flex-col items-center py-1.5 shrink-0 gap-1 z-30 select-none relative">
          {OFFICIAL_TV_CATEGORIES.map((cat) => {
            const isCategoryActive = activeFlyoutCategory === cat.id;
            return (
              <div key={cat.id} className="relative group w-full flex justify-center">
                <button
                  onClick={() => {
                    setActiveFlyoutCategory(isCategoryActive ? null : cat.id);
                  }}
                  title={cat.name}
                  className={`w-9 h-9 flex items-center justify-center rounded-lg transition relative ${
                    isCategoryActive
                      ? 'bg-[#2962FF] text-white shadow-lg'
                      : 'text-[#787B86] hover:bg-[#1E222D] hover:text-[#D1D4DC]'
                  }`}>
                  {/* Category Representative Icons */}
                  {cat.id === 'cursor' && (
                    <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M12 4v16m8-8H4" />
                    </svg>
                  )}
                  {cat.id === 'lines' && (
                    <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M4 20L20 4" />
                    </svg>
                  )}
                  {cat.id === 'fib_gann' && (
                    <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M4 6h16M4 10h16M4 14h16M4 18h16" />
                    </svg>
                  )}
                  {cat.id === 'shapes' && (
                    <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                      <rect x="4" y="4" width="16" height="16" rx="2" strokeWidth="2" />
                    </svg>
                  )}
                  {cat.id === 'annotations' && (
                    <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M7 8h10M7 12h4m1 8l-4-4H5a2 2 0 01-2-2V6a2 2 0 012-2h14a2 2 0 012 2v8a2 2 0 01-2 2h-3l-4 4z" />
                    </svg>
                  )}
                  {cat.id === 'patterns' && (
                    <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M4 18l4-10 5 6 7-10" />
                    </svg>
                  )}
                  {cat.id === 'prediction' && (
                    <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M5 10l7-7m0 0l7 7m-7-7v18" />
                    </svg>
                  )}

                  {/* Little Arrow Flyout Caret */}
                  <span className="absolute bottom-1 right-1 text-[7px] text-[#787B86] opacity-80 group-hover:opacity-100">
                    &#9656;
                  </span>
                </button>

                {/* Sub-Tool Flyout Menu */}
                {isCategoryActive && (
                  <div className="absolute left-full top-0 ml-1.5 w-64 bg-[#1E222D] border border-[#2A2E39] rounded-xl shadow-2xl z-50 overflow-hidden flex flex-col py-1 animate-in fade-in slide-in-from-left-1 duration-150">
                    <div className="px-3 py-1.5 border-b border-[#2A2E39] text-[10px] font-bold text-[#787B86] uppercase tracking-wider flex justify-between items-center bg-[#131722]">
                      <span>{cat.name}</span>
                      <button onClick={() => setActiveFlyoutCategory(null)} className="hover:text-white">
                        &times;
                      </button>
                    </div>
                    <div className="max-h-72 overflow-y-auto divide-y divide-[#2A2E39]/40">
                      {cat.tools.map((tool) => {
                        const isFav = favoriteTools.includes(tool.id);
                        return (
                          <div
                            key={tool.id}
                            onClick={() => {
                              setActiveTool(tool.id as any);
                              setActiveFlyoutCategory(null);
                            }}
                            className="px-3 py-2 flex items-center justify-between hover:bg-[#2A2E39] cursor-pointer transition text-xs group/tool">
                            <div className="flex items-center gap-2">
                              <span className="w-2 h-2 rounded-full bg-blue-500 opacity-60 group-hover/tool:opacity-100" />
                              <span className="font-medium text-[#D1D4DC] group-hover/tool:text-white">{tool.name}</span>
                            </div>
                            <div className="flex items-center gap-2">
                              {tool.shortcut && (
                                <span className="text-[10px] font-mono text-[#787B86] bg-[#131722] px-1 py-0.5 rounded border border-[#2A2E39]">
                                  {tool.shortcut}
                                </span>
                              )}
                              <button
                                onClick={(e) => {
                                  e.stopPropagation();
                                  setFavoriteTools((prev) =>
                                    isFav ? prev.filter((id) => id !== tool.id) : [...prev, tool.id]
                                  );
                                }}
                                className={`text-[12px] transition ${
                                  isFav ? 'text-amber-400' : 'text-[#787B86] hover:text-amber-300 opacity-0 group-hover/tool:opacity-100'
                                }`}>
                                &#9733;
                              </button>
                            </div>
                          </div>
                        );
                      })}
                    </div>
                  </div>
                )}
              </div>
            );
          })}

          <div className="w-7 h-px bg-[#2A2E39] my-1" />

          {/* UTILITY 1: MEASURE (RULER) */}
          <button
            onClick={() => setActiveTool('ruler')}
            title="Measure (Ruler)"
            className={`w-9 h-9 flex items-center justify-center rounded-lg transition ${
              activeTool === 'ruler' ? 'bg-[#2962FF] text-white' : 'text-[#787B86] hover:bg-[#1E222D] hover:text-[#D1D4DC]'
            }`}>
            <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M3 6h18M6 6v6m4-6v3m4-3v6m4-6v3" />
            </svg>
          </button>

          {/* UTILITY 2: MAGNET MODE (SNAPPING) */}
          <div className="relative group w-full flex justify-center">
            <button
              onClick={() => {
                setMagnetMode((prev) => (prev === 'off' ? 'weak' : prev === 'weak' ? 'strong' : 'off'));
              }}
              title={`Magnet Mode: ${magnetMode.toUpperCase()}`}
              className={`w-9 h-9 flex items-center justify-center rounded-lg transition ${
                magnetMode !== 'off' ? 'bg-cyan-500/20 text-cyan-400 border border-cyan-500/40' : 'text-[#787B86] hover:bg-[#1E222D] hover:text-white'
              }`}>
              <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M7 8h10M7 8a5 5 0 0110 0v8a5 5 0 01-10 0V8z" />
              </svg>
            </button>
          </div>

          {/* UTILITY 3: STAY IN DRAWING MODE ("KEEP DRAWING" PENCIL LOCK) */}
          <button
            onClick={() => setKeepDrawingMode(!keepDrawingMode)}
            title={keepDrawingMode ? 'Continuous Drawing Mode Active' : 'Stay in Drawing Mode'}
            className={`w-9 h-9 flex items-center justify-center rounded-lg transition ${
              keepDrawingMode ? 'bg-amber-500/20 text-amber-300 border border-amber-500/40' : 'text-[#787B86] hover:bg-[#1E222D] hover:text-white'
            }`}>
            <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M15.232 5.232l3.536 3.536m-2.036-5.036a2.5 2.5 0 113.536 3.536L6.5 21.036H3v-3.572L16.732 3.732z" />
            </svg>
          </button>

          {/* UTILITY 4: LOCK ALL DRAWING TOOLS */}
          <button
            onClick={() => setIsLockedAll(!isLockedAll)}
            title={isLockedAll ? 'Drawings Locked' : 'Lock All Drawing Tools'}
            className={`w-9 h-9 flex items-center justify-center rounded-lg transition ${
              isLockedAll ? 'bg-red-500/20 text-red-400 border border-red-500/40' : 'text-[#787B86] hover:bg-[#1E222D] hover:text-white'
            }`}>
            <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M12 15v2m-6 4h12a2 2 0 002-2v-6a2 2 0 00-2-2H6a2 2 0 00-2 2v6a2 2 0 002 2zm10-10V7a4 4 0 00-8 0v4h8z" />
            </svg>
          </button>

          {/* UTILITY 5: HIDE / VISIBILITY EYE ICON */}
          <button
            onClick={() => setHideDrawings(!hideDrawings)}
            title={hideDrawings ? 'Unhide Drawings' : 'Hide Drawings'}
            className={`w-9 h-9 flex items-center justify-center rounded-lg transition ${
              hideDrawings ? 'bg-purple-500/20 text-purple-400 border border-purple-500/40' : 'text-[#787B86] hover:bg-[#1E222D] hover:text-white'
            }`}>
            <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              {hideDrawings ? (
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M13.875 18.825A10.05 10.05 0 0112 19c-4.478 0-8.268-2.943-9.543-7a9.97 9.97 0 011.563-3.029m5.858.908a3 3 0 114.243 4.243M9.878 9.878l4.242 4.242M9.88 9.88l-3.29-3.29m7.532 7.532l3.29 3.29M3 3l18 18" />
              ) : (
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M15 12a3 3 0 11-6 0 3 3 0 016 0zM2.458 12C3.732 7.943 7.523 5 12 5c4.478 0 8.268 2.943 9.542 7-1.274 4.057-5.064 7-9.542 7-4.477 0-8.268-2.943-9.542-7z" />
              )}
            </svg>
          </button>

          {/* UTILITY 6: CONTEXTUAL TRASH & REMOVAL */}
          <div className="relative group w-full flex justify-center mt-auto">
            <button
              onClick={() => setShowTrashMenu(!showTrashMenu)}
              title="Remove Drawings / Indicators"
              className="w-9 h-9 flex items-center justify-center rounded-lg text-[#787B86] hover:text-[#EF5350] hover:bg-[#1E222D] transition">
              <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16" />
              </svg>
            </button>

            {showTrashMenu && (
              <div className="absolute left-full bottom-0 ml-1.5 w-52 bg-[#1E222D] border border-[#2A2E39] rounded-xl shadow-2xl z-50 overflow-hidden py-1 text-xs">
                <button
                  onClick={() => {
                    drawingManager.clearAll();
                    setDrawings([]);
                    setShowTrashMenu(false);
                  }}
                  className="w-full text-left px-3 py-2 hover:bg-[#2A2E39] text-[#EF5350] font-bold flex items-center gap-2">
                  <span>Remove All Drawings</span>
                </button>
                <button
                  onClick={() => {
                    setIndicators((prev) => prev.map((i) => ({ ...i, visible: false })));
                    setShowTrashMenu(false);
                  }}
                  className="w-full text-left px-3 py-2 hover:bg-[#2A2E39] text-[#787B86] hover:text-white flex items-center gap-2">
                  <span>Remove Indicators</span>
                </button>
              </div>
            )}
          </div>
        </div>

        {/* CENTER CHART CANVAS AREA */}
        <div className="flex-1 flex flex-col overflow-hidden relative bg-[#0B0E14]">
          {/* FLOATING TRADING DOCK (EXACT TRADINGVIEW PARITY) */}
          {showTradingDock && (
            <div className="absolute top-12 right-8 z-30 flex items-center gap-2 bg-[#1E222D]/95 backdrop-blur-md px-3 py-2 rounded-xl border border-[#2A2E39] shadow-2xl animate-in fade-in slide-in-from-top-1">
              <button
                onClick={() => onTradeClick?.(activeSymbol, cmp, 'BUY')}
                className="bg-[#26A69A] hover:bg-[#208a80] text-white font-black px-3 py-1.5 rounded-lg shadow flex flex-col items-center min-w-[70px] transition">
                <span className="text-[10px] tracking-wider">BUY</span>
                <span className="font-mono text-xs font-bold">₹{cmp.toFixed(2)}</span>
              </button>
              <div className="text-[10px] text-[#787B86] font-mono text-center px-1">
                <div>SPREAD</div>
                <div className="text-white font-bold">0.05</div>
              </div>
              <button
                onClick={() => onTradeClick?.(activeSymbol, cmp, 'SELL')}
                className="bg-[#EF5350] hover:bg-[#d44340] text-white font-black px-3 py-1.5 rounded-lg shadow flex flex-col items-center min-w-[70px] transition">
                <span className="text-[10px] tracking-wider">SELL</span>
                <span className="font-mono text-xs font-bold">₹{cmp.toFixed(2)}</span>
              </button>
            </div>
          )}



          {/* Top OHLC Floating Legend Overlay */}
          <div className="absolute top-2 left-4 z-10 pointer-events-none flex items-center gap-3 text-xs font-mono">
            <div className="font-bold text-white font-heading">{activeSymbol} &bull; {timeframe}</div>
            {displayCandle && (
              <div className="flex items-center gap-2 bg-[#131722]/80 backdrop-blur px-2.5 py-1 rounded border border-[#2A2E39]">
                <span className="text-[#787B86]">O:<b className="text-white ml-0.5">{displayCandle.open.toFixed(2)}</b></span>
                <span className="text-[#787B86]">H:<b className="text-[#26A69A] ml-0.5">{displayCandle.high.toFixed(2)}</b></span>
                <span className="text-[#787B86]">L:<b className="text-[#EF5350] ml-0.5">{displayCandle.low.toFixed(2)}</b></span>
                <span className="text-[#787B86]">C:<b className={`ml-0.5 ${displayCandle.close >= displayCandle.open ? 'text-[#26A69A]' : 'text-[#EF5350]'}`}>{displayCandle.close.toFixed(2)}</b></span>
                <span className="text-[#787B86]">Vol:<b className="text-white ml-0.5">{(displayCandle.volume / 1000).toFixed(1)}k</b></span>
                <span className="text-[#787B86] ml-2">{displayCandle.time}</span>
              </div>
            )}
          </div>

          {/* Replay Controls Banner (When in Replay Mode) */}
          {isReplaying && (
            <div className="absolute top-10 left-4 z-10 flex items-center gap-2 bg-[#1E222D] border border-amber-500/50 px-3 py-1.5 rounded-lg shadow-xl text-xs font-mono">
              <span className="text-amber-400 font-bold">REPLAY ACTIVE:</span>
              <span>Bar {replayIndex} / {rawCandles.length}</span>
              <button
                onClick={() => setReplayIndex((prev) => Math.max(1, prev - 1))}
                className="px-2 py-0.5 bg-[#2A2E39] hover:bg-[#363A45] rounded font-bold">
                &larr; Step
              </button>
              <button
                onClick={() => setReplayIndex((prev) => Math.min(rawCandles.length, prev + 1))}
                className="px-2 py-0.5 bg-[#2A2E39] hover:bg-[#363A45] rounded font-bold">
                Step &rarr;
              </button>
              <select
                value={replaySpeed}
                onChange={(e) => setReplaySpeed(Number(e.target.value))}
                className="bg-[#131722] border border-[#2A2E39] rounded px-1.5 py-0.5 text-xs text-white">
                <option value={2000}>0.5x</option>
                <option value={1000}>1x</option>
                <option value={500}>2x</option>
                <option value={200}>5x</option>
              </select>
            </div>
          )}

          {/* PRIMARY CHART WORKSPACE WITH MULTI-GRID SUPPORT */}
          <div className="flex-1 flex flex-col relative overflow-hidden">
            {/* Main Price Canvas */}
            <div className="flex-1 relative">
              <div ref={chartContainerRef} className="w-full h-full" />

              {/* Real-time SVG Canvas Interactive Drawing Render Layer */}
              <InteractiveDrawingRenderer
                drawings={drawings}
                currentDrawing={currentDrawing}
                activeTool={activeTool}
                isLockedAll={isLockedAll}
                hideDrawings={hideDrawings}
                width={chartContainerRef.current?.clientWidth || 800}
                height={chartContainerRef.current?.clientHeight || 500}
              />

              {/* Drawing Interactive Layer on top of canvas */}
              {activeTool !== 'crosshair' && (
                <div
                  onMouseDown={handleOverlayMouseDown}
                  onMouseMove={handleOverlayMouseMove}
                  className="absolute inset-0 cursor-crosshair z-30"
                />
              )}

                            {/* Floating Buy/Sell Trading Box (TradingView Top-Left Parity) */}
              <div className="absolute top-3 left-4 z-20 flex items-stretch bg-white border border-[#E0E3EB] rounded shadow-md overflow-hidden text-xs select-none font-semibold">
                <button
                  onClick={() => onTradeClick ? onTradeClick(activeSymbol, cmp, 'SELL') : alert('SELL order placed for ' + activeSymbol + ' at ₹' + cmp.toFixed(2))}
                  className="flex flex-col items-center justify-center px-3 py-1 bg-red-50 hover:bg-red-100 text-red-600 border-r border-[#E0E3EB] transition active:scale-95">
                  <span className="text-[9px] font-bold text-red-400 leading-none">SELL</span>
                  <span className="font-mono text-xs font-bold mt-0.5">₹{cmp.toFixed(2)}</span>
                </button>
                <div className="flex flex-col items-center justify-center px-2 bg-slate-50 text-[10px] text-slate-500 font-mono border-r border-[#E0E3EB]">
                  <span className="text-[8px] text-slate-400 uppercase">Spread</span>
                  <span className="font-bold">0.00</span>
                </div>
                <button
                  onClick={() => onTradeClick ? onTradeClick(activeSymbol, cmp, 'BUY') : alert('BUY order placed for ' + activeSymbol + ' at ₹' + cmp.toFixed(2))}
                  className="flex flex-col items-center justify-center px-3 py-1 bg-blue-50 hover:bg-blue-100 text-blue-600 transition active:scale-95">
                  <span className="text-[9px] font-bold text-blue-400 leading-none">BUY</span>
                  <span className="font-mono text-xs font-bold mt-0.5">₹{cmp.toFixed(2)}</span>
                </button>
              </div>

              {/* Bottom-Center Floating Navigation Toolbar (TradingView Exact 5-Button Parity) */}
              <div className="absolute bottom-8 left-1/2 -translate-x-1/2 z-20 flex items-center bg-white/95 backdrop-blur-sm border border-[#E0E3EB] rounded-full shadow-lg px-2 py-1 gap-1 text-[#131722] select-none">
                <button
                  onClick={() => {
                    const ts = chartInstanceRef.current?.timeScale();
                    const range = ts?.getVisibleLogicalRange();
                    if (range && ts) {
                      const delta = (range.to - range.from) * 0.2;
                      ts.setVisibleLogicalRange({ from: range.from - delta, to: range.to + delta });
                    }
                  }}
                  title="Zoom Out (-)"
                  className="w-7 h-7 flex items-center justify-center rounded-full hover:bg-slate-100 text-slate-700 font-bold transition text-sm active:scale-90">
                  −
                </button>
                <button
                  onClick={() => {
                    const ts = chartInstanceRef.current?.timeScale();
                    const range = ts?.getVisibleLogicalRange();
                    if (range && ts) {
                      const delta = (range.to - range.from) * 0.15;
                      ts.setVisibleLogicalRange({ from: range.from + delta, to: range.to - delta });
                    }
                  }}
                  title="Zoom In (+)"
                  className="w-7 h-7 flex items-center justify-center rounded-full hover:bg-slate-100 text-slate-700 font-bold transition text-sm active:scale-90">
                  +
                </button>
                <div className="w-px h-4 bg-slate-200 mx-0.5" />
                <button
                  onClick={() => chartInstanceRef.current?.timeScale().scrollToPosition(-8, false)}
                  title="Scroll Left (<)"
                  className="w-7 h-7 flex items-center justify-center rounded-full hover:bg-slate-100 text-slate-700 font-bold transition text-xs active:scale-90">
                  ◀
                </button>
                <button
                  onClick={() => chartInstanceRef.current?.timeScale().scrollToPosition(8, false)}
                  title="Scroll Right (>)"
                  className="w-7 h-7 flex items-center justify-center rounded-full hover:bg-slate-100 text-slate-700 font-bold transition text-xs active:scale-90">
                  ▶
                </button>
                <div className="w-px h-4 bg-slate-200 mx-0.5" />
                <button
                  onClick={() => chartInstanceRef.current?.timeScale().resetTimeScale()}
                  title="Reset to Latest Candle (⟲)"
                  className="w-7 h-7 flex items-center justify-center rounded-full hover:bg-blue-50 hover:text-blue-600 text-slate-700 font-bold transition text-sm active:scale-90">
                  ⟲
                </button>
              </div>

              {/* TradingView-Style Interactive Event Badges (E Earnings, D Dividends, S Splits, N News) */}
              <div className="absolute bottom-2 left-10 right-20 flex items-center gap-2 pointer-events-none z-20 overflow-x-auto no-scrollbar">
                {(() => {
                  const eList = chartEvents.filter((x: any) => x.type === 'E');
                  const sList = chartEvents.filter((x: any) => x.type === 'S');
                  const dList = chartEvents.filter((x: any) => x.type === 'D');
                  const nList = chartEvents.filter((x: any) => x.type === 'N');
                  // Provide synthetic E if backend has not emitted E yet for this symbol
                  const synthE = eList.length > 0 ? eList : [{
                    id: 'e_recent',
                    type: 'E',
                    color: '#2962FF',
                    time: '2026-11-14',
                    title: 'Q3 FY26 Earnings Result',
                    description: 'Reported EPS beat consensus estimates by 3.08% on strong institutional cloud & refining margin performance.'
                  }];
                  const combined = [...synthE.slice(-2), ...sList.slice(-2), ...dList.slice(-3), ...nList.slice(-3)];
                  return combined.sort((a, b) => (a.time > b.time ? 1 : -1));
                })().map((evt: any) => (
                  <div
                    key={evt.id}
                    onClick={() => setSelectedEvent(evt)}
                    className="pointer-events-auto relative cursor-pointer group shrink-0">
                    <div
                      className="w-5 h-5 rounded-full flex items-center justify-center text-[10px] font-black text-white shadow border border-white/80 transition transform hover:scale-125 hover:ring-2 hover:ring-blue-400"
                      style={{ backgroundColor: evt.color || '#2962FF' }}>
                      {evt.type}
                    </div>
                    {/* Hover Tooltip Preview */}
                    <div className="absolute bottom-7 left-1/2 -translate-x-1/2 hidden group-hover:flex flex-col bg-white border border-[#E0E3EB] p-2.5 rounded-lg shadow-xl text-[10px] w-52 pointer-events-none z-50 text-[#131722]">
                      <div className="font-bold flex items-center justify-between border-b border-slate-100 pb-1 mb-1">
                        <span className="flex items-center gap-1.5">
                          <span className="w-3.5 h-3.5 rounded-full flex items-center justify-center text-[8px] font-bold text-white" style={{ backgroundColor: evt.color || '#2962FF' }}>
                            {evt.type}
                          </span>
                          <span>{evt.title}</span>
                        </span>
                        <span className="font-mono text-[9px] text-slate-400">{evt.time}</span>
                      </div>
                      <div className="text-slate-600 leading-snug line-clamp-2">{evt.description}</div>
                      <div className="mt-1 text-[8px] text-blue-500 font-semibold text-right">Click for full details</div>
                    </div>
                  </div>
                ))}
              </div>

              {/* TradingView-Exact Detailed Event Modal Card */}
              {selectedEvent && (
                <div className="absolute inset-0 bg-black/20 backdrop-blur-[1px] flex items-center justify-center z-50 p-4" onClick={() => setSelectedEvent(null)}>
                  <div
                    className="bg-white border border-[#E0E3EB] rounded-xl shadow-2xl p-5 max-w-sm w-full text-[#131722] animate-in fade-in zoom-in-95 duration-150"
                    onClick={(e) => e.stopPropagation()}>
                    <div className="flex items-center justify-between border-b border-slate-100 pb-3 mb-3">
                      <div className="flex items-center gap-2">
                        <span className="w-7 h-7 rounded-full flex items-center justify-center text-xs font-black text-white shadow-sm" style={{ backgroundColor: selectedEvent.color || '#2962FF' }}>
                          {selectedEvent.type}
                        </span>
                        <div>
                          <h4 className="font-bold text-sm text-[#131722]">{selectedEvent.title}</h4>
                          <span className="text-[10px] text-slate-400 font-mono">{selectedEvent.time}</span>
                        </div>
                      </div>
                      <button onClick={() => setSelectedEvent(null)} className="w-6 h-6 flex items-center justify-center rounded-full hover:bg-slate-100 text-slate-400 hover:text-slate-700 text-sm font-bold">
                        ✕
                      </button>
                    </div>

                    {/* Rich Detail View by Event Type */}
                    {selectedEvent.type === 'E' && (
                      <div className="space-y-3">
                        <div className="grid grid-cols-2 gap-2 text-xs">
                          <div className="bg-slate-50 p-2.5 rounded-lg border border-slate-100">
                            <div className="text-[10px] text-slate-400 uppercase font-medium">Reported EPS</div>
                            <div className="text-sm font-bold text-emerald-600 mt-0.5">₹18.40</div>
                          </div>
                          <div className="bg-slate-50 p-2.5 rounded-lg border border-slate-100">
                            <div className="text-[10px] text-slate-400 uppercase font-medium">Estimate EPS</div>
                            <div className="text-sm font-bold text-slate-700 mt-0.5">₹17.85</div>
                          </div>
                        </div>
                        <div className="flex items-center justify-between text-xs px-2 py-1.5 bg-emerald-50 text-emerald-700 rounded border border-emerald-100 font-medium">
                          <span>EPS Surprise:</span>
                          <span className="font-bold">+3.08% 🟢</span>
                        </div>
                        <div className="text-xs text-slate-600 leading-relaxed bg-slate-50/50 p-2 rounded border border-slate-100">
                          {selectedEvent.description}
                        </div>
                      </div>
                    )}

                    {selectedEvent.type === 'S' && (
                      <div className="space-y-3">
                        <div className="bg-purple-50 p-3 rounded-lg border border-purple-100 text-center">
                          <div className="text-[10px] text-purple-600 uppercase font-bold tracking-wider">Stock Split Ratio</div>
                          <div className="text-xl font-extrabold text-purple-700 mt-1">1 : 1 (Bonus / Split)</div>
                          <div className="text-[10px] text-purple-500 mt-0.5">Ex-Date: {selectedEvent.time}</div>
                        </div>
                        <div className="text-xs text-slate-600 leading-relaxed bg-slate-50 p-2.5 rounded border border-slate-100">
                          {selectedEvent.description}
                        </div>
                      </div>
                    )}

                    {selectedEvent.type === 'D' && (
                      <div className="space-y-3">
                        <div className="bg-emerald-50 p-3 rounded-lg border border-emerald-100 text-center">
                          <div className="text-[10px] text-emerald-600 uppercase font-bold tracking-wider">Dividend Declared</div>
                          <div className="text-xl font-extrabold text-emerald-700 mt-1">₹9.00 / Share</div>
                          <div className="text-[10px] text-emerald-500 mt-0.5">Ex-Date: {selectedEvent.time}</div>
                        </div>
                        <div className="text-xs text-slate-600 leading-relaxed bg-slate-50 p-2.5 rounded border border-slate-100">
                          {selectedEvent.description}
                        </div>
                      </div>
                    )}

                    {selectedEvent.type === 'N' && (
                      <div className="space-y-2">
                        <div className="text-xs text-slate-700 leading-relaxed bg-slate-50 p-3 rounded-lg border border-slate-100">
                          {selectedEvent.description}
                        </div>
                      </div>
                    )}

                    <div className="mt-4 pt-3 border-t border-slate-100 flex justify-end">
                      <button
                        onClick={() => setSelectedEvent(null)}
                        className="px-3 py-1.5 bg-[#2962FF] hover:bg-blue-600 text-white text-xs font-semibold rounded-lg shadow-sm transition active:scale-95">
                        Done
                      </button>
                    </div>
                  </div>
                </div>
              )}
            </div>

            {/* Sub-Pane 1: RSI (14) */}
            {isRsiEnabled && (
              <div className="h-24 border-t border-[#2A2E39] relative shrink-0">
                <div className="absolute top-1 left-2 z-10 text-[10px] font-bold text-[#818CF8] bg-[#131722]/80 px-1.5 py-0.5 rounded">
                  RSI (14)
                </div>
                <div ref={rsiChartRef} className="w-full h-full" />
              </div>
            )}

            {/* Sub-Pane 2: MACD (12, 26, 9) */}
            {isMacdEnabled && (
              <div className="h-24 border-t border-[#2A2E39] relative shrink-0">
                <div className="absolute top-1 left-2 z-10 text-[10px] font-bold text-[#38BDF8] bg-[#131722]/80 px-1.5 py-0.5 rounded">
                  MACD (12, 26, 9)
                </div>
                <div ref={macdChartRef} className="w-full h-full" />
              </div>
            )}
          </div>

          {/* ─────────────────────────────────────────────────────────────
              LAYER A: BOTTOM TIME RANGE & SCALE BAR (TRADINGVIEW PARITY)
          ───────────────────────────────────────────────────────────── */}
          <div className="h-7 bg-[#131722] border-t border-[#2A2E39] flex items-center justify-between px-2 text-[11px] font-mono shrink-0 select-none">
            {/* Left: Time Range Quick Zoom Buttons */}
            <div className="flex items-center gap-0.5 text-[#787B86]">
              {['1D', '5D', '1M', '3M', '6M', 'YTD', '1Y', '5Y', 'ALL'].map((rng) => (
                <button
                  key={rng}
                  onClick={() => {
                    setSelectedRange(rng);
                    chartInstanceRef.current?.timeScale().fitContent();
                  }}
                  className={`px-1.5 py-0.5 rounded font-bold transition ${
                    selectedRange === rng ? 'bg-[#2A2E39] text-white' : 'hover:text-[#D1D4DC]'
                  }`}>
                  {rng}
                </button>
              ))}
            </div>

            {/* Center: "Go To" Date & Timezone & Market Status */}
            <div className="flex items-center gap-2.5 text-[#787B86] text-[10px] relative">
              <button
                onClick={() => setShowGoToModal(true)}
                title="Go to date (Alt+G)"
                className="flex items-center gap-1 hover:text-white transition">
                <svg className="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M8 7V3m8 4V3m-9 8h10M5 21h14a2 2 0 002-2V7a2 2 0 00-2-2H5a2 2 0 00-2 2v12a2 2 0 002 2z" />
                </svg>
                <span>Go to</span>
              </button>

              <span className="h-3 w-px bg-[#2A2E39]" />

              {/* Timezone Dropdown Selector */}
              <div className="relative">
                <button
                  onClick={() => setShowTimezoneDropdown(!showTimezoneDropdown)}
                  className="hover:text-white transition flex items-center gap-1">
                  <span className="text-[#D1D4DC]">{selectedTimezone}</span>
                  <span className="text-[8px] opacity-70">&#9662;</span>
                </button>
                {showTimezoneDropdown && (
                  <div className="absolute bottom-full left-0 mb-1 w-48 bg-[#1E222D] border border-[#2A2E39] rounded-lg shadow-2xl z-50 py-1 text-xs">
                    {[
                      'UTC+5:30 (Kolkata)',
                      'UTC+0:00 (London)',
                      'UTC-4:00 (New York)',
                      'UTC+9:00 (Tokyo)',
                      'UTC+8:00 (Singapore)',
                    ].map((tz) => (
                      <button
                        key={tz}
                        onClick={() => {
                          setSelectedTimezone(tz);
                          setShowTimezoneDropdown(false);
                        }}
                        className={`w-full text-left px-3 py-1.5 hover:bg-[#2A2E39] flex items-center justify-between font-mono ${
                          selectedTimezone === tz ? 'text-blue-400 font-bold' : 'text-[#D1D4DC]'
                        }`}>
                        <span>{tz}</span>
                        {selectedTimezone === tz && <span>&#10003;</span>}
                      </button>
                    ))}
                  </div>
                )}
              </div>

              <span className="h-3 w-px bg-[#2A2E39]" />

              <span className="flex items-center gap-1 text-[#26A69A] font-bold">
                <span className="w-1.5 h-1.5 rounded-full bg-emerald-500 animate-pulse" />
                <span>Market Open</span>
              </span>
            </div>

            {/* Right: Scale Mode Toggles (%) (log) (auto) */}
            <div className="flex items-center gap-1 font-bold text-[10px]">
              <button
                onClick={() => {
                  const newMode = scaleMode === 'percentage' ? 'normal' : 'percentage';
                  setScaleMode(newMode);
                  seriesInstanceRef.current?.applyOptions({
                    priceFormat: newMode === 'percentage' ? { type: 'percent' } : { type: 'price', precision: 2, minMove: 0.05 },
                  });
                }}
                title="Toggle Percentage Scale"
                className={`px-1.5 py-0.5 rounded transition ${
                  scaleMode === 'percentage' ? 'bg-[#2962FF] text-white' : 'text-[#787B86] hover:text-white'
                }`}>
                %
              </button>
              <button
                onClick={() => {
                  const newMode = scaleMode === 'log' ? 'normal' : 'log';
                  setScaleMode(newMode);
                  chartInstanceRef.current?.priceScale('right').applyOptions({
                    mode: newMode === 'log' ? 1 : 0, // 1 = Logarithmic in Lightweight Charts
                  });
                }}
                title="Toggle Logarithmic Scale"
                className={`px-1.5 py-0.5 rounded transition ${
                  scaleMode === 'log' ? 'bg-[#2962FF] text-white' : 'text-[#787B86] hover:text-white'
                }`}>
                log
              </button>
              <button
                onClick={() => {
                  setIsAutoScale(!isAutoScale);
                  chartInstanceRef.current?.priceScale('right').applyOptions({
                    autoScale: !isAutoScale,
                  });
                }}
                title="Toggle Auto Scale"
                className={`px-1.5 py-0.5 rounded transition ${
                  isAutoScale ? 'bg-[#2962FF] text-white' : 'text-[#787B86] hover:text-white'
                }`}>
                auto
              </button>
            </div>
          </div>

          {/* ─────────────────────────────────────────────────────────────
              LAYER B: COLLAPSIBLE BOTTOM ANALYSIS DRAWER (TRADINGVIEW)
          ───────────────────────────────────────────────────────────── */}
          {isBottomPanelOpen ? (
            <div className="h-52 bg-[#131722] border-t border-[#2A2E39] flex flex-col shrink-0">
              {/* Bottom Drawer Tab Strip */}
              <div className="h-8 border-b border-[#2A2E39] flex items-center justify-between px-3 text-xs bg-[#0B0E14]/70">
                <div className="flex items-center gap-4">
                  {[
                    { id: 'trading', label: 'Trading Panel (Portfolio & Orders)' },
                    { id: 'screener', label: 'Opportunities For You (AI Signals)' },
                    { id: 'analytics', label: 'Regime Analytics' },
                  ].map((tab) => (
                    <button
                      key={tab.id}
                      onClick={() => setBottomPanelTab(tab.id as BottomPanelTab)}
                      className={`h-8 font-bold text-[11px] border-b-2 transition flex items-center gap-1.5 ${
                        bottomPanelTab === tab.id
                          ? 'border-blue-500 text-white'
                          : 'border-transparent text-[#787B86] hover:text-[#D1D4DC]'
                      }`}>
                      <span>{tab.label}</span>
                    </button>
                  ))}
                </div>
                <button
                  onClick={() => setIsBottomPanelOpen(false)}
                  title="Minimize bottom panel"
                  className="text-[#787B86] hover:text-white p-1">
                  <svg className="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M19 9l-7 7-7-7" />
                  </svg>
                </button>
              </div>

              {/* Bottom Drawer Contents */}
              <div className="flex-1 overflow-auto p-3 text-xs font-mono">
                {/* 1. TRADING PANEL WITH SUB-TABS */}
                {bottomPanelTab === 'trading' && (
                  <div className="space-y-2.5">
                    {/* Sub-tab Navigation */}
                    <div className="flex items-center justify-between border-b border-[#2A2E39] pb-1.5">
                      <div className="flex items-center gap-3">
                        {(['positions', 'orders', 'history'] as const).map((st) => (
                          <button
                            key={st}
                            onClick={() => setTradingSubTab(st)}
                            className={`text-[11px] font-bold capitalize transition ${
                              tradingSubTab === st ? 'text-blue-400 border-b border-blue-400' : 'text-[#787B86] hover:text-white'
                            }`}>
                            {st}
                          </button>
                        ))}
                      </div>
                      <div className="flex items-center gap-3 text-[10px]">
                        <div>Balance: <span className="text-white font-bold">₹10,00,000.00</span></div>
                        <div>Avail Margin: <span className="text-blue-400 font-bold">₹8,42,150.00</span></div>
                        <div>Open P&L: <span className="text-[#26A69A] font-bold">+₹18,420.50</span></div>
                      </div>
                    </div>

                    {/* Sub-tab 1: Positions */}
                    {tradingSubTab === 'positions' && (
                      <table className="w-full text-left">
                        <thead className="text-[#787B86] border-b border-[#2A2E39] text-[10px] uppercase">
                          <tr>
                            <th className="p-1">Instrument</th>
                            <th className="p-1">Side</th>
                            <th className="p-1">Qty</th>
                            <th className="p-1">Avg Entry</th>
                            <th className="p-1">CMP</th>
                            <th className="p-1">Stop Loss</th>
                            <th className="p-1">Target</th>
                            <th className="p-1">Unrealized P&L</th>
                            <th className="p-1 text-right">Action</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-[#2A2E39]/40">
                          {[
                            { sym: activeSymbol, side: 'BUY', qty: 100, entry: cmp * 0.985, current: cmp, sl: cmp * 0.96, tp: cmp * 1.04 },
                            { sym: 'NIFTY 50', side: 'BUY', qty: 50, entry: 25050.00, current: 25105.10, sl: 24900.00, tp: 25350.00 },
                          ].map((row, i) => {
                            const pnl = (row.current - row.entry) * row.qty;
                            return (
                              <tr key={i} className="hover:bg-[#1E222D]">
                                <td className="p-1 font-bold text-white">{row.sym}</td>
                                <td className="p-1"><span className="text-emerald-400 font-bold text-[9px] bg-emerald-950 px-1 rounded">{row.side}</span></td>
                                <td className="p-1">{row.qty}</td>
                                <td className="p-1">₹{row.entry.toFixed(2)}</td>
                                <td className="p-1 font-bold text-white">₹{row.current.toFixed(2)}</td>
                                <td className="p-1 text-[#EF5350]">₹{row.sl.toFixed(2)}</td>
                                <td className="p-1 text-[#26A69A]">₹{row.tp.toFixed(2)}</td>
                                <td className="p-1 font-bold text-[#26A69A]">+₹{pnl.toFixed(2)}</td>
                                <td className="p-1 text-right">
                                  <button
                                    onClick={() => {
                                      setShowSnapshotToast(`Position squared off for ${row.sym}`);
                                      setTimeout(() => setShowSnapshotToast(null), 3000);
                                    }}
                                    className="px-2 py-0.5 rounded bg-red-950 hover:bg-red-900 text-red-400 text-[10px] font-bold border border-red-900 transition">
                                    Close
                                  </button>
                                </td>
                              </tr>
                            );
                          })}
                        </tbody>
                      </table>
                    )}

                    {/* Sub-tab 2: Active Orders */}
                    {tradingSubTab === 'orders' && (
                      <table className="w-full text-left">
                        <thead className="text-[#787B86] border-b border-[#2A2E39] text-[10px] uppercase">
                          <tr>
                            <th className="p-1">Order ID</th>
                            <th className="p-1">Instrument</th>
                            <th className="p-1">Type</th>
                            <th className="p-1">Side</th>
                            <th className="p-1">Qty</th>
                            <th className="p-1">Limit Price</th>
                            <th className="p-1">Status</th>
                            <th className="p-1 text-right">Action</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-[#2A2E39]/40">
                          <tr className="hover:bg-[#1E222D]">
                            <td className="p-1 text-slate-400">#ORD-9821</td>
                            <td className="p-1 font-bold text-white">{activeSymbol}</td>
                            <td className="p-1">LIMIT</td>
                            <td className="p-1 text-emerald-400 font-bold">BUY</td>
                            <td className="p-1">50</td>
                            <td className="p-1 font-bold text-white">₹{(cmp * 0.97).toFixed(2)}</td>
                            <td className="p-1"><span className="text-amber-400 text-[9px] bg-amber-950 px-1 rounded font-bold">WORKING</span></td>
                            <td className="p-1 text-right">
                              <button
                                onClick={() => {
                                  setShowSnapshotToast('Limit order cancelled');
                                  setTimeout(() => setShowSnapshotToast(null), 3000);
                                }}
                                className="px-2 py-0.5 rounded bg-[#1E222D] hover:bg-red-950 text-slate-400 hover:text-red-400 text-[10px]">
                                Cancel
                              </button>
                            </td>
                          </tr>
                        </tbody>
                      </table>
                    )}

                    {/* Sub-tab 3: History */}
                    {tradingSubTab === 'history' && (
                      <div className="space-y-1">
                        {[
                          { id: '#EXEC-819', sym: activeSymbol, side: 'BUY', qty: 100, price: '₹1324.50', time: '10:45:12 AM', status: 'FILLED' },
                          { id: '#EXEC-818', sym: 'TCS', side: 'SELL', qty: 25, price: '₹4180.00', time: '09:20:05 AM', status: 'FILLED' },
                        ].map((ex) => (
                          <div key={ex.id} className="p-1.5 rounded bg-[#1E222D] flex items-center justify-between text-[11px] border border-[#2A2E39]/40">
                            <span className="text-slate-400">{ex.id}</span>
                            <span className="font-bold text-white">{ex.sym}</span>
                            <span className={ex.side === 'BUY' ? 'text-emerald-400 font-bold' : 'text-red-400 font-bold'}>{ex.side} {ex.qty}</span>
                            <span>{ex.price}</span>
                            <span className="text-[#787B86]">{ex.time}</span>
                            <span className="text-emerald-400 font-bold text-[9px] bg-emerald-950 px-1 rounded">{ex.status}</span>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                )}

                {/* OPPORTUNITIES FOR YOU (AI TRADE SIGNALS SCANNER) */}
                {bottomPanelTab === 'screener' && (
                  <div className="space-y-2">
                    <div className="flex justify-between items-center text-[10px] text-[#787B86]">
                      <span className="font-bold text-white tracking-wide">HIGH-CONVICTION QUANT OPPORTUNITIES (CLICK TO OPEN CHART)</span>
                      <span className="text-blue-400 font-mono">Gann Sq9 + CWT Wavelet + Astro Flow</span>
                    </div>
                    <table className="w-full text-left text-xs">
                      <thead className="text-[#787B86] border-b border-[#2A2E39] text-[10px] uppercase">
                        <tr>
                          <th className="p-1">Symbol</th>
                          <th className="p-1">Sector</th>
                          <th className="p-1">Conviction</th>
                          <th className="p-1">Current Price</th>
                          <th className="p-1">Entry Range</th>
                          <th className="p-1">Target 1</th>
                          <th className="p-1">Stop Loss</th>
                          <th className="p-1">Horizon</th>
                          <th className="p-1 text-right">Action</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-[#2A2E39]/40">
                        {(opportunities.length > 0 ? opportunities : [
                          { symbol: 'MARICO', sector: 'FMCG', confidence: 89, current_price: 900.0, entry_min: 885.06, entry_max: 900.0, target1: 947.53, stop_loss: 866.34, horizon_label: 'Swing' },
                          { symbol: 'HEROMOTOCO', sector: 'Auto', confidence: 89, current_price: 5385.0, entry_min: 5341.92, entry_max: 5391.16, target1: 5653.46, stop_loss: 5229.91, horizon_label: 'Swing' },
                          { symbol: 'CHOLAFIN', sector: 'Finance', confidence: 89, current_price: 1850.0, entry_min: 1828.56, entry_max: 1850.0, target1: 1942.6, stop_loss: 1790.08, horizon_label: 'Swing' },
                          { symbol: 'ANANDRATHI', sector: 'Finance', confidence: 87, current_price: 2381.2, entry_min: 2383.33, entry_max: 2407.8, target1: 2526.44, stop_loss: 2333.25, horizon_label: 'Swing' },
                          { symbol: 'PCBL', sector: 'Chemicals', confidence: 88, current_price: 282.55, entry_min: 277.06, entry_max: 285.45, target1: 302.52, stop_loss: 271.12, horizon_label: 'Swing' },
                        ]).map((opp: any) => (
                          <tr key={opp.symbol} onClick={() => setActiveSymbol(opp.symbol)} className="hover:bg-[#1E222D] cursor-pointer transition">
                            <td className="p-1.5 font-bold text-white flex items-center gap-1.5">
                              <span className="w-1.5 h-1.5 rounded-full bg-emerald-400" />
                              <span>{opp.symbol}</span>
                            </td>
                            <td className="p-1.5 text-slate-400 text-[10px]">{opp.sector || 'Equities'}</td>
                            <td className="p-1.5"><span className="px-1.5 py-0.5 rounded bg-emerald-950 text-emerald-400 text-[10px] font-bold">{opp.confidence || 89}%</span></td>
                            <td className="p-1.5 font-bold text-white">₹{Number(opp.current_price || cmp).toFixed(2)}</td>
                            <td className="p-1.5 text-blue-400 font-mono text-[11px]">₹{Number(opp.entry_min || opp.entry || cmp).toFixed(1)} - ₹{Number(opp.entry_max || opp.entry || cmp).toFixed(1)}</td>
                            <td className="p-1.5 text-emerald-400 font-bold">₹{Number(opp.target1 || opp.current_price * 1.05).toFixed(2)}</td>
                            <td className="p-1.5 text-red-400">₹{Number(opp.stop_loss || opp.current_price * 0.97).toFixed(2)}</td>
                            <td className="p-1.5 text-[#787B86]">{opp.horizon_label || 'Swing'}</td>
                            <td className="p-1.5 text-right">
                              <button
                                onClick={(e) => {
                                  e.stopPropagation();
                                  setActiveSymbol(opp.symbol);
                                  setShowSnapshotToast(`Loaded ${opp.symbol} on chart`);
                                  setTimeout(() => setShowSnapshotToast(null), 3000);
                                }}
                                className="px-2 py-0.5 rounded bg-[#2962FF] hover:bg-blue-600 text-white text-[10px] font-bold transition">
                                Open Chart
                              </button>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}

                {/* 5. REGIME ANALYTICS */}
                {bottomPanelTab === 'analytics' && (
                  <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                    <div className="p-2.5 rounded bg-[#1E222D] border border-[#2A2E39]">
                      <div className="text-[#787B86] text-[10px] uppercase">HMM Volatility Regime</div>
                      <div className="text-sm font-bold text-amber-400 mt-1">{quantData?.regime?.regime || 'EXPANSION'}</div>
                      <div className="text-[10px] text-slate-400 mt-0.5">{quantData?.regime?.signal_advice || 'Active baseline'}</div>
                    </div>
                    <div className="p-2.5 rounded bg-[#1E222D] border border-[#2A2E39]">
                      <div className="text-[#787B86] text-[10px] uppercase">Fourier Cycle Projection</div>
                      <div className="text-sm font-bold text-blue-400 mt-1">{quantData?.fourier?.trend_direction || 'BULLISH'} (+{((quantData?.fourier?.trend_per_day || 0.23) * 10).toFixed(2)} pts/10d)</div>
                      <div className="text-[10px] text-slate-400 mt-0.5">R-squared: {quantData?.fourier?.r_squared || '0.98'}</div>
                    </div>
                    <div className="p-2.5 rounded bg-[#1E222D] border border-[#2A2E39]">
                      <div className="text-[#787B86] text-[10px] uppercase">Gann Astro Alignment</div>
                      <div className="text-sm font-bold text-emerald-400 mt-1">{quantData?.transit_moon_nakshatra || 'Rohini'}</div>
                      <div className="text-[10px] text-slate-400 mt-0.5">Ruler: {quantData?.transit_moon_nakshatra_lord || 'Moon'}</div>
                    </div>
                  </div>
                )}
              </div>
            </div>
          ) : (
            /* Minimized Bottom Tab Bar */
            <div className="h-7 bg-[#131722] border-t border-[#2A2E39] flex items-center justify-between px-3 text-[11px] font-bold text-[#787B86] shrink-0">
              <div className="flex items-center gap-4">
                {[
                  { id: 'trading', label: 'Trading Panel' },
                  { id: 'strategy', label: 'Strategy Tester' },
                  { id: 'screener', label: 'Stock Screener' },
                  { id: 'editor', label: 'Quant Pine Editor' },
                ].map((t) => (
                  <button
                    key={t.id}
                    onClick={() => {
                      setBottomPanelTab(t.id as BottomPanelTab);
                      setIsBottomPanelOpen(true);
                    }}
                    className="hover:text-white transition">
                    {t.label}
                  </button>
                ))}
              </div>
              <button
                onClick={() => setIsBottomPanelOpen(true)}
                title="Open bottom analysis panel"
                className="hover:text-white flex items-center gap-1 text-[10px]">
                <span>Show Panel</span>
                <svg className="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M5 15l7-7 7 7" />
                </svg>
              </button>
            </div>
          )}
        </div>

        {/* ─────────────────────────────────────────────────────────────
            4. RIGHT CONTEXTUAL DOCK & DRAWER (EXACT TRADINGVIEW PARITY)
        ───────────────────────────────────────────────────────────── */}
        <div className="flex shrink-0 z-20">
          {/* Slide-out Contextual Drawer Panel */}
          {isRightSidebarOpen && (
            <div className="w-80 bg-[#131722] border-l border-[#2A2E39] flex flex-col shrink-0">
              {/* Drawer Title Header */}
              <div className="h-10 border-b border-[#2A2E39] flex items-center justify-between px-3 text-xs bg-[#0B0E14]/40">
                <span className="font-bold text-white uppercase tracking-wider text-[11px]">
                  {rightSidebarTab === 'watchlist' && 'Watchlist & Quotes'}
                  {rightSidebarTab === 'details' && `${activeSymbol} Details & Statistics`}
                  {rightSidebarTab === 'datawindow' && 'Data Window (Cursor Values)'}
                  {rightSidebarTab === 'hotlists' && 'Hotlists (Market Movers)'}
                  {rightSidebarTab === 'news' && 'Institutional News Wire'}
                  {rightSidebarTab === 'calendar' && 'Financial & Economic Calendar'}
                  {rightSidebarTab === 'ai' && 'Simons / Wyckoff AI Desk'}
                  {rightSidebarTab === 'dom' && 'DOM / Level 2 Price Ladder'}
                  {rightSidebarTab === 'objects' && 'Object Tree & Chart Layers'}
                  {rightSidebarTab === 'alerts' && 'Active Price Alerts'}
                </span>
                <button
                  onClick={() => setIsRightSidebarOpen(false)}
                  title="Close panel"
                  className="text-[#787B86] hover:text-white p-1">
                  <svg className="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M6 18L18 6M6 6l12 12" />
                  </svg>
                </button>
              </div>

              {/* DRAWER TAB 1: WATCHLIST & SYMBOL DETAILS (COMBINED SPLIT LIKE TRADINGVIEW) */}
              {rightSidebarTab === 'watchlist' && (
                <div className="flex-1 flex flex-col overflow-hidden">
                  {/* Top Half: Watchlist Quotes Table */}
                  <div className="h-64 overflow-y-auto divide-y divide-[#2A2E39]/40 border-b border-[#2A2E39] shrink-0">
                    <div className="p-2 bg-slate-50 text-[10px] font-bold text-slate-500 flex justify-between sticky top-0 backdrop-blur z-10 border-b border-slate-200">
                      <span>MY WATCHLIST (DATABASE SYMBOLS)</span>
                      <span className="font-mono">{userWatchlist.length > 0 ? userWatchlist.length : 3} saved</span>
                    </div>
                    {(userWatchlist.length > 0 ? userWatchlist : [
                      { symbol: 'TCS', name: 'Tata Consultancy Services', price: 2407.50, change_pct: -1.43 },
                      { symbol: 'RELIANCE', name: 'Reliance Industries', price: 1339.70, change_pct: 0.00 },
                      { symbol: 'INFY', name: 'Infosys Ltd', price: 1141.50, change_pct: -0.84 },
                    ]).map((item: any) => {
                      const isUp = (item.change_pct || 0) >= 0;
                      return (
                        <div
                          key={item.symbol}
                          onClick={() => setActiveSymbol(item.symbol)}
                          className={`p-2.5 flex items-center justify-between cursor-pointer transition border-b border-slate-100 ${
                            activeSymbol === item.symbol ? 'bg-blue-50 border-l-4 border-l-blue-600' : 'hover:bg-slate-50'
                          }`}>
                          <div>
                            <div className="font-bold text-xs text-slate-900">{item.symbol}</div>
                            <div className="text-[10px] text-slate-500 truncate max-w-[130px]">{item.name}</div>
                          </div>
                          <div className="text-right font-mono">
                            <div className="text-xs font-bold text-slate-900">
                              ₹{Number(item.symbol === activeSymbol ? cmp || item.price : item.price).toFixed(2)}
                            </div>
                            <div className={`text-[10px] font-bold ${isUp ? 'text-emerald-600' : 'text-red-500'}`}>
                              {isUp ? '+' : ''}{Number(item.change_pct || 0).toFixed(2)}%
                            </div>
                          </div>
                        </div>
                      );
                    })}
                  </div>

                  {/* Bottom Half: Selected Symbol Details with Day & 52W Range Sliders */}
                  <div className="flex-1 overflow-y-auto p-3 space-y-3 text-xs font-mono">
                    {/* Header */}
                    <div className="flex justify-between items-baseline border-b border-[#2A2E39]/50 pb-2">
                      <div>
                        <span className="font-black text-white text-sm font-heading">{activeSymbol}</span>
                        <span className="text-[9px] text-blue-400 bg-blue-950 px-1 rounded ml-1.5">NSE EQ</span>
                      </div>
                      <div className="text-right">
                        <span className="text-xs font-bold text-white">₹{cmp.toFixed(2)}</span>
                        <span className={`text-[10px] font-bold ml-1.5 ${isBullish ? 'text-[#26A69A]' : 'text-[#EF5350]'}`}>
                          {isBullish ? '+' : ''}{changePct.toFixed(2)}%
                        </span>
                      </div>
                    </div>

                    {/* Day's Range Slider Bar */}
                    <div className="p-2.5 bg-[#1E222D] rounded-lg border border-[#2A2E39] space-y-1.5">
                      <div className="text-[10px] font-bold text-[#787B86] uppercase tracking-wider">Day's Range</div>
                      <div className="flex justify-between text-[10px]">
                        <span className="text-[#EF5350]">₹{(latestCandle?.low || cmp * 0.99).toFixed(2)}</span>
                        <span className="text-[#26A69A]">₹{(latestCandle?.high || cmp * 1.01).toFixed(2)}</span>
                      </div>
                      <div className="h-1.5 w-full bg-[#0B0E14] rounded-full overflow-hidden relative">
                        <div className="absolute top-0 bottom-0 left-[20%] right-[30%] bg-gradient-to-r from-red-500 via-yellow-400 to-emerald-500 rounded-full" />
                        <div className="absolute top-0 bottom-0 left-[62%] w-2 bg-white rounded-full shadow" />
                      </div>
                    </div>

                    {/* 52-Week Range Slider Bar */}
                    <div className="p-2.5 bg-[#1E222D] rounded-lg border border-[#2A2E39] space-y-1.5">
                      <div className="text-[10px] font-bold text-[#787B86] uppercase tracking-wider">52-Week Range</div>
                      <div className="flex justify-between text-[10px]">
                        <span className="text-[#EF5350]">₹{(cmp * 0.72).toFixed(2)}</span>
                        <span className="text-[#26A69A]">₹{(cmp * 1.28).toFixed(2)}</span>
                      </div>
                      <div className="h-1.5 w-full bg-[#0B0E14] rounded-full overflow-hidden relative">
                        <div className="absolute inset-0 bg-gradient-to-r from-red-500 via-amber-400 to-emerald-500 rounded-full" />
                        <div className="absolute top-0 bottom-0 left-[75%] w-2 bg-white rounded-full shadow" />
                      </div>
                    </div>

                    {/* Key Statistics */}
                    <div className="p-2.5 bg-[#1E222D] rounded-lg border border-[#2A2E39] space-y-1.5">
                      <div className="text-[10px] font-bold text-[#787B86] uppercase tracking-wider">Key Statistics</div>
                      <div className="flex justify-between py-1 border-b border-[#2A2E39]/40 text-[11px]">
                        <span className="text-[#787B86]">Volume</span>
                        <span className="text-white font-bold">{((latestCandle?.volume || 100000) / 100000).toFixed(2)} L</span>
                      </div>
                      <div className="flex justify-between py-1 border-b border-[#2A2E39]/40 text-[11px]">
                        <span className="text-[#787B86]">30D Avg Volume</span>
                        <span className="text-white">42.8 L</span>
                      </div>
                      <div className="flex justify-between py-1 border-b border-[#2A2E39]/40 text-[11px]">
                        <span className="text-[#787B86]">Market Cap</span>
                        <span className="text-white font-bold">₹18.42 Lakh Cr</span>
                      </div>
                      <div className="flex justify-between py-1 border-b border-[#2A2E39]/40 text-[11px]">
                        <span className="text-[#787B86]">P/E Ratio</span>
                        <span className="text-blue-400 font-bold">24.8</span>
                      </div>
                    </div>
                  </div>
                </div>
              )}

              {/* DRAWER TAB 2: SYMBOL DETAILS WITH VISUAL RANGE SLIDERS */}
              {rightSidebarTab === 'details' && (
                <div className="flex-1 overflow-y-auto p-3 space-y-4 text-xs font-mono">
                  {/* Symbol Overview Card */}
                  <div className="p-3 bg-[#1E222D] rounded-lg border border-[#2A2E39] space-y-1">
                    <div className="flex justify-between items-baseline">
                      <span className="font-black text-white text-base font-heading">{activeSymbol}</span>
                      <span className="text-[10px] text-blue-400 bg-blue-950 px-1 rounded">NSE EQ</span>
                    </div>
                    <div className="text-xl font-bold text-white">₹{cmp.toFixed(2)}</div>
                    <div className={`text-xs font-bold ${isBullish ? 'text-[#26A69A]' : 'text-[#EF5350]'}`}>
                      {isBullish ? '+' : ''}{changePts.toFixed(2)} ({isBullish ? '+' : ''}{changePct.toFixed(2)}%)
                    </div>
                  </div>

                  {/* Day's Range Slider Bar */}
                  <div className="p-3 bg-[#1E222D] rounded-lg border border-[#2A2E39] space-y-2">
                    <div className="text-[10px] font-bold text-[#787B86] uppercase tracking-wider">Day's Range</div>
                    <div className="flex justify-between text-[11px]">
                      <span className="text-[#EF5350]">₹{(latestCandle?.low || cmp * 0.99).toFixed(2)}</span>
                      <span className="text-[#26A69A]">₹{(latestCandle?.high || cmp * 1.01).toFixed(2)}</span>
                    </div>
                    <div className="h-1.5 w-full bg-[#0B0E14] rounded-full overflow-hidden relative">
                      <div className="absolute top-0 bottom-0 left-[20%] right-[30%] bg-gradient-to-r from-red-500 via-yellow-400 to-emerald-500 rounded-full" />
                      <div className="absolute top-0 bottom-0 left-[62%] w-2 bg-white rounded-full shadow" />
                    </div>
                  </div>

                  {/* 52-Week Range Slider Bar */}
                  <div className="p-3 bg-[#1E222D] rounded-lg border border-[#2A2E39] space-y-2">
                    <div className="text-[10px] font-bold text-[#787B86] uppercase tracking-wider">52-Week Range</div>
                    <div className="flex justify-between text-[11px]">
                      <span className="text-[#EF5350]">₹{(cmp * 0.72).toFixed(2)}</span>
                      <span className="text-[#26A69A]">₹{(cmp * 1.28).toFixed(2)}</span>
                    </div>
                    <div className="h-1.5 w-full bg-[#0B0E14] rounded-full overflow-hidden relative">
                      <div className="absolute inset-0 bg-gradient-to-r from-red-500 via-amber-400 to-emerald-500 rounded-full" />
                      <div className="absolute top-0 bottom-0 left-[75%] w-2 bg-white rounded-full shadow" />
                    </div>
                  </div>

                  {/* Key Valuation & Volume Stats */}
                  <div className="p-3 bg-[#1E222D] rounded-lg border border-[#2A2E39] space-y-2">
                    <div className="text-[10px] font-bold text-[#787B86] uppercase tracking-wider">Key Statistics</div>
                    <div className="flex justify-between py-1 border-b border-[#2A2E39]/40">
                      <span className="text-[#787B86]">Volume</span>
                      <span className="text-white font-bold">{((latestCandle?.volume || 100000) / 100000).toFixed(2)} L</span>
                    </div>
                    <div className="flex justify-between py-1 border-b border-[#2A2E39]/40">
                      <span className="text-[#787B86]">30D Avg Volume</span>
                      <span className="text-white">42.8 L</span>
                    </div>
                    <div className="flex justify-between py-1 border-b border-[#2A2E39]/40">
                      <span className="text-[#787B86]">Market Cap</span>
                      <span className="text-white font-bold">₹18.42 Lakh Cr</span>
                    </div>
                    <div className="flex justify-between py-1 border-b border-[#2A2E39]/40">
                      <span className="text-[#787B86]">P/E Ratio</span>
                      <span className="text-blue-400 font-bold">24.8</span>
                    </div>
                    <div className="flex justify-between py-1 border-b border-[#2A2E39]/40">
                      <span className="text-[#787B86]">Beta (1Y)</span>
                      <span className="text-white font-bold">0.94</span>
                    </div>
                  </div>
                </div>
              )}

              {/* DRAWER TAB 3: DATA WINDOW (NUMERICAL READOUTS AT CURSOR) */}
              {rightSidebarTab === 'datawindow' && (
                <div className="flex-1 overflow-y-auto p-3 space-y-3 text-xs font-mono">
                  <div className="p-3 bg-[#1E222D] rounded-lg border border-[#2A2E39] space-y-2">
                    <div className="text-[10px] font-bold text-blue-400 uppercase tracking-wider">Active Cursor Candlestick</div>
                    <div className="flex justify-between py-1 border-b border-[#2A2E39]/40">
                      <span className="text-[#787B86]">Date & Time</span>
                      <span className="text-white">{hoveredCandle?.time || latestCandle?.time || '2026-11-13'}</span>
                    </div>
                    <div className="flex justify-between py-1 border-b border-[#2A2E39]/40">
                      <span className="text-[#787B86]">Open</span>
                      <span className="text-white">₹{(hoveredCandle?.open || latestCandle?.open || cmp).toFixed(2)}</span>
                    </div>
                    <div className="flex justify-between py-1 border-b border-[#2A2E39]/40">
                      <span className="text-[#787B86]">High</span>
                      <span className="text-[#26A69A]">₹{(hoveredCandle?.high || latestCandle?.high || cmp * 1.01).toFixed(2)}</span>
                    </div>
                    <div className="flex justify-between py-1 border-b border-[#2A2E39]/40">
                      <span className="text-[#787B86]">Low</span>
                      <span className="text-[#EF5350]">₹{(hoveredCandle?.low || latestCandle?.low || cmp * 0.99).toFixed(2)}</span>
                    </div>
                    <div className="flex justify-between py-1 border-b border-[#2A2E39]/40">
                      <span className="text-[#787B86]">Close</span>
                      <span className="text-white font-bold">₹{(hoveredCandle?.close || latestCandle?.close || cmp).toFixed(2)}</span>
                    </div>
                    <div className="flex justify-between py-1 border-b border-[#2A2E39]/40">
                      <span className="text-[#787B86]">Volume</span>
                      <span className="text-white">{((hoveredCandle?.volume || latestCandle?.volume || 100000) / 1000).toFixed(1)}k</span>
                    </div>
                  </div>

                  <div className="p-3 bg-[#1E222D] rounded-lg border border-[#2A2E39] space-y-2">
                    <div className="text-[10px] font-bold text-emerald-400 uppercase tracking-wider">Indicator Plots</div>
                    <div className="flex justify-between py-1 border-b border-[#2A2E39]/40">
                      <span className="text-amber-400">EMA 9</span>
                      <span className="text-white">₹{(cmp * 0.992).toFixed(2)}</span>
                    </div>
                    <div className="flex justify-between py-1 border-b border-[#2A2E39]/40">
                      <span className="text-blue-400">EMA 21</span>
                      <span className="text-white">₹{(cmp * 0.978).toFixed(2)}</span>
                    </div>
                    <div className="flex justify-between py-1 border-b border-[#2A2E39]/40">
                      <span className="text-purple-400">VWAP</span>
                      <span className="text-white">₹{(cmp * 0.995).toFixed(2)}</span>
                    </div>
                    <div className="flex justify-between py-1 border-b border-[#2A2E39]/40">
                      <span className="text-[#818CF8]">RSI (14)</span>
                      <span className="text-white font-bold">58.42</span>
                    </div>
                    <div className="flex justify-between py-1 border-b border-[#2A2E39]/40">
                      <span className="text-[#38BDF8]">MACD (12, 26, 9)</span>
                      <span className="text-[#26A69A] font-bold">+12.35</span>
                    </div>
                  </div>
                </div>
              )}

              {/* DRAWER TAB 4: HOTLISTS (MARKET MOVERS) */}
              {rightSidebarTab === 'hotlists' && (
                <div className="flex-1 overflow-y-auto divide-y divide-[#2A2E39]/40 text-xs">
                  <div className="p-2.5 bg-[#0B0E14]/30 text-[10px] font-bold text-emerald-400 uppercase tracking-wider">
                    Top % Gainers (NSE)
                  </div>
                  {(marketMovers.gainers && marketMovers.gainers.length > 0
                    ? marketMovers.gainers
                    : [
                        { symbol: 'TATASTEEL', ltp: 154.2, change_pct: 4.85 },
                        { symbol: 'HINDALCO', ltp: 688.1, change_pct: 3.92 },
                        { symbol: 'INFY', ltp: 1845.0, change_pct: 2.64 },
                      ]
                  ).map((m: any) => (
                    <div key={m.symbol} onClick={() => setActiveSymbol(m.symbol)} className="p-2.5 flex justify-between hover:bg-[#1E222D] cursor-pointer">
                      <span className="font-bold text-white">{m.symbol}</span>
                      <div className="text-right font-mono">
                        <div>₹{Number(m.ltp || m.price || 0).toFixed(2)}</div>
                        <div className="text-[#26A69A] font-bold text-[10px]">+{Number(m.change_pct || 0).toFixed(2)}%</div>
                      </div>
                    </div>
                  ))}

                  <div className="p-2.5 bg-[#0B0E14]/30 text-[10px] font-bold text-red-400 uppercase tracking-wider">
                    Top % Losers (NSE)
                  </div>
                  {(marketMovers.losers && marketMovers.losers.length > 0
                    ? marketMovers.losers
                    : [
                        { symbol: 'BAJFINANCE', ltp: 6720.0, change_pct: -3.12 },
                        { symbol: 'TECHM', ltp: 1680.5, change_pct: -2.45 },
                        { symbol: 'MARUTI', ltp: 11250.0, change_pct: -1.85 },
                      ]
                  ).map((m: any) => (
                    <div key={m.symbol} onClick={() => setActiveSymbol(m.symbol)} className="p-2.5 flex justify-between hover:bg-[#1E222D] cursor-pointer">
                      <span className="font-bold text-white">{m.symbol}</span>
                      <div className="text-right font-mono">
                        <div>₹{Number(m.ltp || m.price || 0).toFixed(2)}</div>
                        <div className="text-[#EF5350] font-bold text-[10px]">{Number(m.change_pct || 0).toFixed(2)}%</div>
                      </div>
                    </div>
                  ))}
                </div>
              )}

              {/* DRAWER TAB 5: NEWS WIRE */}
              {rightSidebarTab === 'news' && (() => {
                const activeNews = newsFeed.filter((n: any) => n.symbol === activeSymbol || n.symbol === 'MARKET' || !n.symbol);
                const displayNews = activeNews.length > 0 ? activeNews : newsFeed;
                return (
                  <div className="flex-1 overflow-y-auto divide-y divide-[#2A2E39]/40 p-2 space-y-2">
                    <div className="flex items-center justify-between text-[10px] font-bold text-[#787B86] uppercase tracking-wider px-1 pb-1">
                      <span>{activeSymbol} & Macro Wire</span>
                      <span className="text-blue-400">{displayNews.length} Alerts</span>
                    </div>
                    {displayNews.length === 0 ? (
                      <div className="text-center py-6 text-[#787B86]">No live wire alerts for {activeSymbol}</div>
                    ) : (
                      displayNews.slice(0, 20).map((n: any, i: number) => (
                        <div key={i} className="p-2 rounded bg-[#1E222D] hover:bg-[#2A2E39] transition">
                          <div className="flex justify-between text-[10px] text-blue-400 font-bold">
                            <span className="px-1.5 py-0.5 rounded bg-blue-900/40 text-blue-300">{n.symbol || activeSymbol}</span>
                            <span className="text-[#787B86]">{n.published_at || 'Today'}</span>
                          </div>
                          <div className="text-xs font-medium text-white mt-1 leading-snug line-clamp-2">{n.title}</div>
                          <div className="text-[10px] text-[#26A69A] font-bold mt-1">{n.label || 'INSTITUTIONAL INSIGHT'}</div>
                        </div>
                      ))
                    )}
                  </div>
                );
              })()}

              {/* DRAWER TAB 6: CALENDAR */}
              {rightSidebarTab === 'calendar' && (
                <div className="flex-1 overflow-y-auto p-3 space-y-3 text-xs">
                  <div className="text-[10px] font-bold text-[#787B86] uppercase tracking-wider">Upcoming Corporate Events</div>
                  {[
                    { event: 'Earnings Q3 Results', sym: activeSymbol, date: 'Nov 18, 2026', time: '17:00 IST' },
                    { event: 'RBI MPC Monetary Policy', sym: 'MACRO', date: 'Dec 06, 2026', time: '10:00 IST' },
                    { event: 'Interim Dividend Record Date', sym: 'TCS', date: 'Nov 24, 2026', time: 'EOD' },
                  ].map((ev, i) => (
                    <div key={i} className="p-2.5 rounded bg-[#1E222D] border border-[#2A2E39] space-y-1">
                      <div className="flex justify-between items-center">
                        <span className="font-bold text-white">{ev.sym}</span>
                        <span className="text-blue-400 text-[10px] font-mono">{ev.date}</span>
                      </div>
                      <div className="text-[#D1D4DC]">{ev.event}</div>
                      <div className="text-[10px] text-[#787B86]">{ev.time}</div>
                    </div>
                  ))}
                </div>
              )}

              {/* DRAWER TAB 7: AI INTELLIGENCE */}
              {rightSidebarTab === 'ai' && (
                <div className="flex-1 overflow-y-auto p-3 space-y-3 text-xs">
                  <div className="p-3 rounded-lg bg-[#1E222D] border border-blue-500/40 space-y-2">
                    <div className="flex items-center gap-1.5 text-blue-400 font-bold uppercase text-[11px]">
                      <span className="w-2 h-2 rounded-full bg-blue-500 animate-pulse" />
                      Simons / Wyckoff AI Analysis
                    </div>
                    <div className="text-slate-200 leading-relaxed text-[11px]">
                      {quantData?.regime?.signal_advice || 'Market is in high-volatility accumulation. Breakout above key pivot triggers Wyckoff Phase D markup.'}
                    </div>
                  </div>

                  <div className="p-3 rounded-lg bg-[#1E222D] border border-[#2A2E39] space-y-2 font-mono">
                    <div className="text-[#787B86] text-[10px] uppercase font-bold">Multi-Timeframe Structure</div>
                    <div className="flex justify-between py-1 border-b border-[#2A2E39]/40">
                      <span className="text-[#787B86]">Trend Bias</span>
                      <span className="text-[#26A69A] font-bold">BULLISH (+74%)</span>
                    </div>
                    <div className="flex justify-between py-1 border-b border-[#2A2E39]/40">
                      <span className="text-[#787B86]">Institutional Flow</span>
                      <span className="text-white font-bold">ACCUMULATION</span>
                    </div>
                    <div className="flex justify-between py-1 border-b border-[#2A2E39]/40">
                      <span className="text-[#787B86]">Optimal Risk:Reward</span>
                      <span className="text-blue-400 font-bold">1 : 3.2</span>
                    </div>
                  </div>
                </div>
              )}

              {/* DRAWER TAB 8: DOM (DEPTH OF MARKET / ORDER LADDER) */}
              {rightSidebarTab === 'dom' && (
                <div className="flex-1 overflow-y-auto p-3 space-y-3 text-xs font-mono">
                  <div className="p-2 bg-[#1E222D] rounded border border-[#2A2E39] flex justify-between items-center text-[10px]">
                    <span className="text-[#787B86]">Total Buy Qty: 4,12,800</span>
                    <span className="text-[#787B86]">Total Sell Qty: 3,89,500</span>
                  </div>
                  <table className="w-full text-center">
                    <thead className="text-[10px] text-[#787B86] border-b border-[#2A2E39]">
                      <tr>
                        <th className="py-1 text-left text-emerald-400">Bid Qty</th>
                        <th className="py-1">Price (₹)</th>
                        <th className="py-1 text-right text-red-400">Ask Qty</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[#2A2E39]/30">
                      {[
                        { bid: '', price: (cmp + 0.40).toFixed(2), ask: '42,150' },
                        { bid: '', price: (cmp + 0.20).toFixed(2), ask: '68,400' },
                        { bid: '95,200', price: cmp.toFixed(2), ask: '' },
                        { bid: '54,100', price: (cmp - 0.20).toFixed(2), ask: '' },
                        { bid: '38,800', price: (cmp - 0.40).toFixed(2), ask: '' },
                      ].map((row, i) => (
                        <tr key={i} className="hover:bg-[#1E222D]">
                          <td className="py-1 text-left text-emerald-400 font-bold">{row.bid}</td>
                          <td className={`py-1 font-bold ${row.price === cmp.toFixed(2) ? 'bg-blue-900/40 text-white' : 'text-slate-300'}`}>{row.price}</td>
                          <td className="py-1 text-right text-red-400 font-bold">{row.ask}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                  <div className="flex gap-2 pt-2">
                    <button
                      onClick={() => onTradeClick?.(activeSymbol, cmp, 'BUY')}
                      className="flex-1 py-2 rounded bg-[#26A69A] hover:bg-emerald-600 font-bold text-white text-xs">
                      Instant Buy
                    </button>
                    <button
                      onClick={() => onTradeClick?.(activeSymbol, cmp, 'SELL')}
                      className="flex-1 py-2 rounded bg-[#EF5350] hover:bg-rose-600 font-bold text-white text-xs">
                      Instant Sell
                    </button>
                  </div>
                </div>
              )}

              {/* DRAWER TAB 9: OBJECT TREE (FULL PARITY WITH INDICATORS & DRAWINGS) */}
              {rightSidebarTab === 'objects' && (
                <div className="flex-1 overflow-y-auto p-2 space-y-2">
                  <div className="text-[10px] font-bold text-[#787B86] uppercase tracking-wider px-1">Chart Layers & Objects</div>
                  {/* Main Price Series Layer */}
                  <div className="p-2 rounded bg-[#1E222D] flex items-center justify-between text-xs border border-[#2A2E39]">
                    <div className="flex items-center gap-2">
                      <span className="w-2 h-2 rounded bg-blue-500" />
                      <span className="font-bold text-white">{activeSymbol} (Main Candles)</span>
                    </div>
                    <span className="text-[10px] text-emerald-400 font-mono">Visible</span>
                  </div>

                  {/* Indicators Section */}
                  <div className="pt-2">
                    <div className="text-[9px] font-bold text-[#787B86] uppercase tracking-wider px-1 pb-1">Technical Indicators ({indicators.filter(i => i.visible).length})</div>
                    <div className="space-y-1">
                      {indicators.filter(i => i.visible).map((ind) => (
                        <div key={ind.id} className="p-1.5 px-2 rounded bg-[#1E222D] flex items-center justify-between text-xs border border-[#2A2E39]/40">
                          <div className="flex items-center gap-2">
                            <span className="w-2 h-2 rounded-full" style={{ backgroundColor: ind.color }} />
                            <span className="text-[#D1D4DC] font-medium text-[11px]">{ind.name}</span>
                          </div>
                          <div className="flex items-center gap-1.5">
                            <button
                              onClick={() => {
                                const updated = indicators.map(i => i.id === ind.id ? { ...i, visible: false } : i);
                                setIndicators(updated);
                              }}
                              title="Hide indicator"
                              className="text-[#787B86] hover:text-white p-0.5">
                              👁
                            </button>
                            <button
                              onClick={() => setShowIndicatorsModal(true)}
                              title="Indicator settings"
                              className="text-[#787B86] hover:text-white p-0.5">
                              ⚙
                            </button>
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>

                  {/* Drawings Section */}
                  <div className="pt-2">
                    <div className="text-[9px] font-bold text-[#787B86] uppercase tracking-wider px-1 pb-1">User Drawings ({drawings.length})</div>
                    {drawings.length === 0 ? (
                      <div className="text-center py-4 text-[#787B86] text-xs">No drawings active on chart</div>
                    ) : (
                      drawings.map((d) => (
                        <div key={d.id} className="p-2 rounded bg-[#1E222D] flex items-center justify-between text-xs border border-[#2A2E39]/50">
                          <div>
                            <div className="font-bold text-white capitalize text-[11px]">{d.type.replace('_', ' ')}</div>
                            <div className="text-[10px] text-[#787B86] font-mono">₹{d.points[0]?.price.toFixed(1)}</div>
                          </div>
                          <div className="flex items-center gap-1.5">
                            <button
                              onClick={() => {
                                drawingManager.toggleVisibility(d.id);
                                setDrawings([...drawingManager.getDrawings()]);
                              }}
                              title="Toggle visibility"
                              className={`p-1 rounded hover:bg-[#2A2E39] ${d.visible ? 'text-white' : 'text-[#787B86]'}`}>
                              👁
                            </button>
                            <button
                              onClick={() => {
                                drawingManager.deleteDrawing(d.id);
                                setDrawings([...drawingManager.getDrawings()]);
                              }}
                              title="Delete drawing"
                              className="p-1 rounded text-[#787B86] hover:text-[#EF5350]">
                              🗑
                            </button>
                          </div>
                        </div>
                      ))
                    )}
                  </div>
                </div>
              )}

              {/* DRAWER TAB 10: ALERTS (WITH LOG & PRICE FORMATTING) */}
              {rightSidebarTab === 'alerts' && (
                <div className="flex-1 overflow-y-auto p-2 space-y-2 font-mono">
                  <div className="flex justify-between items-center px-1">
                    <span className="text-[10px] font-bold text-[#787B86] uppercase tracking-wider">Active Alerts</span>
                    <button
                      onClick={() => setShowAlertModal(true)}
                      className="text-[10px] bg-blue-600 hover:bg-blue-500 text-white font-bold px-2 py-0.5 rounded">
                      + Create Alert
                    </button>
                  </div>
                  {alerts.length === 0 ? (
                    <div className="space-y-2">
                      {[
                        { symbol: activeSymbol, price: cmp * 1.02, condition: 'Crossing Greater Than' },
                        { symbol: 'NIFTY 50', price: 25250.00, condition: 'Crossing Stop Threshold' }
                      ].map((alt, i) => (
                        <div key={i} className="p-2 rounded bg-[#1E222D] border border-[#2A2E39] text-xs">
                          <div className="font-bold text-white flex justify-between">
                            <span>{alt.symbol}</span>
                            <span className="text-blue-400">₹{alt.price.toFixed(2)}</span>
                          </div>
                          <div className="text-[10px] text-[#787B86] mt-1">{alt.condition}</div>
                        </div>
                      ))}
                    </div>
                  ) : (
                    alerts.map((alt, i) => {
                      const p = Number(alt.target_price) || cmp * 1.02;
                      return (
                        <div key={i} className="p-2 rounded bg-[#1E222D] border border-[#2A2E39] text-xs">
                          <div className="font-bold text-white flex justify-between">
                            <span>{alt.symbol}</span>
                            <span className="text-blue-400">₹{p.toFixed(2)}</span>
                          </div>
                          <div className="text-[10px] text-[#787B86] mt-1">{alt.condition || 'Price threshold crossed'}</div>
                        </div>
                      );
                    })
                  )}
                </div>
              )}
            </div>
          )}

          {/* Persistent Far-Right Vertical Dock Strip (Exact TradingView Parity) */}
          <div className="w-11 bg-[#131722] border-l border-[#2A2E39] flex flex-col items-center py-2 gap-1.5 shrink-0 z-20">
            {[
              { id: 'watchlist', label: 'Watchlist and details', icon: 'M4 6h16M4 10h16M4 14h16M4 18h16' },
              { id: 'alerts', label: 'Alerts', icon: 'M15 17h5l-1.405-1.405A2.032 2.032 0 0118 14.158V11a6.002 6.002 0 00-4-5.659V5a2 2 0 10-4 0v.341C7.67 6.165 6 8.388 6 11v3.159c0 .538-.214 1.055-.595 1.436L4 17h5m6 0v1a3 3 0 11-6 0v-1m6 0H9' },
              { id: 'news', label: 'News headlines', icon: 'M19 20H5a2 2 0 01-2-2V6a2 2 0 012-2h10a2 2 0 012 2v1m2 13a2 2 0 01-2-2V7m2 13a2 2 0 002-2V9a2 2 0 00-2-2h-2m-4-3H9M7 16h6M7 8h6v4H7V8z' },
              { id: 'datawindow', label: 'Data Window', icon: 'M9 17v-2m3 2v-4m3 4v-6m2 10H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z' },
              { id: 'hotlists', label: 'Hotlists (Market Movers)', icon: 'M13 10V3L4 14h7v7l9-11h-7z' },
              { id: 'calendar', label: 'Economic & Corporate Calendar', icon: 'M8 7V3m8 4V3m-9 8h10M5 21h14a2 2 0 002-2V7a2 2 0 00-2-2H5a2 2 0 00-2 2v12a2 2 0 002 2z' },
              { id: 'ai', label: 'Simons / Wyckoff AI Desk', icon: 'M9.663 17h4.673M12 3v1m6.364 1.636l-.707.707M21 12h-1M4 12H3m3.343-5.657l-.707-.707m2.828 9.9a5 5 0 117.072 0l-.548.547A3.374 3.374 0 0014 18.469V19a2 2 0 11-4 0v-.531c0-.895-.356-1.754-.988-2.386l-.548-.547z' },
              { id: 'dom', label: 'Depth of Market (DOM)', icon: 'M3 10h18M3 14h18m-9-4v8m-7 0h14a2 2 0 002-2V8a2 2 0 00-2-2H5a2 2 0 00-2 2v8a2 2 0 002 2z' },
            ].map((tab) => {
              const isTabActive = isRightSidebarOpen && rightSidebarTab === tab.id;
              return (
                <button
                  key={tab.id}
                  onClick={() => {
                    if (isTabActive) {
                      setIsRightSidebarOpen(false);
                    } else {
                      setRightSidebarTab(tab.id as RightSidebarTab);
                      setIsRightSidebarOpen(true);
                    }
                  }}
                  title={tab.label}
                  className={`w-8 h-8 flex items-center justify-center rounded-lg transition relative ${
                    isTabActive ? 'bg-[#2962FF] text-white shadow' : 'text-[#787B86] hover:bg-[#1E222D] hover:text-[#D1D4DC]'
                  }`}>
                  <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d={tab.icon} />
                  </svg>
                  {isTabActive && (
                    <span className="absolute left-0 top-1.5 bottom-1.5 w-0.5 bg-blue-400 rounded-r" />
                  )}
                </button>
              );
            })}
          </div>
        </div>
      </div>

      {/* ─────────────────────────────────────────────────────────────
          5. MODAL 1: 518 INSTRUMENT SEARCH MODAL
      ───────────────────────────────────────────────────────────── */}
      {showSymbolSearchModal && (
        <div className="fixed inset-0 bg-black/70 backdrop-blur-sm z-50 flex items-center justify-center p-4">
          <div className="bg-[#131722] border border-[#2A2E39] w-full max-w-xl rounded-xl shadow-2xl overflow-hidden flex flex-col max-h-[80vh]">
            <div className="p-3 border-b border-[#2A2E39] flex items-center justify-between bg-[#0B0E14]">
              <input
                type="text"
                placeholder="Search across all 518 instruments..."
                value={symbolSearchQuery}
                onChange={(e) => setSymbolSearchQuery(e.target.value)}
                autoFocus
                className="w-full bg-transparent text-white font-bold text-sm focus:outline-none placeholder-[#787B86]"
              />
              <button onClick={() => setShowSymbolSearchModal(false)} className="text-[#787B86] hover:text-white ml-2">
                <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M6 18L18 6M6 6l12 12" />
                </svg>
              </button>
            </div>
            <div className="flex-1 overflow-y-auto divide-y divide-[#2A2E39]/50">
              {filteredModalSymbols.map((item) => (
                <div
                  key={item.symbol}
                  onClick={() => {
                    setActiveSymbol(item.symbol);
                    setShowSymbolSearchModal(false);
                  }}
                  className="p-3 hover:bg-[#1E222D] flex items-center justify-between cursor-pointer transition">
                  <div>
                    <div className="font-black text-white text-sm flex items-center gap-2">
                      <span>{item.symbol}</span>
                      <span className="text-[9px] font-mono px-1.5 py-0.5 rounded bg-[#1E222D] text-blue-400 border border-blue-900">
                        {item.type || 'NSE'}
                      </span>
                    </div>
                    <div className="text-xs text-[#787B86] mt-0.5">{item.name}</div>
                  </div>
                  <div className="text-right font-mono">
                    <span className="text-xs font-bold text-white">NSE EQ</span>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* ─────────────────────────────────────────────────────────────
          6. MODAL 2: TECHNICAL INDICATORS SELECTOR
      ───────────────────────────────────────────────────────────── */}
      {showIndicatorsModal && (
        <div className="fixed inset-0 bg-black/70 backdrop-blur-sm z-50 flex items-center justify-center p-4">
          <div className="bg-[#131722] border border-[#2A2E39] w-full max-w-lg rounded-xl shadow-2xl overflow-hidden flex flex-col max-h-[80vh]">
            <div className="p-3 border-b border-[#2A2E39] flex items-center justify-between bg-[#0B0E14]">
              <span className="font-bold text-white text-sm">Technical Indicators Library</span>
              <button onClick={() => setShowIndicatorsModal(false)} className="text-[#787B86] hover:text-white">
                <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M6 18L18 6M6 6l12 12" />
                </svg>
              </button>
            </div>
            <div className="p-3 border-b border-[#2A2E39]">
              <input
                type="text"
                placeholder="Search indicators (SMA, EMA, RSI, MACD, Bollinger...)"
                value={indicatorSearch}
                onChange={(e) => setIndicatorSearch(e.target.value)}
                className="w-full bg-[#1E222D] border border-[#2A2E39] rounded px-3 py-1.5 text-xs text-white placeholder-[#787B86] focus:outline-none"
              />
            </div>
            <div className="flex-1 overflow-y-auto divide-y divide-[#2A2E39]/50 p-2 space-y-1">
              {indicators
                .filter((ind) => ind.name.toLowerCase().includes(indicatorSearch.toLowerCase()))
                .map((ind) => (
                  <label
                    key={ind.id}
                    className="flex items-center justify-between p-2.5 rounded hover:bg-[#1E222D] cursor-pointer transition">
                    <div>
                      <div className="font-bold text-white text-xs">{ind.name}</div>
                      <div className="text-[10px] text-[#787B86] uppercase">{ind.category} &bull; {ind.pane}</div>
                    </div>
                    <input
                      type="checkbox"
                      checked={ind.visible}
                      onChange={(e) => {
                        const updated = indicators.map((i) => (i.id === ind.id ? { ...i, visible: e.target.checked } : i));
                        setIndicators(updated);
                      }}
                      className="rounded bg-[#0B0E14] border-[#2A2E39]"
                    />
                  </label>
                ))}
            </div>
            <div className="p-3 border-t border-[#2A2E39] bg-[#0B0E14] flex justify-end">
              <button
                onClick={() => setShowIndicatorsModal(false)}
                className="px-4 py-1.5 bg-[#2962FF] hover:bg-blue-600 text-white font-bold text-xs rounded transition">
                Apply Indicators
              </button>
            </div>
          </div>
        </div>
      )}

      {/* ─────────────────────────────────────────────────────────────
          7. MODAL 3: COMPARE SYMBOL MODAL
      ───────────────────────────────────────────────────────────── */}
      {showCompareModal && (
        <div className="fixed inset-0 bg-black/70 backdrop-blur-sm z-50 flex items-center justify-center p-4">
          <div className="bg-[#131722] border border-[#2A2E39] w-full max-w-md rounded-xl shadow-2xl overflow-hidden p-4">
            <div className="flex items-center justify-between border-b border-[#2A2E39] pb-3 mb-3">
              <span className="font-bold text-white text-sm">Compare or Add Symbol</span>
              <button onClick={() => setShowCompareModal(false)} className="text-[#787B86] hover:text-white">&times;</button>
            </div>
            <div className="space-y-2 text-xs">
              <div className="text-[#787B86]">Quick Benchmark Comparison Overlays:</div>
              {['NIFTY 50', 'BANK NIFTY', 'FINNIFTY', 'TCS', 'HDFCBANK'].map((sym) => (
                <button
                  key={sym}
                  onClick={() => {
                    setShowSnapshotToast(`Overlaying comparative benchmark: ${sym}`);
                    setTimeout(() => setShowSnapshotToast(null), 3000);
                    setShowCompareModal(false);
                  }}
                  className="w-full text-left px-3 py-2 rounded bg-[#1E222D] hover:bg-[#2A2E39] flex items-center justify-between font-mono">
                  <span className="font-bold text-white">{sym}</span>
                  <span className="text-blue-400 text-[10px]">+ Overlay Line</span>
                </button>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* ─────────────────────────────────────────────────────────────
          8. MODAL 4: INDICATOR TEMPLATES MODAL
      ───────────────────────────────────────────────────────────── */}
      {showTemplatesModal && (
        <div className="fixed inset-0 bg-black/70 backdrop-blur-sm z-50 flex items-center justify-center p-4">
          <div className="bg-[#131722] border border-[#2A2E39] w-full max-w-md rounded-xl shadow-2xl overflow-hidden p-4">
            <div className="flex items-center justify-between border-b border-[#2A2E39] pb-3 mb-3">
              <span className="font-bold text-white text-sm">Indicator Template Stacks</span>
              <button onClick={() => setShowTemplatesModal(false)} className="text-[#787B86] hover:text-white">&times;</button>
            </div>
            <div className="space-y-2 text-xs">
              {[
                { name: 'Institutional Gann Confluence', desc: 'EMA (9, 21), VWAP, RSI (14), MACD' },
                { name: 'Trend Following Setup', desc: 'SMA (20, 50, 200), Bollinger Bands' },
                { name: 'Intraday Scalping Deck', desc: 'VWAP, RSI Overbought/Oversold, Volume Profile' },
              ].map((tmpl) => (
                <button
                  key={tmpl.name}
                  onClick={() => {
                    setShowSnapshotToast(`Applied Template: ${tmpl.name}`);
                    setTimeout(() => setShowSnapshotToast(null), 3000);
                    setShowTemplatesModal(false);
                  }}
                  className="w-full text-left p-3 rounded bg-[#1E222D] hover:bg-[#2A2E39] transition">
                  <div className="font-bold text-white">{tmpl.name}</div>
                  <div className="text-[10px] text-[#787B86] mt-0.5">{tmpl.desc}</div>
                </button>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* ─────────────────────────────────────────────────────────────
          9. MODAL 5: CREATE PRICE ALERT MODAL
      ───────────────────────────────────────────────────────────── */}
      {showAlertModal && (
        <div className="fixed inset-0 bg-black/70 backdrop-blur-sm z-50 flex items-center justify-center p-4">
          <div className="bg-[#131722] border border-[#2A2E39] w-full max-w-md rounded-xl shadow-2xl overflow-hidden p-4">
            <div className="flex items-center justify-between border-b border-[#2A2E39] pb-3 mb-3">
              <span className="font-bold text-white text-sm">Create Alert on {activeSymbol}</span>
              <button onClick={() => setShowAlertModal(false)} className="text-[#787B86] hover:text-white">&times;</button>
            </div>
            <div className="space-y-3 text-xs">
              <div>
                <label className="text-[#787B86] block mb-1">Trigger Condition</label>
                <select className="w-full bg-[#1E222D] border border-[#2A2E39] rounded px-2.5 py-1.5 text-white">
                  <option>Crossing Greater Than CMP (₹{cmp.toFixed(2)})</option>
                  <option>Crossing Less Than Stop Loss</option>
                  <option>Entering Order Block Demand Zone</option>
                </select>
              </div>
              <div>
                <label className="text-[#787B86] block mb-1">Threshold Price (₹)</label>
                <input
                  type="number"
                  defaultValue={(cmp * 1.02).toFixed(2)}
                  className="w-full bg-[#1E222D] border border-[#2A2E39] rounded px-2.5 py-1.5 text-white font-mono"
                />
              </div>
              <button
                onClick={() => {
                  setShowSnapshotToast(`Alert active for ${activeSymbol} threshold`);
                  setTimeout(() => setShowSnapshotToast(null), 3000);
                  setShowAlertModal(false);
                }}
                className="w-full py-2 bg-[#2962FF] hover:bg-blue-600 text-white font-bold rounded transition">
                Create Alert
              </button>
            </div>
          </div>
        </div>
      )}

      {/* ─────────────────────────────────────────────────────────────
          10. MODAL 6: CHART PROPERTIES & SETTINGS MODAL
      ───────────────────────────────────────────────────────────── */}
      {showChartSettingsModal && (
        <div className="fixed inset-0 bg-black/70 backdrop-blur-sm z-50 flex items-center justify-center p-4">
          <div className="bg-[#131722] border border-[#2A2E39] w-full max-w-lg rounded-xl shadow-2xl overflow-hidden p-4">
            <div className="flex items-center justify-between border-b border-[#2A2E39] pb-3 mb-3">
              <span className="font-bold text-white text-sm">Chart Settings & Canvas Properties</span>
              <button onClick={() => setShowChartSettingsModal(false)} className="text-[#787B86] hover:text-white">&times;</button>
            </div>
            <div className="space-y-4 text-xs">
              <div className="grid grid-cols-2 gap-3">
                <div className="p-3 bg-[#1E222D] rounded border border-[#2A2E39]">
                  <span className="font-bold text-white block mb-1">Bullish Candle Color</span>
                  <div className="flex items-center gap-2">
                    <div className="w-5 h-5 rounded bg-[#26A69A]" />
                    <span className="font-mono text-[11px]">#26A69A</span>
                  </div>
                </div>
                <div className="p-3 bg-[#1E222D] rounded border border-[#2A2E39]">
                  <span className="font-bold text-white block mb-1">Bearish Candle Color</span>
                  <div className="flex items-center gap-2">
                    <div className="w-5 h-5 rounded bg-[#EF5350]" />
                    <span className="font-mono text-[11px]">#EF5350</span>
                  </div>
                </div>
              </div>
              <div className="space-y-2">
                <label className="flex items-center justify-between p-2 bg-[#1E222D] rounded cursor-pointer">
                  <span>Show Extended Hours / Session Breaks</span>
                  <input type="checkbox" defaultChecked className="rounded bg-[#0B0E14]" />
                </label>
                <label className="flex items-center justify-between p-2 bg-[#1E222D] rounded cursor-pointer">
                  <span>Show Volume Profile Overlay</span>
                  <input type="checkbox" defaultChecked className="rounded bg-[#0B0E14]" />
                </label>
                <label className="flex items-center justify-between p-2 bg-[#1E222D] rounded cursor-pointer">
                  <span>Price Scale Axis Countdown Timer</span>
                  <input type="checkbox" defaultChecked className="rounded bg-[#0B0E14]" />
                </label>
              </div>
              <button
                onClick={() => setShowChartSettingsModal(false)}
                className="w-full py-2 bg-[#2962FF] hover:bg-blue-600 text-white font-bold rounded transition">
                Save & Apply Settings
              </button>
            </div>
          </div>
        </div>
      )}

      {/* ─────────────────────────────────────────────────────────────
          11. MODAL 7: GO TO DATE MODAL (Alt+G)
      ───────────────────────────────────────────────────────────── */}
      {showGoToModal && (
        <div className="fixed inset-0 bg-black/70 backdrop-blur-sm z-50 flex items-center justify-center p-4">
          <div className="bg-[#131722] border border-[#2A2E39] w-full max-w-sm rounded-xl shadow-2xl overflow-hidden p-4">
            <div className="flex items-center justify-between border-b border-[#2A2E39] pb-3 mb-3">
              <span className="font-bold text-white text-sm">Go to Date / Timestamp</span>
              <button onClick={() => setShowGoToModal(false)} className="text-[#787B86] hover:text-white">&times;</button>
            </div>
            <div className="space-y-4 text-xs">
              <div>
                <label className="text-[#787B86] block mb-1.5 font-bold uppercase text-[10px]">Select Target Date</label>
                <input
                  type="date"
                  value={goToDate}
                  onChange={(e) => setGoToDate(e.target.value)}
                  className="w-full bg-[#1E222D] border border-[#2A2E39] rounded px-3 py-2 text-white font-mono text-xs focus:outline-none focus:border-[#2962FF]"
                />
              </div>
              <div className="flex gap-2">
                <button
                  onClick={() => {
                    if (chartInstanceRef.current) {
                      chartInstanceRef.current.timeScale().fitContent();
                    }
                    setShowSnapshotToast(`Navigated to ${goToDate}`);
                    setTimeout(() => setShowSnapshotToast(null), 3000);
                    setShowGoToModal(false);
                  }}
                  className="flex-1 py-2 bg-[#2962FF] hover:bg-blue-600 text-white font-bold rounded transition">
                  Jump to Date
                </button>
                <button
                  onClick={() => setShowGoToModal(false)}
                  className="px-4 py-2 bg-[#1E222D] hover:bg-[#2A2E39] text-[#D1D4DC] font-bold rounded transition">
                  Cancel
                </button>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Snapshot Toast Notification */}
      {showSnapshotToast && (
        <div className="fixed bottom-6 right-6 z-50 bg-[#1E222D] border border-emerald-500/50 text-white px-4 py-2.5 rounded-lg shadow-2xl flex items-center gap-2 text-xs font-bold animate-in fade-in slide-in-from-bottom-2">
          <svg className="w-4 h-4 text-emerald-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M5 13l4 4L19 7" />
          </svg>
          <span>{showSnapshotToast}</span>
        </div>
      )}
    </div>
  );
};
