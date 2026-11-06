import { StatusHeader } from "../components/StatusHeader";
import { StatusBanner } from "../components/StatusBanner";
import { FooterBar } from "../components/FooterBar";
import { Button } from "../components/Button";
import { useSession } from "../state/sessionStore";
import { useT } from "../i18n/useT";
import "./HostScreen.css";

function formatElapsed(totalSec: number) {
  const m = Math.floor(totalSec / 60);
  const s = totalSec % 60;
  return `${m}:${s.toString().padStart(2, "0")}`;
}

export function HostScreen() {
  const { state, sendCommand } = useSession();
  const t = useT();
  const { currentSpeaker, queue, devices, turn, sessionElapsedSec } = state.moderatorFloor;
  // 화면이 "지금 진행자가 말하는 중"인지 아는 법 — currentSpeaker.role이 moderator면 본인 발언이다 (계약 §7)
  const moderatorSpeaking = currentSpeaker?.role === "moderator";

  function toggleModeratorFallback() {
    sendCommand({ type: "floor.moderator_speak", payload: { turn } });
  }

  return (
    <div className="host-screen">
      <button
        type="button"
        className={`host-screen__fallback ${moderatorSpeaking ? "host-screen__fallback--active" : ""}`}
        title={t.moderatorFallback}
        onClick={toggleModeratorFallback}
      >
        💬
      </button>

      <StatusHeader
        deviceNo={state.deviceNo}
        role={state.role}
        lang={state.lang}
        right={<span>{t.devicesConnected(devices.length)}</span>}
      />

      {currentSpeaker ? (
        <StatusBanner
          tone="speaking"
          title={t.speaking}
          subtitle={t.hostSpeakingLine(currentSpeaker.deviceNo, currentSpeaker.silenceSec ?? 0)}
          // 진행자 본인이 말하는 중일 때 회수 명령은 moderator_speaking 사유로 거부된다 (계약 §7) — 버튼 자체를 안 보여준다
          right={
            moderatorSpeaking ? undefined : (
              <Button variant="subtle" onClick={() => sendCommand({ type: "floor.revoke", payload: { deviceNo: currentSpeaker.deviceNo } })}>
                {t.revokeFloor}
              </Button>
            )
          }
        />
      ) : (
        <StatusBanner tone="idle" title={t.hostIdleTitle} subtitle={t.hostIdleSubtitle} />
      )}

      <div className="host-screen__queue">
        <div className="host-screen__queue-label">{t.queueCount(queue.length)}</div>
        <ul className="host-screen__queue-list">
          {/* 발언 중인 사람이 있으면 승인 버튼을 막는다 — 먼저 회수해야 승인 가능 (계약 §7 speaker_busy) */}
          {queue.map((entry, idx) => {
            const canApprove = idx === 0 && !currentSpeaker;
            return (
              <li key={entry.deviceNo} className="host-screen__queue-item">
                <span className="host-screen__queue-pos">{idx + 1}</span>
                <span className="host-screen__queue-dot" />
                <span className="host-screen__queue-name">{entry.deviceNo}</span>
                <span className="host-screen__queue-wait">{t.waitTime(entry.waitingSec)}</span>
                <Button
                  variant={canApprove ? "primary" : "outline"}
                  disabled={!canApprove}
                  onClick={() => sendCommand({ type: "floor.grant", payload: { deviceNo: entry.deviceNo } })}
                >
                  {currentSpeaker ? t.approveBlocked : t.approve}
                </Button>
              </li>
            );
          })}
        </ul>
      </div>

      <FooterBar left={t.hostPriority} right={t.sessionElapsed(formatElapsed(sessionElapsedSec ?? 0))} />
    </div>
  );
}
