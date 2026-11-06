import { useEffect, useRef, useState } from "react";
import { effectiveParticipantStatus, SessionProvider, useSession } from "../state/sessionStore";
import { KioskFrame } from "../components/KioskFrame";
import { ConnectingOverlay } from "../components/ConnectingOverlay";
import { RejectionBanner } from "../components/RejectionBanner";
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
    if (prevConnection.current === "lost" && state.connection === "ok") {
      setJustReconnected(true);
      const timer = setTimeout(() => setJustReconnected(false), 1000);
      prevConnection.current = state.connection;
      return () => clearTimeout(timer);
    }
    prevConnection.current = state.connection;
  }, [state.connection]);

  if (state.phase === "setup") return <SetupScreen />;

  // 진행자는 SoftAP/브로커 호스트라 범위 이탈·재진입 개념이 없다 — 역할 분기를 연결 상태 체크보다 먼저 둔다.
  if (state.role === "moderator") {
    const speaker = state.moderatorFloor.currentSpeaker;
    if (speaker) return speaker.role === "moderator" ? <SpeakingScreen /> : <ListeningScreen />;
    return <HostScreen />;
  }

  if (state.connection === "lost") return <OutOfRangeScreen />;
  if (justReconnected) return <ReconnectedScreen />;

  const status = effectiveParticipantStatus(state);
  // 누군가 말하는 동안은 대기열에 있어도(요청 중) 수신 화면으로 가린다 — 말하기가 끝나면
  // currentSpeaker가 다시 null이 되므로 자연히 원래 status로 되돌아간다
  const speaker = state.participantFloor.currentSpeaker;
  switch (speaker && status !== "speaking" ? "idle" : status) {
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
        <RejectionBanner />
        <ConnectingOverlay />
      </KioskFrame>
    </SessionProvider>
  );
}
