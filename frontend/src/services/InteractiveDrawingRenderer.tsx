import React from 'react';
import type { DrawingItem } from './DrawingEngine';

interface DrawingLayerProps {
  drawings: DrawingItem[];
  currentDrawing: DrawingItem | null;
  activeTool: string;
  isLockedAll: boolean;
  hideDrawings: boolean;
  width: number;
  height: number;
}

export const InteractiveDrawingRenderer: React.FC<DrawingLayerProps> = ({
  drawings,
  currentDrawing,
  hideDrawings,
  width,
  height,
}) => {
  if (hideDrawings || width === 0 || height === 0) return null;

  const allDrawings = [...drawings, ...(currentDrawing ? [currentDrawing] : [])];

  const renderSingleDrawing = (item: DrawingItem) => {
    const { id, type, points, color, lineWidth, lineStyle } = item;
    if (!points || points.length === 0) return null;

    const strokeDash = lineStyle === 'dashed' ? '6,6' : lineStyle === 'dotted' ? '2,4' : undefined;
    const p1 = points[0];
    const p2 = points.length > 1 ? points[1] : p1;

    const x1 = p1.x ?? 0;
    const y1 = p1.y ?? 0;
    const x2 = p2.x ?? x1;
    const y2 = p2.y ?? y1;

    switch (type) {
      // ─────────────────────────────────────────────────────────────
      // 1. TRENDLINES, RAYS & CHANNELS
      // ─────────────────────────────────────────────────────────────
      case 'trendline':
      case 'line_trend' as any:
      case 'line_infoline' as any:
      case 'line_trendangle' as any: {
        const dx = x2 - x1;
        const dy = y2 - y1;
        const distance = Math.hypot(dx, dy);
        const priceDelta = p2.price - p1.price;
        const pctDelta = p1.price ? ((priceDelta / p1.price) * 100).toFixed(2) : '0.00';

        return (
          <g key={id}>
            <line
              x1={x1}
              y1={y1}
              x2={x2}
              y2={y2}
              stroke={color || '#2962FF'}
              strokeWidth={lineWidth || 2}
              strokeDasharray={strokeDash}
            />
            {/* End Point Markers */}
            <circle cx={x1} cy={y1} r={4} fill="#131722" stroke={color || '#2962FF'} strokeWidth={2} />
            <circle cx={x2} cy={y2} r={4} fill="#131722" stroke={color || '#2962FF'} strokeWidth={2} />
            {/* Price & Delta Badge */}
            {points.length > 1 && distance > 20 && (
              <g transform={`translate(${(x1 + x2) / 2}, ${(y1 + y2) / 2 - 12})`}>
                <rect x={-45} y={-10} width={90} height={20} rx={4} fill="#1E222D" stroke="#2A2E39" strokeWidth={1} />
                <text x={0} y={4} textAnchor="middle" fill="#D1D4DC" fontSize={9} fontFamily="monospace" fontWeight="bold">
                  {priceDelta >= 0 ? '+' : ''}{priceDelta.toFixed(1)} ({pctDelta}%)
                </text>
              </g>
            )}
          </g>
        );
      }

      case 'line_ray' as any:
      case 'ray': {
        const dx = x2 - x1;
        const dy = y2 - y1;
        const factor = Math.max(width, height) * 2;
        const extendedX = x1 + dx * factor;
        const extendedY = y1 + dy * factor;

        return (
          <g key={id}>
            <line
              x1={x1}
              y1={y1}
              x2={extendedX}
              y2={extendedY}
              stroke={color || '#2962FF'}
              strokeWidth={lineWidth || 2}
              strokeDasharray={strokeDash}
            />
            <circle cx={x1} cy={y1} r={4} fill="#131722" stroke={color || '#2962FF'} strokeWidth={2} />
          </g>
        );
      }

      case 'line_horizontal' as any:
      case 'line_horiz_ray' as any:
      case 'horizontal_line': {
        return (
          <g key={id}>
            <line
              x1={0}
              y1={y1}
              x2={width}
              y2={y1}
              stroke={color || '#F59E0B'}
              strokeWidth={lineWidth || 2}
              strokeDasharray={strokeDash}
            />
            <rect x={width - 70} y={y1 - 10} width={68} height={20} rx={3} fill="#1E222D" stroke={color || '#F59E0B'} strokeWidth={1} />
            <text x={width - 36} y={y1 + 4} textAnchor="middle" fill="#FFFFFF" fontSize={10} fontFamily="monospace" fontWeight="bold">
              {p1.price.toFixed(2)}
            </text>
          </g>
        );
      }

      case 'line_vertical' as any:
      case 'vertical_line': {
        return (
          <g key={id}>
            <line
              x1={x1}
              y1={0}
              x2={x1}
              y2={height}
              stroke={color || '#8B5CF6'}
              strokeWidth={lineWidth || 2}
              strokeDasharray={strokeDash}
            />
            <rect x={x1 - 35} y={height - 24} width={70} height={20} rx={3} fill="#1E222D" stroke={color || '#8B5CF6'} strokeWidth={1} />
            <text x={x1} y={height - 10} textAnchor="middle" fill="#FFFFFF" fontSize={9} fontFamily="monospace">
              {p1.time}
            </text>
          </g>
        );
      }

      case 'line_parallel_channel' as any:
      case 'parallel_channel': {
        const offset = 30;
        return (
          <g key={id}>
            <line x1={x1} y1={y1} x2={x2} y2={y2} stroke={color || '#3B82F6'} strokeWidth={2} />
            <line x1={x1} y1={y1 + offset} x2={x2} y2={y2 + offset} stroke={color || '#3B82F6'} strokeWidth={2} />
            <polygon
              points={`${x1},${y1} ${x2},${y2} ${x2},${y2 + offset} ${x1},${y1 + offset}`}
              fill={color || '#3B82F6'}
              fillOpacity={0.12}
            />
          </g>
        );
      }

      // ─────────────────────────────────────────────────────────────
      // 2. FIBONACCI RETRACEMENT & GANN
      // ─────────────────────────────────────────────────────────────
      case 'fib_retrace' as any:
      case 'fib_extension' as any:
      case 'gann_box' as any:
      case 'fibonacci': {
        const levels = [
          { ratio: 0.0, label: '0.0%', color: '#787B86' },
          { ratio: 0.236, label: '23.6%', color: '#EF5350' },
          { ratio: 0.382, label: '38.2%', color: '#F59E0B' },
          { ratio: 0.5, label: '50.0%', color: '#10B981' },
          { ratio: 0.618, label: '61.8% (Golden)', color: '#2563EB' },
          { ratio: 0.786, label: '78.6%', color: '#8B5CF6' },
          { ratio: 1.0, label: '100.0%', color: '#787B86' },
        ];

        const minX = Math.min(x1, x2);
        const maxX = Math.max(x1, x2);
        const startY = y1;
        const diffY = y2 - y1;
        const startPrice = p1.price;
        const diffPrice = p2.price - p1.price;

        return (
          <g key={id}>
            {levels.map((lvl) => {
              const currentY = startY + diffY * lvl.ratio;
              const currentP = startPrice + diffPrice * lvl.ratio;
              return (
                <g key={lvl.ratio}>
                  <line
                    x1={minX}
                    y1={currentY}
                    x2={Math.max(maxX, width - 60)}
                    y2={currentY}
                    stroke={lvl.color}
                    strokeWidth={lvl.ratio === 0.618 ? 2 : 1}
                    strokeDasharray={lvl.ratio === 0.5 ? '4,4' : undefined}
                  />
                  <text
                    x={minX + 6}
                    y={currentY - 4}
                    fill={lvl.color}
                    fontSize={10}
                    fontFamily="monospace"
                    fontWeight="bold">
                    {lvl.label} - ₹{currentP.toFixed(2)}
                  </text>
                </g>
              );
            })}
            <rect
              x={minX}
              y={Math.min(startY + diffY * 0.382, startY + diffY * 0.618)}
              width={Math.max(maxX, width - 60) - minX}
              height={Math.abs(diffY * (0.618 - 0.382))}
              fill="#2563EB"
              fillOpacity={0.12}
            />
          </g>
        );
      }

      // ─────────────────────────────────────────────────────────────
      // 3. GEOMETRIC SHAPES (ORDER BLOCKS / RECTANGLES / CIRCLES)
      // ─────────────────────────────────────────────────────────────
      case 'shape_rectangle' as any:
      case 'rectangle': {
        const left = Math.min(x1, x2);
        const top = Math.min(y1, y2);
        const rectW = Math.abs(x2 - x1);
        const rectH = Math.abs(y2 - y1);
        const isBullish = p1.price <= p2.price;
        const blockColor = isBullish ? '#26A69A' : '#EF5350';

        return (
          <g key={id}>
            <rect
              x={left}
              y={top}
              width={rectW}
              height={rectH}
              fill={blockColor}
              fillOpacity={0.18}
              stroke={blockColor}
              strokeWidth={1.5}
            />
            <text
              x={left + 6}
              y={top + 14}
              fill={blockColor}
              fontSize={10}
              fontFamily="sans-serif"
              fontWeight="bold">
              {isBullish ? 'BULLISH ORDER BLOCK' : 'BEARISH SUPPLY ZONE'}
            </text>
            <circle cx={left} cy={top} r={3.5} fill="#131722" stroke={blockColor} strokeWidth={1.5} />
            <circle cx={left + rectW} cy={top + rectH} r={3.5} fill="#131722" stroke={blockColor} strokeWidth={1.5} />
          </g>
        );
      }

      case 'shape_circle' as any:
      case 'circle': {
        const radius = Math.hypot(x2 - x1, y2 - y1);
        return (
          <g key={id}>
            <circle
              cx={x1}
              cy={y1}
              r={radius}
              fill={color || '#3B82F6'}
              fillOpacity={0.15}
              stroke={color || '#3B82F6'}
              strokeWidth={2}
            />
          </g>
        );
      }

      // ─────────────────────────────────────────────────────────────
      // 4. MEASUREMENT TOOL (RULER)
      // ─────────────────────────────────────────────────────────────
      case 'ruler':
      case 'measure' as any:
      case 'pred_price_range' as any:
      case 'pred_date_price_range' as any: {
        const left = Math.min(x1, x2);
        const top = Math.min(y1, y2);
        const rectW = Math.abs(x2 - x1);
        const rectH = Math.abs(y2 - y1);
        const priceDelta = p2.price - p1.price;
        const pctDelta = p1.price ? ((priceDelta / p1.price) * 100).toFixed(2) : '0.00';
        const isPositive = priceDelta >= 0;
        const rulerColor = isPositive ? '#26A69A' : '#EF5350';

        return (
          <g key={id}>
            <rect
              x={left}
              y={top}
              width={rectW}
              height={rectH}
              fill={rulerColor}
              fillOpacity={0.15}
              stroke={rulerColor}
              strokeWidth={1.5}
              strokeDasharray="4,4"
            />
            <g transform={`translate(${left + rectW / 2}, ${top + rectH / 2})`}>
              <rect x={-65} y={-16} width={130} height={32} rx={6} fill="#1E222D" stroke={rulerColor} strokeWidth={1.5} />
              <text x={0} y={-2} textAnchor="middle" fill="#FFFFFF" fontSize={11} fontFamily="monospace" fontWeight="bold">
                {priceDelta >= 0 ? '+' : ''}{priceDelta.toFixed(2)} ({pctDelta}%)
              </text>
              <text x={0} y={10} textAnchor="middle" fill="#787B86" fontSize={9} fontFamily="sans-serif">
                Range Measurement
              </text>
            </g>
          </g>
        );
      }

      // ─────────────────────────────────────────────────────────────
      // 5. LONG & SHORT RISK/REWARD POSITION BOXES
      // ─────────────────────────────────────────────────────────────
      case 'pred_long' as any:
      case 'long_position': {
        const entryY = y1;
        const targetY = Math.min(y1, y2) - 30;
        const stopY = Math.max(y1, y2) + 20;
        const boxWidth = Math.max(80, Math.abs(x2 - x1) || 130);

        return (
          <g key={id}>
            <rect x={x1} y={targetY} width={boxWidth} height={entryY - targetY} fill="#26A69A" fillOpacity={0.25} stroke="#26A69A" strokeWidth={1} />
            <rect x={x1} y={entryY} width={boxWidth} height={stopY - entryY} fill="#EF5350" fillOpacity={0.25} stroke="#EF5350" strokeWidth={1} />
            <line x1={x1} y1={entryY} x2={x1 + boxWidth} y2={entryY} stroke="#D1D4DC" strokeWidth={2} />
            <text x={x1 + 6} y={targetY + 12} fill="#26A69A" fontSize={10} fontFamily="monospace" fontWeight="bold">
              TARGET (+{(Math.abs(p2.price - p1.price)).toFixed(1)})
            </text>
            <text x={x1 + 6} y={entryY - 4} fill="#FFFFFF" fontSize={10} fontFamily="monospace" fontWeight="bold">
              ENTRY: ₹{p1.price.toFixed(1)}
            </text>
            <text x={x1 + 6} y={stopY - 4} fill="#EF5350" fontSize={10} fontFamily="monospace" fontWeight="bold">
              STOP LOSS
            </text>
          </g>
        );
      }

      case 'pred_short' as any:
      case 'short_position': {
        const entryY = y1;
        const stopY = Math.min(y1, y2) - 20;
        const targetY = Math.max(y1, y2) + 30;
        const boxWidth = Math.max(80, Math.abs(x2 - x1) || 130);

        return (
          <g key={id}>
            <rect x={x1} y={stopY} width={boxWidth} height={entryY - stopY} fill="#EF5350" fillOpacity={0.25} stroke="#EF5350" strokeWidth={1} />
            <rect x={x1} y={entryY} width={boxWidth} height={targetY - entryY} fill="#26A69A" fillOpacity={0.25} stroke="#26A69A" strokeWidth={1} />
            <line x1={x1} y1={entryY} x2={x1 + boxWidth} y2={entryY} stroke="#D1D4DC" strokeWidth={2} />
            <text x={x1 + 6} y={stopY + 12} fill="#EF5350" fontSize={10} fontFamily="monospace" fontWeight="bold">
              STOP LOSS
            </text>
            <text x={x1 + 6} y={entryY - 4} fill="#FFFFFF" fontSize={10} fontFamily="monospace" fontWeight="bold">
              ENTRY: ₹{p1.price.toFixed(1)}
            </text>
            <text x={x1 + 6} y={targetY - 4} fill="#26A69A" fontSize={10} fontFamily="monospace" fontWeight="bold">
              TARGET (+{(Math.abs(p2.price - p1.price)).toFixed(1)})
            </text>
          </g>
        );
      }

      // ─────────────────────────────────────────────────────────────
      // 6. TEXT ANNOTATIONS
      // ─────────────────────────────────────────────────────────────
      case 'text_standard' as any:
      case 'text':
      case 'text_callout' as any:
      case 'text_price_label' as any: {
        return (
          <g key={id}>
            <rect x={x1} y={y1 - 22} width={110} height={26} rx={4} fill="#1E222D" stroke="#2A2E39" strokeWidth={1.5} />
            <text x={x1 + 8} y={y1 - 6} fill="#FFFFFF" fontSize={11} fontFamily="sans-serif" fontWeight="bold">
              {item.text || `Note: ₹${p1.price.toFixed(1)}`}
            </text>
            <circle cx={x1} cy={y1} r={3} fill="#2962FF" />
          </g>
        );
      }

      default:
        return (
          <g key={id}>
            <line
              x1={x1}
              y1={y1}
              x2={x2}
              y2={y2}
              stroke={color || '#2962FF'}
              strokeWidth={lineWidth || 2}
            />
            <circle cx={x1} cy={y1} r={3.5} fill="#131722" stroke={color || '#2962FF'} strokeWidth={1.5} />
            <circle cx={x2} cy={y2} r={3.5} fill="#131722" stroke={color || '#2962FF'} strokeWidth={1.5} />
          </g>
        );
    }
  };

  return (
    <svg
      className="absolute inset-0 pointer-events-none z-20 w-full h-full"
      style={{ overflow: 'hidden' }}>
      {allDrawings.map((draw) => renderSingleDrawing(draw))}
    </svg>
  );
};
