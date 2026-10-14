import { useSession } from "../state/sessionStore";
import { scenarios } from "../mock/scenarios";
import "./DevPanel.css";

// BE WS가 아직 없어서 화면을 눈으로 확인하기 위한 개발 전용 패널.
// 프로덕션 빌드에는 포함되지 않는다(App.tsx에서 import.meta.env.DEV로 분기).
export function DevPanel() {
  const { dispatchServerEvent, setRole, join, state } = useSession();

  function run(name: keyof typeof scenarios) {
    scenarios[name].forEach((event) => dispatchServerEvent(event));
  }

  return (
    <div className="dev-panel">
      <div className="dev-panel__title">DEV 목업 컨트롤 (phase: {state.phase})</div>
      <div className="dev-panel__row">
        <button onClick={() => { setRole("participant"); join(); }}>참여자로 입장</button>
        <button onClick={() => { setRole("host"); join(); }}>진행자로 입장</button>
      </div>
      <div className="dev-panel__row">
        <button onClick={() => run("participantListening")}>수신 중</button>
        <button onClick={() => run("participantRequesting")}>발언 요청 중</button>
        <button onClick={() => run("participantSpeaking")}>발언 중</button>
        <button onClick={() => run("participantOutOfRange")}>통신 범위 이탈</button>
        <button onClick={() => run("participantBackOnline")}>재연결 완료</button>
      </div>
      <div className="dev-panel__row">
        <button onClick={() => run("hostQueue")}>진행자 대기열 예시</button>
      </div>
    </div>
  );
}
