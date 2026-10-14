import { StatusHeader } from "../components/StatusHeader";
import { StatusBanner } from "../components/StatusBanner";
import { FooterBar } from "../components/FooterBar";
import { Button } from "../components/Button";
import { useSession } from "../state/sessionStore";
import "./HostScreen.css";

function formatElapsed(totalSec: number) {
  const m = Math.floor(totalSec / 60);
  const s = totalSec % 60;
  return `${m}:${s.toString().padStart(2, "0")}`;
}

export function HostScreen() {
  const { state } = useSession();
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
          title="발언 중"
          subtitle={`${currentSpeaker.label} · ${currentSpeaker.lang} 남은 0:${currentSpeaker.remainingSec
            .toString()
            .padStart(2, "0")}`}
          right={<Button variant="subtle">발언권 회수</Button>}
        />
      ) : (
        <StatusBanner tone="idle" title="대기 중" subtitle="발언 중인 참여자가 없습니다" />
      )}

      <div className="host-screen__queue">
        <div className="host-screen__queue-label">
          발언 요청 대기열 <span>{queue.length}건</span>
        </div>
        <ul className="host-screen__queue-list">
          {queue.map((entry, idx) => (
            <li key={entry.participantId} className="host-screen__queue-item">
              <span className="host-screen__queue-pos">{idx + 1}</span>
              <span className="host-screen__queue-dot" />
              <span className="host-screen__queue-name">
                {entry.label} · {entry.lang}
              </span>
              <span className="host-screen__queue-wait">대기 0:{entry.waitingSec.toString().padStart(2, "0")}</span>
              <Button variant={idx === 0 ? "primary" : "outline"}>승인</Button>
            </li>
          ))}
        </ul>
      </div>

      <FooterBar left="PTT 진행자 우선 발언" right={`세션 ${formatElapsed(sessionElapsedSec)} 경과`} />
    </div>
  );
}
