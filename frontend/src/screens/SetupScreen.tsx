import { useEffect, useState } from "react";
import { useSession } from "../state/sessionStore";
import { useT } from "../i18n/useT";
import { Button } from "../components/Button";
import { requestQuit } from "../net/quitApp";
import "./SetupScreen.css";

// 종료 덮개 단계. 확인 → 보내는 중 → (끄지 못했으면) 안내. 끄는 데 성공하면 백엔드가 내려가 연결 중 덮개가 이어 받는다
type QuitStep = "confirm" | "quitting" | "unsupported" | "failed";
const QUIT_GIVEUP_MS = 10000;

// 다이얼 엔코더 입력(상하: 행 이동, 좌우: 값 변경, 누름: 확정) 대응을 위해
// 목록형 레이아웃으로 구성. focusedIndex가 "다이얼 커서"가 현재 가리키는 행이다.
// 문장 교정(2)·목소리(3)는 한 줄에 반씩 놓는다 — 다섯 줄을 다 쌓으면 Join 줄이 화면 밖으로 밀린다 (S15P31E111-209)
type RowIndex = 0 | 1 | 2 | 3 | 4;

export function SetupScreen() {
  const { state, setRole, setLang, setSuggestEnabled, setTtsVoice, join } = useSession();
  const t = useT();
  const [focusedIndex, setFocusedIndex] = useState<RowIndex>(0);
  // 참여자는 진행자 단말이 감지돼야 들어간다 (join()이 한 번 더 막는다). 진행자는 기다릴 것이 없다
  const isModerator = state.role === "moderator";
  const canJoin = isModerator || state.hostDetected;
  const [quitStep, setQuitStep] = useState<QuitStep | null>(null);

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

  return (
    <div className="setup-screen">
      <header className="setup-screen__header">
        <span className="setup-screen__title">{t.setupTitle}</span>
        <span className="setup-screen__device">{t.deviceStatus(state.deviceNo || "—")}</span>
      </header>

      <ul className="setup-screen__list">
        <SetupRow
          focused={focusedIndex === 0}
          label="역할 · ROLE"
          value={state.role === "moderator" ? "진행자" : "참여자"}
          onFocus={() => setFocusedIndex(0)}
          onCycle={() => {
            setFocusedIndex(0);
            setRole(state.role === "moderator" ? "participant" : "moderator");
          }}
        />
        <SetupRow
          focused={focusedIndex === 1}
          label="언어 · LANGUAGE"
          value={state.lang === "ko" ? "한국어" : "English"}
          onFocus={() => setFocusedIndex(1)}
          onCycle={() => {
            setFocusedIndex(1);
            setLang(state.lang === "ko" ? "en" : "ko");
          }}
        />
        {/* 교정은 화면에만 남고, 목소리는 백엔드에 저장돼 바로 바뀐다 (sessionStore suggestEnabled · ttsVoice) */}
        <li className="setup-screen__pair">
          <SetupRow
            compact
            focused={focusedIndex === 2}
            label={t.setupSuggest}
            value={state.suggestEnabled ? t.setupOn : t.setupOff}
            onFocus={() => setFocusedIndex(2)}
            onCycle={() => {
              setFocusedIndex(2);
              setSuggestEnabled(!state.suggestEnabled);
            }}
          />
          <SetupRow
            compact
            focused={focusedIndex === 3}
            label={t.setupVoice}
            value={state.ttsVoice === "female" ? t.setupFemale : t.setupMale}
            onFocus={() => setFocusedIndex(3)}
            onCycle={() => {
              setFocusedIndex(3);
              setTtsVoice(state.ttsVoice === "female" ? "male" : "female");
            }}
          />
        </li>
        <li
          className={`setup-screen__row setup-screen__row--action ${focusedIndex === 4 ? "setup-screen__row--focused" : ""} ${canJoin ? "" : "setup-screen__row--disabled"}`}
          aria-disabled={!canJoin}
          onClick={() => {
            setFocusedIndex(4);
            join();
          }}
        >
          <span className="setup-screen__row-label">{t.join}</span>
          <span className="setup-screen__row-arrow">↵</span>
        </li>
      </ul>

      <footer className="setup-screen__footer">
        <Button variant="subtle" className="setup-screen__quit" onClick={() => setQuitStep("confirm")}>
          {t.quit}
        </Button>
        {/* 진행자 단말 감지는 참여자에게만 보인다. 진행자 단말 이름은 아직 화면에 안 와서 이름 없이 둔다 */}
        {!isModerator && (
          <div className="setup-screen__footer-text">{state.hostDetected ? t.hostDetected : t.hostSearching}</div>
        )}
        <div className="setup-screen__dial-hint">▲▼ 이동 · ◀▶ 변경 · 눌러서 확정</div>
      </footer>

      {quitStep && (
        <div className="setup-screen__quit-overlay">
          <div className="setup-screen__quit-text">
            {quitStep === "confirm" ? t.quitConfirm : quitStep === "quitting" ? t.quitting : quitStep === "unsupported" ? t.quitUnsupported : t.quitFailed}
          </div>
          {quitStep === "confirm" && (
            <div className="setup-screen__quit-actions">
              <Button variant="outline" onClick={() => setQuitStep(null)}>
                {t.quitCancel}
              </Button>
              <Button variant="primary" className="setup-screen__quit-confirm" onClick={confirmQuit}>
                {t.quit}
              </Button>
            </div>
          )}
          {(quitStep === "unsupported" || quitStep === "failed") && (
            <div className="setup-screen__quit-actions">
              <Button variant="outline" onClick={() => setQuitStep(null)}>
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
  label,
  value,
  onFocus,
  onCycle,
}: {
  compact?: boolean; // 반 줄짜리 — 바깥 줄(setup-screen__pair) 안에 둘이 들어가므로 li 가 아니다
  focused: boolean;
  label: string;
  value: string;
  onFocus: () => void;
  onCycle: () => void;
}) {
  const Tag = compact ? "div" : "li";
  return (
    <Tag
      className={`setup-screen__row ${compact ? "setup-screen__row--compact" : ""} ${focused ? "setup-screen__row--focused" : ""}`}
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
