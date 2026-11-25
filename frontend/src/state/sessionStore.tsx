import { createContext, useCallback, useContext, useEffect, useRef, useReducer, type ReactNode } from "react";
import type {
  ClientCommand,
  CommandRejected,
  ConnectionStatus,
  DialInput,
  EndReason,
  IncomingUtterance,
  Lang,
  ModeratorFloorState,
  ParticipantFloorState,
  Role,
  ServerEvent,
  SessionEvent,
  Suspect,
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
  // 지금 돌고 있는 백엔드의 역할 = 마지막 device.info 의 role. role 은 설정 화면에서 바꾸면 따라 바뀌지만 이 값은 그대로다.
  // Join 때 이것과 다르면 백엔드가 다시 뜬다 (S15P31E111-227). 아직 못 받았으면 null
  deviceRole: Role | null;
  // Join 의 설정 저장 (PUT /api/config, S15P31E111-227). 설정 화면이 이 값으로 덮개를 그린다
  joinStatus: JoinStatus;
  // 진행자 단말을 봤는가 = connection.status가 ok인가 (백엔드 회신 2026-11-06, floor_link.py status).
  // 아직 못 받았거나 화면 연결이 끊기면 false — 참여자는 이 값이 true일 때만 Join 된다
  hostDetected: boolean;

  // 진행자 단말과의 연결(connection.status) — 참여자 화면에서만 의미 있다. null = 아직 못 받음
  connection: ConnectionStatus | null;
  connectionLostSec: number; // lost가 된 뒤 경과. 서버가 숫자를 안 줘서 클라이언트가 잰다

  participantFloor: ParticipantFloorState;
  moderatorFloor: ModeratorFloorState;
  // 이번 화면 연결에서 floor.state.moderator를 받았는가. 받기 전의 moderatorFloor는 기본값(session none)이라
  // 「세션이 없다」로 읽으면 안 된다 — 다시 연결되면 false로 돌아간다
  moderatorFloorSynced: boolean;
  // moderatorFloor 를 받은 시각(Date.now). 백엔드는 이 단말이 말할 때만 1초마다 다시 보내고 그 밖에는 바뀔 때만 보낸다
  // (backend/device/screen_ws.py _tick_if_speaking) — 화면은 sessionElapsedSec 에 이 뒤로 흐른 시간을 더해 그린다 (S15P31E111-244)
  moderatorFloorAt: number;
  // 받은 문장 — 최근 MAX_UTTERANCES개, 오래된 것이 앞이다. 한 칸에 담으면 새 문장이 앞 문장을 덮었다
  // (실기기 시험 2026-11-09: 4문장 중 마지막 하나만 남음). 번역문은 seq로 해당 문장에 붙는다
  utterances: IncomingUtterance[];
  // 진행자: 참여자 발언이 끝나도 RECEIVING_HOLD_MS 동안 수신 화면을 유지한다. 마지막 문장은 마이크가 닫힌 뒤
  // 0.2~0.4초 늦게 온다 (실기기 시험 2026-11-09) — 곧장 대기열로 바꾸면 한 번도 안 보인다.
  // receivingHoldId는 발언이 끝날 때마다 오른다 — 앞 발언의 타이머가 뒤 발언의 유지를 일찍 끝내지 않게
  receivingHold: boolean;
  receivingHoldId: number;
  // 고를 수 있는 밑줄 문장(자기 발화) — 오래된 것이 앞이다. 인식 중 글 안에 밑줄로 보이고(SuggestText), 밑줄이나
  // 「밑줄 N건 고치기」를 누르면 그 문장의 후보 창(SuggestCard)이 뜬다.
  // suggest.done 이 오거나 화면 연결이 끊기면 빠진다
  suggestions: Suggestion[];
  session: SessionEvent | null;
  // 이 세션의 started 를 처음 받은 시각(Date.now). 참여자는 경과 초를 못 받아서 이때부터 센다 (S15P31E111-244).
  // 다시 붙을 때 같은 세션 번호의 started 가 또 와도 그대로 둔다. 세션이 끝나면 null
  sessionStartedAt: number | null;
  rejection: (CommandRejected & { receivedAt: number }) | null;
  // 마지막으로 본 발언자 단말. 발언권 상태에는 끝난 단말 번호가 없어서 이 값으로 누가 끝났는지 안다.
  // 화면 연결이 끊기면 null — 끊긴 동안 누가 말했는지 모른다
  lastSpeaker: string | null;
  // 마이크 열기 실패로 끝난 발언 안내 (S15P31E111-202). 참여자는 내 발언만, 진행자는 모든 발언이다.
  // FAULT_NOTICE_MS 뒤나 다음 발언이 시작되면 지운다
  faultNotice: { deviceNo: string; receivedAt: number } | null;

  // 설정 화면에서 고르는 값 둘 (S15P31E111-209).
  // suggestEnabled 는 이 브라우저의 localStorage 에 남는다 (아래 SUGGEST_ENABLED_KEY). false 면 밑줄·후보 창을 그리지 않고
  // 그 문장을 바로 「그대로」 보낸다 (아래 효과)
  // ttsVoice 는 백엔드에 저장된다 — PUT /api/config {voice} 로 보내면 합성기에 바로 적용되고(다음 구부터) device.json 에 남는다.
  // 연결되면 GET /api/config 의 값으로 맞춘다. 여성 = F3, 남성 = M4 (backend/device/device_b.py VOICE_SID)
  suggestEnabled: boolean;
  ttsVoice: TtsVoice;
  // 후보 창이 열린 밑줄 문장과 그 안에서 고르던 밑줄 자리 (팀장 결정 11/10: 자동 덮개 대신 글 안 밑줄 + 눌렀을 때 창).
  // 밑줄이나 「고치기」 버튼을 눌렀을 때만 연다. 그 문장이 결정되거나(suggest.done) 닫으면 null
  suggestOpen: { localId: string; active: number } | null;

  // 화면의 "대화 신청" 버튼(계약 §7 참여자 명령)을 눌렀다는 낙관적 표시(계약 §8) — 백엔드가
  // floor.request/cancel을 아직 안 받아(NOT_YET) 서버 확인이 안 오므로 로컬에서 먼저 보여준다.
  // 서버가 실제로 requesting/speaking을 보내주면(지원되는 날) 그 값이 이 플래그를 덮는다
  localRequesting: boolean;
}

export type TtsVoice = "female" | "male";

// idle 아무 일 없음 · saving PUT 답 기다림 · restarting 역할이 바뀌어 백엔드가 다시 뜨는 중 ·
// saveFailed 400·500 · roleFailed 다시 뜬 백엔드가 새 역할로 안 왔다(시한) 또는 역할이 명령 인자로 묶였다
export type JoinStatus = "idle" | "saving" | "restarting" | "saveFailed" | "roleFailed";

export interface Suggestion {
  localId: string;
  original: string;
  suspects: Suspect[];
  touched: boolean; // suggest.touch 를 보냈다 — 한 문장에 한 번만 보낸다 (백엔드 회신 2026-11-09)
  // 이미 골랐다(후보 또는 그대로). 하나를 고르면 바로 결정되므로 나머지 밑줄도 더 못 고른다.
  // 덮개는 suggest.done 이 올 때까지 고른 글을 보여 준다
  chosen: { start: number; end: number; term: string } | "keep" | null;
}

// 교정 켬/끔은 이 브라우저의 localStorage 에 남긴다 — 새로고침 뒤에도 그대로다.
// ⚠️ 단말 키오스크는 크롬 프로필이 tmpfs 라 재부팅하면 기본값(켬)으로 돌아간다 (infra kiosk.sh). 재부팅 뒤에도
//    남겨야 하면 목소리처럼 device.json 에 두는 길이 있다 (!126 리뷰)
const SUGGEST_ENABLED_KEY = "e111.suggestEnabled";
function readSuggestEnabled(): boolean {
  try {
    return localStorage.getItem(SUGGEST_ENABLED_KEY) !== "off";
  } catch {
    return true;
  }
}

const initialState: AppState = {
  phase: "setup",

  wsConnected: false,
  reconnectAttempts: 0,

  deviceNo: "",
  role: "participant",
  lang: "ko",
  configured: true,
  deviceRole: null,
  joinStatus: "idle",
  hostDetected: false,

  connection: null,
  connectionLostSec: 0,

  participantFloor: { status: "idle", currentSpeaker: null },
  moderatorFloor: { session: "none", currentSpeaker: null, turn: 0, queue: [], devices: [] },
  moderatorFloorSynced: false,
  moderatorFloorAt: 0,
  utterances: [],
  receivingHold: false,
  receivingHoldId: 0,
  suggestions: [],
  session: null,
  sessionStartedAt: null,
  rejection: null,
  lastSpeaker: null,
  faultNotice: null,
  suggestEnabled: readSuggestEnabled(),
  ttsVoice: "female",
  suggestOpen: null,
  localRequesting: false,
};

// 수신 화면에 쌓아 둘 문장 수. 화면에는 맨 아래(최신) 몇 줄이 보이고, 위로 끌면 앞 문장을 본다
const MAX_UTTERANCES = 20;
// 참여자 발언이 끝난 뒤 진행자 수신 화면을 유지하는 시간
const RECEIVING_HOLD_MS = 5000;
// 밑줄 문장의 안전장치: suggest.done 이 이만큼 안 오면 덮개를 스스로 닫는다. 보류(5초, device_b.py HOLD_S)는 백엔드가 재고
// done 은 늘 오지만, 안 오면 덮개가 화면을 계속 가린다 (done 을 모르는 백엔드 판 등).
// ⚠️ 보류 × 2(10초)보다 길어야 한다 — 첫 touch 가 보류를 처음부터 다시 재므로, 짧으면 고르는 중인 덮개가 정해지기 전에 닫힌다
const SUGGEST_GIVEUP_MS = 15000;
// 마이크 열기 실패 안내를 보이는 시간. 명령 거부 배너(3초)와 같다
const FAULT_NOTICE_MS = 3000;
// 역할을 바꾼 Join 에서 새 역할의 device.info 를 기다리는 시간. 백엔드가 0.5초 뒤 끝나고 → 유닛이 6초 기다려 다시 띄우고 →
// 모델까지 올리는 시간이다 (-227 리뷰). Pi 실측은 아직 없다 — 넘으면 늘린다.
// !140 전 백엔드는 저장만 하고 다시 뜨지 않는다 — 그때 이 시한 뒤 「역할을 바꾸지 못했습니다」를 보인다
const ROLE_RESTART_GIVEUP_MS = 60000;
// PUT 답을 기다리는 시간. 넘으면 네트워크 오류와 같이 본다
const SAVE_TIMEOUT_MS = 5000;

type Action =
  | { kind: "SET_ROLE"; role: Role }
  | { kind: "SET_LANG"; lang: Lang }
  | { kind: "SET_SUGGEST_ENABLED"; value: boolean }
  | { kind: "SET_TTS_VOICE"; voice: TtsVoice }
  | { kind: "JOIN" }
  | { kind: "SET_JOIN_STATUS"; status: JoinStatus }
  | { kind: "LEAVE" }
  | { kind: "WS_OPEN" }
  | { kind: "WS_CLOSE"; attempt: number }
  | { kind: "SERVER_EVENT"; event: ServerEvent }
  | { kind: "CLEAR_REJECTION" }
  | { kind: "CLEAR_FAULT_NOTICE" }
  | { kind: "SET_LOCAL_REQUESTING"; value: boolean }
  | { kind: "END_RECEIVING_HOLD"; id: number }
  | { kind: "SUGGEST_TOUCH"; localId: string }
  | { kind: "SUGGEST_CHOOSE"; localId: string; chosen: NonNullable<Suggestion["chosen"]> }
  | { kind: "SUGGEST_GIVEUP"; localId: string }
  | { kind: "SUGGEST_OPEN"; localId: string; active: number }
  | { kind: "SUGGEST_CLOSE" }
  | { kind: "TICK" };

function reducer(state: AppState, action: Action): AppState {
  switch (action.kind) {
    case "SET_ROLE":
      return { ...state, role: action.role };
    case "SET_LANG":
      return { ...state, lang: action.lang };
    case "SET_SUGGEST_ENABLED":
      return { ...state, suggestEnabled: action.value, suggestOpen: action.value ? state.suggestOpen : null };
    case "SUGGEST_OPEN":
      return { ...state, suggestOpen: { localId: action.localId, active: action.active } };
    case "SUGGEST_CLOSE":
      return { ...state, suggestOpen: null };
    case "SET_TTS_VOICE":
      return { ...state, ttsVoice: action.voice };
    case "JOIN":
      return { ...state, phase: "session", joinStatus: "idle" };
    case "SET_JOIN_STATUS":
      return { ...state, joinStatus: action.status };
    case "LEAVE":
      return backToSetup(state);
    case "WS_OPEN":
      return { ...state, wsConnected: true, reconnectAttempts: 0 };
    case "WS_CLOSE":
      // 화면 연결이 끊기면 진행자가 아직 있는지 모른다 — 다시 붙어 connection.status가 와야 안다
      // 진행자 발언권 상태도 다시 받아야 안다 (백엔드가 다시 떴으면 세션이 없어졌을 수 있다).
      // 받은 문장도 비운다 — seq는 화면 서버가 뜰 때마다 1부터 다시 세므로, 남겨 두면 다시 뜬 뒤의 seq 1이
      // 앞 목록의 seq 1과 겹쳐 번역문이 두 줄을 다 바꾼다 (!98 리뷰)
      return {
        ...state,
        wsConnected: false,
        reconnectAttempts: action.attempt,
        hostDetected: false,
        moderatorFloorSynced: false,
        utterances: [],
        receivingHold: false,
        // 끊긴 동안 결정됐을 수 있고 그 suggest.done 은 못 받는다 — 고를 수 없는 덮개를 남기지 않는다
        suggestions: [],
        // 끊긴 동안 다른 단말이 말했을 수 있다 — 다시 붙어 받은 device_fault 를 엉뚱한 단말로 안내하지 않는다
        lastSpeaker: null,
      };
    case "CLEAR_REJECTION":
      return { ...state, rejection: null };
    case "CLEAR_FAULT_NOTICE":
      return { ...state, faultNotice: null };
    case "SET_LOCAL_REQUESTING":
      return { ...state, localRequesting: action.value };
    case "END_RECEIVING_HOLD":
      return action.id === state.receivingHoldId ? { ...state, receivingHold: false } : state;
    case "SUGGEST_TOUCH":
      return updateSuggestion(state, action.localId, { touched: true });
    case "SUGGEST_CHOOSE":
      return updateSuggestion(state, action.localId, { chosen: action.chosen });
    case "SUGGEST_GIVEUP":
      return {
        ...state,
        suggestions: state.suggestions.filter((s) => s.localId !== action.localId),
        suggestOpen: state.suggestOpen?.localId === action.localId ? null : state.suggestOpen,
      };
    case "TICK":
      return tick(state);
    case "SERVER_EVENT":
      return applyServerEvent(state, action.event);
    default:
      return state;
  }
}

// 설정 화면으로 돌아간다 — 나가기 버튼, 그리고 세션이 끝났다는 알림(session: ended) 둘 다 이 길이다.
// 지난 세션의 화면 값(수신 줄·낙관적 요청 표시·거부 배너)은 들고 가지 않는다
function backToSetup(state: AppState): AppState {
  return {
    ...state,
    phase: "setup",
    utterances: [],
    receivingHold: false,
    suggestions: [],
    localRequesting: false,
    rejection: null,
    faultNotice: null,
  };
}

// 방금 마이크 열기 실패(device_fault)로 끝난 발언의 단말. 아니면 null.
// lastEndReason 은 다음 발언이 시작될 때까지 같은 값으로 거듭 온다 (backend/device/screen_ws.py:458-465) —
// device_fault 로 바뀌는 순간만 본다. 끝난 단말은 마지막으로 본 발언자다. 못 봤으면(막 붙었다) 안내하지 않는다
function faultEnded(before: EndReason | undefined, after: EndReason | undefined, lastSpeaker: string | null) {
  if (after !== "device_fault" || before === "device_fault") return null;
  return lastSpeaker;
}

// 발언권 상태 하나를 받은 뒤의 발언자 기억과 안내. show 는 안내할 단말인가 (참여자는 나만, 진행자는 모두)
function trackFault(
  state: AppState,
  before: EndReason | undefined,
  after: { currentSpeaker: { deviceNo: string } | null; lastEndReason?: EndReason },
  show: (deviceNo: string) => boolean,
): Pick<AppState, "lastSpeaker" | "faultNotice"> {
  if (after.currentSpeaker) {
    // 새 발언이 시작됐다 — 지난 안내는 지운다
    return { lastSpeaker: after.currentSpeaker.deviceNo, faultNotice: null };
  }
  const ended = faultEnded(before, after.lastEndReason, state.lastSpeaker);
  const faultNotice = ended && show(ended) ? { deviceNo: ended, receivedAt: Date.now() } : state.faultNotice;
  return { lastSpeaker: state.lastSpeaker, faultNotice };
}

function updateSuggestion(state: AppState, localId: string, patch: Partial<Suggestion>): AppState {
  return { ...state, suggestions: state.suggestions.map((s) => (s.localId === localId ? { ...s, ...patch } : s)) };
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
        deviceRole: event.payload.role,
        lang: event.payload.lang,
        configured: event.payload.configured,
      };
    case "utterance": {
      const u = event.payload;
      const utterances = [...state.utterances, u].slice(-MAX_UTTERANCES);
      // 밑줄이 있는 자기 발화 — 백엔드가 보내기를 보류하고 화면이 고르기를 기다린다
      if (!u.localId || !u.suspects?.length) return { ...state, utterances };
      const suggestion: Suggestion = { localId: u.localId, original: u.original, suspects: u.suspects, touched: false, chosen: null };
      return { ...state, utterances, suggestions: [...state.suggestions, suggestion] };
    }
    case "suggest.done": {
      // 결정된 글로 목록의 그 줄을 바꾸고 밑줄을 지운다. 덮개에서도 뺀다
      const { localId, text } = event.payload;
      return {
        ...state,
        utterances: state.utterances.map((u) =>
          u.localId === localId ? { ...u, original: text, suspects: undefined } : u,
        ),
        suggestions: state.suggestions.filter((s) => s.localId !== localId),
        suggestOpen: state.suggestOpen?.localId === localId ? null : state.suggestOpen,
      };
    }
    case "utterance.translated": {
      // 번역문은 원문과 다른 메시지로, 구가 나올 때마다 온다 (backend/device/screen_ws.py:62-98).
      // seq가 같은 문장에 붙인다 — 다음 문장이 먼저 와 있어도 앞 문장의 번역을 버리지 않는다.
      // 목록에서 이미 밀려난 문장의 번역만 버린다
      const { seq, translated, done, stopped } = event.payload;
      if (!state.utterances.some((u) => u.seq === seq)) return state;
      return {
        ...state,
        utterances: state.utterances.map((u) =>
          u.seq === seq ? { ...u, translated, translationDone: done, translationStopped: stopped } : u,
        ),
      };
    }
    case "floor.state.participant": {
      // 서버가 idle이 아닌 실제 상태를 보내주면 그 값이 진짜다 — 낙관적 표시는 더 이상 필요 없다.
      // ⚠️ 누군가(진행자 포함) 말하는 동안엔 status가 "idle" 그대로라도(대기열 자리는 그대로,
      //    그냥 듣는 입장) currentSpeaker가 채워진다 — 이때는 localRequesting을 끄지 않는다.
      //    화면(ParticipantScreen)이 currentSpeaker를 직접 보고 그 순간만 수신 화면으로 가리며,
      //    말하기가 끝나 currentSpeaker가 다시 null이 되면 "요청 중" 표시가 저절로 돌아온다
      const p = event.payload;
      // lastEndReason 은 누구 발언이든 온다 — 참여자 화면은 내 발언이 끝난 것만 안내한다
      const fault = trackFault(state, state.participantFloor.lastEndReason, p, (no) => no === state.deviceNo);
      return {
        ...state,
        participantFloor: p,
        localRequesting: p.status === "idle" ? state.localRequesting : false,
        ...fault,
      };
    }
    case "floor.state.moderator": {
      // 참여자가 말하다 멈췄으면 잠시 수신 화면을 유지한다 — 진행자 본인 발언이 끝난 것은 해당 없다
      const before = state.moderatorFloor.currentSpeaker;
      const participantEnded = before?.role === "participant" && !event.payload.currentSpeaker;
      // 진행자는 참여자 발언과 본인 발언 모두 안내한다
      const fault = trackFault(state, state.moderatorFloor.lastEndReason, event.payload, () => true);
      return {
        ...state,
        moderatorFloor: event.payload,
        moderatorFloorSynced: true,
        moderatorFloorAt: Date.now(),
        ...(participantEnded && { receivingHold: true, receivingHoldId: state.receivingHoldId + 1 }),
        ...fault,
      };
    }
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
      // 진행자가 세션을 끝내면 모든 단말이 ended를 받는다 (backend/control/device_link.py _session →
      // screen_ws.py SessionEnded). 진행자·참여자 모두 설정 화면으로 돌아간다 (팀장 요청 2026-11-09)
      if (event.payload.state === "ended") return backToSetup({ ...state, session: event.payload, sessionStartedAt: null });
      return {
        ...state,
        session: event.payload,
        // 화면이 다시 붙으면 백엔드가 같은 started 를 또 보낸다 (screen_ws.py 접속 직후 묶음) — 새 세션일 때만 다시 잰다
        sessionStartedAt:
          state.sessionStartedAt !== null && state.session?.state === "started" && state.session.sessionId === event.payload.sessionId
            ? state.sessionStartedAt
            : Date.now(),
      };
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
  setSuggestEnabled: (value: boolean) => void;
  setTtsVoice: (voice: TtsVoice) => void;
  join: () => void; // 설정을 저장하고 들어간다 (S15P31E111-227). 결과는 state.joinStatus
  dismissJoinStatus: () => void; // 「저장 실패」·「역할을 바꾸지 못했습니다」 닫기
  leave: () => void; // 나가기 버튼. 진행자는 세션을 끝내고, 참여자는 이 단말만 설정 화면으로 간다
  sendCommand: (cmd: ClientCommand) => void;
  requestFloor: () => void; // "대화 신청" 버튼. 명령을 보내고 낙관적으로 바로 보여준다 (계약 §8)
  cancelFloorRequest: () => void;
  // 밑줄 문장 고르기 (SuggestOverlay). 셋 다 응답이 없고, 결정되면 suggest.done 이 온다
  suggestTouch: (localId: string) => void;
  suggestPick: (localId: string, pick: { start: number; end: number; term: string }) => void;
  suggestKeep: (localId: string) => void;
  openSuggest: (localId: string, active: number) => void; // 밑줄 또는 「고치기」 버튼을 눌렀다 — 보류 타이머도 다시 재게 한다
  closeSuggest: () => void;
  // 다이얼 입력을 받는다. 돌려준 함수로 끊는다. 상태가 아니라 사건이라 reducer 를 안 거친다 —
  // 같은 스텝이 두 번 와도 둘 다 한 칸씩이어야 한다. 설정 화면은 SetupScreen 이, 나머지 화면은 DialNavigator 가 받는다
  // (S15P31E111-222 · -234)
  subscribeDial: (listener: (input: DialInput) => void) => () => void;
}

const SessionContext = createContext<SessionContextValue | null>(null);

export function SessionProvider({ children }: { children: ReactNode }) {
  const [state, dispatch] = useReducer(reducer, initialState);
  const socketRef = useRef<ScreenSocket | null>(null);
  // 세션이 없는 동안 session.start를 이미 보냈다 — 답(floor.state.moderator)이 오기 전에 또 보내지 않는다
  const sessionStartSent = useRef(false);
  // 역할을 바꾼 Join 에서 기다리는 새 역할 (joinStatus restarting 동안만 뜻이 있다)
  const pendingRole = useRef<Role | null>(null);
  // 역할을 바꿔 다시 뜬 참여자 백엔드에서 진행자 단말 감지를 기다린다 (아래 효과)
  const joinOnHost = useRef(false);
  // GET /api/config 가 한 번이라도 답했다 = 단말이다. 단말은 백엔드가 화면 앱을 내주므로 화면이 떠 있으면 백엔드도 떠 있다 —
  // 그때 저장이 안 되면 들어가지 않는다. 미리보기(infra/preview/server.py)에는 /api/config 가 없어 false 로 남는다 (-227 리뷰)
  const configApi = useRef(false);
  const dialListeners = useRef(new Set<(input: DialInput) => void>());
  // 렌더마다 새 함수면 받는 쪽 효과가 매번 끊었다 다시 건다 — 한 번 만들어 둔다
  const subscribeDial = useCallback((listener: (input: DialInput) => void) => {
    dialListeners.current.add(listener);
    return () => {
      dialListeners.current.delete(listener);
    };
  }, []);

  // 노트북 시연용 키보드 (S15P31E111-247, 팀 요청 11/25 — 단말 한 대를 노트북으로 대신한다).
  // ← → = 다이얼 돌리기, Space = 다이얼 누르기, Enter = 아케이드(단말) 버튼. 단말에는 키보드가 없어 늘 켜 둔다.
  // Enter 는 단말 버튼과 같은 명령을 보낸다 — 백엔드가 화면 명령을 버튼과 똑같이 받는다
  // (screen_ws.py floor.request·cancel·release, control/floor.py ScreenToggle = 진행자 버튼)
  const stateRef = useRef(state);
  useEffect(() => {
    stateRef.current = state;
  });
  useEffect(() => {
    const listeners = dialListeners.current;
    const press = () => {
      const s = stateRef.current;
      const socket = socketRef.current;
      if (!socket) return;
      if (s.role === "moderator") {
        socket.send({ type: "floor.moderator_speak", payload: { turn: s.moderatorFloor.turn } });
        return;
      }
      const status = effectiveParticipantStatus(s);
      if (status === "idle") {
        socket.send({ type: "floor.request" });
        dispatch({ kind: "SET_LOCAL_REQUESTING", value: true });
      } else if (status === "requesting") {
        socket.send({ type: "floor.cancel" });
        dispatch({ kind: "SET_LOCAL_REQUESTING", value: false });
      } else if (status === "speaking") {
        socket.send({ type: "floor.release" });
      }
      // session_idle · disconnected: 받아 줄 세션·진행자가 없다
    };
    const onKey = (e: KeyboardEvent) => {
      if (e.ctrlKey || e.metaKey || e.altKey) return;
      const dial: DialInput | null =
        e.key === "ArrowLeft" ? { type: "input.dial", payload: { step: -1 } }
        : e.key === "ArrowRight" ? { type: "input.dial", payload: { step: 1 } }
        : e.key === " " ? { type: "input.select", payload: {} }
        : null;
      if (!dial && e.key !== "Enter") return;
      // 다이얼이 고른 버튼에 브라우저 포커스도 가 있어 Space · Enter 가 그 버튼을 한 번 더 누르지 않게 막는다
      e.preventDefault();
      if (e.type !== "keydown" || (e.repeat && e.key !== "ArrowLeft" && e.key !== "ArrowRight")) return;
      if (dial) listeners.forEach((listener) => listener(dial));
      else press();
    };
    window.addEventListener("keydown", onKey);
    window.addEventListener("keyup", onKey); // Space 는 keyup 에서 버튼을 누른다 — 그것도 막는다
    return () => {
      window.removeEventListener("keydown", onKey);
      window.removeEventListener("keyup", onKey);
    };
  }, []);

  useEffect(() => {
    const listeners = dialListeners.current;
    const socket = connectScreenSocket({
      onEvent: (event) => {
        if (event.type === "input.dial" || event.type === "input.select") {
          listeners.forEach((listener) => listener(event));
          return;
        }
        dispatch({ kind: "SERVER_EVENT", event });
      },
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

  // 연결될 때마다 백엔드에 저장된 목소리로 맞춘다 (device.json voice). 없으면(옛 백엔드 · 아직 안 고름) 화면 값 그대로.
  // 답이 오면 이 화면은 단말 백엔드가 내준 것이다 — Join 이 저장 없이 들어가지 못하게 표시해 둔다 (configApi)
  useEffect(() => {
    if (!state.wsConnected) return;
    let gone = false;
    fetch("/api/config")
      .then((r) => (r.ok ? r.json() : null))
      .then((c: { voice?: TtsVoice | null } | null) => {
        if (c) configApi.current = true;
        if (!gone && (c?.voice === "female" || c?.voice === "male")) dispatch({ kind: "SET_TTS_VOICE", voice: c.voice });
      })
      .catch(() => {});
    return () => {
      gone = true;
    };
  }, [state.wsConnected]);

  // 진행자가 Join한 상태인데 세션이 없으면 session.start를 보낸다. 두 경우가 이 한 규칙이다
  //   - Join 직후 (백엔드 요청 2026-11-06)
  //   - 백엔드가 다시 떠서 세션이 없어졌을 때 (실기기 시험 2026-11-09 — 화면만 Join 상태로 남아
  //     「대화 신청」이 no_session으로 계속 거부됐다)
  // ⚠️ 진행자가 세션을 끝내면 설정 화면으로 돌아가므로(leave · session ended) 끝낸 세션을 다시 열지는 않는다.
  //    floor.state.moderator를 이번 연결에서 받기 전(moderatorFloorSynced=false)의 session은 기본값이라 보지 않는다
  useEffect(() => {
    if (state.moderatorFloor.session === "running") {
      sessionStartSent.current = false;
      return;
    }
    if (state.phase !== "session" || state.role !== "moderator" || !state.moderatorFloorSynced) {
      sessionStartSent.current = false;
      return;
    }
    if (sessionStartSent.current) return;
    sessionStartSent.current = true;
    socketRef.current?.send({ type: "session.start" });
  }, [state.phase, state.role, state.moderatorFloorSynced, state.moderatorFloor.session]);

  // 역할을 바꾼 Join — 백엔드가 끝나고 다시 떠서 새 역할의 device.info 를 보내면 들어간다 (S15P31E111-227).
  // 그 전에 들어가면 진행자 session.start 가 곧 내려갈 옛 백엔드로 간다.
  // 참여자는 진행자 단말 감지(connection.status)가 device.info 뒤에 따로 온다 — 덮개는 걷고, 감지되면 들어간다(아래 효과)
  useEffect(() => {
    if (state.joinStatus !== "restarting") return;
    if (!state.wsConnected || state.deviceRole !== pendingRole.current) return;
    if (state.deviceRole === "moderator" || state.hostDetected) {
      dispatch({ kind: "JOIN" });
      return;
    }
    joinOnHost.current = true;
    dispatch({ kind: "SET_JOIN_STATUS", status: "idle" });
  }, [state.joinStatus, state.wsConnected, state.deviceRole, state.hostDetected]);

  // 이미 Join 을 눌렀다 — 진행자 단말이 감지되면 다시 누르지 않아도 들어간다. 그 사이 설정을 바꾸면 그만둔다(setRole·setLang)
  useEffect(() => {
    if (!joinOnHost.current || state.phase !== "setup" || !state.hostDetected) return;
    joinOnHost.current = false;
    dispatch({ kind: "JOIN" });
  }, [state.phase, state.hostDetected]);

  useEffect(() => {
    if (state.joinStatus !== "restarting") return;
    const timer = setTimeout(() => dispatch({ kind: "SET_JOIN_STATUS", status: "roleFailed" }), ROLE_RESTART_GIVEUP_MS);
    return () => clearTimeout(timer);
  }, [state.joinStatus]);

  // 참여자 발언이 끝난 뒤의 수신 화면 유지를 RECEIVING_HOLD_MS 뒤에 끝낸다
  useEffect(() => {
    if (!state.receivingHold) return;
    const id = state.receivingHoldId;
    const timer = setTimeout(() => dispatch({ kind: "END_RECEIVING_HOLD", id }), RECEIVING_HOLD_MS);
    return () => clearTimeout(timer);
  }, [state.receivingHold, state.receivingHoldId]);

  // 밑줄 문장의 안전장치 — suggest.done 이 SUGGEST_GIVEUP_MS 동안 안 오면 스스로 뺀다
  const firstSuggestion = state.suggestions[0]?.localId;
  useEffect(() => {
    if (!firstSuggestion) return;
    const timer = setTimeout(() => dispatch({ kind: "SUGGEST_GIVEUP", localId: firstSuggestion }), SUGGEST_GIVEUP_MS);
    return () => clearTimeout(timer);
  }, [firstSuggestion]);

  // 문장 교정을 껐으면 밑줄 문장을 고를 사람이 없다 — 덮개 없이 바로 「그대로」 보낸다.
  // 안 보내면 백엔드가 보류 시간 동안 상대에게 보내지 않고 기다린다
  const firstUnchosen = state.suggestions.find((s) => s.chosen === null)?.localId;
  useEffect(() => {
    if (state.suggestEnabled || !firstUnchosen) return;
    socketRef.current?.send({ type: "suggest.keep", payload: { localId: firstUnchosen } });
    dispatch({ kind: "SUGGEST_CHOOSE", localId: firstUnchosen, chosen: "keep" });
  }, [state.suggestEnabled, firstUnchosen]);

  // 명령 거부 배너는 3초 이상 보인 뒤 스스로 지운다 (계약 §7)
  useEffect(() => {
    if (!state.rejection) return;
    const timer = setTimeout(() => dispatch({ kind: "CLEAR_REJECTION" }), 3000);
    return () => clearTimeout(timer);
  }, [state.rejection]);

  // 마이크 열기 실패 안내도 같은 식으로 스스로 지운다. 새 안내가 오면 receivedAt 이 달라 처음부터 다시 잰다
  useEffect(() => {
    if (!state.faultNotice) return;
    const timer = setTimeout(() => dispatch({ kind: "CLEAR_FAULT_NOTICE" }), FAULT_NOTICE_MS);
    return () => clearTimeout(timer);
  }, [state.faultNotice]);

  // 밑줄 문장을 처음 만질 때 한 번, 백엔드 보류 타이머를 처음부터 다시 재게 한다 (한 문장에 한 번만 — 백엔드 회신 2026-11-09).
  // 후보 창 안을 만질 때뿐 아니라 **밑줄을 눌러 창을 여는 순간**에도 보낸다 — 고민하는 사이에 보류가 끝나 창이 닫히지 않게
  const touch = (localId: string) => {
    if (state.suggestions.find((s) => s.localId === localId)?.touched !== false) return;
    socketRef.current?.send({ type: "suggest.touch", payload: { localId } });
    dispatch({ kind: "SUGGEST_TOUCH", localId });
  };

  const value: SessionContextValue = {
    state,
    setRole: (role) => {
      joinOnHost.current = false;
      dispatch({ kind: "SET_ROLE", role });
    },
    setLang: (lang) => {
      joinOnHost.current = false;
      dispatch({ kind: "SET_LANG", lang });
    },
    setSuggestEnabled: (value) => {
      try {
        localStorage.setItem(SUGGEST_ENABLED_KEY, value ? "on" : "off");
      } catch {
        // 저장 못 해도 이번 실행에는 적용된다
      }
      dispatch({ kind: "SET_SUGGEST_ENABLED", value });
    },
    setTtsVoice: (voice) => {
      dispatch({ kind: "SET_TTS_VOICE", voice });
      // 백엔드에 저장하고 바로 적용한다. 실패해도 화면 값은 바뀐 채 둔다 — 다음 연결 때 GET 이 되돌린다
      fetch("/api/config", { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ voice }) }).catch(() => {});
    },
    join: () => {
      // 설정 화면에서 고른 역할·언어를 백엔드에 저장하고 들어간다 (S15P31E111-227, 백엔드 요청 11/11).
      // 저장 안 하면 화면만 고른 역할로 돌고 백엔드는 device.json 역할 그대로다 — 자체망 2회차에 세션이 한 번도 안 열렸다
      if (state.joinStatus === "saving" || state.joinStatus === "restarting") return;
      const { role, lang, deviceRole } = state;
      const switching = deviceRole !== null && role !== deviceRole;
      // 참여자는 진행자 단말이 감지됐을 때만 들어간다. 진행자는 자기가 진행자 단말이라 기다릴 것이 없다.
      // 역할을 바꾸는 Join 이면 감지 여부는 옛 역할 백엔드의 값이라 보지 않는다 — 다시 뜬 뒤 본다 (위 효과)
      if (!switching && role !== "moderator" && !state.hostDetected) return;
      dispatch({ kind: "SET_JOIN_STATUS", status: "saving" });
      fetch("/api/config", {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ role, lang }),
        signal: AbortSignal.timeout(SAVE_TIMEOUT_MS),
      })
        .then(async (res) => {
          // 400 틀린 값 · 500 파일을 못 썼다 (backend/device/rest_api.py:4) — 설정 화면에 남는다
          if (res.status === 400 || res.status >= 500) return dispatch({ kind: "SET_JOIN_STATUS", status: "saveFailed" });
          const saved: { role?: Role } | null = res.ok ? await res.json().catch(() => null) : null;
          // 404·405·JSON 아닌 답: 미리보기면 /api/config 가 없는 서버라 저장 없이 들어간다. 단말이면 저장 실패다
          if (!saved) return dispatch(configApi.current ? { kind: "SET_JOIN_STATUS", status: "saveFailed" } : { kind: "JOIN" });
          // 답의 role 은 「다시 뜨면 돌 역할」이다. 고른 역할과 다르면 명령 인자 --role 이 묶고 있어 바꿀 수 없다
          if (saved.role !== role) return dispatch({ kind: "SET_JOIN_STATUS", status: "roleFailed" });
          // 지금 돌고 있는 역할과 다르면 백엔드가 0.5초 뒤 끝나고 단말 유닛이 다시 띄운다 (S15P31E111-221). 새 역할로 오면 위 효과가 들어간다
          if (deviceRole !== null && saved.role !== deviceRole) {
            pendingRole.current = saved.role;
            return dispatch({ kind: "SET_JOIN_STATUS", status: "restarting" });
          }
          dispatch({ kind: "JOIN" }); // 진행자 session.start는 위 효과가 보낸다
        })
        // 네트워크 오류·시한 초과도 같다 — 미리보기만 들어가고 단말은 저장 실패다
        .catch(() => dispatch(configApi.current ? { kind: "SET_JOIN_STATUS", status: "saveFailed" } : { kind: "JOIN" }));
    },
    dismissJoinStatus: () => dispatch({ kind: "SET_JOIN_STATUS", status: "idle" }),
    leave: () => {
      if (state.role === "moderator") {
        // 세션을 끝내면 참여자도 ended를 받아 설정 화면으로 간다. 세션이 없으면 보낼 것이 없다(no_session 거부)
        if (state.moderatorFloor.session === "running") socketRef.current?.send({ type: "session.end" });
      } else if (effectiveParticipantStatus(state) === "requesting") {
        // 참여자가 세션에서 빠지는 명령은 없다 — 대기열 자리만 비우고 이 화면만 나간다
        socketRef.current?.send({ type: "floor.cancel" });
      }
      dispatch({ kind: "LEAVE" });
    },
    sendCommand: (cmd) => socketRef.current?.send(cmd),
    subscribeDial,
    requestFloor: () => {
      socketRef.current?.send({ type: "floor.request" });
      dispatch({ kind: "SET_LOCAL_REQUESTING", value: true });
    },
    cancelFloorRequest: () => {
      socketRef.current?.send({ type: "floor.cancel" });
      dispatch({ kind: "SET_LOCAL_REQUESTING", value: false });
    },
    suggestTouch: touch,
    suggestPick: (localId, pick) => {
      socketRef.current?.send({ type: "suggest.pick", payload: { localId, ...pick } });
      dispatch({ kind: "SUGGEST_CHOOSE", localId, chosen: pick });
    },
    suggestKeep: (localId) => {
      socketRef.current?.send({ type: "suggest.keep", payload: { localId } });
      dispatch({ kind: "SUGGEST_CHOOSE", localId, chosen: "keep" });
    },
    openSuggest: (localId, active) => {
      touch(localId);
      dispatch({ kind: "SUGGEST_OPEN", localId, active });
    },
    closeSuggest: () => dispatch({ kind: "SUGGEST_CLOSE" }),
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
