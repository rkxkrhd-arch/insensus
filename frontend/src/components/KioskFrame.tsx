import { useEffect, useState, type ReactNode } from "react";
import "./KioskFrame.css";

// 화면 앱은 패널 크기(480×320) 기준으로 그린다.
// 배포에서는 그 480×320 상자를 창 크기에 맞춰 늘린다 — 단말의 크로미움은 HDMI 800×480 으로 뜨고
// 패널이 그것을 480×320 으로 줄여 보여 준다(infra/os-install.md "해상도", kiosk.sh 는 창 크기를 안 준다).
// 가로 800/480·세로 480/320 으로 늘리면 패널이 줄이면서 원래 비율로 돌아온다. 창이 480×320 이면 배율 1 이다.
// ⚠️ Pi 에서 직접 재지 않았다 — 위 문서의 HDMI 800×480 기록에 기댄 계산이다
const DESIGN_W = 480;
const DESIGN_H = 320;

function viewportScale() {
  return { x: window.innerWidth / DESIGN_W, y: window.innerHeight / DESIGN_H };
}

// 개발 중 브라우저 미리보기에서는 프레임 경계가 보여야 레이아웃 작업이 쉬우므로 테두리를 그려준다.
export function KioskFrame({ children }: { children: ReactNode }) {
  if (import.meta.env.DEV) {
    return (
      <div className="kiosk-frame">
        <div className="kiosk-frame__screen">{children}</div>
      </div>
    );
  }
  return <FullScreen>{children}</FullScreen>;
}

function FullScreen({ children }: { children: ReactNode }) {
  const [scale, setScale] = useState(viewportScale);

  useEffect(() => {
    const onResize = () => setScale(viewportScale());
    window.addEventListener("resize", onResize);
    return () => window.removeEventListener("resize", onResize);
  }, []);

  return (
    <div className="kiosk-frame__screen kiosk-frame__screen--full" style={{ transform: `scale(${scale.x}, ${scale.y})` }}>
      {children}
    </div>
  );
}
