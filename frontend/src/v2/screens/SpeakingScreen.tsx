import { useSession } from "../../state/sessionStore";
import { useV2T } from "../useV2T";
import { Pill } from "../components/Pill";
import { FloodScreen, FloodTopRow, FloodBottomBar } from "../components/FloodLayout";
import "./SpeakingScreen.css";

export function SpeakingScreen() {
  const { state, sendCommand } = useSession();
  const t = useV2T();
  const moderator = state.role === "moderator";
  const recognizedText = moderator ? state.moderatorFloor.recognizedText : state.participantFloor.recognizedText;
  const silenceSec =
    (moderator ? state.moderatorFloor.currentSpeaker?.silenceSec : state.participantFloor.silenceSec) ?? 0;
  // 진행자 발언은 회수가 아니라 토글로 반납한다 (계약 §7) — 참여자는 floor.release
  const end = moderator
    ? () => sendCommand({ type: "floor.moderator_speak", payload: { turn: state.moderatorFloor.turn } })
    : () => sendCommand({ type: "floor.release" });

  return (
    <FloodScreen tone="speaking">
      <FloodTopRow
        left={
          <>
            <span aria-hidden>●</span> {t.v2SpeakNow}
          </>
        }
        right={`${state.deviceNo} · ${state.lang.toUpperCase()}`}
      />

      <div className="v2-speaking__body">
        <p className="v2-speaking__recognized">
          {recognizedText}
          <span className="v2-speaking__cursor" />
        </p>
      </div>

      <FloodBottomBar
        left={
          <span className="v2-speaking__silence">
            <span className="v2-speaking__silence-track">
              <span
                className="v2-speaking__silence-fill"
                style={{ width: `${Math.min(1, silenceSec / 10) * 100}%` }}
              />
            </span>
            {t.v2Silence(silenceSec)}
          </span>
        }
        right={<Pill onClick={end}>{t.v2End}</Pill>}
      />
    </FloodScreen>
  );
}
