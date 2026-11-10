import { useState, type ReactNode } from "react";
import { useSession, type Suggestion } from "../state/sessionStore";
import { useT } from "../i18n/useT";
import "./SuggestOverlay.css";

// 오인식 의심 단어(밑줄)를 고치는 자리 둘 (팀장 결정 2026-11-10: 자동 덮개 대신 밑줄 + 눌렀을 때 창).
//   SuggestText     받아 적힌 글 안에 밑줄만 친다. 밑줄을 누르면 그 문장·자리로 후보 창을 연다 (ParticipantScreen 인식 중)
//   SuggestOverlay  후보 창. state.suggestOpen 이 있을 때만 그린다. 닫거나 결정되면(suggest.done) 사라진다.
//                   창이 닫혀 있는데 밑줄 문장이 남아 있으면 머리줄 아래 오른쪽에 「밑줄 N건 고치기」 버튼만 둔다 —
//                   마지막 문장은 마이크를 닫은 뒤 오는 일이 흔해서, 발언 화면을 떠난 뒤에도 고칠 길이 있어야 한다.
// 백엔드가 상대에게 보내기를 보류하는 동안(기본 5초)만 고를 수 있다. 안 고르면 원문이 그대로 나간다.
// ⚠️ 설정의 「교정」을 끄면(state.suggestEnabled=false) 이 둘은 아무것도 그리지 않는다 — 밑줄 문장은 sessionStore 가 바로
//    「그대로」로 돌려보내서 보류도 없다. 켜면 밑줄 → 누름 → 창 → 고르기 흐름이 그대로 돈다
export function SuggestOverlay() {
  const { state, openSuggest } = useSession();
  const t = useT();
  if (!state.suggestEnabled) return null;
  const open = state.suggestOpen && state.suggestions.find((s) => s.localId === state.suggestOpen?.localId);
  if (open && state.suggestOpen) return <SuggestCard key={open.localId} suggestion={open} initialActive={state.suggestOpen.active} />;
  const first = state.suggestions[0];
  if (!first) return null;
  return (
    <button type="button" className="suggest-badge" onClick={() => openSuggest(first.localId, 0)}>
      {t.suggestFix(state.suggestions.length)}
    </button>
  );
}

// 받아 적힌 글(text)을 그리되, 아직 안 결정된 밑줄 문장이 들어 있으면 그 문장의 의심 단어에 밑줄을 친다.
// text 는 백엔드가 문장들을 이어 붙인 글이라, 밑줄 문장의 원문을 글 안에서 찾아 자리를 맞춘다.
// 결정된 문장(suggest.done)은 suggestions 에서 빠지므로 그냥 글로 보인다.
// ⚠️ 보류 중인 문장은 늘 글의 **뒤쪽**이라 가장 새 문장부터 뒤에서(lastIndexOf) 찾는다 — 같은 글이 이미 정해진 채
//    앞에 있으면(잘못 들은 말을 다시 말한 경우) 앞에서 찾을 때 밑줄이 앞 문장에 붙는다 (!126 리뷰)
export function SuggestText({ text }: { text: string }) {
  const { state, openSuggest } = useSession();
  if (!state.suggestEnabled) return <>{text}</>;
  const found: { from: number; s: Suggestion }[] = [];
  let end = text.length;
  for (let i = state.suggestions.length - 1; i >= 0; i--) {
    const s = state.suggestions[i];
    const from = text.lastIndexOf(s.original, Math.max(0, end - s.original.length));
    if (from < 0 || from + s.original.length > end) continue;
    found.unshift({ from, s });
    end = from;
  }
  const parts: ReactNode[] = [];
  let at = 0;
  for (const { from, s } of found) {
    if (from > at) parts.push(<span key={`p${at}`}>{text.slice(at, from)}</span>);
    parts.push(<SentenceWithUnderlines key={s.localId} suggestion={s} onPick={(i) => openSuggest(s.localId, i)} />);
    at = from + s.original.length;
  }
  if (at < text.length) parts.push(<span key={`p${at}`}>{text.slice(at)}</span>);
  return <>{parts}</>;
}

// 한 문장을 밑줄 자리와 그 사이 글로 나눠 그린다. 고른 자리는 고른 말로 바꿔 보인다
function SentenceWithUnderlines({ suggestion, onPick }: { suggestion: Suggestion; onPick: (i: number) => void }) {
  const { original, chosen } = suggestion;
  const suspects = [...suggestion.suspects].sort((a, b) => a.start - b.start);
  const parts: ReactNode[] = [];
  let at = 0;
  suspects.forEach((s, i) => {
    if (s.start > at) parts.push(<span key={`t${at}`}>{original.slice(at, s.start)}</span>);
    const picked = chosen !== null && chosen !== "keep" && chosen.start === s.start ? chosen.term : null;
    parts.push(
      <button
        key={`s${s.start}`}
        type="button"
        className={`suggest-text__heard ${picked ? "suggest-text__heard--picked" : ""}`}
        disabled={chosen !== null}
        // 글 상자(DragScroll)가 pointerdown 에서 포인터를 잡아 두면 click 이 이 단추까지 안 온다 —
        // 밑줄 위에서 시작한 누름은 끌기가 아니라 고르기로 본다
        onPointerDown={(e) => e.stopPropagation()}
        onClick={() => onPick(i)}
      >
        {picked ?? original.slice(s.start, s.end)}
      </button>,
    );
    at = s.end;
  });
  if (at < original.length) parts.push(<span key={`t${at}`}>{original.slice(at)}</span>);
  return <>{parts}</>;
}

function SuggestCard({ suggestion, initialActive }: { suggestion: Suggestion; initialActive: number }) {
  const { suggestPick, suggestKeep, closeSuggest } = useSession();
  const t = useT();
  const { localId, original, chosen } = suggestion;
  const suspects = [...suggestion.suspects].sort((a, b) => a.start - b.start);
  const [active, setActive] = useState(Math.min(initialActive, suspects.length - 1));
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
    // 처음 만질 때 suggest.touch 를 한 번 보낸다 — 사람이 고르는 중이니 보류를 다시 재게 (sessionStore)
    // touch 는 창을 여는 쪽(openSuggest: 밑줄·배지)이 이미 보냈다 — 창 안을 눌러도 다시 안 보낸다 (문장당 한 번, device_b.py)
    <div className="suggest-overlay">
      <div className="suggest-overlay__title">
        <span>{decided ? t.suggestSending : t.suggestTitle}</span>
        <button type="button" className="suggest-overlay__close" onClick={closeSuggest}>
          {t.suggestClose}
        </button>
      </div>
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
