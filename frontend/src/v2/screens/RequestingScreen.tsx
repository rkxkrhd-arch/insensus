import { useSession } from "../../state/sessionStore";
import { useV2T } from "../useV2T";
import { Pill } from "../components/Pill";
import { FloodScreen, FloodTopRow, FloodBottomBar } from "../components/FloodLayout";
import "./RequestingScreen.css";

export function RequestingScreen() {
  const { state } = useSession();
  const t = useV2T();
  const pos = state.participantFloor.queuePosition ?? 0;

  return (
    <FloodScreen tone="requesting">
      <FloodTopRow
        left={t.v2Requesting}
        right={`${state.channel} · ${state.lang} · ${state.batteryPct}%`}
      />

      <div className="v2-requesting__body">
        <span className="v2-requesting__num">{pos}</span>
        <div>
          <div className="v2-requesting__ordinal">{t.v2Ordinal(pos)}</div>
          <div className="v2-requesting__waiting">{t.v2WaitingForHost}</div>
        </div>
      </div>

      <FloodBottomBar left={t.v2PttCancel} right={<Pill>{t.v2Cancel}</Pill>} />
    </FloodScreen>
  );
}
