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
  const { state } = useSession();
  const t = useT();
  const { currentSpeaker, queue, sessionElapsedSec } = state.host;

  return (
    <div className="host-screen">
      <StatusHeader
        channel={state.channel}
        role={state.role}
        lang={state.lang}
        right={
          <>
            <span>{state.peopleCount}명</span>
            <span>{state.batteryPct}%</span>
          </>
        }
      />

      {currentSpeaker ? (
        <StatusBanner
          tone="speaking"
          title={t.speaking}
          subtitle={t.hostSpeakingLine(currentSpeaker.label, currentSpeaker.lang, currentSpeaker.silenceSec)}
          right={<Button variant="subtle">{t.revokeFloor}</Button>}
        />
      ) : (
        <StatusBanner tone="idle" title={t.hostIdleTitle} subtitle={t.hostIdleSubtitle} />
      )}

      <div className="host-screen__queue">
        <div className="host-screen__queue-label">{t.queueCount(queue.length)}</div>
        <ul className="host-screen__queue-list">
          {/* 발언 중인 사람이 있으면 승인 버튼을 막는다 — 먼저 회수해야 승인 가능 (floor-control.md Q4) */}
          {queue.map((entry, idx) => (
            <li key={entry.participantId} className="host-screen__queue-item">
              <span className="host-screen__queue-pos">{idx + 1}</span>
              <span className="host-screen__queue-dot" />
              <span className="host-screen__queue-name">
                {entry.label} · {entry.lang}
              </span>
              <span className="host-screen__queue-wait">{t.waitTime(entry.waitingSec)}</span>
              <Button variant={idx === 0 && !currentSpeaker ? "primary" : "outline"} disabled={!!currentSpeaker}>
                {currentSpeaker ? t.approveBlocked : t.approve}
              </Button>
            </li>
          ))}
        </ul>
      </div>

      <FooterBar left={t.hostPriority} right={t.sessionElapsed(formatElapsed(sessionElapsedSec))} />
    </div>
  );
}
