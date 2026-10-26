import { StatusHeader } from "../components/StatusHeader";
import { StatusBanner } from "../components/StatusBanner";
import { FooterBar } from "../components/FooterBar";
import { Button } from "../components/Button";
import { useSession } from "../state/sessionStore";
import { useT } from "../i18n/useT";
import "./HostScreen.css";

// 진행자 본인 발언은 물리 버튼 전용이 원칙(ws-events v2, 2026-10-23 결정)이지만,
// 버튼 고장 대비 화면 비상 대체 버튼을 두기로 BE와 합의함(열린 질문 #3 답변).
// BE 쪽 정식 명령 이름은 아직 계약서에 없어 로컬에서 floor.state.host를 직접 구성해 흉내낸다.
const MODERATOR_SELF_ID = "__self__";

function formatElapsed(totalSec: number) {
  const m = Math.floor(totalSec / 60);
  const s = totalSec % 60;
  return `${m}:${s.toString().padStart(2, "0")}`;
}

export function HostScreen() {
  const { state, dispatchServerEvent } = useSession();
  const t = useT();
  const { currentSpeaker, queue, sessionElapsedSec } = state.host;
  const moderatorSpeaking = currentSpeaker?.participantId === MODERATOR_SELF_ID;

  function toggleModeratorFallback() {
    dispatchServerEvent({
      type: "floor.state.host",
      payload: {
        ...state.host,
        currentSpeaker: moderatorSpeaking
          ? null
          : { participantId: MODERATOR_SELF_ID, label: t.moderatorSelfLabel, lang: state.lang, waitingSec: 0, silenceSec: 0 },
      },
    });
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
          // 진행자 본인이 말하는 중일 때 회수 명령은 moderator_speaking 사유로 거부된다 (ws-events v2 §7) — 버튼 자체를 안 보여준다
          right={moderatorSpeaking ? undefined : <Button variant="subtle">{t.revokeFloor}</Button>}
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
