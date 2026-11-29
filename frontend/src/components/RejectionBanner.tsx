import { useSession } from "../state/sessionStore";
import { strings } from "../i18n/strings";
import "./RejectionBanner.css";

// 명령 거부(command.rejected) 안내. 보낸 화면에만 오는 값이라 그대로 띄운다 (계약 §7, "3초 이상 보인다").
// 마이크 열기 실패 반납(device_fault) 안내도 같은 자리에 띄운다 (S15P31E111-202). 둘이 겹치면 반납 안내가 이긴다 —
// 거부는 다시 누르면 되지만, 반납은 마이크를 고치기 전까지 되풀이된다
export function RejectionBanner() {
  const { state } = useSession();
  const t = strings[state.lang];
  if (state.faultNotice) {
    return (
      <div className="rejection-banner rejection-banner--fault">
        <span className="rejection-banner__line">
          {state.role === "moderator" ? t.faultEnded(state.faultNotice.deviceNo) : t.faultMine}
        </span>
        <span className="rejection-banner__line">{t.faultCheckMic}</span>
      </div>
    );
  }
  if (!state.rejection) return null;
  const text = t.rejectReason(state.rejection.reason);
  if (!text) return null; // stale_turn은 빈 문자열 — 사람에게 안 보여도 된다 (계약 §7)
  return <div className="rejection-banner">{text}</div>;
}
