import { SessionProvider, useSession } from "./state/sessionStore";
import { KioskFrame } from "./components/KioskFrame";
import { ConnectingOverlay } from "./components/ConnectingOverlay";
import { RejectionBanner } from "./components/RejectionBanner";
import { SetupScreen } from "./screens/SetupScreen";
import { ParticipantScreen, ReceivingScreen, TalkingScreen } from "./screens/ParticipantScreen";
import { HostScreen } from "./screens/HostScreen";

function Screen() {
  const { state } = useSession();

  if (state.phase === "setup") return <SetupScreen />;
  if (state.role !== "moderator") return <ParticipantScreen />;

  const speaker = state.moderatorFloor.currentSpeaker;
  if (speaker && speaker.role !== "moderator") return <ReceivingScreen />;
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
