// 화면 앱이 본 것을 백엔드 로그로 남긴다 (S15P31E111-183).
//
// 화면 앱은 파일을 못 쓴다. 그래서 /ws 로 작은 묶음을 보내고 백엔드가 같은 JSON 줄로 적는다
// (backend/device/screen_ws.py "계측 줄과 client.log"). 남기는 것은 셋이다.
//
//   cmd    명령을 보냈다. cmd_id 로 백엔드의 screen_cmd·screen_result 줄과 잇는다
//   state  서버 메시지를 받았다. 발언권 상태는 값이 바뀔 때만 남긴다
//   ws     연결·끊김
//
// ⚠️ 화면 동작을 바꾸지 않는다. 아무것도 기다리지 않고, 예외를 올려 보내지 않고, 상태를 안 바꾼다.
// ⚠️ 원문을 안 남긴다. 자막은 번호와 보낸 단말만 남긴다. recognizedText 도 안 싣는다.
// ⚠️ 계약 v3 에 없는 type 이다. 모르는 백엔드는 조용히 버린다 (계약 §4). 그래서 답을 기다리지 않는다.

import type { ServerEvent } from "../types/protocol";

const CONTRACT_V = 3;
const FLUSH_MS = 1000;
export const FLUSH_COUNT = 20; // 이만큼 쌓이면 타이머를 안 기다린다
export const KEEP_MAX = 200; // 끊긴 동안 들고 있는 한도. 넘으면 오래된 것부터 버린다

type Entry = Record<string, string | number | null | undefined>;

export interface ClientLog {
  cmd: (cmdId: string, type: string, device?: string) => void;
  received: (event: ServerEvent) => void;
  ws: (what: "open" | "close", attempt: number) => void;
  flush: () => void;
  close: () => void;
}

export interface ClientLogClock {
  now: () => number;
  schedule: (fn: () => void) => number;
  cancel: (id: number) => void;
}

const browserClock: ClientLogClock = {
  now: () => Date.now(),
  schedule: (fn) => window.setTimeout(fn, FLUSH_MS),
  cancel: (id) => window.clearTimeout(id),
};

// 받은 메시지 하나의 칸. 발언권 상태는 [칸, 같은지 보는 값] 이고 나머지는 늘 남긴다
function describe(event: ServerEvent): [Entry, string | null] {
  const type = event.type;
  const base: Entry = { type };
  const p = (event as { payload?: unknown }).payload;
  if (!p || typeof p !== "object") return [base, null];
  switch (event.type) {
    case "floor.state.participant": {
      const { status, currentSpeaker } = event.payload;
      const fields = { ...base, status, speaker: currentSpeaker?.deviceNo ?? null };
      return [fields, JSON.stringify(fields)];
    }
    case "floor.state.moderator": {
      const { session, currentSpeaker, turn, queue } = event.payload;
      const fields = { ...base, status: session, speaker: currentSpeaker?.deviceNo ?? null, turn, queue: queue?.length };
      return [fields, JSON.stringify(fields)];
    }
    case "utterance":
      return [{ ...base, seq: event.payload.seq, from_device: event.payload.fromDeviceNo }, null];
    case "session":
      return [{ ...base, what: event.payload.state, session_id: event.payload.sessionId }, null];
    case "connection.status":
      return [{ ...base, status: event.payload.status }, null];
    case "command.rejected":
      return [{ ...base, cmd_id: event.payload.cmd_id, reason: event.payload.reason, device: event.payload.deviceNo }, null];
    default:
      return [base, null];
  }
}

// send 는 보냈으면 true, 소켓이 안 열려 있으면 false 를 돌려준다
export function createClientLog(send: (body: string) => boolean, clock: ClientLogClock = browserClock): ClientLog {
  let entries: Entry[] = [];
  let dropped = 0;
  let timer: number | null = null;
  let closed = false;
  const lastState = new Map<string, string>();

  function flush() {
    if (timer !== null) {
      clock.cancel(timer);
      timer = null;
    }
    if (entries.length === 0) return;
    let sent = false;
    try {
      const payload = dropped > 0 ? { entries, dropped } : { entries };
      sent = send(JSON.stringify({ type: "client.log", v: CONTRACT_V, payload }));
    } catch {
      sent = false; // 로그 때문에 화면이 죽으면 안 된다
    }
    if (sent) {
      entries = [];
      dropped = 0;
    } else if (!closed) {
      arm();
    }
  }

  function arm() {
    if (timer === null) timer = clock.schedule(flush);
  }

  function add(entry: Entry) {
    if (closed) return;
    entries.push({ ...entry, t_ms: clock.now() });
    if (entries.length > KEEP_MAX) {
      dropped += entries.length - KEEP_MAX;
      entries = entries.slice(-KEEP_MAX);
    }
    if (entries.length >= FLUSH_COUNT) flush();
    else arm();
  }

  return {
    cmd(cmdId, type, device) {
      add({ ev: "cmd", cmd_id: cmdId, type, device });
    },
    received(event) {
      const [fields, key] = describe(event);
      if (key !== null) {
        if (lastState.get(event.type) === key) return;
        lastState.set(event.type, key);
      }
      add({ ev: "state", ...fields });
    },
    ws(what, attempt) {
      if (what === "open") lastState.clear(); // 다시 붙으면 서버가 상태를 다시 민다. 받은 것을 남긴다
      add({ ev: "ws", what, attempt });
    },
    flush,
    close() {
      flush();
      closed = true;
      if (timer !== null) {
        clock.cancel(timer);
        timer = null;
      }
    },
  };
}
