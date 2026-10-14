import { StatusHeader } from "../components/StatusHeader";
import { StatusBanner } from "../components/StatusBanner";
import { FooterBar } from "../components/FooterBar";
import { Button } from "../components/Button";
import { useSession } from "../state/sessionStore";
import { useT } from "../i18n/useT";
import { OutOfRangeScreen } from "./OutOfRangeScreen";
import "./ParticipantScreen.css";

function otherLang(lang: "KO" | "EN") {
  return lang === "KO" ? "EN" : "KO";
}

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
  const t = useT();
  const incoming = state.incoming;

  return (
    <>
      <StatusBanner
        tone="idle"
        title={t.receiving}
        subtitle={incoming ? t.speakerLine(incoming.fromRole, incoming.lang) : undefined}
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
          <p className="participant-screen__placeholder">{t.waitingPlaceholder}</p>
        )}
      </div>
      <FooterBar left={t.pttRequest} right={t.ledIdleTts} />
    </>
  );
}

function RequestingBody() {
  const { state } = useSession();
  const t = useT();
  const pos = state.participantFloor.queuePosition ?? 0;

  return (
    <>
      <StatusBanner tone="requesting" title={t.requesting} subtitle={t.waitingApproval} />
      <div className="participant-screen__requesting-body">
        <div className="participant-screen__queue-circle">
          <span className="participant-screen__queue-label">{t.queuePosition}</span>
          <span className="participant-screen__queue-num">{pos}</span>
        </div>
        <div>
          <p className="participant-screen__waiting-title">{t.waitingForHost}</p>
          <p className="participant-screen__waiting-desc">{t.waitingDesc}</p>
        </div>
      </div>
      <FooterBar left={t.pttCancel} right={<Button variant="subtle">{t.cancelRequest}</Button>} />
    </>
  );
}

function SpeakingBody() {
  const { state } = useSession();
  const t = useT();
  const floor = state.participantFloor;
  const remaining = floor.remainingSec ?? 0;
  // 발언 제한시간은 10초 무입력 기준(멘토링 확정)과 별개로, 최대 발언 길이 예시는 30초로 가정(시안 기준)
  const total = 30;

  return (
    <>
      <StatusBanner
        tone="speaking"
        title={t.speaking}
        subtitle={t.micOpen}
        right={t.remaining(remaining)}
        progress={remaining / total}
      />
      <div className="participant-screen__body">
        {/* 인식 중: 본인이 말한 언어(state.lang) 그대로. 번역 미리보기: 다른 참여자들이 들을 상대 언어 */}
        <div className="participant-screen__section-label">{t.recognizing(state.lang)}</div>
        <p className="participant-screen__original participant-screen__original--live">
          {floor.recognizedText}
          <span className="participant-screen__cursor" />
        </p>
        <div className="participant-screen__section-label">{t.translationPreview(otherLang(state.lang))}</div>
        <p className="participant-screen__translated-preview">{floor.translationPreview}</p>
      </div>
      <FooterBar left={t.ledSpeaking} right={<Button variant="subtle">{t.endSpeaking}</Button>} />
    </>
  );
}
