import { useSession } from "../../state/sessionStore";
import { useV2T } from "../useV2T";
import { Pill } from "../components/Pill";
import "./HostScreen.css";

export function HostScreen() {
  const { state, sendCommand } = useSession();
  const t = useV2T();
  const { currentSpeaker, queue, turn, devices } = state.moderatorFloor;
  // 화면이 "지금 진행자가 말하는 중"인지 아는 법 — currentSpeaker.role이 moderator면 본인 발언이다 (계약 §7)
  const moderatorSpeaking = currentSpeaker?.role === "moderator";

  function toggleModeratorFallback() {
    sendCommand({ type: "floor.moderator_speak", payload: { turn } });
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
        <div className="v2-host__current-label">{t.v2HostLabel(state.deviceNo)}</div>
        {currentSpeaker ? (
          <>
            <div className="v2-host__current-sub">{t.v2NowSpeaking}</div>
            <div className="v2-host__current-name">{currentSpeaker.deviceNo}</div>
            <div className="v2-host__current-meta">{t.v2Silence(currentSpeaker.silenceSec ?? 0)}</div>
            {/* 진행자 본인 발언 중엔 회수 명령이 moderator_speaking 사유로 거부된다 — 버튼을 안 보여준다 */}
            {!moderatorSpeaking && (
              <Pill
                className="v2-host__revoke"
                onClick={() => sendCommand({ type: "floor.revoke", payload: { deviceNo: currentSpeaker.deviceNo } })}
              >
                {t.v2Revoke}
              </Pill>
            )}
          </>
        ) : (
          <div className="v2-host__idle">{t.v2HostIdle}</div>
        )}
      </div>

      <div className="v2-host__queue">
        <div className="v2-host__queue-header">
          <span className="v2-host__queue-count">{t.v2RequestsCount(queue.length)}</span>
          <span className="v2-host__queue-meta">{t.v2DevicesConnected(devices.length)}</span>
        </div>

        <ul className="v2-host__queue-list">
          {/* 발언 중인 사람이 있으면 승인을 막는다 — 먼저 회수해야 승인 가능 (계약 §7 speaker_busy) */}
          {queue.map((entry, idx) => {
            const isNext = idx === 0 && !currentSpeaker;
            return (
              <li
                key={entry.deviceNo}
                className={`v2-host__queue-item ${isNext ? "v2-host__queue-item--next" : ""}`}
              >
                <div>
                  <div className="v2-host__queue-name">{entry.deviceNo}</div>
                  <div className="v2-host__queue-meta2">0:{entry.waitingSec.toString().padStart(2, "0")}</div>
                </div>
                {currentSpeaker ? (
                  <span className="v2-host__tap-approve v2-host__tap-approve--blocked">{t.v2ApproveBlocked}</span>
                ) : (
                  <Pill
                    tone={isNext ? "dark" : "light"}
                    onClick={() => sendCommand({ type: "floor.grant", payload: { deviceNo: entry.deviceNo } })}
                  >
                    {isNext ? t.v2TapToApprove : t.v2Approve}
                  </Pill>
                )}
              </li>
            );
          })}
        </ul>
      </div>
    </div>
  );
}
