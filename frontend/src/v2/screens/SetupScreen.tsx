import { useState } from "react";
import { useSession } from "../../state/sessionStore";
import { useV2T } from "../useV2T";
import "./SetupScreen.css";

// 다이얼 엔코더(상하: 행 이동, 좌우: 값 변경, 누름: 확정) 대응 목록형 레이아웃.
type RowIndex = 0 | 1 | 2;

export function SetupScreen() {
  const { state, setRole, setLang, join } = useSession();
  const t = useV2T();
  const [focusedIndex, setFocusedIndex] = useState<RowIndex>(0);

  return (
    <div className="v2-setup">
      <ul className="v2-setup__list">
        <Row
          focused={focusedIndex === 0}
          label="ROLE"
          value={state.role === "moderator" ? "진행자" : "참여자"}
          onFocus={() => setFocusedIndex(0)}
          onCycle={() => {
            setFocusedIndex(0);
            setRole(state.role === "moderator" ? "participant" : "moderator");
          }}
        />
        <Row
          focused={focusedIndex === 1}
          label="LANGUAGE"
          value={state.lang === "ko" ? "한국어" : "English"}
          onFocus={() => setFocusedIndex(1)}
          onCycle={() => {
            setFocusedIndex(1);
            setLang(state.lang === "ko" ? "en" : "ko");
          }}
        />
        <li
          className={`v2-setup__row v2-setup__row--action ${focusedIndex === 2 ? "v2-setup__row--focused" : ""}`}
          onClick={() => {
            setFocusedIndex(2);
            if (state.hostDetected) join();
          }}
        >
          <span>{t.join}</span>
          <span className="v2-setup__join-meta">{t.hostDetected}</span>
        </li>
      </ul>

      <div className="v2-setup__dial-hint">▲▼ 이동 · ◀▶ 변경 · 눌러서 확정</div>
    </div>
  );
}

function Row({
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
      className={`v2-setup__row ${focused ? "v2-setup__row--focused" : ""}`}
      onClick={onFocus}
    >
      <span className="v2-setup__row-label">{label}</span>
      <span className="v2-setup__row-value">
        <button type="button" className="v2-setup__chevron" onClick={(e) => { e.stopPropagation(); onCycle(); }}>
          ◀
        </button>
        {value}
        <button type="button" className="v2-setup__chevron" onClick={(e) => { e.stopPropagation(); onCycle(); }}>
          ▶
        </button>
      </span>
    </li>
  );
}
