import { useSession } from "../../state/sessionStore";
import { useV2T } from "../useV2T";
import { Pill } from "../components/Pill";
import { FloodScreen, FloodTopRow, FloodBottomBar } from "../components/FloodLayout";
import "./RequestingScreen.css";

export function RequestingScreen() {
  const { state } = useSession();
  const t = useV2T();

  return (
    <FloodScreen tone="requesting">
      <FloodTopRow
        left={t.v2Requesting}
        right={`${state.channel} · ${state.lang} · ${state.batteryPct}%`}
      />

      {/* 대기열 순번은 참여자 화면에 노출하지 않는다 (floor-control.md S-06) */}
      <div className="v2-requesting__body">
        <span className="v2-requesting__pulse" />
        <div className="v2-requesting__waiting">{t.v2WaitingForHost}</div>
      </div>

      <FloodBottomBar left={t.v2PttCancel} right={<Pill>{t.v2Cancel}</Pill>} />
    </FloodScreen>
  );
}
