// Kết nối WebSocket. Địa chỉ server lấy từ ?server=... trên URL, mặc định cùng máy, cổng 8765.
export function serverUrl() {
  const q = new URLSearchParams(location.search).get('server');
  return q || `ws://${location.hostname || 'localhost'}:8765`;
}

export class Net {
  constructor(url, handlers) {
    this.ws = new WebSocket(url);
    this.ws.onmessage = (e) => {
      const msg = JSON.parse(e.data);
      handlers[msg.t]?.(msg);        // gọi hàm xử lý theo loại tin nhắn
    };
    this.ws.onclose = () => handlers.close?.();
    this.ready = new Promise((resolve, reject) => {
      this.ws.onopen = resolve;
      this.ws.onerror = reject;
    });
  }

  send(msg) {
    if (this.ws.readyState === WebSocket.OPEN) this.ws.send(JSON.stringify(msg));
  }
}
