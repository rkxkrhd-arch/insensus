import { useSession } from "../../state/sessionStore";
import { useV2T } from "../useV2T";
import { FloodScreen, FloodTopRow, FloodBottomBar } from "../components/FloodLayout";
import "./ReconnectedScreen.css";

// 통신 범위 이탈 -> 회복 전환 시 1초간만 보이는 참여자 전용 화면 (진행자는 뜨지 않음)
export function ReconnectedScreen() {
  const { state } = useSession();
  const t = useV2T();

  return (
    <FloodScreen tone="speaking">
      <FloodTopRow left={<span className="v2-rc__check">✓</span>} right={`${state.channel} · ${state.peopleCount}명 · ${state.batteryPct}%`} />

      <div className="v2-rc__body">
        <div className="v2-rc__title">통신 범위 내 진입</div>
        <div className="v2-rc__title-en">Connection restored</div>
        <div className="v2-rc__desc">{t.v2ReconnectedDesc}</div>
        <div className="v2-rc__progress-track">
          <div className="v2-rc__progress-fill" />
        </div>
      </div>

      <FloodBottomBar left={t.v2Connected} right={t.v2SignalGood} />
    </FloodScreen>
  );
}
