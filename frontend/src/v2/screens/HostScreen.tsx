import { useSession } from "../../state/sessionStore";
import { useV2T } from "../useV2T";
import { Pill } from "../components/Pill";
import "./HostScreen.css";

export function HostScreen() {
  const { state } = useSession();
  const t = useV2T();
  const { currentSpeaker, queue } = state.host;

  return (
    <div className="v2-host">
      <div className="v2-host__current">
        <div className="v2-host__current-label">{t.v2HostLabel(state.channel)}</div>
        {currentSpeaker ? (
          <>
            <div className="v2-host__current-sub">{t.v2NowSpeaking}</div>
            <div className="v2-host__current-name">{currentSpeaker.label}</div>
            <div className="v2-host__current-meta">
              {currentSpeaker.lang} · {t.v2Silence(currentSpeaker.silenceSec)}
            </div>
            <Pill className="v2-host__revoke">{t.v2Revoke}</Pill>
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
