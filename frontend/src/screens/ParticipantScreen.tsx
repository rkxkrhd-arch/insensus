import { Fragment, useEffect, useRef, useState } from "react";
import { StatusHeader } from "../components/StatusHeader";
import { StatusBanner } from "../components/StatusBanner";
import { FooterBar } from "../components/FooterBar";
import { Button } from "../components/Button";
import { DragScroll } from "../components/DragScroll";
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

  return (
    <div className="participant-screen">
      <StatusHeader
        deviceNo={state.deviceNo}
        role={state.role}
        lang={state.lang}
        // 나가기는 수신 화면에 둔다 (팀장 요청 2026-11-09). 이 단말만 설정 화면으로 가고 세션은 그대로다.
        // 세션 대기 중에도 둔다 — 세션이 안 열리면 나갈 길이 없었다 (S15P31E111-243)
        right={
          shown === "idle" || shown === "session_idle" ? (
            <Button variant="subtle" className="status-header__leave" onClick={leave}>
              {t.leave}
            </Button>
          ) : null
        }
      />

      {shown === "session_idle" && <SessionWaitBody />}
      {shown === "idle" && <ListeningBody />}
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
    </>
  );
}

// 진행자도 남이 말하는 동안은 참여자와 같은 수신 화면을 쓴다 (App.tsx). 이 화면은 진행자만 온다.
// 오른쪽 위는 대기열 화면과 같은 세션 종료다 — 대기열을 거치지 않고 여기서 바로 끝낸다 (S15P31E111-225 팀 요청)
export function ReceivingScreen({ onOpenQueue }: { onOpenQueue: () => void }) {
  const { state, leave } = useSession();
  const t = useT();
  return (
    <div className="participant-screen">
      <StatusHeader
        deviceNo={state.deviceNo}
        role={state.role}
        lang={state.lang}
        right={
          <Button variant="subtle" className="status-header__leave" onClick={leave}>
            {t.endSession}
          </Button>
        }
      />
      <ListeningBody onOpenQueue={onOpenQueue} />
    </div>
  );
}

// 발언 중 화면도 역할에 상관없이 같은 것을 쓴다 (버튼·값만 역할별로 갈린다)
export function TalkingScreen() {
  const { state } = useSession();
  return (
    <div className="participant-screen">
      <StatusHeader deviceNo={state.deviceNo} role={state.role} lang={state.lang} right={null} />
      <SpeakingBody />
    </div>
  );
}

// onOpenQueue는 진행자 수신 화면에서만 넘어온다 — 있으면 발언 요청 수 버튼을 띄운다
function ListeningBody({ onOpenQueue }: { onOpenQueue?: () => void }) {
  const { state, requestFloor, sendCommand } = useSession();
  const pendingCount = state.moderatorFloor.queue.length;
  const t = useT();
  const elapsedSec = useSessionElapsed();
  const utterances = state.utterances;
  const latest = utterances.at(-1);
  // 진행자는 승인 없이 바로 말하는 토글(floor.moderator_speak)이지만 화면에선 참여자의 대화 신청과 같은 버튼이다
  const press =
    state.role === "moderator"
      ? () => sendCommand({ type: "floor.moderator_speak", payload: { turn: state.moderatorFloor.turn } })
      : requestFloor;

  // 문장마다 보일 글: 번역문(또는 같은 언어면 원문), 비어 있으면 그 문장의 번역 상태 문구
  const lineText = (u: IncomingUtterance) =>
    displayedText(u) ??
    { pending: t.translationPending, stopped: t.translationStopped, failed: t.translationFailed }[translationState(u)];
  // 목록에 발언자가 섞여 있으면 발언자가 바뀌는 줄에 단말 번호를 작게 붙인다 — 위 부제는 마지막 문장의
  // 발언자 하나뿐이라 앞 줄이 누구 것인지 알 수 없다 (!98 리뷰). 한 사람뿐이면 부제로 충분하다
  const mixed = utterances.some((u) => u.fromDeviceNo !== utterances[0].fromDeviceNo);
  const speakerChanged = (i: number) => mixed && (i === 0 || utterances[i - 1].fromDeviceNo !== utterances[i].fromDeviceNo);
  // 지금 말하는 사람이 없으면 「수신 중」이 아니라 「대기 중」이다 — 진행자가 대기열의 나가기로 왔을 때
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
      {/* 받은 문장을 아래로 쌓는다 — 최신이 맨 아래이고 앞 문장은 흐리게. 넘치면 드래그로 스크롤하고,
          새 문장·새 구가 붙으면 맨 아래를 따라간다 (실기기 시험 2026-11-09: 한 칸이라 앞 문장이 덮였다).
          여백은 바깥 틀에 둔다: 스크롤 상자 안에 여백이 있으면 위쪽 흐림 띠가 그 아래에서 시작한다 */}
      <div className="participant-screen__body participant-screen__body--column">
        <DragScroll className="participant-screen__live" follow={latest ? `${utterances.length}:${lineText(latest)}` : ""}>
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
        </DragScroll>
      </div>
      {onOpenQueue && (
        <button
          type="button"
          className={`participant-screen__queue-btn ${pendingCount > 0 ? "participant-screen__queue-btn--pending" : ""}`}
          title={t.openQueue}
          aria-label={t.openQueue}
          onClick={onOpenQueue}
        >
          {pendingCount}
        </button>
      )}
      {/* 대화 신청은 요청 취소·발언 종료와 같은 자리(우측 아래)에 둔다 */}
      <FooterBar
        // 왼쪽 아래는 진행자 대기열과 같은 세션 경과 자리다 (S15P31E111-244). 세션이 없으면 참여자는 PTT 안내,
        // 진행자 수신 화면은 가운데에 요청 수 버튼이 들어가므로 비운다
        left={elapsedSec !== null ? t.sessionElapsed(formatElapsed(elapsedSec)) : onOpenQueue ? null : t.pttRequest}
        right={
          <Button variant="subtle" onClick={press}>
            {t.requestFloor}
          </Button>
        }
      />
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
      <FooterBar
        left={t.pttCancel}
        right={
          <Button variant="subtle" onClick={cancelFloorRequest}>
            {t.cancelRequest}
          </Button>
        }
      />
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
        {/* 받아 적은 글이 길면 드래그로 스크롤한다. 「인식 중」 표시는 상자 밖이라 위에 남는다 */}
        <DragScroll className="participant-screen__live" follow={recognizedText}>
          <p className="participant-screen__original participant-screen__original--live">
            {/* 교정이 켜져 있으면 의심 단어에 밑줄만 보이고, 누르면 후보 창이 뜬다 (SuggestOverlay). 꺼져 있으면 그냥 글 */}
            <SuggestText text={recognizedText ?? ""} />
            <span className="participant-screen__cursor" />
          </p>
        </DragScroll>
      </div>
      <FooterBar left={t.ledSpeaking} right={<Button variant="subtle" onClick={end}>{t.endSpeaking}</Button>} />
    </>
  );
}
