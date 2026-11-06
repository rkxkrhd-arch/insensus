import { useSession } from "../../state/sessionStore";
import { useV2T } from "../useV2T";
import { roleText, strings } from "../../i18n/strings";
import { Pill } from "../components/Pill";
import "./ListeningScreen.css";

export function ListeningScreen() {
  const { state, requestFloor, sendCommand } = useSession();
  const t = useV2T();
  const incoming = state.incoming;
  // 진행자는 승인 없이 바로 말하는 토글(floor.moderator_speak)이지만 화면에선 참여자의 대화 신청과 같은 버튼이다
  const press =
    state.role === "moderator"
      ? () => sendCommand({ type: "floor.moderator_speak", payload: { turn: state.moderatorFloor.turn } })
      : requestFloor;

  return (
    <div className="v2-listening">
      {/* 대화 신청은 취소·종료 Pill과 같은 자리(우측 아래)에 둔다 */}
      <Pill className="v2-listening__request-pill" onClick={press}>
        {strings[state.lang].requestFloor}
      </Pill>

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
