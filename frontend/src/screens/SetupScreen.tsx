import { useEffect, useRef, useState } from "react";
import { useSession } from "../state/sessionStore";
import { useT } from "../i18n/useT";
import { Button } from "../components/Button";
import { requestQuit } from "../net/quitApp";
import type { DialInput } from "../types/protocol";
import "./SetupScreen.css";

// 종료 덮개 단계. 확인 → 보내는 중 → (끄지 못했으면) 안내. 끄는 데 성공하면 백엔드가 내려가 연결 중 덮개가 이어 받는다
type QuitStep = "confirm" | "quitting" | "unsupported" | "failed";
const QUIT_GIVEUP_MS = 10000;

// 목록형 레이아웃이다. focusedIndex 가 "다이얼 커서"가 지금 가리키는 자리다.
// 문장 교정(2)·목소리(3)는 한 줄에 반씩 놓는다 — 다섯 줄을 다 쌓으면 Join 줄이 화면 밖으로 밀린다 (S15P31E111-209)
// 다이얼은 한 축이다 (S15P31E111-222). 돌리면 커서가 위에서 아래 순서(0 → 5)로 움직이고, 누르면 그 자리를 실행한다.
// 값 줄(0~3)은 누르면 편집 모드 — 돌려서 값을 바꾸고 다시 눌러서 확정한다. 편집 중에는 커서가 안 움직인다
type RowIndex = 0 | 1 | 2 | 3 | 4 | 5;
const JOIN: RowIndex = 4;
const QUIT: RowIndex = 5;
const LAST: RowIndex = QUIT;

export function SetupScreen() {
  const { state, setRole, setLang, setSuggestEnabled, setTtsVoice, join, dismissJoinStatus, subscribeDial } = useSession();
  const t = useT();
  const [focusedIndex, setFocusedIndex] = useState<RowIndex>(0);
  const [editing, setEditing] = useState(false);
  // 참여자는 진행자 단말이 감지돼야 들어간다 (join()이 한 번 더 막는다). 진행자는 기다릴 것이 없다
  const isModerator = state.role === "moderator";
  const canJoin = isModerator || state.hostDetected;
  const [quitStep, setQuitStep] = useState<QuitStep | null>(null);
  // 종료 확인창에서 다이얼이 가리키는 버튼. 처음엔 취소다 — 잘못 두 번 눌러 꺼지지 않게
  const [quitChoice, setQuitChoice] = useState<"cancel" | "quit">("cancel");

  const confirmQuit = async () => {
    setQuitStep("quitting");
    const result = await requestQuit();
    setQuitStep(result === "ok" ? "quitting" : result);
  };

  // 「종료하는 중…」에는 닫기가 없다. 백엔드는 살아 있는데 답만 못 받은 회차(quitApp.ts catch)에 덮개에 갇히지 않게,
  // 이만큼 지나도 화면이 그대로면 「종료하지 못했습니다 + 닫기」로 바꾼다 (!132 리뷰)
  useEffect(() => {
    if (quitStep !== "quitting") return;
    const timer = setTimeout(() => setQuitStep("failed"), QUIT_GIVEUP_MS);
    return () => clearTimeout(timer);
  }, [quitStep]);

  const openQuit = () => {
    setQuitChoice("cancel");
    setQuitStep("confirm");
  };

  // 터치로 다른 자리를 잡으면 편집은 끝난다
  const focus = (index: RowIndex) => {
    setFocusedIndex(index);
    setEditing(false);
  };

  // 값 줄의 값을 하나 넘긴다. 넷 다 둘 중 하나라 방향과 상관없이 바꾼다
  const cycle = (index: RowIndex) => {
    if (index === 0) setRole(state.role === "moderator" ? "participant" : "moderator");
    else if (index === 1) setLang(state.lang === "ko" ? "en" : "ko");
    else if (index === 2) setSuggestEnabled(!state.suggestEnabled);
    else if (index === 3) setTtsVoice(state.ttsVoice === "female" ? "male" : "female");
  };

  // Join 저장 덮개 (S15P31E111-227). 역할 바꾸는 중에는 기다릴 뿐이고, 실패면 닫기 하나다
  const joinStatus = state.joinStatus;
  const joinFailed = joinStatus === "saveFailed" || joinStatus === "roleFailed";

  const onDial = (input: DialInput) => {
    if (joinStatus === "restarting" || joinStatus === "saving") return;
    if (joinFailed) {
      if (input.type === "input.select") dismissJoinStatus();
      return;
    }
    if (quitStep === "confirm") {
      if (input.type === "input.dial") setQuitChoice(input.payload.step > 0 ? "quit" : "cancel");
      else if (quitChoice === "quit") void confirmQuit();
      else setQuitStep(null);
      return;
    }
    if (quitStep === "unsupported" || quitStep === "failed") {
      if (input.type === "input.select") setQuitStep(null); // 닫기 하나뿐이다
      return;
    }
    if (quitStep === "quitting") return;

    if (input.type === "input.dial") {
      if (editing) cycle(focusedIndex);
      else setFocusedIndex((i) => Math.min(LAST, Math.max(0, i + input.payload.step)) as RowIndex);
      return;
    }
    if (focusedIndex === JOIN) join();
    else if (focusedIndex === QUIT) openQuit();
    else setEditing((e) => !e);
  };

  // 다이얼 입력은 이 화면이 떠 있는 동안만 받는다. 처리기는 매번 새 상태를 보도록 ref 로 건넨다
  const onDialRef = useRef(onDial);
  useEffect(() => {
    onDialRef.current = onDial;
  });
  useEffect(() => subscribeDial((input) => onDialRef.current(input)), [subscribeDial]);

  const rowProps = (index: RowIndex) => ({
    focused: focusedIndex === index,
    editing: editing && focusedIndex === index,
    onFocus: () => focus(index),
    onCycle: () => {
      focus(index);
      cycle(index);
    },
  });

  return (
    <div className="setup-screen">
      <header className="setup-screen__header">
        <span className="setup-screen__title">{t.setupTitle}</span>
        <span className="setup-screen__device">{t.deviceStatus(state.deviceNo || "—")}</span>
      </header>

      <ul className="setup-screen__list">
        <SetupRow {...rowProps(0)} label="역할 · ROLE" value={state.role === "moderator" ? "진행자" : "참여자"} />
        <SetupRow {...rowProps(1)} label="언어 · LANGUAGE" value={state.lang === "ko" ? "한국어" : "English"} />
        {/* 교정은 화면에만 남고, 목소리는 백엔드에 저장돼 바로 바뀐다 (sessionStore suggestEnabled · ttsVoice) */}
        <li className="setup-screen__pair">
          <SetupRow {...rowProps(2)} compact label={t.setupSuggest} value={state.suggestEnabled ? t.setupOn : t.setupOff} />
          <SetupRow {...rowProps(3)} compact label={t.setupVoice} value={state.ttsVoice === "female" ? t.setupFemale : t.setupMale} />
        </li>
        <li
          className={`setup-screen__row setup-screen__row--action ${focusedIndex === JOIN ? "setup-screen__row--focused" : ""} ${canJoin ? "" : "setup-screen__row--disabled"}`}
          aria-disabled={!canJoin}
          onClick={() => {
            focus(JOIN);
            join();
          }}
        >
          <span className="setup-screen__row-label">{t.join}</span>
          <span className="setup-screen__row-arrow">↵</span>
        </li>
      </ul>

      <footer className="setup-screen__footer">
        <Button
          variant="subtle"
          className={`setup-screen__quit ${focusedIndex === QUIT ? "setup-screen__quit--focused" : ""}`}
          onClick={() => {
            focus(QUIT);
            openQuit();
          }}
        >
          {t.quit}
        </Button>
        {/* 진행자 단말 감지는 참여자에게만 보인다. 진행자 단말 이름은 아직 화면에 안 와서 이름 없이 둔다 */}
        {!isModerator && (
          <div className="setup-screen__footer-text">{state.hostDetected ? t.hostDetected : t.hostSearching}</div>
        )}
        <div className="setup-screen__dial-hint">{editing ? t.dialHintEditing : t.dialHint}</div>
      </footer>

      {quitStep && (
        <div className="setup-screen__quit-overlay">
          <div className="setup-screen__quit-text">
            {quitStep === "confirm" ? t.quitConfirm : quitStep === "quitting" ? t.quitting : quitStep === "unsupported" ? t.quitUnsupported : t.quitFailed}
          </div>
          {quitStep === "confirm" && (
            <div className="setup-screen__quit-actions">
              <Button
                variant="outline"
                className={quitChoice === "cancel" ? "setup-screen__quit-choice--focused" : ""}
                onClick={() => setQuitStep(null)}
              >
                {t.quitCancel}
              </Button>
              <Button
                variant="primary"
                className={`setup-screen__quit-confirm ${quitChoice === "quit" ? "setup-screen__quit-choice--focused" : ""}`}
                onClick={confirmQuit}
              >
                {t.quit}
              </Button>
            </div>
          )}
          {(quitStep === "unsupported" || quitStep === "failed") && (
            <div className="setup-screen__quit-actions">
              <Button variant="outline" className="setup-screen__quit-choice--focused" onClick={() => setQuitStep(null)}>
                {t.quitClose}
              </Button>
            </div>
          )}
        </div>
      )}

      {/* 종료 덮개와 같은 모양을 쓴다. 저장 답은 금방 오므로 saving 에는 덮개를 안 띄운다 */}
      {(joinStatus === "restarting" || joinFailed) && (
        <div className="setup-screen__quit-overlay">
          <div className="setup-screen__quit-text">
            {joinStatus === "restarting" ? t.joinSwitching : joinStatus === "saveFailed" ? t.joinSaveFailed : t.joinRoleFailed}
          </div>
          {joinFailed && (
            <div className="setup-screen__quit-actions">
              <Button variant="outline" className="setup-screen__quit-choice--focused" onClick={dismissJoinStatus}>
                {t.quitClose}
              </Button>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

function SetupRow({
  compact = false,
  focused,
  editing,
  label,
  value,
  onFocus,
  onCycle,
}: {
  compact?: boolean; // 반 줄짜리 — 바깥 줄(setup-screen__pair) 안에 둘이 들어가므로 li 가 아니다
  focused: boolean;
  editing: boolean; // 다이얼로 값을 바꾸는 중 (S15P31E111-222)
  label: string;
  value: string;
  onFocus: () => void;
  onCycle: () => void;
}) {
  const Tag = compact ? "div" : "li";
  return (
    <Tag
      className={`setup-screen__row ${compact ? "setup-screen__row--compact" : ""} ${focused ? "setup-screen__row--focused" : ""} ${editing ? "setup-screen__row--editing" : ""}`}
      onClick={onFocus}
    >
      <span className="setup-screen__row-label">{label}</span>
      <span className="setup-screen__row-value">
        <button
          type="button"
          className="setup-screen__chevron"
          onClick={(e) => {
            e.stopPropagation();
            onCycle();
          }}
        >
          ◀
        </button>
        {value}
        <button
          type="button"
          className="setup-screen__chevron"
          onClick={(e) => {
            e.stopPropagation();
            onCycle();
          }}
        >
          ▶
        </button>
      </span>
    </Tag>
  );
}
