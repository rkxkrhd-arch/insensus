import { StatusHeader } from "../components/StatusHeader";
import { Button } from "../components/Button";
import { DialHint } from "../components/DialHint";
import { useSession } from "../state/sessionStore";
import { useT } from "../i18n/useT";
import "./OutOfRangeScreen.css";

export function OutOfRangeScreen() {
  const { state, leave } = useSession();
  const t = useT();

  return (
    <div className="out-of-range">
      {/* 오른쪽 위는 수신 화면과 같은 나가기다 — 진행자 단말이 안 돌아오면 이 화면에 갇혔다 (S15P31E111-243).
          빨간 화면 전체가 이탈을 말하므로 「약함」 표시는 뺐다.
          고를 것이 나가기 하나라 처음부터 골라 둔다 — 비터치 시안 S3 (S15P31E111-247) */}
      <StatusHeader
        deviceNo={state.deviceNo}
        role={state.role}
        lang={state.lang}
        right={
          <>
            <span className="status-header__elapsed out-of-range__lost">{t.rangeLostSec(state.connectionLostSec)}</span>
            <Button variant="subtle" className="status-header__leave" data-dial-default onClick={leave}>
              {t.leave}
            </Button>
          </>
        }
      />

      <div className="out-of-range__body">
        <span className="out-of-range__icon">!</span>
        <div>
          <div className="out-of-range__title">통신 범위 이탈</div>
          <div className="out-of-range__title-en">Out of range</div>
          <div className="out-of-range__desc">진행자 쪽으로 이동해 주세요.</div>
          <div className="out-of-range__desc-en">Move closer to the host device.</div>
        </div>
      </div>

      <DialHint dial={t.dialOutOfRange} tone="danger" />
    </div>
  );
}
