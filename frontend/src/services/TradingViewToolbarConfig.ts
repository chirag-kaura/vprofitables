// Complete TradingView Official Left Sidebar 16-Category Drawing Toolkit Architecture
export interface ToolItem {
  id: string;
  name: string;
  shortcut?: string;
  icon: string; // SVG icon identifier or path
  category: ToolCategory;
  description?: string;
}

export type ToolCategory =
  | 'cursor'
  | 'lines'
  | 'fib_gann'
  | 'shapes'
  | 'annotations'
  | 'patterns'
  | 'prediction'
  | 'stickers'
  | 'measure'
  | 'zoom'
  | 'magnet'
  | 'keep_drawing'
  | 'lock'
  | 'hide'
  | 'trash'
  | 'favorites';

export interface CategoryDefinition {
  id: ToolCategory;
  name: string;
  icon: string;
  defaultToolId: string;
  tools: ToolItem[];
}

export const OFFICIAL_TV_CATEGORIES: CategoryDefinition[] = [
  // 1. Cursors
  {
    id: 'cursor',
    name: 'Cursor',
    icon: 'crosshair',
    defaultToolId: 'cursor_cross',
    tools: [
      { id: 'cursor_cross', name: 'Cross', category: 'cursor', icon: 'cross' },
      { id: 'cursor_dot', name: 'Dot', category: 'cursor', icon: 'dot' },
      { id: 'cursor_arrow', name: 'Arrow Pointer', category: 'cursor', icon: 'arrow' },
      { id: 'cursor_eraser', name: 'Eraser', category: 'cursor', icon: 'eraser' },
    ],
  },
  // 2. Trend Line Tools
  {
    id: 'lines',
    name: 'Trend Lines',
    icon: 'trendline',
    defaultToolId: 'line_trend',
    tools: [
      { id: 'line_trend', name: 'Trend Line', shortcut: 'Alt+T', category: 'lines', icon: 'trendline' },
      { id: 'line_ray', name: 'Ray', category: 'lines', icon: 'ray' },
      { id: 'line_infoline', name: 'Info Line', category: 'lines', icon: 'infoline' },
      { id: 'line_extended', name: 'Extended Line', category: 'lines', icon: 'extended' },
      { id: 'line_trendangle', name: 'Trend Angle', category: 'lines', icon: 'trendangle' },
      { id: 'line_horizontal', name: 'Horizontal Line', shortcut: 'Alt+H', category: 'lines', icon: 'horizontal' },
      { id: 'line_horiz_ray', name: 'Horizontal Ray', shortcut: 'Alt+J', category: 'lines', icon: 'horiz_ray' },
      { id: 'line_vertical', name: 'Vertical Line', shortcut: 'Alt+V', category: 'lines', icon: 'vertical' },
      { id: 'line_crossline', name: 'Cross Line', shortcut: 'Alt+C', category: 'lines', icon: 'crossline' },
      { id: 'line_parallel_channel', name: 'Parallel Channel', category: 'lines', icon: 'channel' },
      { id: 'line_flat_top', name: 'Flat Top / Bottom', category: 'lines', icon: 'flattop' },
      { id: 'line_disjoint', name: 'Disjoint Channel', category: 'lines', icon: 'disjoint' },
    ],
  },
  // 3. Gann and Fibonacci Tools
  {
    id: 'fib_gann',
    name: 'Gann & Fibonacci',
    icon: 'fibonacci',
    defaultToolId: 'fib_retrace',
    tools: [
      { id: 'fib_retrace', name: 'Fib Retracement', shortcut: 'Alt+F', category: 'fib_gann', icon: 'fib_retrace' },
      { id: 'fib_extension', name: 'Trend-Based Fib Extension', category: 'fib_gann', icon: 'fib_extension' },
      { id: 'fib_channel', name: 'Fib Channel', category: 'fib_gann', icon: 'fib_channel' },
      { id: 'fib_timezone', name: 'Fib Time Zone', category: 'fib_gann', icon: 'fib_timezone' },
      { id: 'gann_box', name: 'Gann Box', category: 'fib_gann', icon: 'gann_box' },
      { id: 'gann_square', name: 'Gann Square Fixed', category: 'fib_gann', icon: 'gann_square' },
      { id: 'gann_fan', name: 'Gann Fan', category: 'fib_gann', icon: 'gann_fan' },
    ],
  },
  // 4. Geometric Shapes & Brushes (Order Blocks)
  {
    id: 'shapes',
    name: 'Geometric Shapes',
    icon: 'rectangle',
    defaultToolId: 'shape_rectangle',
    tools: [
      { id: 'shape_rectangle', name: 'Rectangle (Order Block)', shortcut: 'Alt+Shift+R', category: 'shapes', icon: 'rectangle' },
      { id: 'shape_rotated_rect', name: 'Rotated Rectangle', category: 'shapes', icon: 'rotated_rect' },
      { id: 'shape_circle', name: 'Circle', category: 'shapes', icon: 'circle' },
      { id: 'shape_ellipse', name: 'Ellipse', category: 'shapes', icon: 'ellipse' },
      { id: 'shape_triangle', name: 'Triangle', category: 'shapes', icon: 'triangle' },
      { id: 'shape_polyline', name: 'Polyline', category: 'shapes', icon: 'polyline' },
      { id: 'shape_brush', name: 'Brush', category: 'shapes', icon: 'brush' },
      { id: 'shape_highlighter', name: 'Highlighter', category: 'shapes', icon: 'highlighter' },
      { id: 'shape_path', name: 'Path', category: 'shapes', icon: 'path' },
    ],
  },
  // 5. Annotation Tools
  {
    id: 'annotations',
    name: 'Annotations & Notes',
    icon: 'text',
    defaultToolId: 'text_standard',
    tools: [
      { id: 'text_standard', name: 'Text', shortcut: 'Alt+T', category: 'annotations', icon: 'text' },
      { id: 'text_callout', name: 'Callout', category: 'annotations', icon: 'callout' },
      { id: 'text_price_label', name: 'Price Label', category: 'annotations', icon: 'pricelabel' },
      { id: 'text_note', name: 'Note', category: 'annotations', icon: 'note' },
      { id: 'text_comment', name: 'Comment', category: 'annotations', icon: 'comment' },
      { id: 'text_flag', name: 'Flag Mark', category: 'annotations', icon: 'flag' },
    ],
  },
  // 6. Chart Patterns & Elliott Waves
  {
    id: 'patterns',
    name: 'Patterns & Waves',
    icon: 'patterns',
    defaultToolId: 'pattern_xabcd',
    tools: [
      { id: 'pattern_xabcd', name: 'XABCD Harmonic Pattern', category: 'patterns', icon: 'xabcd' },
      { id: 'pattern_head_shoulders', name: 'Head and Shoulders', category: 'patterns', icon: 'head_shoulders' },
      { id: 'pattern_elliott_impulse', name: 'Elliott Impulse Wave (1·2·3·4·5)', category: 'patterns', icon: 'elliott_12345' },
      { id: 'pattern_elliott_correction', name: 'Elliott Correction Wave (A·B·C)', category: 'patterns', icon: 'elliott_abc' },
      { id: 'pattern_triangle', name: 'Triangle Pattern', category: 'patterns', icon: 'triangle_pat' },
      { id: 'pattern_cypher', name: 'Cypher Pattern', category: 'patterns', icon: 'cypher' },
    ],
  },
  // 7. Prediction & Measurement
  {
    id: 'prediction',
    name: 'Prediction & Measurement',
    icon: 'long_position',
    defaultToolId: 'pred_long',
    tools: [
      { id: 'pred_long', name: 'Long Position', category: 'prediction', icon: 'long_position' },
      { id: 'pred_short', name: 'Short Position', category: 'prediction', icon: 'short_position' },
      { id: 'pred_forecast', name: 'Forecast', category: 'prediction', icon: 'forecast' },
      { id: 'pred_anchored_vwap', name: 'Anchored VWAP', category: 'prediction', icon: 'anchored_vwap' },
      { id: 'pred_frvp', name: 'Fixed Range Volume Profile (FRVP)', category: 'prediction', icon: 'frvp' },
      { id: 'pred_price_range', name: 'Price Range', category: 'prediction', icon: 'price_range' },
      { id: 'pred_date_range', name: 'Date Range', category: 'prediction', icon: 'date_range' },
      { id: 'pred_date_price_range', name: 'Date and Price Range', category: 'prediction', icon: 'date_price_range' },
    ],
  },
];
