import { useSession } from "../../state/sessionStore";
import { useV2T } from "../useV2T";
import { roleText, strings } from "../../i18n/strings";
import "./ListeningScreen.css";

export function ListeningScreen() {
  const { state, requestFloor, sendCommand } = useSession();
  const t = useV2T();
  const incoming = state.incoming;
  const moderator = state.role === "moderator";
  // 진행자는 "대화 신청"이 아니라 비상 발언 토글이다 (HostScreen의 💬와 같은 명령)
  const press = moderator
    ? () => sendCommand({ type: "floor.moderator_speak", payload: { turn: state.moderatorFloor.turn } })
    : requestFloor;

  return (
    <div className="v2-listening">
      <button
        type="button"
        className="v2-listening__request-btn"
        title={strings[state.lang].requestFloor}
        onClick={press}
      >
        {moderator ? "💬" : "🙋"}
      </button>

      <div className="v2-listening__rail">
        <span className="v2-listening__rail-icon" aria-hidden>
          ◁)
        </span>
        <span className="v2-listening__rail-label">{t.v2Receiving}</span>
        <span className="v2-listening__rail-lang">{state.lang.toUpperCase()}</span>
      </div>

      <div className="v2-listening__content">
        <div className="v2-listening__header">
          <span>
            {t.v2From} · {incoming ? (incoming.fromRole ? roleText(incoming.fromRole, state.lang) : incoming.fromDeviceNo) : "—"}
          </span>
          <span className="v2-listening__header-meta">{state.deviceNo}</span>
        </div>

        <p className="v2-listening__original">{incoming ? incoming.original : "—"}</p>
      </div>
    </div>
  );
}
