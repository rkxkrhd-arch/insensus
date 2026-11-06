import type { IncomingUtterance } from "../types/protocol";

// 수신 화면에 보일 글. 옮길 필요가 없으면(willTranslate=false, 같은 언어) 원문이고,
// 옮기는 줄이면 번역문만 보인다. 원문으로 대신하지 않는다(팀 결정).
// 번역문이 비어 있으면 null — 왜 비었는지는 translationState 가 가른다
export function displayedText(u: IncomingUtterance): string | null {
  if (!u.willTranslate) return u.original;
  return u.translated ? u.translated : null;
}

// 번역문이 비어 있을 때 화면이 보일 상태 (S15P31E111-178 "닫는 메시지" 표)
//   pending  아직 오는 중
//   stopped  끼어들기로 첫 구가 나오기 전에 잘렸다
//   failed   번역을 아예 못 했다 (번역기가 없거나 안 올라간 단말)
export function translationState(u: IncomingUtterance): "pending" | "stopped" | "failed" {
  if (!u.translationDone) return "pending";
  return u.translationStopped ? "stopped" : "failed";
}
