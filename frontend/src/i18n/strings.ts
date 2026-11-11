import type { Lang, RejectReason, Role } from "../types/protocol";

function pad(n: number) {
  return n.toString().padStart(2, "0");
}

function roleLabel(role: Role, lang: Lang) {
  if (lang === "en") return role === "moderator" ? "Moderator" : "Participant";
  return role === "moderator" ? "진행자" : "참여자";
}

const REJECT_REASON_KO: Record<RejectReason, string> = {
  not_moderator: "진행자 단말이 아닙니다",
  no_session: "세션이 없습니다",
  session_active: "이미 세션 중입니다",
  speaker_busy: "누군가 발언 중입니다",
  device_disconnected: "대상의 연결이 끊겼습니다",
  not_in_queue: "대기열에 없는 단말입니다",
  no_speaker: "발언자가 없습니다",
  moderator_speaking: "진행자 본인이 발언 중입니다",
  not_speaker: "지금 발언자가 아닙니다",
  disconnected: "진행자 단말과 연결이 끊겼습니다",
  stale_turn: "",
};

const REJECT_REASON_EN: Record<RejectReason, string> = {
  not_moderator: "Not the moderator device",
  no_session: "No session",
  session_active: "Session already active",
  speaker_busy: "Someone is already speaking",
  device_disconnected: "Target device is disconnected",
  not_in_queue: "Not in the queue",
  no_speaker: "No one is speaking",
  moderator_speaking: "Moderator is speaking",
  not_speaker: "Not the current speaker",
  disconnected: "Disconnected from the moderator device",
  stale_turn: "",
};

const KO = {
  setupTitle: "단말 설정",
  deviceStatus: (id: string) => `${id} · 모델 준비 완료`,
  hostDetected: "진행자 단말 감지됨",
  hostSearching: "진행자 단말 찾는 중",
  join: "입장 · Join",
  // 설정 화면 반 줄 둘 (S15P31E111-209). 반 줄이라 이름은 짧게 — 문장 교정 = 오인식 밑줄 고르기
  setupSuggest: "교정",
  setupVoice: "목소리",
  setupOn: "켬",
  setupOff: "끔",
  setupFemale: "여성",
  setupMale: "남성",
  // 설정 화면 하단 다이얼 안내 (S15P31E111-222). 다이얼은 돌리기 한 축과 누르기뿐이다
  dialHint: "돌려서 이동 · 눌러서 선택",
  dialHintEditing: "돌려서 변경 · 눌러서 확정",
  leave: "나가기",
  // 진행자 대기열 오른쪽 위 버튼 (S15P31E111-217 · -225). 세션을 끝내 참여자 전부가 설정 화면으로 간다 —
  // 「홈으로」면 내 화면만 돌아가는 줄 알아서 하는 일을 이름으로 쓴다 (!132 리뷰). 진행자의 「나가기」는 수신 화면으로 가기다
  endSession: "세션 종료",
  // 설정 화면 왼쪽 아래 종료 (S15P31E111-217). 실제로 끄는 일은 백엔드가 한다 — 키오스크가 Restart=always 라 창을 닫아도 다시 뜬다
  quit: "종료",
  quitConfirm: "프로그램을 종료할까요?",
  quitCancel: "취소",
  quitting: "종료하는 중…",
  quitUnsupported: "아직 이 단말에서 종료할 수 없습니다",
  quitFailed: "종료하지 못했습니다",
  quitClose: "닫기",
  // Join 때 설정 저장 (S15P31E111-227). 역할이 바뀌면 백엔드가 다시 뜬다
  joinSwitching: "역할 바꾸는 중…",
  joinSaveFailed: "저장 실패 — 설정을 저장하지 못했습니다",
  joinRoleFailed: "역할을 바꾸지 못했습니다",
  devicesChip: (n: number) => `단말 ${n}대`,

  sessionWaitTitle: "세션 대기 중",
  sessionWaitDesc: "진행자가 세션을 시작하면 바로 들을 수 있어요.",

  receiving: "수신 중",
  receivingIdle: "대기 중", // 수신 화면인데 말하는 사람이 없다 (S15P31E111-225)
  speakerLine: (deviceNo: string, speakerRole?: Role) =>
    speakerRole ? `발화자 · ${roleLabel(speakerRole, "ko")}` : `발화자 · ${deviceNo}`,
  waitingPlaceholder: "대기 중입니다.",
  translationPending: "번역 준비 중",
  translationStopped: "번역 중단됨",
  translationFailed: "번역 못 함",
  pttRequest: "PTT 눌러서 발언 요청",
  requestFloor: "대화 신청",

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
  ledSpeaking: "LED ● 초록 점등",
  endSpeaking: "발언 종료",

  outOfRangeBadge: "약함",
  rangeLostSec: (sec: number) => `범위 이탈 ${sec}초째`,
  connecting: "연결 중…",
  reconnecting: (n: number) => `재연결 시도 중 · ${n}회`,

  reconnectedDesc: "진행자 단말과 다시 연결되었습니다. 이전 화면으로 돌아갑니다.",
  connectedBadge: (deviceNo: string) => `${deviceNo} 연결됨`,
  signalGood: "신호 양호",

  hostIdleTitle: "대기 중",
  hostIdleSubtitle: "발언 중인 참여자가 없습니다",
  hostSpeakingLine: (deviceNo: string, sec: number) => `${deviceNo} · 침묵 ${sec}/10초`,
  revokeFloor: "발언권 회수",
  openQueue: "발언 요청 대기열 보기",
  rejoin: "수신 화면으로 돌아가기",
  queueCount: (n: number) => `발언 요청 대기열 ${n}건`,
  waitTime: (sec: number) => `대기 0:${pad(sec)}`,
  approve: "승인",
  approveBlocked: "먼저 회수",
  moderatorSelfLabel: "진행자(나)",
  sessionElapsed: (time: string) => `세션 ${time} 경과`,

  suggestTitle: "잘못 들은 말이 있나요?",
  suggestSending: "고른 글로 보냅니다",
  suggestFor: (heard: string) => `「${heard}」 후보:`,
  suggestKeep: "그대로",
  suggestFix: (n: number) => `밑줄 ${n}건 고치기`,
  suggestClose: "닫기",

  // 마이크 열기 실패로 발언이 끝났다 (device_fault). 첫 줄은 역할별, 둘째 줄은 같다
  faultMine: "마이크를 열지 못했습니다",
  faultEnded: (deviceNo: string) => `${deviceNo} 마이크 문제로 발언이 끝났습니다`,
  faultCheckMic: "마이크(USB 오디오) 연결을 확인하세요",

  rejectReason: (reason: RejectReason) => REJECT_REASON_KO[reason],
};

const EN: typeof KO = {
  setupTitle: "Device Setup",
  deviceStatus: (id) => `${id} · Model Ready`,
  hostDetected: "Host device detected",
  hostSearching: "Looking for the host device",
  join: "Join",
  setupSuggest: "Fix",
  setupVoice: "Voice",
  setupOn: "On",
  setupOff: "Off",
  setupFemale: "Female",
  setupMale: "Male",
  dialHint: "Turn to move · Press to select",
  dialHintEditing: "Turn to change · Press to confirm",
  leave: "Leave",
  endSession: "End session",
  quit: "Quit",
  quitConfirm: "Quit the app?",
  quitCancel: "Cancel",
  quitting: "Quitting…",
  quitUnsupported: "This device can't quit the app yet",
  quitFailed: "Couldn't quit the app",
  quitClose: "Close",
  joinSwitching: "Switching role…",
  joinSaveFailed: "Couldn't save the settings",
  joinRoleFailed: "Couldn't switch the role",
  devicesChip: (n) => `${n} device${n === 1 ? "" : "s"}`,

  sessionWaitTitle: "Waiting for session",
  sessionWaitDesc: "You can listen as soon as the host starts the session.",

  receiving: "Receiving",
  receivingIdle: "Idle",
  speakerLine: (deviceNo, speakerRole) =>
    speakerRole ? `Speaker · ${roleLabel(speakerRole, "en")}` : `Speaker · ${deviceNo}`,
  waitingPlaceholder: "Waiting.",
  translationPending: "Translation pending",
  translationStopped: "Translation stopped",
  translationFailed: "Translation unavailable",
  pttRequest: "Press PTT to request to speak",
  requestFloor: "Request to speak",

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
  ledSpeaking: "LED ● green",
  endSpeaking: "End speaking",

  outOfRangeBadge: "Weak",
  rangeLostSec: (sec) => `Out of range for ${sec}s`,
  connecting: "Connecting…",
  reconnecting: (n) => `Reconnecting · x${n}`,

  reconnectedDesc: "Reconnected to the host device. Returning to the previous screen.",
  connectedBadge: (deviceNo) => `${deviceNo} connected`,
  signalGood: "Signal good",

  hostIdleTitle: "Idle",
  hostIdleSubtitle: "No participant is currently speaking",
  hostSpeakingLine: (deviceNo, sec) => `${deviceNo} · silence ${sec}/10s`,
  revokeFloor: "Revoke floor",
  openQueue: "Open request queue",
  rejoin: "Back to listening",
  queueCount: (n) => `${n} pending request${n === 1 ? "" : "s"}`,
  waitTime: (sec) => `waiting ${pad(sec)}s`,
  approve: "Approve",
  approveBlocked: "Revoke first",
  moderatorSelfLabel: "Host (me)",
  sessionElapsed: (time) => `Session ${time} elapsed`,

  suggestTitle: "Did I mishear something?",
  suggestSending: "Sending your choice",
  suggestFor: (heard) => `"${heard}":`,
  suggestKeep: "Keep",
  suggestFix: (n) => `Fix ${n} underline${n === 1 ? "" : "s"}`,
  suggestClose: "Close",

  faultMine: "Couldn't open the microphone",
  faultEnded: (deviceNo) => `${deviceNo}: speech ended (mic problem)`,
  faultCheckMic: "Check the mic (USB audio) connection",

  rejectReason: (reason) => REJECT_REASON_EN[reason],
};

export const strings: Record<Lang, typeof KO> = { ko: KO, en: EN };

export function roleText(role: Role, lang: Lang) {
  return roleLabel(role, lang);
}
