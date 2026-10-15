import { useSession } from "../../state/sessionStore";
import { useV2T } from "../useV2T";
import { roleText } from "../../i18n/strings";
import "./ListeningScreen.css";

export function ListeningScreen() {
  const { state } = useSession();
  const t = useV2T();
  const incoming = state.incoming;

  return (
    <div className="v2-listening">
      <div className="v2-listening__rail">
        <span className="v2-listening__rail-icon" aria-hidden>
          ◁)
        </span>
        <span className="v2-listening__rail-label">{t.v2Receiving}</span>
        <span className="v2-listening__rail-lang">{state.lang}</span>
      </div>

      <div className="v2-listening__content">
        <div className="v2-listening__header">
          <span>
            {t.v2From} · {incoming ? roleText(incoming.fromRole, state.lang) : "—"}
          </span>
          <span className="v2-listening__header-meta">
            {state.channel} · {state.peopleCount}명 · {state.batteryPct}%
          </span>
        </div>

        {incoming ? (
          <>
            <p className="v2-listening__translated">{incoming.translatedText ?? incoming.originalText}</p>
            <p className="v2-listening__original">{incoming.originalText}</p>
          </>
        ) : (
          <p className="v2-listening__original">—</p>
        )}
      </div>
    </div>
  );
}
