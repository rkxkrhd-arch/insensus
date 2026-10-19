// DRAFT — BE WS 인터페이스 계약은 아직 미확정(W1 목표: 인터페이스 계약 v1).
// BE의 MQTT 토픽 초안(utterance / floor.request / floor.release / floor.state / status)을
// 화면-백엔드 간 WebSocket 메시지로 옮겨본 추정 스키마. 계약이 확정되면 이 파일을 그 기준으로 교체한다.

export type Lang = "KO" | "EN";
export type Role = "host" | "participant";

export interface DeviceInfo {
  channel: string;
  role: Role;
  lang: Lang;
  peopleCount: number;
  batteryPct: number;
}

export type ParticipantFloorStatus = "idle" | "requesting" | "speaking";

export interface ParticipantFloorState {
  status: ParticipantFloorStatus;
  // 대기열 순번은 의도적으로 없음: 참여자 화면에는 순번을 보이지 않는다(floor-control.md S-06, BE 실측 문서 기준)
  silenceSec?: number; // speaking일 때, 마지막 발화 이후 무음 시간. 10초 도달 시 자동 회수(멘토링 확정)
  recognizedText?: string; // speaking일 때 ASR 실시간 텍스트
  translationPreview?: string; // speaking일 때 번역 미리보기
}

export interface IncomingUtterance {
  from: string;
  fromRole: Role;
  lang: Lang;
  originalText: string;
  translatedText?: string; // 내 언어와 같으면 없음(번역 생략)
}

export interface QueueEntry {
  participantId: string;
  label: string; // 예: "참여자 3"
  lang: Lang;
  waitingSec: number;
}

export interface HostFloorState {
  currentSpeaker: (QueueEntry & { silenceSec: number }) | null;
  queue: QueueEntry[];
  sessionElapsedSec: number;
}

export type ConnectionStatus = "ok" | "weak" | "reconnecting";

export interface ConnectionMeta {
  reconnectAttempts: number;
  lastSeenSecAgo: number;
}

// 서버(백엔드) -> 화면
export type ServerEvent =
  | { type: "device.info"; payload: DeviceInfo }
  | { type: "utterance"; payload: IncomingUtterance }
  | { type: "floor.state.participant"; payload: ParticipantFloorState }
  | { type: "floor.state.host"; payload: HostFloorState }
  | { type: "connection.status"; payload: { status: ConnectionStatus } & ConnectionMeta };

// 화면 -> 서버(백엔드)
export type ClientCommand =
  | { type: "session.join"; role: Role; lang: Lang }
  | { type: "floor.request" }
  | { type: "floor.cancel" }
  | { type: "floor.release" }
  | { type: "floor.approve"; participantId: string }
  | { type: "floor.revoke" };
