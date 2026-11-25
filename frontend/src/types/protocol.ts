// 화면(React) <-> 백엔드 WebSocket 계약 v3 (2026-11-03 전달, 저장소엔 문서 자체가 없다).
// 실제 송수신 값은 backend/device/screen_ws.py(커밋 23168e2, S15P31E111-163)가 정본이다 —
// 계약 문서가 정한 칸 중 백엔드가 아직 안 채우는 칸은 여기서도 뺀다(옵셔널이 아니라 아예 없음).
// 예외: utterance.translated — 화면이 "번역문이 없을 때"를 따로 그려야 해서 옵셔널로 둔다.

export type Lang = "ko" | "en";
export type Role = "moderator" | "participant";

// 당분간 ok·lost 둘만 온다 — weak·reconnecting을 가르는 숫자(재시도 횟수·마지막 수신 경과)가
// 발언권 쪽에서 화면 서버로 안 넘어온다 (screen_ws.py _connection_message).
export type ConnectionStatus = "ok" | "lost";

export interface ConnectionStatusPayload {
  status: ConnectionStatus;
  // 진행자 단말 번호 (S15P31E111-198). 진행자를 아직 모르면 null. 진행자 단말에는 제 번호가 온다.
  // lost여도 마지막으로 안 번호가 그대로 온다 ("ssafy-01과 끊김"). 바뀌면 connection.status가 다시 온다.
  // 옵셔널인 까닭: 이 칸이 없던 백엔드와 미리보기 서버(infra/preview/server.py)는 안 싣는다
  moderatorDeviceNo?: string | null;
}

export interface DeviceInfo {
  deviceNo: string; // "ssafy-01" 형식
  role: Role;
  lang: Lang;
  configured: boolean; // false면 설정 화면. 설정 파일이 아직 없어 지금은 항상 true
}

export type ParticipantFloorStatus = "session_idle" | "idle" | "requesting" | "speaking" | "disconnected";

// device_fault = 마이크를 못 열어 스스로 반납했다 (backend/contract/events.py EndReason, S15P31E111-202).
// 끝난 단말 번호는 안 실려 온다 — 화면이 마지막으로 본 발언자로 안다 (sessionStore faultEnded)
export type EndReason =
  | "self"
  | "timeout"
  | "moderator"
  | "barge_in"
  | "disconnect"
  | "session_end"
  | "device_fault";

export interface ParticipantFloorState {
  status: ParticipantFloorStatus;
  currentSpeaker: { deviceNo: string } | null;
  silenceSec?: number; // speaking일 때만. 서버가 1초마다 다시 보낸다
  recognizedText?: string; // 문장 단위로 늘어난다(흐르지 않음) — 서버가 문장을 통째로 이어 보낸다
  lastEndReason?: EndReason;
}

export interface ModeratorCurrentSpeaker {
  deviceNo: string;
  role: Role;
  silenceSec?: number; // 진행자 본인 발언일 때만 온다 — 남의 무음은 이 단말이 모른다
}

export interface QueueEntry {
  deviceNo: string;
  waitingSec: number;
}

export interface DeviceConnectionEntry {
  deviceNo: string;
  connection: ConnectionStatus;
}

export interface ModeratorFloorState {
  session: "none" | "running";
  currentSpeaker: ModeratorCurrentSpeaker | null;
  turn: number; // floor.moderator_speak가 그대로 되싣는 값
  queue: QueueEntry[];
  devices: DeviceConnectionEntry[]; // 접속 현황(다른 단말만) — 승인 가능 여부 판단용
  recognizedText?: string; // 진행자 본인이 말하는 동안
  sessionElapsedSec?: number; // session이 running일 때만
  lastEndReason?: EndReason;
}

export interface IncomingUtterance {
  seq: number;
  fromDeviceNo: string;
  fromRole?: Role;
  srcLang: Lang;
  original: string;
  // 번역문이 뒤따라 오는가. 백엔드(A)가 정한다 — 같은 언어면 false (screen_ws.py, S15P31E111-178)
  willTranslate: boolean;
  // 아래 셋은 utterance.translated 메시지로 채워진다 (sessionStore). 처음 올 때는 없다
  translated?: string; // 지금까지 옮긴 전부. 구가 나올 때마다 길어진다
  translationDone?: boolean; // true면 더 안 온다
  translationStopped?: boolean; // done일 때만. true = 끼어들기로 잘림
  // 아래 둘은 밑줄(오인식 의심 단어)이 있는 **자기 발화**에만 온다 (screen_ws.py _spoken, MR !97).
  // 백엔드가 상대에게 보내기를 잠시 보류하고, 화면이 suggest.* 로 고른 결과를 알린다
  localId?: string; // 이 문장의 번호. seq(화면 줄 번호)와 다른 번호다
  suspects?: Suspect[];
}

// original.slice(start, end) === heard. cands 는 최대 3개
export interface Suspect {
  start: number;
  end: number;
  heard: string;
  cands: string[];
}

// 밑줄 문장이 어떤 글로 결정됐는가 — 고르든(pick) 그대로든(keep) 보류가 끝나든(timeout·end) 한 번 온다.
// 「상대에게 도착했다」가 아니라 「더는 못 고친다」다 (백엔드 회신 2026-11-09, 안)
export interface SuggestDone {
  localId: string;
  text: string; // 상대에게 나가는 글
  by: "pick" | "keep" | "timeout" | "end";
}

export interface TranslatedUtterance {
  seq: number; // 어느 원문 줄의 번역인가 (IncomingUtterance.seq)
  translated: string;
  done: boolean;
  stopped?: boolean; // done일 때만 실린다
}

export interface SessionEvent {
  state: "started" | "ended";
  sessionId: string;
}

// 다이얼 (S15P31E111-206 백엔드 · -222 화면). 한 스텝에 하나씩 온다 — 시계방향 +1. 뜻(이동·값 바꾸기)은 화면이 정한다
// (backend/device/screen_ws.py 머리 「다이얼」). 설정 화면은 SetupScreen, 나머지 화면은 DialNavigator 가 받는다 —
// 화면이 터치가 안 되므로 화면 조작은 다이얼뿐이다 (S15P31E111-247)
export type DialInput = { type: "input.dial"; payload: { step: 1 | -1 } } | { type: "input.select"; payload: Record<string, never> };

export type RejectReason =
  | "not_moderator"
  | "no_session"
  | "session_active"
  | "speaker_busy"
  | "device_disconnected"
  | "not_in_queue"
  | "no_speaker"
  | "moderator_speaking"
  | "not_speaker"
  | "disconnected"
  | "stale_turn";

export interface CommandRejected {
  cmd_id?: string; // 보낼 때 cmd_id를 안 실었으면 응답에도 빠진다
  reason: RejectReason;
  deviceNo?: string; // 대상이 있는 명령일 때만
}

// 서버(백엔드) -> 화면
export type ServerEvent =
  | { type: "device.info"; payload: DeviceInfo }
  | { type: "utterance"; payload: IncomingUtterance }
  | { type: "utterance.translated"; payload: TranslatedUtterance }
  | { type: "floor.state.participant"; payload: ParticipantFloorState }
  | { type: "floor.state.moderator"; payload: ModeratorFloorState }
  | { type: "connection.status"; payload: ConnectionStatusPayload }
  | { type: "session"; payload: SessionEvent }
  | { type: "command.rejected"; payload: CommandRejected }
  | { type: "suggest.done"; payload: SuggestDone }
  | DialInput;

// 화면 -> 서버(백엔드). cmd_id는 전송 계층(net/screenSocket.ts)이 붙인다 — 여기 타입엔 없다.
// ⚠️ 참여자 명령(floor.request·floor.cancel·floor.release)은 계약엔 있으나 백엔드가 아직
//    안 받는다 (screen_ws.py NOT_YET — 로그만 남기고 조용히 버리며, 거부 응답도 안 온다).
//    그래도 보내 둔다 — 물리 버튼이 기본이고 화면 터치는 보조(계약 §7)라 해는 없고,
//    백엔드가 나중에 지원하면 그대로 실제 동작으로 전환된다. 그때까지 화면은 낙관적으로
//    표시한다(sessionStore.tsx localRequesting, 계약 §8 "낙관적 표시"와 같은 원리)
export type ClientCommand =
  | { type: "floor.grant"; payload: { deviceNo: string } }
  | { type: "floor.revoke"; payload: { deviceNo: string } }
  | { type: "session.start" }
  | { type: "session.end" }
  | { type: "floor.moderator_speak"; payload: { turn: number } }
  | { type: "floor.request" }
  | { type: "floor.cancel" }
  | { type: "floor.release" }
  // 밑줄 문장 고르기. 응답이 없다 — command.rejected 도 안 온다 (screen_ws.py SUGGEST_COMMANDS)
  | { type: "suggest.pick"; payload: { localId: string; start: number; end: number; term: string } }
  | { type: "suggest.keep"; payload: { localId: string } }
  | { type: "suggest.touch"; payload: { localId: string } };
