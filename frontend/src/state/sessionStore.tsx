import { createContext, useContext, useEffect, useReducer, type ReactNode } from "react";
import type {
  ConnectionMeta,
  ConnectionStatus,
  HostFloorState,
  IncomingUtterance,
  Lang,
  ParticipantFloorState,
  Role,
  ServerEvent,
} from "../types/protocol";

export type AppPhase = "setup" | "session";

export interface AppState {
  phase: AppPhase;

  // 단말 설정 화면
  deviceId: string;
  hostDetected: boolean;
  role: Role;
  lang: Lang;

  // 세션 공통
  channel: string;
  peopleCount: number;
  batteryPct: number;
  connection: ConnectionStatus;
  connectionMeta: ConnectionMeta;

  // 참여자 전용
  participantFloor: ParticipantFloorState;
  incoming: IncomingUtterance | null;

  // 진행자 전용
  host: HostFloorState;
}

const initialState: AppState = {
  phase: "setup",

  deviceId: "DEV-03",
  hostDetected: true,
  role: "participant",
  lang: "KO",

  channel: "CH-01",
  peopleCount: 4,
  batteryPct: 82,
  connection: "ok",
  connectionMeta: { reconnectAttempts: 0, lastSeenSecAgo: 0 },

  participantFloor: { status: "idle" },
  incoming: null,

  host: { currentSpeaker: null, queue: [], sessionElapsedSec: 0 },
};

type Action =
  | { kind: "SET_ROLE"; role: Role }
  | { kind: "SET_LANG"; lang: Lang }
  | { kind: "JOIN" }
  | { kind: "SERVER_EVENT"; event: ServerEvent }
  | { kind: "TICK" };

function reducer(state: AppState, action: Action): AppState {
  switch (action.kind) {
    case "SET_ROLE":
      return { ...state, role: action.role };
    case "SET_LANG":
      return { ...state, lang: action.lang };
    case "JOIN":
      return { ...state, phase: "session" };
    case "TICK":
      return tick(state);
    case "SERVER_EVENT":
      return applyServerEvent(state, action.event);
    default:
      return state;
  }
}

function tick(state: AppState): AppState {
  const next = { ...state };

  if (state.participantFloor.status === "speaking" && (state.participantFloor.remainingSec ?? 0) > 0) {
    next.participantFloor = {
      ...state.participantFloor,
      remainingSec: (state.participantFloor.remainingSec ?? 1) - 1,
    };
  }

  if (state.connection === "reconnecting") {
    next.connectionMeta = {
      ...state.connectionMeta,
      lastSeenSecAgo: state.connectionMeta.lastSeenSecAgo + 1,
    };
  }

  if (state.role === "host") {
    next.host = {
      ...state.host,
      sessionElapsedSec: state.host.sessionElapsedSec + 1,
      currentSpeaker: state.host.currentSpeaker
        ? { ...state.host.currentSpeaker, remainingSec: Math.max(0, state.host.currentSpeaker.remainingSec - 1) }
        : null,
      queue: state.host.queue.map((q) => ({ ...q, waitingSec: q.waitingSec + 1 })),
    };
  }

  return next;
}

function applyServerEvent(state: AppState, event: ServerEvent): AppState {
  switch (event.type) {
    case "device.info":
      return {
        ...state,
        channel: event.payload.channel,
        role: event.payload.role,
        lang: event.payload.lang,
        peopleCount: event.payload.peopleCount,
        batteryPct: event.payload.batteryPct,
      };
    case "utterance":
      return { ...state, incoming: event.payload };
    case "floor.state.participant":
      return { ...state, participantFloor: event.payload };
    case "floor.state.host":
      return { ...state, host: event.payload };
    case "connection.status":
      return {
        ...state,
        connection: event.payload.status,
        connectionMeta: {
          reconnectAttempts: event.payload.reconnectAttempts,
          lastSeenSecAgo: event.payload.lastSeenSecAgo,
        },
      };
    default:
      return state;
  }
}

interface SessionContextValue {
  state: AppState;
  setRole: (role: Role) => void;
  setLang: (lang: Lang) => void;
  join: () => void;
  dispatchServerEvent: (event: ServerEvent) => void;
}

const SessionContext = createContext<SessionContextValue | null>(null);

export function SessionProvider({ children }: { children: ReactNode }) {
  const [state, dispatch] = useReducer(reducer, initialState);

  useEffect(() => {
    const id = setInterval(() => dispatch({ kind: "TICK" }), 1000);
    return () => clearInterval(id);
  }, []);

  const value: SessionContextValue = {
    state,
    setRole: (role) => dispatch({ kind: "SET_ROLE", role }),
    setLang: (lang) => dispatch({ kind: "SET_LANG", lang }),
    join: () => dispatch({ kind: "JOIN" }),
    dispatchServerEvent: (event) => dispatch({ kind: "SERVER_EVENT", event }),
  };

  return <SessionContext.Provider value={value}>{children}</SessionContext.Provider>;
}

export function useSession() {
  const ctx = useContext(SessionContext);
  if (!ctx) throw new Error("useSession must be used within SessionProvider");
  return ctx;
}
