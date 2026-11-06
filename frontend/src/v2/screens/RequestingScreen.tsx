import { useSession } from "../../state/sessionStore";
import { useV2T } from "../useV2T";
import { Pill } from "../components/Pill";
import { FloodScreen, FloodTopRow, FloodBottomBar } from "../components/FloodLayout";
import "./RequestingScreen.css";

export function RequestingScreen() {
  const { state, cancelFloorRequest } = useSession();
  const t = useV2T();

  return (
    <FloodScreen tone="requesting">
      <FloodTopRow left={t.v2Requesting} right={`${state.deviceNo} · ${state.lang.toUpperCase()}`} />

      {/* 대기열 순번은 참여자 화면에 노출하지 않는다 (계약 §5-2 "참여자는 자기 순번을 모른다") */}
      <div className="v2-requesting__body">
        <span className="v2-requesting__pulse" />
        <div className="v2-requesting__waiting">{t.v2WaitingForHost}</div>
      </div>

      <FloodBottomBar left={t.v2PttCancel} right={<Pill onClick={cancelFloorRequest}>{t.v2Cancel}</Pill>} />
    </FloodScreen>
  );
}
