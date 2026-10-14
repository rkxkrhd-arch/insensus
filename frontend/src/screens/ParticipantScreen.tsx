import { StatusHeader } from "../components/StatusHeader";
import { StatusBanner } from "../components/StatusBanner";
import { FooterBar } from "../components/FooterBar";
import { Button } from "../components/Button";
import { useSession } from "../state/sessionStore";
import { OutOfRangeScreen } from "./OutOfRangeScreen";
import "./ParticipantScreen.css";

export function ParticipantScreen() {
  const { state } = useSession();

  if (state.connection === "reconnecting") {
    return <OutOfRangeScreen />;
  }

  const headerRight = (
    <>
      <span>{state.peopleCount}명</span>
      <span>{state.batteryPct}%</span>
    </>
  );

  return (
    <div className="participant-screen">
      <StatusHeader channel={state.channel} role={state.role} lang={state.lang} right={headerRight} />

      {state.participantFloor.status === "idle" && <ListeningBody />}
      {state.participantFloor.status === "requesting" && <RequestingBody />}
      {state.participantFloor.status === "speaking" && <SpeakingBody />}
    </div>
  );
}

function ListeningBody() {
  const { state } = useSession();
  const incoming = state.incoming;

  return (
    <>
      <StatusBanner
        tone="idle"
        title="수신 중"
        subtitle={incoming ? `발화자 · ${incoming.fromRole === "host" ? "진행자" : "참여자"} (${incoming.lang})` : undefined}
      />
      <div className="participant-screen__body">
        {incoming ? (
          <>
            <p className="participant-screen__original">{incoming.originalText}</p>
            {incoming.translatedText && (
              <p className="participant-screen__translated">{incoming.translatedText}</p>
            )}
          </>
        ) : (
          <p className="participant-screen__placeholder">대기 중입니다.</p>
        )}
      </div>
      <FooterBar left="PTT 눌러서 발언 요청" right="LED ○ 소등 · TTS 재생 중" />
    </>
  );
}

function RequestingBody() {
  const { state } = useSession();
  const pos = state.participantFloor.queuePosition ?? 0;

  return (
    <>
      <StatusBanner tone="requesting" title="발언 요청 중" subtitle="진행자 승인 대기" />
      <div className="participant-screen__requesting-body">
        <div className="participant-screen__queue-circle">
          <span className="participant-screen__queue-label">순번</span>
          <span className="participant-screen__queue-num">{pos}</span>
        </div>
        <div>
          <p className="participant-screen__waiting-title">Waiting for the host</p>
          <p className="participant-screen__waiting-desc">
            진행자가 승인하면 LED가 초록으로 바뀌고 바로 말할 수 있어요.
          </p>
        </div>
      </div>
      <FooterBar left="PTT 한 번 더 누르면 취소" right={<Button variant="subtle">요청 취소</Button>} />
    </>
  );
}

function SpeakingBody() {
  const { state } = useSession();
  const floor = state.participantFloor;
  const remaining = floor.remainingSec ?? 0;
  // 발언 제한시간은 10초 무입력 기준(멘토링 확정)과 별개로, 최대 발언 길이 예시는 30초로 가정(시안 기준)
  const total = 30;

  return (
    <>
      <StatusBanner
        tone="speaking"
        title="발언 중"
        subtitle="마이크 열림"
        right={`남은 0:${remaining.toString().padStart(2, "0")}`}
        progress={remaining / total}
      />
      <div className="participant-screen__body">
        <div className="participant-screen__section-label">인식 중 · {state.lang === "KO" ? "EN" : state.lang}</div>
        <p className="participant-screen__original participant-screen__original--live">
          {floor.recognizedText}
          <span className="participant-screen__cursor" />
        </p>
        <div className="participant-screen__section-label">번역 미리보기 · {state.lang}</div>
        <p className="participant-screen__translated-preview">{floor.translationPreview}</p>
      </div>
      <FooterBar left="LED ● 초록 점등" right={<Button variant="subtle">발언 종료</Button>} />
    </>
  );
}
