import { useState } from "react";
import { useSession } from "../state/sessionStore";
import { useT } from "../i18n/useT";
import "./SetupScreen.css";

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
        {/* 진행자 단말 감지는 참여자에게만 보인다. 진행자 단말 이름은 아직 화면에 안 와서 이름 없이 둔다 */}
        {!isModerator && (
          <div className="setup-screen__footer-text">{state.hostDetected ? t.hostDetected : t.hostSearching}</div>
        )}
        <div className="setup-screen__dial-hint">▲▼ 이동 · ◀▶ 변경 · 눌러서 확정</div>
      </footer>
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
