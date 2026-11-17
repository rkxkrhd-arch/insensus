import { useEffect, useState } from "react";
import { useSession } from "./sessionStore";

// 세션 경과 초. 세션이 없으면 null. 1초마다 다시 그린다 (S15P31E111-244)
//   진행자  백엔드 sessionElapsedSec(세션 시작 기준) + 받은 뒤 흐른 시간. 그 값은 발언권 상태가 바뀔 때만 와서
//           그대로 쓰면 멈춰 보였다 (backend/device/screen_ws.py _tick_if_speaking). 새 값이 오면 그 값부터 다시 센다
//   참여자  경과 초가 안 온다 — 세션 started 를 처음 받은 때부터 센다. 세션 도중에 화면을 새로 열면 0 부터다
export function useSessionElapsed(): number | null {
  const { state } = useSession();
  const base =
    state.role === "moderator"
      ? state.moderatorFloor.session === "running"
        ? { sec: state.moderatorFloor.sessionElapsedSec ?? 0, at: state.moderatorFloorAt }
        : null
      : state.session?.state === "started" && state.sessionStartedAt !== null
        ? { sec: 0, at: state.sessionStartedAt }
        : null;
  const running = base !== null;
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    if (!running) return;
    const id = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(id);
  }, [running]);
  return base ? base.sec + Math.max(0, Math.floor((now - base.at) / 1000)) : null;
}

export function formatElapsed(totalSec: number) {
  const m = Math.floor(totalSec / 60);
  const s = totalSec % 60;
  return `${m}:${s.toString().padStart(2, "0")}`;
}
