import { useState } from "react";
import { SessionProvider, useSession } from "./state/sessionStore";
import { KioskFrame } from "./components/KioskFrame";
import { ConnectingOverlay } from "./components/ConnectingOverlay";
import { RejectionBanner } from "./components/RejectionBanner";
import { SetupScreen } from "./screens/SetupScreen";
import { ParticipantScreen, ReceivingScreen, TalkingScreen } from "./screens/ParticipantScreen";
import { HostScreen } from "./screens/HostScreen";

function Screen() {
  const { state } = useSession();
  // 수신 중에 대기열 화면을 열어 둔 발언의 turn. 새 발언자가 잡으면 turn이 오르므로(floor.py)
  // 발언자가 바뀌는 순간 저절로 수신 화면으로 돌아간다
  const [queueViewTurn, setQueueViewTurn] = useState<number | null>(null);

  if (state.phase === "setup") return <SetupScreen />;
  if (state.role !== "moderator") return <ParticipantScreen />;

  const { currentSpeaker: speaker, turn } = state.moderatorFloor;
  if (speaker && speaker.role !== "moderator") {
    if (queueViewTurn === turn) return <HostScreen onRejoin={() => setQueueViewTurn(null)} />;
    return <ReceivingScreen onOpenQueue={() => setQueueViewTurn(turn)} />;
  }
  if (speaker) return <TalkingScreen />; // 진행자 본인이 말하는 중
  return <HostScreen />;
}

export default function App() {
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
