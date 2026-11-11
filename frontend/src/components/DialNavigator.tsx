import { useEffect } from "react";
import { useSession } from "../state/sessionStore";
import type { DialInput } from "../types/protocol";
import "./DialNavigator.css";

const MARK = "data-dial-focus";

// 설정 화면 밖의 다이얼 (S15P31E111-234, 팀장 요청 — -222 에서는 설정 화면만 받았다).
// 돌리면 지금 보이는 버튼 사이로 포커스를 옮기고(위 → 아래 순서, 끝에서 멈춤), 누르면 포커스된 버튼을 누른다.
// 화면마다 따로 짜지 않고 그려진 버튼을 그대로 따른다 — 버튼이 늘거나 줄어도 여기는 그대로다.
// 커서는 브라우저 포커스로 들고, 표시는 data-dial-focus 로 따로 한다 — button:focus 는 창에 포커스가 없으면 안 그려진다
// (헤드리스 시험에서 테두리가 안 보였다). 터치로 누른 버튼도 포커스가 가므로 다이얼은 거기서 이어 간다
export function DialNavigator() {
  const { subscribeDial } = useSession();
  useEffect(() => subscribeDial(onDial), [subscribeDial]);
  // 터치로 다른 버튼에 포커스가 가면 다이얼 표시를 지운다 — 테두리가 두 군데 남지 않게
  useEffect(() => {
    const onFocusIn = (e: FocusEvent) => {
      const marked = document.querySelector(`[${MARK}]`);
      if (marked && marked !== e.target) marked.removeAttribute(MARK);
    };
    document.addEventListener("focusin", onFocusIn);
    return () => document.removeEventListener("focusin", onFocusIn);
  }, []);
  return null;
}

function onDial(input: DialInput) {
  // 설정 화면은 자기 규칙(편집 모드)으로 받는다 (SetupScreen). 연결 중 덮개 아래 버튼은 고르지 않는다
  if (document.querySelector(".setup-screen, .connecting-overlay")) return;
  const list = targets();
  const at = list.indexOf(document.activeElement as HTMLButtonElement);
  if (input.type === "input.select") {
    // 아직 아무것도 안 골랐으면 누르기는 아무 일도 안 한다 — 잘못 눌러 세션 종료 같은 버튼이 눌리지 않게
    if (at >= 0) list[at].click();
    return;
  }
  if (list.length === 0) return;
  const next = at < 0 ? (input.payload.step > 0 ? 0 : list.length - 1) : Math.min(list.length - 1, Math.max(0, at + input.payload.step));
  document.querySelector(`[${MARK}]`)?.removeAttribute(MARK);
  list[next].setAttribute(MARK, "");
  list[next].focus(); // 대기열처럼 넘치는 목록이면 포커스가 보이는 자리로 스크롤한다
}

// 고를 수 있는 버튼. 밑줄 후보 창이 열려 있으면 그 창 안만 — 창 뒤의 버튼으로 새지 않게
function targets(): HTMLButtonElement[] {
  const scope = document.querySelector(".suggest-overlay") ?? document.querySelector(".kiosk-frame__screen") ?? document.body;
  return [...scope.querySelectorAll("button")].filter((b) => !b.disabled && b.getClientRects().length > 0);
}
