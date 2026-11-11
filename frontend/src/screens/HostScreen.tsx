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

// onRejoin은 수신 중에 이 화면을 열었을 때만 넘어온다 — 발언 중인 참여자 줄을 누르면 그 수신 화면으로 돌아간다.
// onLeaveQueue는 발언자가 없을 때 넘어온다 — 「대기 중」 줄의 나가기가 세션은 그대로 두고 수신 화면으로 간다 (S15P31E111-225)
export function HostScreen({ onRejoin, onLeaveQueue }: { onRejoin?: () => void; onLeaveQueue?: () => void }) {
  const { state, sendCommand, leave } = useSession();
  const t = useT();
  const { session, currentSpeaker, queue, devices, turn, sessionElapsedSec } = state.moderatorFloor;
  // 화면이 "지금 진행자가 말하는 중"인지 아는 법 — currentSpeaker.role이 moderator면 본인 발언이다 (계약 §7)
  const moderatorSpeaking = currentSpeaker?.role === "moderator";

  return (
    <div className="host-screen">
      <StatusHeader
        deviceNo={state.deviceNo}
        role={state.role}
        lang={state.lang}
        // 참여 단말 수는 왼쪽(단말 번호·역할·언어 옆)으로 합치고, 오른쪽 위는 세션 종료 자리다 (팀장 요청 2026-11-09,
        // S15P31E111-225 에서 나가기와 자리를 바꿨다). 세션을 끝낸다 — 참여자도 모두 설정 화면으로 간다 (sessionStore leave)
        extra={t.devicesChip(devices.length)}
        right={
          <Button variant="subtle" className="status-header__leave" onClick={leave}>
            {t.endSession}
          </Button>
        }
      />

      {currentSpeaker ? (
        // 남이 말하는 중에는 수신 화면에서 이 화면을 연 경우뿐이다 — 대기열이 보이도록 한 줄로 줄인다.
        // 발언자 이름 버튼이 그 수신 화면으로 돌아가는 길이다
        <div className="host-screen__speaking">
          <button type="button" className="host-screen__rejoin" title={t.rejoin} onClick={onRejoin} disabled={!onRejoin}>
            <span className="host-screen__speaking-dot" />
            {currentSpeaker.deviceNo}
            {onRejoin && " ▶"}
          </button>
          {/* 진행자 본인이 말하는 중일 때 회수 명령은 moderator_speaking 사유로 거부된다 (계약 §7) — 버튼 자체를 안 보여준다 */}
          {!moderatorSpeaking && (
            <Button
              variant="subtle"
              className="host-screen__revoke"
              onClick={() => sendCommand({ type: "floor.revoke", payload: { deviceNo: currentSpeaker.deviceNo } })}
            >
              {t.revokeFloor}
            </Button>
          )}
        </div>
      ) : (
        // 나가기는 대기열에서 번역 수신 화면으로 간다. 세션은 그대로다 — 끝내는 것은 오른쪽 위 세션 종료다 (S15P31E111-225)
        <StatusBanner
          tone="idle"
          title={t.hostIdleTitle}
          subtitle={t.hostIdleSubtitle}
          right={
            onLeaveQueue && (
              <Button variant="subtle" className="host-screen__leave-queue" onClick={onLeaveQueue}>
                {t.leave}
              </Button>
            )
          }
        />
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

      {/* 진행자 발언(floor.moderator_speak)도 참여자의 대화 신청과 같은 버튼·같은 자리(우측 아래)다 */}
      <FooterBar
        // 경과 시간은 세션이 열려 있을 때만 — 세션이 없는데 「0:00 경과」로 보이면 열린 줄 안다
        left={session === "running" ? t.sessionElapsed(formatElapsed(sessionElapsedSec ?? 0)) : null}
        right={
          <Button variant="subtle" onClick={() => sendCommand({ type: "floor.moderator_speak", payload: { turn } })}>
            {t.requestFloor}
          </Button>
        }
      />
    </div>
  );
}
