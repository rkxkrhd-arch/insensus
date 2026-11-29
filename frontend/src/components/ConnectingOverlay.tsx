import { useEffect, useState } from "react";
import { useSession } from "../state/sessionStore";
import { strings } from "../i18n/strings";
import "./ConnectingOverlay.css";

// 이 단말 백엔드와의 WebSocket 연결 자체가 끊겼을 때(로컬 백엔드가 안 떠 있거나 재시작 중).
// connection.status(진행자 단말과의 연결, OutOfRangeScreen)와는 다른 자리다 — 계약 §3
// "끊긴 지 1초 뒤부터 '연결 중…' 덮개. 마지막 화면은 흐리게 남긴다".
export function ConnectingOverlay() {
  const { state } = useSession();
  const [show, setShow] = useState(false);

  useEffect(() => {
    if (state.wsConnected) {
      setShow(false);
      return;
    }
    const timer = setTimeout(() => setShow(true), 1000);
    return () => clearTimeout(timer);
  }, [state.wsConnected]);

  if (!show) return null;
  const t = strings[state.lang];
  return (
    <div className="connecting-overlay">
      <div className="connecting-overlay__text">{t.connecting}</div>
      {state.reconnectAttempts > 0 && (
        <div className="connecting-overlay__attempts">{t.reconnecting(state.reconnectAttempts)}</div>
      )}
    </div>
  );
}
