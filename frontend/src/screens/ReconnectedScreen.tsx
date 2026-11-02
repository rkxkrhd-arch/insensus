import { StatusHeader } from "../components/StatusHeader";
import { useSession } from "../state/sessionStore";
import { useT } from "../i18n/useT";
import "./ReconnectedScreen.css";

// 통신 범위 이탈(disconnected) -> 회복(ok) 전환 시 1초간만 보이는 참여자 전용 화면.
// 진행자는 SoftAP/브로커 호스트라 범위 이탈 개념이 없어 이 화면도 뜨지 않는다.
export function ReconnectedScreen() {
  const { state } = useSession();
  const t = useT();

  return (
    <div className="reconnected">
      <StatusHeader channel={state.channel} role={state.role} lang={state.lang} right={<span>{state.peopleCount}명 · {state.batteryPct}%</span>} />

      <div className="reconnected__body">
        <div className="reconnected__icons">
          <span className="reconnected__check">✓</span>
          <span className="reconnected__signal">▂▄▆</span>
        </div>
        <div className="reconnected__title">통신 범위 내 진입</div>
        <div className="reconnected__title-en">Connection restored</div>
        <div className="reconnected__desc">{t.reconnectedDesc}</div>
        <div className="reconnected__progress-track">
          <div className="reconnected__progress-fill" />
        </div>
      </div>

      <footer className="reconnected__footer">
        <span>
          <span className="reconnected__dot" />
          {t.connectedBadge(state.channel)}
        </span>
        <span>{t.signalGood(state.batteryPct)}</span>
      </footer>
    </div>
  );
}
