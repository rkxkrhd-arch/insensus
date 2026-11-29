import { useSyncExternalStore } from "react";
import { useSession } from "../state/sessionStore";
import { useT } from "../i18n/useT";
import { Button } from "./Button";
import "./EndSessionConfirm.css";

// 진행자의 세션 종료 확인 창 (S15P31E111-247). 다이얼은 한 번 잘못 눌러도 바로 끝나지 않게 확인을 거친다.
// 세션 종료 버튼은 수신·대기열 화면 머리줄에 있고 창은 화면 위에 한 장만 뜨므로, 열림 상태는 여기 하나에 둔다
let open = false;
const listeners = new Set<() => void>();
function setOpen(value: boolean) {
  open = value;
  listeners.forEach((l) => l());
}
const subscribe = (l: () => void) => {
  listeners.add(l);
  return () => listeners.delete(l);
};

export function openEndSession() {
  setOpen(true);
}

export function EndSessionConfirm() {
  const { state, leave } = useSession();
  const t = useT();
  const shown = useSyncExternalStore(subscribe, () => open);
  // 다른 길로 설정 화면에 갔으면(세션 끝남 알림 등) 창도 닫는다
  if (!shown || state.phase === "setup") return null;

  return (
    <div className="end-session-confirm">
      <div className="end-session-confirm__card">
        <div className="end-session-confirm__title">{t.endSessionConfirm}</div>
        <div className="end-session-confirm__desc">{t.endSessionDesc}</div>
        <div className="end-session-confirm__actions">
          {/* 처음엔 취소가 골라져 있다 — 돌려서 세션 종료로 옮긴 뒤 눌러야 끝난다 (DialNavigator data-dial-default) */}
          <Button variant="subtle" data-dial-default onClick={() => setOpen(false)}>
            {t.quitCancel}
          </Button>
          <Button
            variant="subtle"
            className="end-session-confirm__end"
            onClick={() => {
              setOpen(false);
              leave();
            }}
          >
            {t.endSession}
          </Button>
        </div>
        <div className="end-session-confirm__hint">{t.endSessionHint}</div>
      </div>
    </div>
  );
}
