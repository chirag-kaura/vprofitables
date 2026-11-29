/**
 * frontend/src/services/vPulseSocket.ts — Phase 4: V-Pulse Real-Time WebSocket Client
 * Connects to FastAPI `/ws/v2/stream` (backed by NATS JetStream) for sub-5ms live events.
 */

export interface VPulseEvent {
  subject: string;
  ts_ms: number;
  data?: Record<string, any>;
}

type Listener = (ev: VPulseEvent) => void;

class VPulseSocketClient {
  private ws: WebSocket | null = null;
  private listeners: Set<Listener> = new Set();
  private reconnectTimer: any = null;
  private connected = false;

  public connect(): void {
    if (this.ws && (this.ws.readyState === WebSocket.OPEN || this.ws.readyState === WebSocket.CONNECTING)) {
      return;
    }
    try {
      const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
      const host = window.location.port === '5173' ? `${window.location.hostname}:5050` : window.location.host;
      const tok =
        localStorage.getItem('vprof_token') ||
        localStorage.getItem('token') ||
        localStorage.getItem('auth_token') ||
        '';
      if (!tok) {
        return; // Wait until user is authenticated before opening tenant-isolated WebSocket
      }
      this.ws = new WebSocket(`${proto}//${host}/ws/v2/stream?token=${encodeURIComponent(tok)}`);

      this.ws.onopen = () => {
        this.connected = true;
      };
      this.ws.onmessage = (msg) => {
        try {
          const parsed: VPulseEvent = JSON.parse(msg.data);
          this.listeners.forEach((fn) => fn(parsed));
        } catch {}
      };
      this.ws.onclose = () => {
        this.connected = false;
        this.ws = null;
        if (!this.reconnectTimer) {
          this.reconnectTimer = setTimeout(() => {
            this.reconnectTimer = null;
            if (this.listeners.size > 0) this.connect();
          }, 4000);
        }
      };
      this.ws.onerror = () => {
        try { this.ws?.close(); } catch {}
      };
    } catch {}
  }

  public subscribe(fn: Listener): () => void {
    this.listeners.add(fn);
    this.connect();
    return () => {
      this.listeners.delete(fn);
    };
  }

  public isConnected(): boolean {
    return this.connected;
  }
}

export const vPulseSocket = new VPulseSocketClient();
