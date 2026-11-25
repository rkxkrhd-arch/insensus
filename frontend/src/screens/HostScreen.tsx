import { StatusHeader } from "../components/StatusHeader";
import { StatusBanner } from "../components/StatusBanner";
import { FooterBar } from "../components/FooterBar";
import { Button } from "../components/Button";
import { DialHint } from "../components/DialHint";
import { openEndSession } from "../components/EndSessionConfirm";
import { useSession } from "../state/sessionStore";
import { formatElapsed, useSessionElapsed } from "../state/useSessionElapsed";
import { useT } from "../i18n/useT";
import "./HostScreen.css";

// 진행자 대기열. 발언자가 없을 때만 온다 — 참여자가 말하면 수신 화면, 진행자 본인이 말하면 발언 화면이다 (App.tsx).
// 승인하면 바로 그 참여자의 수신 화면으로 간다. 대화 신청은 없다 — 진행자 발언은 단말 버튼으로 한다 (S15P31E111-247)
// onLeaveQueue: 「대기 중」 띠의 나가기. 세션은 그대로 두고 발언자 없는 수신 화면으로 간다 (S15P31E111-225 자리, -247 에서 다시 넣음)
export function HostScreen({ onLeaveQueue }: { onLeaveQueue: () => void }) {
  const { state, sendCommand } = useSession();
  const t = useT();
  const { currentSpeaker, queue, devices } = state.moderatorFloor;
  const elapsedSec = useSessionElapsed();

  return (
    <div className="host-screen">
      <StatusHeader
        deviceNo={state.deviceNo}
        role={state.role}
        lang={state.lang}
        // 참여 단말 수는 왼쪽(단말 번호·역할·언어 옆)으로 합치고, 오른쪽 위는 세션 종료 자리다 (팀장 요청 2026-11-09,
        // S15P31E111-225 에서 나가기와 자리를 바꿨다). 확인 창을 거쳐 세션을 끝낸다 (EndSessionConfirm)
        extra={t.devicesChip(devices.length)}
        right={
          <Button variant="subtle" className="status-header__leave" onClick={openEndSession}>
            {t.endSession}
          </Button>
        }
      />

      {/* 다이얼 순서: 세션 종료 → 나가기 → 줄마다 승인. 처음엔 1번 줄 승인, 대기열이 비었으면 나가기가 골라져 있다 */}
      <StatusBanner
        tone="idle"
        title={t.hostIdleTitle}
        subtitle={t.hostIdleSubtitle}
        right={
          <Button
            variant="subtle"
            className="host-screen__leave-queue"
            data-dial-default={queue.length === 0 || undefined}
            onClick={onLeaveQueue}
          >
            {t.leave}
          </Button>
        }
      />

      <div className="host-screen__queue">
        <div className="host-screen__queue-label">{t.queueCount(queue.length)}</div>
        <ul className="host-screen__queue-list">
          {/* 줄마다 승인할 수 있다 — 백엔드도 대기열에 있는 누구든 받는다 (backend/control/floor.py Grant, 팀 요청 11/25).
              화면이 뜨면 맨 앞 줄 승인이 골라져 있다 (DialNavigator data-dial-default).
              발언자가 있을 때는 이 화면에 오지 않지만, 상태가 막 바뀌는 순간을 위해 막아 둔다 (계약 §7 speaker_busy) */}
          {queue.map((entry, idx) => {
            const canApprove = !currentSpeaker;
            return (
              <li key={entry.deviceNo} className="host-screen__queue-item">
                <span className="host-screen__queue-pos">{idx + 1}</span>
                <span className="host-screen__queue-dot" />
                <span className="host-screen__queue-name">{entry.deviceNo}</span>
                <span className="host-screen__queue-wait">{t.waitTime(entry.waitingSec)}</span>
                <Button
                  variant="subtle"
                  disabled={!canApprove}
                  data-dial-default={(canApprove && idx === 0) || undefined}
                  onClick={() => sendCommand({ type: "floor.grant", payload: { deviceNo: entry.deviceNo } })}
                >
                  {t.approve}
                </Button>
              </li>
            );
          })}
        </ul>
      </div>

      {/* 경과 시간은 세션이 열려 있을 때만 — 세션이 없는데 「0:00 경과」로 보이면 열린 줄 안다 */}
      <FooterBar left={elapsedSec !== null ? t.sessionElapsed(formatElapsed(elapsedSec)) : null} />
      <DialHint dial={t.dialApprove} led={{ tone: "idle", text: t.ledModeratorSpeak }} />
    </div>
  );
}
