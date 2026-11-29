// Drawing Engine Service for TradingView Terminal
export type DrawingType =
  | 'cursor'
  | 'crosshair'
  | 'trendline'
  | 'horizontal_line'
  | 'vertical_line'
  | 'ray'
  | 'extended_line'
  | 'trend_angle'
  | 'horizontal_ray'
  | 'crossline'
  | 'parallel_channel'
  | 'flat_top_bottom'
  | 'disjoint_channel'
  | 'fibonacci'
  | 'fib_extension'
  | 'fib_channel'
  | 'fib_timezone'
  | 'gann_box'
  | 'gann_square'
  | 'gann_fan'
  | 'rectangle'
  | 'rotated_rect'
  | 'circle'
  | 'ellipse'
  | 'triangle'
  | 'polyline'
  | 'brush'
  | 'highlighter'
  | 'path'
  | 'text'
  | 'callout'
  | 'price_label'
  | 'note'
  | 'comment'
  | 'flag'
  | 'pattern_xabcd'
  | 'pattern_head_shoulders'
  | 'pattern_elliott_impulse'
  | 'pattern_elliott_correction'
  | 'pattern_triangle'
  | 'pattern_cypher'
  | 'long_position'
  | 'short_position'
  | 'forecast'
  | 'anchored_vwap'
  | 'frvp'
  | 'price_range'
  | 'date_range'
  | 'date_price_range'
  | 'ruler';

export interface DrawingPoint {
  time: string;
  price: number;
  x?: number;
  y?: number;
}

export interface DrawingItem {
  id: string;
  type: DrawingType;
  points: DrawingPoint[];
  color: string;
  lineWidth: number;
  lineStyle: 'solid' | 'dashed' | 'dotted';
  fillColor?: string;
  fillOpacity?: number;
  text?: string;
  locked: boolean;
  visible: boolean;
  extra?: Record<string, any>;
}

export class DrawingManager {
  private drawings: DrawingItem[] = [];
  private undoStack: DrawingItem[][] = [];
  private redoStack: DrawingItem[][] = [];

  constructor(initialDrawings: DrawingItem[] = []) {
    this.drawings = [...initialDrawings];
  }

  getDrawings(): DrawingItem[] {
    return this.drawings;
  }

  addDrawing(drawing: DrawingItem) {
    this.saveState();
    this.drawings.push(drawing);
    this.redoStack = [];
  }

  updateDrawing(id: string, updates: Partial<DrawingItem>) {
    this.saveState();
    this.drawings = this.drawings.map((d) => (d.id === id ? { ...d, ...updates } : d));
  }

  deleteDrawing(id: string) {
    this.saveState();
    this.drawings = this.drawings.filter((d) => d.id !== id);
  }

  clearAll() {
    this.saveState();
    this.drawings = [];
  }

  toggleLock(id: string) {
    this.drawings = this.drawings.map((d) => (d.id === id ? { ...d, locked: !d.locked } : d));
  }

  toggleVisibility(id: string) {
    this.drawings = this.drawings.map((d) => (d.id === id ? { ...d, visible: !d.visible } : d));
  }

  private saveState() {
    this.undoStack.push(JSON.parse(JSON.stringify(this.drawings)));
    if (this.undoStack.length > 50) this.undoStack.shift();
  }

  undo(): boolean {
    if (this.undoStack.length === 0) return false;
    this.redoStack.push(JSON.parse(JSON.stringify(this.drawings)));
    this.drawings = this.undoStack.pop()!;
    return true;
  }

  redo(): boolean {
    if (this.redoStack.length === 0) return false;
    this.undoStack.push(JSON.parse(JSON.stringify(this.drawings)));
    this.drawings = this.redoStack.pop()!;
    return true;
  }

  exportJson(): string {
    return JSON.stringify(this.drawings);
  }

  importJson(json: string) {
    try {
      this.drawings = JSON.parse(json);
      this.undoStack = [];
      this.redoStack = [];
    } catch (e) {
      console.error('Failed to import drawings JSON', e);
    }
  }
}
