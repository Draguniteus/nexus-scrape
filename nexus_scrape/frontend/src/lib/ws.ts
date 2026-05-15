import type { WSGraphEvent } from '@/types/nexus';

type WSStatus = 'connecting' | 'connected' | 'disconnected' | 'error';

type Listener = (event: WSGraphEvent) => void;

export class WSClient {
  private ws: WebSocket | null = null;
  private url: string;
  private jobId: string;
  private listeners: Set<Listener> = new Set();
  private _status: WSStatus = 'disconnected';
  private reconnectDelay = 1000;
  private maxDelay = 30000;
  private shouldReconnect = true;
  private pingInterval: ReturnType<typeof setInterval> | null = null;

  constructor(url: string, jobId: string) {
    this.url = url;
    this.jobId = jobId;
  }

  get status(): WSStatus {
    return this._status;
  }

  connect(): void {
    if (this.ws?.readyState === WebSocket.OPEN) return;
    this._status = 'connecting';
    this.ws = new WebSocket(`${this.url}/pivot/ws/graph/${this.jobId}`);

    this.ws.onopen = () => {
      this._status = 'connected';
      this.reconnectDelay = 1000;
      this.startPing();
    };

    this.ws.onmessage = (evt) => {
      try {
        const event: WSGraphEvent = JSON.parse(evt.data as string);
        this.listeners.forEach((l) => l(event));
      } catch (e) {
        console.error('[WS] parse error', e);
      }
    };

    this.ws.onerror = () => {
      this._status = 'error';
    };

    this.ws.onclose = () => {
      this._status = 'disconnected';
      this.stopPing();
      if (this.shouldReconnect) {
        setTimeout(() => this.connect(), this.reconnectDelay);
        this.reconnectDelay = Math.min(this.reconnectDelay * 1.5, this.maxDelay);
      }
    };
  }

  disconnect(): void {
    this.shouldReconnect = false;
    this.stopPing();
    this.ws?.close();
    this.ws = null;
    this._status = 'disconnected';
  }

  on(listener: Listener): () => void {
    this.listeners.add(listener);
    return () => this.listeners.delete(listener);
  }

  private startPing(): void {
    this.pingInterval = setInterval(() => {
      if (this.ws?.readyState === WebSocket.OPEN) {
        this.ws.send(JSON.stringify({ type: 'ping' }));
      }
    }, 30000);
  }

  private stopPing(): void {
    if (this.pingInterval) {
      clearInterval(this.pingInterval);
      this.pingInterval = null;
    }
  }
}
