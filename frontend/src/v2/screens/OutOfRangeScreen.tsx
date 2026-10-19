import { useSession } from "../../state/sessionStore";
import { useV2T } from "../useV2T";
import { FloodScreen, FloodTopRow, FloodBottomBar } from "../components/FloodLayout";
import "./OutOfRangeScreen.css";

export function OutOfRangeScreen() {
  const { state } = useSession();
  const t = useV2T();

  return (
    <FloodScreen tone="danger">
      <FloodTopRow left={<span className="v2-oor__icon">⚠</span>} right={`${state.channel} · ${t.v2NoSignal}`} />

      <div className="v2-oor__body">
        <div className="v2-oor__title">범위 이탈</div>
        <div className="v2-oor__title-en">Out of range</div>
        <div className="v2-oor__desc">진행자 쪽으로 이동하세요 · Move closer to the host</div>
      </div>

      <FloodBottomBar
        left={t.v2Reconnecting(state.connectionMeta.reconnectAttempts)}
        right={t.v2LastSeen(state.connectionMeta.lastSeenSecAgo)}
      />
    </FloodScreen>
  );
}
