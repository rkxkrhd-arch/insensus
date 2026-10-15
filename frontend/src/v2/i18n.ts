import type { Lang } from "../types/protocol";

function ordinalEn(n: number) {
  const mod100 = n % 100;
  if (mod100 >= 11 && mod100 <= 13) return `${n}th`;
  switch (n % 10) {
    case 1:
      return `${n}st`;
    case 2:
      return `${n}nd`;
    case 3:
      return `${n}rd`;
    default:
      return `${n}th`;
  }
}

const KO = {
  join: "입장 · Join",
  hostDetected: (channel: string) => `${channel} 감지됨 →`,

  v2Receiving: "수신",
  v2From: "FROM",

  v2Requesting: "요청 중",
  v2Ordinal: (n: number) => `${n}번째 순서`,
  v2WaitingForHost: "진행자 승인을 기다리는 중입니다",
  v2PttCancel: "PTT 다시 누르면 취소",
  v2Cancel: "취소",

  v2SpeakNow: "말하세요",
  v2Silence: (sec: number) => `침묵 ${sec} / 10초`,
  v2End: "종료",

  v2HostLabel: (channel: string) => `진행자 · ${channel}`,
  v2NowSpeaking: "지금 발언",
  v2Revoke: "회수",
  v2RequestsCount: (n: number) => `요청 ${n}`,
  v2TapToApprove: "탭하여 승인",
  v2Approve: "승인",
  v2HostIdle: "발언 중인 참여자 없음",

  v2NoSignal: "신호 없음",
  v2Reconnecting: (n: number) => `재연결 ${n}회 시도 중`,
  v2LastSeen: (sec: number) => `마지막 수신 ${sec}초 전`,
};

const EN: typeof KO = {
  join: "Join",
  hostDetected: (channel) => `${channel} detected →`,

  v2Receiving: "Receiving",
  v2From: "FROM",

  v2Requesting: "Requesting",
  v2Ordinal: (n) => `${ordinalEn(n)} in line`,
  v2WaitingForHost: "Waiting for the host",
  v2PttCancel: "Press PTT again to cancel",
  v2Cancel: "Cancel",

  v2SpeakNow: "Speak now",
  v2Silence: (sec) => `Silence ${sec} / 10s`,
  v2End: "End",

  v2HostLabel: (channel) => `Host · ${channel}`,
  v2NowSpeaking: "Now speaking",
  v2Revoke: "Revoke",
  v2RequestsCount: (n) => `Requests ${n}`,
  v2TapToApprove: "Tap to approve",
  v2Approve: "Approve",
  v2HostIdle: "No one is speaking",

  v2NoSignal: "No signal",
  v2Reconnecting: (n) => `Reconnecting · attempt ${n}`,
  v2LastSeen: (sec) => `Last seen ${sec}s ago`,
};

export const v2Strings: Record<Lang, typeof KO> = { KO, EN };
