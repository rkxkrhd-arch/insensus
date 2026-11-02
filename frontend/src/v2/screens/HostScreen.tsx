import { useSession } from "../../state/sessionStore";
import { useV2T } from "../useV2T";
import { Pill } from "../components/Pill";
import "./HostScreen.css";

// 진행자 본인 발언은 물리 버튼 전용 원칙(ws-events v2, 2026-10-23)이지만, 버튼 고장 대비
// 화면 비상 대체 버튼을 두기로 BE와 합의함(열린 질문 #3 답변). 정식 명령은 계약서에 아직 없어
// 로컬에서 floor.state.host를 직접 구성해 흉내낸다.
const MODERATOR_SELF_ID = "__self__";

export function HostScreen() {
  const { state, dispatchServerEvent } = useSession();
  const t = useV2T();
  const { currentSpeaker, queue } = state.host;
  const moderatorSpeaking = currentSpeaker?.participantId === MODERATOR_SELF_ID;

  function toggleModeratorFallback() {
    dispatchServerEvent({
      type: "floor.state.host",
      payload: {
        ...state.host,
        currentSpeaker: moderatorSpeaking
          ? null
          : { participantId: MODERATOR_SELF_ID, label: t.v2ModeratorSelf, lang: state.lang, waitingSec: 0, silenceSec: 0 },
      },
    });
  }

  return (
    <div className="v2-host">
      <button
        type="button"
        className={`v2-host__fallback ${moderatorSpeaking ? "v2-host__fallback--active" : ""}`}
        title={t.v2ModeratorFallback}
        onClick={toggleModeratorFallback}
      >
        💬
      </button>

      <div className="v2-host__current">
        <div className="v2-host__current-label">{t.v2HostLabel(state.channel)}</div>
        {currentSpeaker ? (
          <>
            <div className="v2-host__current-sub">{t.v2NowSpeaking}</div>
            <div className="v2-host__current-name">{currentSpeaker.label}</div>
            <div className="v2-host__current-meta">
              {currentSpeaker.lang} · {t.v2Silence(currentSpeaker.silenceSec)}
            </div>
            {/* 진행자 본인 발언 중엔 회수 명령이 moderator_speaking 사유로 거부된다 — 버튼을 안 보여준다 */}
            {!moderatorSpeaking && <Pill className="v2-host__revoke">{t.v2Revoke}</Pill>}
          </>
        ) : (
          <div className="v2-host__idle">{t.v2HostIdle}</div>
        )}
      </div>

      <div className="v2-host__queue">
        <div className="v2-host__queue-header">
          <span className="v2-host__queue-count">{t.v2RequestsCount(queue.length)}</span>
          <span className="v2-host__queue-meta">
            {state.peopleCount}명 · {state.batteryPct}%
          </span>
        </div>

        <ul className="v2-host__queue-list">
          {/* 발언 중인 사람이 있으면 승인을 막는다 — 먼저 회수해야 승인 가능 (floor-control.md Q4) */}
          {queue.map((entry, idx) => {
            const isNext = idx === 0 && !currentSpeaker;
            return (
              <li
                key={entry.participantId}
                className={`v2-host__queue-item ${isNext ? "v2-host__queue-item--next" : ""}`}
              >
                <div>
                  <div className="v2-host__queue-name">{entry.label}</div>
                  <div className="v2-host__queue-meta2">
                    {entry.lang} · 0:{entry.waitingSec.toString().padStart(2, "0")}
                  </div>
                </div>
                {currentSpeaker ? (
                  <span className="v2-host__tap-approve v2-host__tap-approve--blocked">{t.v2ApproveBlocked}</span>
                ) : isNext ? (
                  <span className="v2-host__tap-approve">{t.v2TapToApprove}</span>
                ) : (
                  <Pill tone="light">{t.v2Approve}</Pill>
                )}
              </li>
            );
          })}
        </ul>
      </div>
    </div>
  );
}
