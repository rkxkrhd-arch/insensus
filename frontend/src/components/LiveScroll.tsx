import { useLayoutEffect, useRef, type ReactNode } from "react";
import "./LiveScroll.css";

// 받아 적은 글·번역문처럼 길어지는 글을 담는 상자. 새 글은 아래에 붙으므로 늘 맨 아래(최신)를 따라간다.
// 화면이 터치가 안 되고 다이얼은 버튼 사이만 옮기므로(S15P31E111-247) 끌어서 앞부분을 보는 길은 없앴다 —
// 위로 넘친 앞 글은 흐림 띠 아래로 가려진다 (옛 DragScroll)
export function LiveScroll({ className = "", follow, children }: { className?: string; follow: unknown; children: ReactNode }) {
  const ref = useRef<HTMLDivElement>(null);

  // 글이 바뀔 때(follow) 맨 아래로 붙인다
  useLayoutEffect(() => {
    const el = ref.current;
    if (!el) return;
    el.scrollTop = el.scrollHeight;
    markAbove(el);
  }, [follow]);

  return (
    <div ref={ref} className={`live-scroll ${className}`}>
      <div className="live-scroll__fade" />
      {children}
    </div>
  );
}

// 위로 가려진 글이 있으면 위쪽 가장자리를 흐리게 한다 (CSS data-above) — 잘린 첫 줄이 「더 있다」로 읽히게
function markAbove(el: HTMLDivElement) {
  el.dataset.above = el.scrollTop > 2 ? "true" : "false";
}
