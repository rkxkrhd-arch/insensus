import { SessionProvider, useSession } from "../state/sessionStore";
import { KioskFrame } from "../components/KioskFrame";
import { DevPanel } from "../components/DevPanel";
import { SetupScreen } from "./screens/SetupScreen";
import { ListeningScreen } from "./screens/ListeningScreen";
import { RequestingScreen } from "./screens/RequestingScreen";
import { SpeakingScreen } from "./screens/SpeakingScreen";
import { HostScreen } from "./screens/HostScreen";
import { OutOfRangeScreen } from "./screens/OutOfRangeScreen";

function Screen() {
  const { state } = useSession();

  if (state.phase === "setup") return <SetupScreen />;
  if (state.connection === "reconnecting") return <OutOfRangeScreen />;
  if (state.role === "host") return <HostScreen />;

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
