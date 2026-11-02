import type { Lang, Role } from "../types/protocol";

function pad(n: number) {
  return n.toString().padStart(2, "0");
}

function roleLabel(role: Role, lang: Lang) {
  if (lang === "EN") return role === "host" ? "Host" : "Participant";
  return role === "host" ? "진행자" : "참여자";
}

const KO = {
  setupTitle: "단말 설정",
  deviceStatus: (id: string) => `${id} · 모델 준비 완료`,
  hostDetected: (channel: string) => `진행자 단말 ${channel} 감지됨`,
  softApWaiting: "SoftAP 연결 대기",
  join: "입장 · Join",

  receiving: "수신 중",
  speakerLine: (speakerRole: Role, speakerLang: Lang) => `발화자 · ${roleLabel(speakerRole, "KO")} (${speakerLang})`,
  waitingPlaceholder: "대기 중입니다.",
  pttRequest: "PTT 눌러서 발언 요청",
  ledIdleTts: "LED ○ 소등 · TTS 재생 중",

  requesting: "발언 요청 중",
  waitingApproval: "진행자 승인 대기",
  waitingForHost: "진행자 승인을 기다리는 중입니다",
  waitingDesc: "진행자가 승인하면 LED가 초록으로 바뀌고 바로 말할 수 있어요.",
  pttCancel: "PTT 한 번 더 누르면 취소",
  cancelRequest: "요청 취소",

  speaking: "발언 중",
  micOpen: "마이크 열림",
  silence: (sec: number) => `침묵 ${sec}/10초`,
  recognizing: (lang: string) => `인식 중 · ${lang}`,
  translationPreview: (lang: string) => `번역 미리보기 · ${lang}`,
  ledSpeaking: "LED ● 초록 점등",
  endSpeaking: "발언 종료",

  outOfRangeBadge: "약함",
  reconnecting: (n: number) => `재연결 시도 중 · ${n}회`,
  lastSeen: (sec: number) => `마지막 수신 ${sec}초 전`,

  reconnectedDesc: "진행자 단말과 다시 연결되었습니다. 이전 화면으로 돌아갑니다.",
  connectedBadge: (channel: string) => `${channel} 연결됨`,
  signalGood: (pct: number) => `신호 양호 · ${pct}%`,

  hostIdleTitle: "대기 중",
  hostIdleSubtitle: "발언 중인 참여자가 없습니다",
  hostSpeakingLine: (label: string, lang: string, sec: number) => `${label} · ${lang} 침묵 ${sec}/10초`,
  revokeFloor: "발언권 회수",
  queueCount: (n: number) => `발언 요청 대기열 ${n}건`,
  waitTime: (sec: number) => `대기 0:${pad(sec)}`,
  approve: "승인",
  approveBlocked: "먼저 회수",
  hostPriority: "PTT 진행자 우선 발언",
  moderatorSelfLabel: "진행자(나)",
  moderatorFallback: "버튼 고장 시 발언 전환",
  sessionElapsed: (time: string) => `세션 ${time} 경과`,
};

const EN: typeof KO = {
  setupTitle: "Device Setup",
  deviceStatus: (id) => `${id} · Model Ready`,
  hostDetected: (channel) => `Host device ${channel} detected`,
  softApWaiting: "Waiting for SoftAP connection",
  join: "Join",

  receiving: "Receiving",
  speakerLine: (speakerRole, speakerLang) => `Speaker · ${roleLabel(speakerRole, "EN")} (${speakerLang})`,
  waitingPlaceholder: "Waiting.",
  pttRequest: "Press PTT to request to speak",
  ledIdleTts: "LED ○ off · Playing TTS",

  requesting: "Requesting to speak",
  waitingApproval: "Waiting for host approval",
  waitingForHost: "Waiting for the host",
  waitingDesc: "Once approved, the LED turns green and you can speak right away.",
  pttCancel: "Press PTT again to cancel",
  cancelRequest: "Cancel request",

  speaking: "Speaking",
  micOpen: "Mic open",
  silence: (sec) => `Silence ${sec}/10s`,
  recognizing: (lang) => `Recognizing · ${lang}`,
  translationPreview: (lang) => `Translation preview · ${lang}`,
  ledSpeaking: "LED ● green",
  endSpeaking: "End speaking",

  outOfRangeBadge: "Weak",
  reconnecting: (n) => `Reconnecting · x${n}`,
  lastSeen: (sec) => `Last seen ${sec}s ago`,

  reconnectedDesc: "Reconnected to the host device. Returning to the previous screen.",
  connectedBadge: (channel) => `${channel} connected`,
  signalGood: (pct) => `Signal good · ${pct}%`,

  hostIdleTitle: "Idle",
  hostIdleSubtitle: "No participant is currently speaking",
  hostSpeakingLine: (label, lang, sec) => `${label} · ${lang} silence ${sec}/10s`,
  revokeFloor: "Revoke floor",
  queueCount: (n) => `${n} pending request${n === 1 ? "" : "s"}`,
  waitTime: (sec) => `waiting ${pad(sec)}s`,
  approve: "Approve",
  approveBlocked: "Revoke first",
  hostPriority: "PTT: host priority speak",
  moderatorSelfLabel: "Host (me)",
  moderatorFallback: "Emergency floor toggle (button failure)",
  sessionElapsed: (time) => `Session ${time} elapsed`,
};

export const strings: Record<Lang, typeof KO> = { KO, EN };

export function roleText(role: Role, lang: Lang) {
  return roleLabel(role, lang);
}
