import { useEffect } from "react";
import { useSession } from "../state/sessionStore";
import type { DialInput } from "../types/protocol";
import "./DialNavigator.css";

const MARK = "data-dial-focus";
// 화면이 뜨거나 버튼이 늘고 줄 때 먼저 골라 둘 버튼. 화면마다 아래 줄 첫 버튼에 붙인다 (S15P31E111-247).
// 오른쪽 위(나가기 · 세션 종료)와 발언권 회수에는 붙이지 않는다 — 한 번 잘못 눌러 끝나거나 끊기지 않게
const DEFAULT = "data-dial-default";

// 설정 화면 밖의 다이얼 (S15P31E111-234, 팀장 요청 — -222 에서는 설정 화면만 받았다).
// 화면은 터치가 안 된다 (S15P31E111-247). 다이얼만으로 모든 버튼에 닿아야 한다:
//  - 순서는 그려진 버튼 순서 = 화면 읽는 순서(오른쪽 위 → 본문 → 아래 줄 왼쪽에서 오른쪽). 끝에서 더 돌리면 반대쪽 끝으로 넘어간다.
//    떠 있는 버튼처럼 보이는 자리와 DOM 자리가 다른 것은 두지 않는다 (요청 수 동그라미를 뺀 까닭)
//  - 화면이 바뀌면 data-dial-default 버튼으로 돌아간다. 없으면 아무것도 안 골라진다.
//    같은 화면에서 버튼이 늘고 줄 때는 고른 버튼이 남아 있으면 그대로 둔다 — 대기열에 새 요청이 들어오는 순간
//    커서가 1번 줄로 튀어 엉뚱한 단말이 승인됐고, 밑줄이 새로 생기면 「발언 종료」로 튈 수 있었다 (팀 시험 11/25)
// 커서는 data-dial-focus 표시 하나로 든다. 브라우저 포커스(activeElement)는 창이 포커스를 잃으면 body 로 돌아가서
// 주황은 그대로인데 누르기가 안 먹었다 (패널 미리보기에서 확인 — 화면 밖을 누르면 그랬다). focus() 는 스크롤용으로만 부른다
export function DialNavigator() {
  const { subscribeDial } = useSession();
  useEffect(() => subscribeDial(onDial), [subscribeDial]);
  useEffect(() => {
    let last: HTMLButtonElement[] = [];
    let frame = 0;
    // 받은 문장이 붙을 때마다 DOM 이 바뀌니 한 프레임에 한 번만, 버튼 목록이 실제로 달라졌을 때만 고친다
    const check = () => {
      frame = 0;
      const list = targets();
      if (list.length === last.length && list.every((b, i) => b === last[i])) return;
      last = list;
      if (list.some((b) => b.hasAttribute(MARK))) return;
      resetFocus(list);
    };
    const observer = new MutationObserver(() => {
      if (!frame) frame = requestAnimationFrame(check);
    });
    observer.observe(document.body, { childList: true, subtree: true, attributes: true, attributeFilter: ["disabled"] });
    check();
    return () => {
      observer.disconnect();
      cancelAnimationFrame(frame);
    };
  }, []);
  return null;
}

function onDial(input: DialInput) {
  // 설정 화면은 자기 규칙(편집 모드)으로 받는다 (SetupScreen). 연결 중 덮개 아래 버튼은 고르지 않는다
  if (document.querySelector(".setup-screen, .connecting-overlay")) return;
  const list = targets();
  const at = list.findIndex((b) => b.hasAttribute(MARK));
  if (input.type === "input.select") {
    // 아직 아무것도 안 골랐으면 누르기는 아무 일도 안 한다 — 잘못 눌러 세션 종료 같은 버튼이 눌리지 않게
    if (at >= 0) list[at].click();
    return;
  }
  if (list.length === 0) return;
  // 끝에서 더 돌리면 반대쪽 끝으로 넘어간다 (팀 요청 11/25 — 멈추면 고장 난 줄 알았다)
  const next = at < 0 ? (input.payload.step > 0 ? 0 : list.length - 1) : wrap(at + input.payload.step, list.length);
  mark(list[next]);
}

function wrap(index: number, length: number) {
  return ((index % length) + length) % length;
}

function mark(button: HTMLButtonElement) {
  document.querySelector(`[${MARK}]`)?.removeAttribute(MARK);
  button.setAttribute(MARK, "");
  button.focus(); // 대기열처럼 넘치는 목록이면 포커스가 보이는 자리로 스크롤한다
}

function resetFocus(list: HTMLButtonElement[]) {
  if (document.querySelector(".setup-screen")) return;
  const first = list.find((b) => b.hasAttribute(DEFAULT));
  if (first) {
    mark(first);
    return;
  }
  document.querySelector(`[${MARK}]`)?.removeAttribute(MARK);
  if (document.activeElement instanceof HTMLElement) document.activeElement.blur();
}

// 고를 수 있는 버튼. 밑줄 후보 창 · 세션 종료 확인 창이 열려 있으면 그 창 안만 — 창 뒤의 버튼으로 새지 않게
function targets(): HTMLButtonElement[] {
  const scope =
    document.querySelector(".end-session-confirm, .suggest-overlay") ?? document.querySelector(".kiosk-frame__screen") ?? document.body;
  return [...scope.querySelectorAll("button")].filter((b) => !b.disabled && b.getClientRects().length > 0);
}
