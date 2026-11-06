import { useSession } from "../state/sessionStore";
import { strings } from "../i18n/strings";
import "./RejectionBanner.css";

// 명령 거부(command.rejected) 안내. 보낸 화면에만 오는 값이라 그대로 띄운다 (계약 §7, "3초 이상 보인다")
export function RejectionBanner() {
  const { state } = useSession();
  if (!state.rejection) return null;
  const text = strings[state.lang].rejectReason(state.rejection.reason);
  if (!text) return null; // stale_turn은 빈 문자열 — 사람에게 안 보여도 된다 (계약 §7)
  return <div className="rejection-banner">{text}</div>;
}
