import { useState } from "react";
import { SessionProvider, useSession } from "./state/sessionStore";
import { KioskFrame } from "./components/KioskFrame";
import { ConnectingOverlay } from "./components/ConnectingOverlay";
import { RejectionBanner } from "./components/RejectionBanner";
import { SuggestOverlay } from "./components/SuggestOverlay";
import { DialNavigator } from "./components/DialNavigator";
import { EndSessionConfirm } from "./components/EndSessionConfirm";
import { SetupScreen } from "./screens/SetupScreen";
import { ParticipantScreen, ReceivingScreen, TalkingScreen } from "./screens/ParticipantScreen";
import { HostScreen } from "./screens/HostScreen";

function Screen() {
  const { state } = useSession();
  // 진행자 화면 흐름 (S15P31E111-247, 비터치 화면 시안):
  //   수신(발언자 없음) ─「대기열」→ 대기열 ─승인→ 참여자 발언 수신 ─회수·발언 끝→ 대기열
  // 발언자가 없을 때 대기열 대신 수신 화면을 보인다. 입장하면 수신 화면부터다 (S15P31E111-226).
  // 설정 화면으로 돌아가면 다시 켠다 — 다음 세션도 수신 화면에서 시작한다 (렌더 중에 고치는 것은 React 의 「이전 렌더 값에 맞추기」)
  const [receivingView, setReceivingView] = useState(true);
  if (state.phase === "setup" && !receivingView) setReceivingView(true);
  // 참여자 발언이 끝나면(회수 포함) 대기열로 간다. 끝날 때마다 sessionStore 가 receivingHoldId 를 올린다.
  // 진행자 본인 발언이 끝난 것은 올리지 않으므로 그때는 발언 전 화면 그대로다
  const [seenHoldId, setSeenHoldId] = useState(state.receivingHoldId);
  if (state.receivingHoldId !== seenHoldId) {
    setSeenHoldId(state.receivingHoldId);
    setReceivingView(false);
  }
  // 수신 화면 유지(receivingHold)를 건너뛴 회차. 유지 중에 「대기열」을 누르거나 회수했으면 바로 대기열이다
  const [skipHoldId, setSkipHoldId] = useState<number | null>(null);

  // 참여자의 나가기는 화면만 설정으로 보내고 단말은 세션에 남는다 — 단말 버튼으로 신청해 승인되면 마이크가 열린다.
  // 그때는 설정 화면이어도 발언 화면을 띄운다: 침묵 초와 「발언 종료」가 보여야 한다 (!98 리뷰)
  if (state.phase === "setup" && state.role !== "moderator" && state.participantFloor.status === "speaking") {
    return <TalkingScreen />;
  }
  if (state.phase === "setup") return <SetupScreen />;
  if (state.role !== "moderator") return <ParticipantScreen />;

  const speaker = state.moderatorFloor.currentSpeaker;
  // 참여자가 말하는 중 — 아래 버튼이 「발언권 회수」인 수신 화면. 회수가 받아들여지면 sessionStore 가
  // 다음 유지 회차(receivingHoldId + 1)를 여니 그 회차를 미리 건너뛴다 — 회수하면 바로 대기열이다
  if (speaker && speaker.role !== "moderator") {
    return <ReceivingScreen onRevoke={() => setSkipHoldId(state.receivingHoldId + 1)} />;
  }
  if (speaker) return <TalkingScreen />; // 진행자 본인이 말하는 중
  // 참여자 발언이 막 끝났다 — 마지막 문장이 늦게 오니 잠시 수신 화면을 유지한다 (sessionStore receivingHold).
  // 유지하는 동안에도 「대기열」로 바로 갈 수 있다
  if (state.receivingHold && skipHoldId !== state.receivingHoldId) {
    return <ReceivingScreen onOpenQueue={() => setSkipHoldId(state.receivingHoldId)} />;
  }
  if (receivingView) return <ReceivingScreen onOpenQueue={() => setReceivingView(false)} />;
  return <HostScreen onLeaveQueue={() => setReceivingView(true)} />;
}

export default function App() {
  return (
    <SessionProvider>
      <KioskFrame>
        <Screen />
        <RejectionBanner />
        <SuggestOverlay />
        <EndSessionConfirm />
        <ConnectingOverlay />
        <DialNavigator />
      </KioskFrame>
    </SessionProvider>
  );
}
