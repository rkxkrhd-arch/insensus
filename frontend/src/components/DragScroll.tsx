import { useLayoutEffect, useRef, type ReactNode } from "react";
import "./DragScroll.css";

// 받아 적은 글·번역문처럼 길어지는 글을 담는 상자. 넘치면 잘라 내지 않고 드래그로 스크롤한다.
// 새 글은 아래에 붙으므로 맨 아래(최신)를 따라가고, 위로 끌어 올리면 앞부분을 본다 — 다시 맨 아래까지
// 내리면 따라가기가 돌아온다.
// ⚠️ 터치·마우스를 pointer 이벤트로 직접 처리한다. 단말 브라우저가 터치를 마우스로 넘기면 기본 스크롤이
//    안 되기 때문이다 (그래서 CSS touch-action: none 으로 기본 동작을 끈다)
export function DragScroll({ className = "", follow, children }: { className?: string; follow: unknown; children: ReactNode }) {
  const ref = useRef<HTMLDivElement>(null);
  const atBottom = useRef(true);
  const drag = useRef<{ y: number; top: number } | null>(null);

  // 글이 바뀔 때(follow) 사용자가 맨 아래에 있었으면 계속 맨 아래로 붙인다
  useLayoutEffect(() => {
    const el = ref.current;
    if (!el) return;
    if (atBottom.current) el.scrollTop = el.scrollHeight;
    markAbove(el);
  }, [follow]);

  const remember = () => {
    const el = ref.current;
    if (!el) return;
    atBottom.current = el.scrollTop + el.clientHeight >= el.scrollHeight - 4;
    markAbove(el);
  };

  return (
    <div
      ref={ref}
      className={`drag-scroll ${className}`}
      onPointerDown={(e) => {
        drag.current = { y: e.clientY, top: e.currentTarget.scrollTop };
        e.currentTarget.setPointerCapture(e.pointerId);
      }}
      onPointerMove={(e) => {
        if (!drag.current) return;
        // 배포 화면은 늘려서 그린다(KioskFrame) — 손가락이 움직인 만큼 글이 움직이게 그 배율로 나눈다
        const el = e.currentTarget;
        const scaleY = el.getBoundingClientRect().height / el.offsetHeight || 1;
        el.scrollTop = drag.current.top - (e.clientY - drag.current.y) / scaleY;
      }}
      onPointerUp={() => {
        drag.current = null;
      }}
      onPointerCancel={() => {
        drag.current = null;
      }}
      onScroll={remember}
    >
      <div className="drag-scroll__fade" />
      {children}
    </div>
  );
}

// 위로 가려진 글이 있으면 위쪽 가장자리를 흐리게 한다 (CSS data-above) — 잘린 첫 줄이 「더 있다」로 읽히게
function markAbove(el: HTMLDivElement) {
  el.dataset.above = el.scrollTop > 2 ? "true" : "false";
}
