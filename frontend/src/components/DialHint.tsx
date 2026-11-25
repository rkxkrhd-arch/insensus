import "./DialHint.css";

export type LedTone = "idle" | "requesting" | "speaking";

// 맨 아래 안내줄 (S15P31E111-247 비터치 시안). 이 화면에서 다이얼과 단말 버튼이 하는 일을 적는다.
// 왼쪽은 다이얼(돌림 화살표), 오른쪽은 단말 버튼(LED 색 점) — LED 색은 그 버튼을 눌렀을 때가 아니라 지금 단말 LED 색이다
export function DialHint({ dial, led, tone }: { dial: string; led?: { tone: LedTone; text: string }; tone?: "edit" | "danger" }) {
  return (
    <div className={`dial-hint ${tone ? `dial-hint--${tone}` : ""}`}>
      <span className="dial-hint__item dial-hint__item--dial">
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" aria-hidden="true">
          <path d="M20 12a8 8 0 1 1-2.3-5.7" />
          <path d="M20 4v4h-4" />
        </svg>
        {dial}
      </span>
      {led && (
        <span className="dial-hint__item">
          <span className={`dial-hint__led dial-hint__led--${led.tone}`} />
          {led.text}
        </span>
      )}
    </div>
  );
}
