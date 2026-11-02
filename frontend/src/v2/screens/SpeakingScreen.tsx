import { useSession } from "../../state/sessionStore";
import { useV2T } from "../useV2T";
import { Pill } from "../components/Pill";
import { FloodScreen, FloodTopRow, FloodBottomBar } from "../components/FloodLayout";
import "./SpeakingScreen.css";

export function SpeakingScreen() {
  const { state } = useSession();
  const t = useV2T();
  const floor = state.participantFloor;
  const silenceSec = floor.silenceSec ?? 0;

  return (
    <FloodScreen tone="speaking">
      <FloodTopRow
        left={
          <>
            <span aria-hidden>●</span> {t.v2SpeakNow}
          </>
        }
        right={`${state.channel} · ${state.lang}`}
      />

      <div className="v2-speaking__body">
        <p className="v2-speaking__recognized">
          {floor.recognizedText}
          <span className="v2-speaking__cursor" />
        </p>
        <p className="v2-speaking__preview">{floor.translationPreview}</p>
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
        right={<Pill>{t.v2End}</Pill>}
      />
    </FloodScreen>
  );
}
