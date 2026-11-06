// 화면(React) <-> 백엔드 WebSocket 계약 v3 (2026-11-03 전달, 저장소엔 문서 자체가 없다).
// 실제 송수신 값은 backend/device/screen_ws.py(커밋 23168e2, S15P31E111-163)가 정본이다 —
// 계약 문서가 정한 칸 중 백엔드가 아직 안 채우는 칸은 여기서도 뺀다(옵셔널이 아니라 아예 없음).

export type Lang = "ko" | "en";
export type Role = "moderator" | "participant";

// 당분간 ok·lost 둘만 온다 — weak·reconnecting을 가르는 숫자(재시도 횟수·마지막 수신 경과)가
// 발언권 쪽에서 화면 서버로 안 넘어온다 (screen_ws.py _connection_message).
export type ConnectionStatus = "ok" | "lost";

export interface DeviceInfo {
  deviceNo: string; // "ssafy-01" 형식
  role: Role;
  lang: Lang;
  configured: boolean; // false면 설정 화면. 설정 파일이 아직 없어 지금은 항상 true
}

export type ParticipantFloorStatus = "session_idle" | "idle" | "requesting" | "speaking" | "disconnected";

export type EndReason = "self" | "timeout" | "moderator" | "barge_in" | "disconnect" | "session_end";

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
  seq: number; // 수신 순번. 화면의 정렬 기준 (시각은 안 온다 — 단말끼리 시계가 안 맞는다)
  fromDeviceNo: string;
  fromRole?: Role; // 참여자 단말에서는 남의 역할을 가릴 수 없어 늘 빠진다
  srcLang: Lang;
  original: string;
  // ⚠️ translated는 계약엔 있으나 백엔드가 아직 안 보낸다 (주석: "번역문은 다음 스토리다").
  //    화면은 항상 원문만 온다고 가정한다 — 필드 자체를 타입에 넣지 않는다
}

export interface SessionEvent {
  state: "started" | "ended";
  sessionId: string;
}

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
  | { type: "floor.state.participant"; payload: ParticipantFloorState }
  | { type: "floor.state.moderator"; payload: ModeratorFloorState }
  | { type: "connection.status"; payload: { status: ConnectionStatus } }
  | { type: "session"; payload: SessionEvent }
  | { type: "command.rejected"; payload: CommandRejected };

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
  | { type: "floor.release" };
