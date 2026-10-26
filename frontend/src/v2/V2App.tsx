import { useEffect, useRef, useState } from "react";
import { SessionProvider, useSession } from "../state/sessionStore";
import { KioskFrame } from "../components/KioskFrame";
import { DevPanel } from "../components/DevPanel";
import { SetupScreen } from "./screens/SetupScreen";
import { ListeningScreen } from "./screens/ListeningScreen";
import { RequestingScreen } from "./screens/RequestingScreen";
import { SpeakingScreen } from "./screens/SpeakingScreen";
import { HostScreen } from "./screens/HostScreen";
import { OutOfRangeScreen } from "./screens/OutOfRangeScreen";
import { ReconnectedScreen } from "./screens/ReconnectedScreen";

function Screen() {
  const { state } = useSession();
  const [justReconnected, setJustReconnected] = useState(false);
  const prevConnection = useRef(state.connection);

  useEffect(() => {
    if (prevConnection.current === "reconnecting" && state.connection === "ok") {
      setJustReconnected(true);
      const timer = setTimeout(() => setJustReconnected(false), 1000);
      prevConnection.current = state.connection;
      return () => clearTimeout(timer);
    }
    prevConnection.current = state.connection;
  }, [state.connection]);

  if (state.phase === "setup") return <SetupScreen />;

  // 진행자는 SoftAP/브로커 호스트라 범위 이탈·재진입 개념이 없다 — 역할 분기를 연결 상태 체크보다 먼저 둔다.
  if (state.role === "host") return <HostScreen />;

  if (state.connection === "reconnecting") return <OutOfRangeScreen />;
  if (justReconnected) return <ReconnectedScreen />;

  switch (state.participantFloor.status) {
    case "requesting":
      return <RequestingScreen />;
    case "speaking":
      return <SpeakingScreen />;
    default:
      return <ListeningScreen />;
  }
}

export default function V2App() {
  return (
    <SessionProvider>
      <KioskFrame>
        <Screen />
      </KioskFrame>
      {import.meta.env.DEV && <DevPanel />}
    </SessionProvider>
  );
}
