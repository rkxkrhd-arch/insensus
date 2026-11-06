import { createContext, useContext, useEffect, useRef, useReducer, type ReactNode } from "react";
import type {
  ClientCommand,
  CommandRejected,
  ConnectionStatus,
  IncomingUtterance,
  Lang,
  ModeratorFloorState,
  ParticipantFloorState,
  Role,
  ServerEvent,
  SessionEvent,
} from "../types/protocol";
import { connectScreenSocket, type ScreenSocket } from "../net/screenSocket";

export type AppPhase = "setup" | "session";

export interface AppState {
  phase: AppPhase;

  // 이 단말 백엔드와의 WebSocket 연결 자체. 서버가 안 알려주는 값이라 클라이언트가 직접 잰다 (계약 §3)
  wsConnected: boolean;
  reconnectAttempts: number;

  // device.info(접속 직후 온다). 연결 전에는 로컬 기본값 — SetupScreen 프리뷰용
  deviceNo: string;
  role: Role;
  lang: Lang;
  configured: boolean;
  // 진행자 단말을 봤는가 = connection.status가 ok인가 (백엔드 회신 2026-11-06, floor_link.py status).
  // 아직 못 받았거나 화면 연결이 끊기면 false — 참여자는 이 값이 true일 때만 Join 된다
  hostDetected: boolean;

  // 진행자 단말과의 연결(connection.status) — 참여자 화면에서만 의미 있다. null = 아직 못 받음
  connection: ConnectionStatus | null;
  connectionLostSec: number; // lost가 된 뒤 경과. 서버가 숫자를 안 줘서 클라이언트가 잰다

  participantFloor: ParticipantFloorState;
  moderatorFloor: ModeratorFloorState;
  incoming: IncomingUtterance | null;
  session: SessionEvent | null;
  rejection: (CommandRejected & { receivedAt: number }) | null;

  // 화면의 "대화 신청" 버튼(계약 §7 참여자 명령)을 눌렀다는 낙관적 표시(계약 §8) — 백엔드가
  // floor.request/cancel을 아직 안 받아(NOT_YET) 서버 확인이 안 오므로 로컬에서 먼저 보여준다.
  // 서버가 실제로 requesting/speaking을 보내주면(지원되는 날) 그 값이 이 플래그를 덮는다
  localRequesting: boolean;
}

const initialState: AppState = {
  phase: "setup",

  wsConnected: false,
  reconnectAttempts: 0,

  deviceNo: "",
  role: "participant",
  lang: "ko",
  configured: true,
  hostDetected: false,

  connection: null,
  connectionLostSec: 0,

  participantFloor: { status: "idle", currentSpeaker: null },
  moderatorFloor: { session: "none", currentSpeaker: null, turn: 0, queue: [], devices: [] },
  incoming: null,
  session: null,
  rejection: null,
  localRequesting: false,
};

type Action =
  | { kind: "SET_ROLE"; role: Role }
  | { kind: "SET_LANG"; lang: Lang }
  | { kind: "JOIN" }
  | { kind: "WS_OPEN" }
  | { kind: "WS_CLOSE"; attempt: number }
  | { kind: "SERVER_EVENT"; event: ServerEvent }
  | { kind: "CLEAR_REJECTION" }
  | { kind: "SET_LOCAL_REQUESTING"; value: boolean }
  | { kind: "TICK" };

function reducer(state: AppState, action: Action): AppState {
  switch (action.kind) {
    case "SET_ROLE":
      return { ...state, role: action.role };
    case "SET_LANG":
      return { ...state, lang: action.lang };
    case "JOIN":
      return { ...state, phase: "session" };
    case "WS_OPEN":
      return { ...state, wsConnected: true, reconnectAttempts: 0 };
    case "WS_CLOSE":
      // 화면 연결이 끊기면 진행자가 아직 있는지 모른다 — 다시 붙어 connection.status가 와야 안다
      return { ...state, wsConnected: false, reconnectAttempts: action.attempt, hostDetected: false };
    case "CLEAR_REJECTION":
      return { ...state, rejection: null };
    case "SET_LOCAL_REQUESTING":
      return { ...state, localRequesting: action.value };
    case "TICK":
      return tick(state);
    case "SERVER_EVENT":
      return applyServerEvent(state, action.event);
    default:
      return state;
  }
}

function tick(state: AppState): AppState {
  // silenceSec·waitingSec·sessionElapsedSec는 서버가 1초마다 다시 보내준다(계약 §5 "보내는 시점") —
  // 여기서 더 셀 것은 connection이 lost인 동안 경과한 시간뿐이다(서버가 안 주는 값)
  if (state.connection !== "lost") return state;
  return { ...state, connectionLostSec: state.connectionLostSec + 1 };
}

function applyServerEvent(state: AppState, event: ServerEvent): AppState {
  switch (event.type) {
    case "device.info":
      return {
        ...state,
        deviceNo: event.payload.deviceNo,
        role: event.payload.role,
        lang: event.payload.lang,
        configured: event.payload.configured,
      };
    case "utterance":
      return { ...state, incoming: event.payload };
    case "utterance.translated": {
      // 번역문은 원문과 다른 메시지로, 구가 나올 때마다 온다 (backend/device/screen_ws.py:62-98).
      // 지금 보이는 줄(seq)의 것만 받는다. 다른 줄의 늦은 번역은 버린다
      const cur = state.incoming;
      if (!cur || cur.seq !== event.payload.seq) return state;
      return {
        ...state,
        incoming: {
          ...cur,
          translated: event.payload.translated,
          translationDone: event.payload.done,
          translationStopped: event.payload.stopped,
        },
      };
    }
    case "floor.state.participant": {
      // 서버가 idle이 아닌 실제 상태를 보내주면 그 값이 진짜다 — 낙관적 표시는 더 이상 필요 없다.
      // ⚠️ 누군가(진행자 포함) 말하는 동안엔 status가 "idle" 그대로라도(대기열 자리는 그대로,
      //    그냥 듣는 입장) currentSpeaker가 채워진다 — 이때는 localRequesting을 끄지 않는다.
      //    화면(ParticipantScreen)이 currentSpeaker를 직접 보고 그 순간만 수신 화면으로 가리며,
      //    말하기가 끝나 currentSpeaker가 다시 null이 되면 "요청 중" 표시가 저절로 돌아온다
      const p = event.payload;
      return {
        ...state,
        participantFloor: p,
        localRequesting: p.status === "idle" ? state.localRequesting : false,
      };
    }
    case "floor.state.moderator":
      return { ...state, moderatorFloor: event.payload };
    case "connection.status": {
      const status = event.payload.status;
      const justLost = status === "lost" && state.connection !== "lost";
      return {
        ...state,
        connection: status,
        hostDetected: status === "ok",
        connectionLostSec: justLost ? 0 : state.connectionLostSec,
      };
    }
    case "session":
      return { ...state, session: event.payload };
    case "command.rejected":
      // stale_turn은 사람에게 안 보여도 된다(계약 §7) — 곧 오는 floor.state.moderator가 스스로 바로잡는다.
      // session_active도 숨긴다 — 이미 열린 세션에 Join이 session.start를 또 보낸 것뿐이고, 백엔드 상태는
      // 그대로다 (backend/control/floor.py SessionStart, 백엔드 동의 2026-11-06)
      if (event.payload.reason === "stale_turn" || event.payload.reason === "session_active") return state;
      return { ...state, rejection: { ...event.payload, receivedAt: Date.now() } };
    default:
      return state;
  }
}

interface SessionContextValue {
  state: AppState;
  setRole: (role: Role) => void;
  setLang: (lang: Lang) => void;
  join: () => void;
  sendCommand: (cmd: ClientCommand) => void;
  requestFloor: () => void; // "대화 신청" 버튼. 명령을 보내고 낙관적으로 바로 보여준다 (계약 §8)
  cancelFloorRequest: () => void;
}

const SessionContext = createContext<SessionContextValue | null>(null);

export function SessionProvider({ children }: { children: ReactNode }) {
  const [state, dispatch] = useReducer(reducer, initialState);
  const socketRef = useRef<ScreenSocket | null>(null);
  // 진행자가 Join했고 아직 session.start를 못 보냈다. 화면 연결이 열리기 전에 보낸 명령은
  // 버려지므로(screenSocket.ts send) 연결이 열린 뒤 아래 효과에서 한 번 보낸다.
  // ⚠️ Join 한 번에 한 번이다 — 진행자가 세션을 끝낸 뒤 화면이 저절로 다시 열면 안 된다
  const sessionStartPending = useRef(false);

  useEffect(() => {
    const socket = connectScreenSocket({
      onEvent: (event) => dispatch({ kind: "SERVER_EVENT", event }),
      onOpen: () => dispatch({ kind: "WS_OPEN" }),
      onClose: (attempt) => dispatch({ kind: "WS_CLOSE", attempt }),
    });
    socketRef.current = socket;
    return () => {
      socketRef.current = null;
      socket.close();
    };
  }, []);

  useEffect(() => {
    const id = setInterval(() => dispatch({ kind: "TICK" }), 1000);
    return () => clearInterval(id);
  }, []);

  // 진행자 Join → 세션이 없으면 session.start (백엔드 요청 2026-11-06). 세션이 이미 열려 있으면
  // 안 보낸다 — 아직 floor.state.moderator를 못 받아 모르고 보냈다면 session_active 거부는 숨긴다
  useEffect(() => {
    if (!sessionStartPending.current || !state.wsConnected) return;
    sessionStartPending.current = false;
    if (state.moderatorFloor.session === "none") socketRef.current?.send({ type: "session.start" });
  }, [state.phase, state.wsConnected, state.moderatorFloor.session]);

  // 명령 거부 배너는 3초 이상 보인 뒤 스스로 지운다 (계약 §7)
  useEffect(() => {
    if (!state.rejection) return;
    const timer = setTimeout(() => dispatch({ kind: "CLEAR_REJECTION" }), 3000);
    return () => clearTimeout(timer);
  }, [state.rejection]);

  const value: SessionContextValue = {
    state,
    setRole: (role) => dispatch({ kind: "SET_ROLE", role }),
    setLang: (lang) => dispatch({ kind: "SET_LANG", lang }),
    join: () => {
      // 참여자는 진행자 단말이 감지됐을 때만 들어간다. 진행자는 자기가 진행자 단말이라 기다릴 것이 없다
      if (state.role !== "moderator" && !state.hostDetected) return;
      if (state.role === "moderator") sessionStartPending.current = true;
      dispatch({ kind: "JOIN" });
    },
    sendCommand: (cmd) => socketRef.current?.send(cmd),
    requestFloor: () => {
      socketRef.current?.send({ type: "floor.request" });
      dispatch({ kind: "SET_LOCAL_REQUESTING", value: true });
    },
    cancelFloorRequest: () => {
      socketRef.current?.send({ type: "floor.cancel" });
      dispatch({ kind: "SET_LOCAL_REQUESTING", value: false });
    },
  };

  return <SessionContext.Provider value={value}>{children}</SessionContext.Provider>;
}

// 화면에 그릴 참여자 상태 — localRequesting(낙관적 표시)을 실제 status 위에 겹친다.
// 서버가 idle이 아닌 값을 보내는 순간 그 값이 이기므로(위 applyServerEvent), 여기서는
// "idle인데 로컬로는 요청 중"인 경우만 덧씌우면 된다
export function effectiveParticipantStatus(state: AppState): ParticipantFloorState["status"] {
  if (state.participantFloor.status === "idle" && state.localRequesting) return "requesting";
  return state.participantFloor.status;
}

export function useSession() {
  const ctx = useContext(SessionContext);
  if (!ctx) throw new Error("useSession must be used within SessionProvider");
  return ctx;
}
