import { SessionProvider, useSession } from "./state/sessionStore";
import { KioskFrame } from "./components/KioskFrame";
import { SetupScreen } from "./screens/SetupScreen";
import { ParticipantScreen } from "./screens/ParticipantScreen";
import { HostScreen } from "./screens/HostScreen";
import { DevPanel } from "./components/DevPanel";

function Screen() {
  const { state } = useSession();

  if (state.phase === "setup") return <SetupScreen />;
  return state.role === "host" ? <HostScreen /> : <ParticipantScreen />;
}

export default function App() {
  return (
    <SessionProvider>
      <KioskFrame>
        <Screen />
      </KioskFrame>
      {import.meta.env.DEV && <DevPanel />}
    </SessionProvider>
  );
}
