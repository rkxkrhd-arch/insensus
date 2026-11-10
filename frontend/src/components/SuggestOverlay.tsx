import { useState, type ReactNode } from "react";
import { useSession, type Suggestion } from "../state/sessionStore";
import { useT } from "../i18n/useT";
import "./SuggestOverlay.css";

// 오인식 의심 단어(밑줄)가 있는 자기 발화를 고르는 덮개. 어느 화면이든 그 위에 뜬다 (App.tsx) —
// 마지막 문장은 마이크를 닫은 뒤 오는 일이 흔해서, 발언 화면을 떠난 뒤(대기·대기열)에도 골라야 한다.
// 머리줄 아래에 둔다: 하단 바의 「발언 종료」를 가리지 않게.
// 백엔드가 상대에게 보내기를 보류하는 동안만 뜨고, suggest.done 이 오면 닫힌다 (sessionStore suggestions)
export function SuggestOverlay() {
  const { state } = useSession();
  const first = state.suggestions[0];
  // 문장 교정을 껐으면 띄우지 않는다 — 그 문장은 sessionStore 가 바로 「그대로」 보낸다 (S15P31E111-209)
  if (!first || !state.suggestEnabled) return null;
  // 문장이 바뀌면 고르던 밑줄(active)을 처음으로 돌린다
  return <SuggestCard key={first.localId} suggestion={first} />;
}

function SuggestCard({ suggestion }: { suggestion: Suggestion }) {
  const { suggestTouch, suggestPick, suggestKeep } = useSession();
  const t = useT();
  const { localId, original, chosen } = suggestion;
  const suspects = [...suggestion.suspects].sort((a, b) => a.start - b.start);
  const [active, setActive] = useState(0);
  const current = suspects[active];
  const decided = chosen !== null;

  // 원문을 밑줄 자리와 그 사이 글로 나눈다. 고른 자리는 고른 말로 바꿔 보인다
  const parts: ReactNode[] = [];
  let at = 0;
  suspects.forEach((s, i) => {
    if (s.start > at) parts.push(<span key={`t${at}`}>{original.slice(at, s.start)}</span>);
    const picked = chosen !== null && chosen !== "keep" && chosen.start === s.start ? chosen.term : null;
    parts.push(
      <button
        key={`s${s.start}`}
        type="button"
        className={`suggest-overlay__heard ${i === active && !decided ? "suggest-overlay__heard--active" : ""} ${picked ? "suggest-overlay__heard--picked" : ""}`}
        disabled={decided}
        onClick={() => setActive(i)}
      >
        {picked ?? original.slice(s.start, s.end)}
      </button>,
    );
    at = s.end;
  });
  if (at < original.length) parts.push(<span key={`t${at}`}>{original.slice(at)}</span>);

  return (
    // 처음 만질 때 suggest.touch 를 한 번 보낸다 — 사람이 고르는 중이니 보류 3초를 다시 재게 (sessionStore)
    <div className="suggest-overlay" onPointerDown={() => suggestTouch(localId)}>
      <div className="suggest-overlay__title">{decided ? t.suggestSending : t.suggestTitle}</div>
      <p className="suggest-overlay__text">{parts}</p>
      <div className="suggest-overlay__cands">
        <span className="suggest-overlay__for">{t.suggestFor(current.heard)}</span>
        {current.cands.map((term) => (
          <button
            key={term}
            type="button"
            className="suggest-overlay__cand"
            disabled={decided}
            onClick={() => suggestPick(localId, { start: current.start, end: current.end, term })}
          >
            {term}
          </button>
        ))}
        <button type="button" className="suggest-overlay__cand suggest-overlay__cand--keep" disabled={decided} onClick={() => suggestKeep(localId)}>
          {t.suggestKeep}
        </button>
      </div>
    </div>
  );
}
