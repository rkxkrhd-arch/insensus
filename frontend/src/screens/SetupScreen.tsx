import { useState } from "react";
import { useSession } from "../state/sessionStore";
import { useT } from "../i18n/useT";
import "./SetupScreen.css";

// 다이얼 엔코더 입력(상하: 행 이동, 좌우: 값 변경, 누름: 확정) 대응을 위해
// 목록형 레이아웃으로 구성. focusedIndex가 "다이얼 커서"가 현재 가리키는 행이다.
type RowIndex = 0 | 1 | 2;

export function SetupScreen() {
  const { state, setRole, setLang, join } = useSession();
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
        <li
          className={`setup-screen__row setup-screen__row--action ${focusedIndex === 2 ? "setup-screen__row--focused" : ""} ${canJoin ? "" : "setup-screen__row--disabled"}`}
          aria-disabled={!canJoin}
          onClick={() => {
            setFocusedIndex(2);
            join();
          }}
        >
          <span className="setup-screen__row-label">{t.join}</span>
          <span className="setup-screen__row-arrow">↵</span>
        </li>
      </ul>

      <footer className="setup-screen__footer">
        <div className="setup-screen__footer-text">
          {!isModerator && <div>{state.hostDetected ? t.hostDetected : t.hostSearching}</div>}
          <div className="setup-screen__footer-sub">{t.softApWaiting}</div>
        </div>
        <div className="setup-screen__dial-hint">▲▼ 이동 · ◀▶ 변경 · 눌러서 확정</div>
      </footer>
    </div>
  );
}

function SetupRow({
  focused,
  label,
  value,
  onFocus,
  onCycle,
}: {
  focused: boolean;
  label: string;
  value: string;
  onFocus: () => void;
  onCycle: () => void;
}) {
  return (
    <li
      className={`setup-screen__row ${focused ? "setup-screen__row--focused" : ""}`}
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
    </li>
  );
}
