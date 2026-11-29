import { Fragment, useEffect, useRef, useState, type ReactNode } from "react";
import { StatusHeader } from "../components/StatusHeader";
import { StatusBanner } from "../components/StatusBanner";
import { MenuBar } from "../components/MenuBar";
import { DialHint } from "../components/DialHint";
import { Button } from "../components/Button";
import { LiveScroll } from "../components/LiveScroll";
import { openEndSession } from "../components/EndSessionConfirm";
import { SuggestText } from "../components/SuggestOverlay";
import { effectiveParticipantStatus, useSession } from "../state/sessionStore";
import { formatElapsed, useSessionElapsed } from "../state/useSessionElapsed";
import { useT } from "../i18n/useT";
import { displayedText, translationState } from "../state/utterance";
import type { IncomingUtterance } from "../types/protocol";
import { OutOfRangeScreen } from "./OutOfRangeScreen";
import { ReconnectedScreen } from "./ReconnectedScreen";
import "./ParticipantScreen.css";

export function ParticipantScreen() {
  const { state, leave } = useSession();
  const t = useT();
  const [justReconnected, setJustReconnected] = useState(false);
  const prevConnection = useRef(state.connection);

  useEffect(() => {
    if (prevConnection.current === "lost" && state.connection === "ok") {
      setJustReconnected(true);
      const timer = setTimeout(() => setJustReconnected(false), 1000);
      prevConnection.current = state.connection;
      return () => clearTimeout(timer);
    }
    prevConnection.current = state.connection;
  }, [state.connection]);

  if (state.connection === "lost") {
    return <OutOfRangeScreen />;
  }

  if (justReconnected) {
    return <ReconnectedScreen />;
  }

  const status = effectiveParticipantStatus(state);
  // 누군가(진행자 포함) 말하는 동안은 대기열에 있어도(요청 중) 수신 화면으로 가린다 —
  // 말하기가 끝나면 currentSpeaker가 다시 null이 되므로 "요청 중" 표시는 저절로 돌아온다
  const speaker = state.participantFloor.currentSpeaker;
  const shown = speaker && status !== "speaking" ? "idle" : status;
  const canLeave = shown === "idle" || shown === "session_idle";

  return (
    <div className="participant-screen">
      <StatusHeader
        deviceNo={state.deviceNo}
        role={state.role}
        lang={state.lang}
        // 나가기는 수신 화면에 둔다 (팀장 요청 2026-11-09). 이 단말만 설정 화면으로 가고 세션은 그대로다.
        // 세션 대기 중에도 둔다 — 세션이 안 열리면 나갈 길이 없었다 (S15P31E111-243).
        // 세션 경과는 비터치 시안대로 머리줄 오른쪽이다 (S15P31E111-247, 이전 -244 는 왼쪽 아래)
        right={
          <>
            <SessionElapsed />
            {canLeave && (
              <Button variant="subtle" className="status-header__leave" onClick={leave}>
                {t.leave}
              </Button>
            )}
          </>
        }
      />

      {shown === "session_idle" && <SessionWaitBody />}
      {shown === "idle" && (
        <ListeningBody hint={<DialHint dial={t.dialLeave} led={{ tone: "idle", text: t.ledRequest }} />} />
      )}
      {shown === "requesting" && <RequestingBody />}
      {shown === "speaking" && <SpeakingBody />}
    </div>
  );
}

// 진행자 단말은 보이는데 세션이 아직 안 열렸다 (session_idle, backend/device/screen_ws.py _STATUS)
function SessionWaitBody() {
  const t = useT();
  // 설명을 띠의 부제로 두면 480px에서 제목이 두 줄로 꺾인다 — 아래 빈 본문에 둔다
  return (
    <>
      <StatusBanner tone="idle" title={t.sessionWaitTitle} />
      <div className="participant-screen__body">
        <p className="participant-screen__placeholder">{t.sessionWaitDesc}</p>
      </div>
      <DialHint dial={t.dialLeave} />
    </>
  );
}

// 진행자 수신 화면. 참여자와 같은 본문(받은 문장)을 쓰고 이 화면은 진행자만 온다 (App.tsx).
// 둘로 갈린다 (S15P31E111-247): 참여자가 말하는 중이면 아래 버튼이 「발언권 회수」, 아무도 안 말하면 「대기열」이다.
// 받은 문장은 sessionStore 의 utterances 하나라 화면이 바뀌어도 그대로 이어진다.
// 오른쪽 위는 대기열 화면과 같은 세션 종료다 — 대기열을 거치지 않고 여기서 바로 끝낸다 (S15P31E111-225 팀 요청)
export function ReceivingScreen({ onOpenQueue, onRevoke }: { onOpenQueue?: () => void; onRevoke?: () => void }) {
  const { state, sendCommand } = useSession();
  const t = useT();
  const speaker = state.moderatorFloor.currentSpeaker;
  const action =
    speaker && speaker.role !== "moderator" ? (
      // 회수는 한 번 잘못 눌러 남의 발언이 끊기면 안 되니 기본으로 골라 두지 않는다 (DialNavigator).
      // key 를 갈라 둔다 — 같은 자리 버튼을 React 가 재사용하면 다이얼이 메뉴가 바뀐 줄 몰라 기본 버튼으로 안 돌아간다
      <Button
        key="revoke"
        variant="subtle"
        onClick={() => {
          onRevoke?.();
          sendCommand({ type: "floor.revoke", payload: { deviceNo: speaker.deviceNo } });
        }}
      >
        {t.revokeFloor}
      </Button>
    ) : (
      <Button key="queue" variant="subtle" data-dial-default onClick={onOpenQueue}>
        {t.openQueue(state.moderatorFloor.queue.length)}
      </Button>
    );
  return (
    <div className="participant-screen">
      <StatusHeader
        deviceNo={state.deviceNo}
        role={state.role}
        lang={state.lang}
        right={
          <>
            <SessionElapsed />
            <Button variant="subtle" className="status-header__leave" onClick={openEndSession}>
              {t.endSession}
            </Button>
          </>
        }
      />
      <ListeningBody
        action={action}
        // 참여자가 말하는 중에는 단말 버튼 안내를 싣지 않는다 — 회수는 화면의 「발언권 회수」로만 안내한다 (팀 결정 11/25)
        hint={
          speaker && speaker.role !== "moderator" ? (
            <DialHint dial={t.dialRevoke} />
          ) : (
            <DialHint dial={t.dialToQueue} led={{ tone: "idle", text: t.ledModeratorSpeak }} />
          )
        }
      />
    </div>
  );
}

// 발언 중 화면도 역할에 상관없이 같은 것을 쓴다 (버튼·값만 역할별로 갈린다)
export function TalkingScreen() {
  const { state } = useSession();
  return (
    <div className="participant-screen">
      <StatusHeader deviceNo={state.deviceNo} role={state.role} lang={state.lang} right={<SessionElapsed />} />
      <SpeakingBody />
    </div>
  );
}

// 머리줄 오른쪽 세션 경과 (S15P31E111-244 → -247 에서 왼쪽 아래에서 옮겼다). 세션이 없으면 안 그린다
function SessionElapsed() {
  const t = useT();
  const elapsedSec = useSessionElapsed();
  return elapsedSec !== null ? <span className="status-header__elapsed">{t.sessionElapsedShort(formatElapsed(elapsedSec))}</span> : null;
}

// action 은 진행자 수신 화면에서만 넘어온다 (회수 · 대기열). 참여자는 메뉴줄이 없다 — 발언 요청은 단말 버튼으로 한다 (S15P31E111-247)
function ListeningBody({ action, hint }: { action?: ReactNode; hint: ReactNode }) {
  const { state } = useSession();
  const t = useT();
  const utterances = state.utterances;
  const latest = utterances.at(-1);

  // 문장마다 보일 글: 번역문(또는 같은 언어면 원문), 비어 있으면 그 문장의 번역 상태 문구
  const lineText = (u: IncomingUtterance) =>
    displayedText(u) ??
    { pending: t.translationPending, stopped: t.translationStopped, failed: t.translationFailed }[translationState(u)];
  // 목록에 발언자가 섞여 있으면 발언자가 바뀌는 줄에 단말 번호를 작게 붙인다 — 위 부제는 마지막 문장의
  // 발언자 하나뿐이라 앞 줄이 누구 것인지 알 수 없다 (!98 리뷰). 한 사람뿐이면 부제로 충분하다
  const mixed = utterances.some((u) => u.fromDeviceNo !== utterances[0].fromDeviceNo);
  const speakerChanged = (i: number) => mixed && (i === 0 || utterances[i - 1].fromDeviceNo !== utterances[i].fromDeviceNo);
  // 지금 말하는 사람이 없으면 「수신 중」이 아니라 「대기 중」이다 — 발언자 없는 진행자 수신 화면이
  // 「수신 중 · 발화자 …」면 누가 말하는 줄 안다 (S15P31E111-225 리뷰). 지난 발화자 부제도 같이 뺀다.
  // 진행자는 발언이 막 끝난 유지 동안(receivingHold) 마지막 문장이 아직 오므로 수신 중으로 둔다
  const speaker = state.role === "moderator" ? state.moderatorFloor.currentSpeaker : state.participantFloor.currentSpeaker;
  const receiving = speaker != null ||(state.role === "moderator" && state.receivingHold);

  return (
    <>
      <StatusBanner
        tone="idle"
        title={receiving ? t.receiving : t.receivingIdle}
        subtitle={receiving && latest ? t.speakerLine(latest.fromDeviceNo, latest.fromRole) : undefined}
      />
      {/* 받은 문장을 아래로 쌓는다 — 최신이 맨 아래이고 앞 문장은 흐리게. 새 문장·새 구가 붙으면 맨 아래를 따라가고,
          위로 넘친 앞 문장은 다시 보지 않는다 (실기기 시험 2026-11-09: 한 칸이라 앞 문장이 덮였다 · S15P31E111-247 터치 없음).
          여백은 바깥 틀에 둔다: 스크롤 상자 안에 여백이 있으면 위쪽 흐림 띠가 그 아래에서 시작한다 */}
      <div className="participant-screen__body participant-screen__body--column">
        <LiveScroll className="participant-screen__live" follow={latest ? `${utterances.length}:${lineText(latest)}` : ""}>
          {utterances.length === 0 && <p className="participant-screen__placeholder">{t.waitingPlaceholder}</p>}
          {utterances.map((u, i) => {
            const shown = displayedText(u);
            const isLatest = u === latest;
            return (
              <Fragment key={u.seq}>
                {speakerChanged(i) && <div className="participant-screen__from">{u.fromDeviceNo}</div>}
                <p
                  className={
                    shown
                      ? `participant-screen__translated ${isLatest ? "" : "participant-screen__translated--past"}`
                      : "participant-screen__placeholder"
                  }
                >
                  {lineText(u)}
                  {shown && u.translationStopped && <span className="participant-screen__stopped"> ({t.translationStopped})</span>}
                </p>
              </Fragment>
            );
          })}
        </LiveScroll>
      </div>
      {action && <MenuBar>{action}</MenuBar>}
      {hint}
    </>
  );
}

function RequestingBody() {
  const { cancelFloorRequest } = useSession();
  const t = useT();

  return (
    <>
      <StatusBanner tone="requesting" title={t.requesting} subtitle={t.waitingApproval} />
      <div className="participant-screen__requesting-body">
        {/* 대기열 순번은 참여자 화면에 노출하지 않는다 (계약 §5-2 "참여자는 자기 순번을 모른다") */}
        <div className="participant-screen__queue-circle">
          <span className="participant-screen__queue-pulse" />
        </div>
        <div>
          <p className="participant-screen__waiting-title">{t.waitingForHost}</p>
          <p className="participant-screen__waiting-desc">{t.waitingDesc}</p>
        </div>
      </div>
      <MenuBar>
        <Button variant="subtle" data-dial-default onClick={cancelFloorRequest}>
          {t.cancelRequest}
        </Button>
      </MenuBar>
      <DialHint dial={t.dialCancel} led={{ tone: "requesting", text: t.ledCancel }} />
    </>
  );
}

function SpeakingBody() {
  const { state, sendCommand } = useSession();
  const t = useT();
  const moderator = state.role === "moderator";
  const recognizedText = moderator ? state.moderatorFloor.recognizedText : state.participantFloor.recognizedText;
  const silenceSec =
    (moderator ? state.moderatorFloor.currentSpeaker?.silenceSec : state.participantFloor.silenceSec) ?? 0;
  // 진행자 발언은 회수가 아니라 토글로 반납한다 (계약 §7) — 참여자는 floor.release
  const end = moderator
    ? () => sendCommand({ type: "floor.moderator_speak", payload: { turn: state.moderatorFloor.turn } })
    : () => sendCommand({ type: "floor.release" });

  return (
    <>
      <StatusBanner
        tone="speaking"
        title={t.speaking}
        subtitle={t.micOpen}
        right={t.silence(silenceSec)}
        progress={silenceSec / 10}
      />
      <div className="participant-screen__body participant-screen__body--column">
        <div className="participant-screen__section-label">{t.recognizing(state.lang)}</div>
        {/* 받아 적은 글이 길면 맨 아래(최신)를 따라간다. 「인식 중」 표시는 상자 밖이라 위에 남는다 */}
        <LiveScroll className="participant-screen__live" follow={recognizedText}>
          <p className="participant-screen__original participant-screen__original--live">
            {/* 교정이 켜져 있으면 의심 단어에 밑줄만 보이고, 누르면 후보 창이 뜬다 (SuggestOverlay). 꺼져 있으면 그냥 글 */}
            <SuggestText text={recognizedText ?? ""} />
            <span className="participant-screen__cursor" />
          </p>
        </LiveScroll>
      </div>
      <MenuBar>
        <Button variant="subtle" data-dial-default onClick={end}>
          {t.endSpeaking}
        </Button>
      </MenuBar>
      <DialHint dial={t.dialMove} led={{ tone: "speaking", text: t.ledEnd }} />
    </>
  );
}
