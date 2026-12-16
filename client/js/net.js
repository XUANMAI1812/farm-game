// Kết nối WebSocket. Thứ tự chọn địa chỉ server:
// 1) ?server=... trên URL  2) máy dev (trang mở ở cổng 8000) -> cổng 8765  3) cùng tên miền, đường dẫn /ws (sau Nginx)
export function serverUrl() {
  const q = new URLSearchParams(location.search).get('server');
  if (q) return q;
  if (location.port === '8000') return `ws://${location.hostname}:8765`;
  const proto = location.protocol === 'https:' ? 'wss' : 'ws';
  return `${proto}://${location.host}/ws`;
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
