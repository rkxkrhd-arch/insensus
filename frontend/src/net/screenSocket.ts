// 백엔드 화면 WebSocket(backend/device/screen_ws.py)에 붙는 클라이언트. 계약 §3.
//
// 재연결은 화면 앱이 직접 한다 — WebSocket에 자동 재연결이 없어서다. 간격은 0.5초부터
// 두 배씩 늘려 최대 2초(§3 "최대 2초로 짧게 잡은 것은 localhost라서다").
//
// ⚠️ 이 "연결됨" 여부는 connection.status(§5-5, 진행자 단말과의 연결)와 다르다 — 이건 이
//    단말 자신의 백엔드에 WebSocket이 붙어 있는지다. 로컬 백엔드가 아예 안 떠 있거나 막
//    재시작하는 중에만 끊긴다.

import type { ClientCommand, ServerEvent } from "../types/protocol";

const WS_PATH = "/ws";
const BACKOFF_START_MS = 500;
const BACKOFF_MAX_MS = 2000;
const CONTRACT_V = 3;

export interface ScreenSocketHandlers {
  onEvent: (event: ServerEvent) => void;
  onOpen: () => void;
  onClose: (attempt: number) => void; // attempt = 이 끊김 뒤 몇 번째 재연결을 거는지
}

export interface ScreenSocket {
  send: (cmd: ClientCommand) => void;
  close: () => void;
}

function wsUrl(): string {
  const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
  return `${proto}//${window.location.host}${WS_PATH}`;
}

export function connectScreenSocket(handlers: ScreenSocketHandlers): ScreenSocket {
  let ws: WebSocket | null = null;
  let backoffMs = BACKOFF_START_MS;
  let attempt = 0;
  let closed = false;
  let timer: ReturnType<typeof setTimeout> | null = null;
  let cmdSeq = 0;

  function open() {
    if (closed) return;
    const socket = new WebSocket(wsUrl());
    ws = socket;

    socket.addEventListener("open", () => {
      backoffMs = BACKOFF_START_MS;
      attempt = 0;
      handlers.onOpen();
    });

    socket.addEventListener("message", (ev) => {
      let body: unknown;
      try {
        body = JSON.parse(ev.data);
      } catch {
        return; // 못 읽는 메시지는 조용히 버린다 (계약 §4와 대칭)
      }
      if (body && typeof body === "object" && typeof (body as { type?: unknown }).type === "string") {
        handlers.onEvent(body as ServerEvent);
      }
    });

    const onDown = () => {
      if (ws !== socket) return; // 이미 치운 소켓의 뒤늦은 이벤트
      ws = null;
      if (closed) return;
      attempt += 1;
      handlers.onClose(attempt);
      timer = setTimeout(open, backoffMs);
      backoffMs = Math.min(backoffMs * 2, BACKOFF_MAX_MS);
    };
    socket.addEventListener("close", onDown);
    socket.addEventListener("error", onDown);
  }

  open();

  return {
    send(cmd) {
      if (!ws || ws.readyState !== WebSocket.OPEN) return; // 끊긴 동안 보낸 명령은 버린다 — 재전송하지 않는다
      cmdSeq += 1;
      ws.send(JSON.stringify({ ...cmd, v: CONTRACT_V, cmd_id: `c-${cmdSeq}` }));
    },
    close() {
      closed = true;
      if (timer) clearTimeout(timer);
      ws?.close();
      ws = null;
    },
  };
}
