// 백엔드 화면 WebSocket(backend/device/screen_ws.py)에 붙는 클라이언트. 계약 §3.
//
// 재연결은 화면 앱이 직접 한다 — WebSocket에 자동 재연결이 없어서다. 간격은 0.5초부터
// 두 배씩 늘려 최대 2초(§3 "최대 2초로 짧게 잡은 것은 localhost라서다").
//
// ⚠️ 이 "연결됨" 여부는 connection.status(§5-5, 진행자 단말과의 연결)와 다르다 — 이건 이
//    단말 자신의 백엔드에 WebSocket이 붙어 있는지다. 로컬 백엔드가 아예 안 떠 있거나 막
//    재시작하는 중에만 끊긴다.
//
// 명령·수신·연결은 clientLog.ts 가 백엔드 로그로 남긴다 (S15P31E111-183). 여기서는 부르기만 한다.
// ⚠️ 부를 때마다 quietly 로 감싼다. 로그가 터져도 화면 동작(onEvent·명령 보내기·재연결)은 그대로 가야 한다
//    (clientLog.ts 머리 「예외를 올려 보내지 않는다」를 부르는 쪽에서도 지킨다).

import type { ClientCommand, ServerEvent } from "../types/protocol";
import { createClientLog } from "./clientLog";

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

// 로그 한 번. 터지면 버린다 — 로그를 못 남겨도 화면은 그대로 간다
function quietly(write: () => void): void {
  try {
    write();
  } catch {
    // 로그 때문에 화면이 멈추면 안 된다
  }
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
  const log = createClientLog((body) => {
    if (!ws || ws.readyState !== WebSocket.OPEN) return false;
    ws.send(body);
    return true;
  });

  function open() {
    if (closed) return;
    const socket = new WebSocket(wsUrl());
    ws = socket;

    socket.addEventListener("open", () => {
      quietly(() => log.ws("open", attempt));
      backoffMs = BACKOFF_START_MS;
      attempt = 0;
      handlers.onOpen();
      quietly(() => log.flush()); // 끊긴 동안 들고 있던 것
    });

    socket.addEventListener("message", (ev) => {
      let body: unknown;
      try {
        body = JSON.parse(ev.data);
      } catch {
        return; // 못 읽는 메시지는 조용히 버린다 (계약 §4와 대칭)
      }
      if (body && typeof body === "object" && typeof (body as { type?: unknown }).type === "string") {
        quietly(() => log.received(body as ServerEvent));
        handlers.onEvent(body as ServerEvent);
      }
    });

    const onDown = () => {
      if (ws !== socket) return; // 이미 치운 소켓의 뒤늦은 이벤트
      ws = null;
      if (closed) return;
      attempt += 1;
      quietly(() => log.ws("close", attempt));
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
      const cmdId = `c-${cmdSeq}`;
      const target = "payload" in cmd && "deviceNo" in cmd.payload ? cmd.payload.deviceNo : undefined;
      quietly(() => log.cmd(cmdId, cmd.type, target));
      ws.send(JSON.stringify({ ...cmd, v: CONTRACT_V, cmd_id: cmdId }));
    },
    close() {
      quietly(() => log.close()); // 소켓을 닫기 전에 남은 것을 보낸다
      closed = true;
      if (timer) clearTimeout(timer);
      ws?.close();
      ws = null;
    },
  };
}
