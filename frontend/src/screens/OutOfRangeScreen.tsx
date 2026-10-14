import { StatusHeader } from "../components/StatusHeader";
import { useSession } from "../state/sessionStore";
import "./OutOfRangeScreen.css";

export function OutOfRangeScreen() {
  const { state } = useSession();

  return (
    <div className="out-of-range">
      <StatusHeader channel={state.channel} role={state.role} lang={state.lang} right={<span>약함</span>} />

      <div className="out-of-range__body">
        <span className="out-of-range__icon">!</span>
        <div>
          <div className="out-of-range__title">통신 범위 이탈</div>
          <div className="out-of-range__title-en">Out of range</div>
          <div className="out-of-range__desc">진행자 쪽으로 이동해 주세요.</div>
          <div className="out-of-range__desc-en">Move closer to the host device.</div>
        </div>
      </div>

      <footer className="out-of-range__footer">
        <span>재연결 시도 중 · {state.connectionMeta.reconnectAttempts}회</span>
        <span className="out-of-range__footer-right">마지막 수신 {state.connectionMeta.lastSeenSecAgo}초 전</span>
      </footer>
    </div>
  );
}
