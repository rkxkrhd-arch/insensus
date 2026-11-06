import { StatusHeader } from "../components/StatusHeader";
import { useSession } from "../state/sessionStore";
import { useT } from "../i18n/useT";
import "./OutOfRangeScreen.css";

export function OutOfRangeScreen() {
  const { state } = useSession();
  const t = useT();

  return (
    <div className="out-of-range">
      <StatusHeader deviceNo={state.deviceNo} role={state.role} lang={state.lang} right={<span>{t.outOfRangeBadge}</span>} />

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
        <span>{t.rangeLostSec(state.connectionLostSec)}</span>
      </footer>
    </div>
  );
}
