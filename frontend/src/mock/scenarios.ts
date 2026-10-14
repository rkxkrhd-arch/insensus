import type { ServerEvent } from "../types/protocol";

// 백엔드 WS가 없는 동안 화면을 눈으로 확인하기 위한 목업 시나리오.
// 시안(초안-1) 각 화면의 실제 문구를 그대로 재현한다.

export const scenarios: Record<string, ServerEvent[]> = {
  participantListening: [
    {
      type: "floor.state.participant",
      payload: { status: "idle" },
    },
    {
      type: "utterance",
      payload: {
        from: "host-1",
        fromRole: "host",
        lang: "KO",
        originalText: "안전모 착용 확인 후 3번 구역으로 이동해 주세요.",
        translatedText: "Please check your helmet, then move to Zone 3.",
      },
    },
  ],

  participantRequesting: [
    {
      type: "floor.state.participant",
      payload: { status: "requesting", queuePosition: 2 },
    },
  ],

  participantSpeaking: [
    {
      type: "floor.state.participant",
      payload: {
        status: "speaking",
        remainingSec: 23,
        recognizedText: "Where should we store the extra scaffolding",
        translationPreview: "남는 비계는 어디에 보관해야 하나요…",
      },
    },
  ],

  participantOutOfRange: [
    {
      type: "connection.status",
      payload: { status: "reconnecting", reconnectAttempts: 3, lastSeenSecAgo: 8 },
    },
  ],

  participantBackOnline: [
    { type: "connection.status", payload: { status: "ok", reconnectAttempts: 0, lastSeenSecAgo: 0 } },
  ],

  hostQueue: [
    {
      type: "floor.state.host",
      payload: {
        currentSpeaker: { participantId: "p2", label: "참여자 2", lang: "EN", waitingSec: 0, remainingSec: 18 },
        queue: [
          { participantId: "p3", label: "참여자 3", lang: "EN", waitingSec: 24 },
          { participantId: "p1", label: "참여자 1", lang: "EN", waitingSec: 5 },
        ],
        sessionElapsedSec: 18 * 60 + 42,
      },
    },
  ],
};
