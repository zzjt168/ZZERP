// 编程中心 WebSocket：连 ZZCoder 后端（与 HTTP 同端口），断线自动重连。
// 只做连接 + 消息收发，不含业务；页面用 lastEventAt 判断「后端是否活着」。
import { ref, onBeforeUnmount } from 'vue';
import { getCoderApi, wsUrlFromApi } from '@/config/codeCenter';

const MAX_RETRY_DELAY = 15000;

export function useZzcoderWs({ onMessage } = {}) {
  const state = ref('idle'); // idle | connecting | open | closed
  const lastEventAt = ref(0);
  const events = ref([]); // 最近 50 条，页面上直接看

  let ws = null;
  let retry = 0;
  let timer = null;
  let disposed = false;

  function pushEvent(type, payload) {
    events.value.unshift({ type, payload, at: Date.now() });
    if (events.value.length > 50) events.value.length = 50;
    lastEventAt.value = Date.now();
  }

  function scheduleReconnect() {
    if (disposed) return;
    const delay = Math.min(1000 * 2 ** retry, MAX_RETRY_DELAY);
    retry += 1;
    timer = setTimeout(connect, delay);
  }

  function connect() {
    if (disposed) return;
    if (ws && (ws.readyState === WebSocket.OPEN || ws.readyState === WebSocket.CONNECTING)) return;
    clearTimeout(timer);
    const url = wsUrlFromApi(getCoderApi(), window.location);
    state.value = 'connecting';
    try {
      ws = new WebSocket(url);
    } catch (_) {
      state.value = 'closed';
      scheduleReconnect();
      return;
    }
    ws.onopen = () => {
      retry = 0;
      state.value = 'open';
      pushEvent('open', { url });
      // 让服务端把这条连接当节点心跳来源（服务端支持 heartbeat 类型）
      try {
        ws.send(JSON.stringify({ type: 'heartbeat', timestamp: Date.now() }));
      } catch (_) { /* 忽略 */ }
    };
    ws.onmessage = (e) => {
      let msg = null;
      try { msg = JSON.parse(e.data); } catch (_) { msg = { type: 'text', content: e.data }; }
      pushEvent(msg && msg.type ? msg.type : 'message', msg);
      if (typeof onMessage === 'function') onMessage(msg);
    };
    ws.onclose = () => {
      state.value = 'closed';
      ws = null;
      if (!disposed) scheduleReconnect();
    };
    ws.onerror = () => {
      // onerror 后必定 onclose，重连交给 onclose
      if (state.value === 'connecting') state.value = 'closed';
    };
  }

  function disconnect() {
    disposed = true;
    clearTimeout(timer);
    if (ws) {
      try { ws.close(); } catch (_) { /* 忽略 */ }
      ws = null;
    }
    state.value = 'idle';
  }

  /** 换了后端地址后重连：允许再次连接（disconnect 之后也可用） */
  function reconnect() {
    clearTimeout(timer);
    disposed = false;
    retry = 0;
    if (ws) {
      try { ws.close(); } catch (_) { /* 忽略 */ }
      ws = null;
    }
    connect();
  }

  function send(msg) {
    if (!ws || ws.readyState !== WebSocket.OPEN) return false;
    try {
      ws.send(JSON.stringify(msg));
      return true;
    } catch (_) {
      return false;
    }
  }

  onBeforeUnmount(disconnect);

  return { state, lastEventAt, events, connect, disconnect, reconnect, send };
}
