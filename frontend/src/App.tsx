import { useState } from "react";
import { SessionProvider, useSession } from "./state/sessionStore";
import { KioskFrame } from "./components/KioskFrame";
import { ConnectingOverlay } from "./components/ConnectingOverlay";
import { RejectionBanner } from "./components/RejectionBanner";
import { SuggestOverlay } from "./components/SuggestOverlay";
import { DialNavigator } from "./components/DialNavigator";
import { SetupScreen } from "./screens/SetupScreen";
import { ParticipantScreen, ReceivingScreen, TalkingScreen } from "./screens/ParticipantScreen";
import { HostScreen } from "./screens/HostScreen";

function Screen() {
  const { state } = useSession();
  // 수신 중에 대기열 화면을 열어 둔 발언의 turn. 새 발언자가 잡으면 turn이 오르므로(floor.py)
  // 발언자가 바뀌는 순간 저절로 수신 화면으로 돌아간다
  const [queueViewTurn, setQueueViewTurn] = useState<number | null>(null);
  // 발언자가 없을 때 대기열 대신 수신 화면을 보인다. 입장하면 수신 화면부터다 (S15P31E111-226).
  // 요청 수 버튼으로 대기열을 열면 끄고, 대기열의 나가기로 다시 켠다 (S15P31E111-225).
  // 설정 화면으로 돌아가면 다시 켠다 — 다음 세션도 수신 화면에서 시작한다 (렌더 중에 고치는 것은 React 의 「이전 렌더 값에 맞추기」)
  const [receivingView, setReceivingView] = useState(true);
  if (state.phase === "setup" && !receivingView) setReceivingView(true);
  const openQueue = (turn: number) => {
    setReceivingView(false);
    setQueueViewTurn(turn);
  };

  // 참여자의 나가기는 화면만 설정으로 보내고 단말은 세션에 남는다 — 단말 버튼으로 신청해 승인되면 마이크가 열린다.
  // 그때는 설정 화면이어도 발언 화면을 띄운다: 침묵 초와 「발언 종료」가 보여야 한다 (!98 리뷰)
  if (state.phase === "setup" && state.role !== "moderator" && state.participantFloor.status === "speaking") {
    return <TalkingScreen />;
  }
  if (state.phase === "setup") return <SetupScreen />;
  if (state.role !== "moderator") return <ParticipantScreen />;

  const { currentSpeaker: speaker, turn } = state.moderatorFloor;
  if (speaker && speaker.role !== "moderator") {
    if (queueViewTurn === turn) return <HostScreen onRejoin={() => setQueueViewTurn(null)} />;
    return <ReceivingScreen onOpenQueue={() => openQueue(turn)} />;
  }
  if (speaker) return <TalkingScreen />; // 진행자 본인이 말하는 중
  // 참여자 발언이 막 끝났다 — 마지막 문장이 늦게 오니 잠시 수신 화면을 유지한다 (sessionStore receivingHold).
  // 유지하는 동안에도 요청 수 버튼으로 대기열을 열 수 있다 — 열면 유지를 끝내고 대기열로 간다
  if (receivingView || (state.receivingHold && queueViewTurn !== turn)) {
    return <ReceivingScreen onOpenQueue={() => openQueue(turn)} />;
  }
  return <HostScreen onLeaveQueue={() => setReceivingView(true)} />;
}

export default function App() {
  return (
    <SessionProvider>
      <KioskFrame>
        <Screen />
        <RejectionBanner />
        <SuggestOverlay />
        <ConnectingOverlay />
        <DialNavigator />
      </KioskFrame>
    </SessionProvider>
  );
}
