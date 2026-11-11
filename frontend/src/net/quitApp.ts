// 설정 화면 종료 버튼이 부르는 REST (S15P31E111-217).
//
// 화면 앱은 스스로 꺼지지 못한다. 키오스크 유닛이 Restart=always 라 창을 닫아도 1초 뒤 다시 뜬다
// (infra/systemd/e111-kiosk.service). 그래서 끄는 일은 백엔드에 맡긴다.
// ⚠️ POST /api/quit 은 FE 가 백엔드 팀에 요청한 길이다. 백엔드가 아직 안 달았으면 404 · 405 — 「아직 못 끔」으로 본다.
//    /api/config 와 같은 자리(화면 앱을 내주는 서버)라 주소는 경로만 쓴다 (backend/device/rest_api.py attach)

const QUIT_PATH = "/api/quit";

export type QuitResult = "ok" | "unsupported" | "failed";

export async function requestQuit(): Promise<QuitResult> {
  try {
    const res = await fetch(QUIT_PATH, { method: "POST" });
    if (res.ok) return "ok";
    return res.status === 404 || res.status === 405 ? "unsupported" : "failed";
  } catch {
    // 답 전에 연결이 끊겼다. 백엔드가 끄는 중에도 이렇게 끊길 수 있어 실패라고 단정하지 않는다 — 연결 중 덮개가 이어 받는다.
    // 백엔드가 살아 있는데 fetch 만 실패했으면 설정 화면이 시한(SetupScreen.tsx QUIT_GIVEUP_MS) 뒤에 「종료하지 못했습니다」로 바꾼다
    return "ok";
  }
}
