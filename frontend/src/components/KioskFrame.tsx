import type { ReactNode } from "react";
import "./KioskFrame.css";

// 실 기기는 480x320을 꽉 채우지만, 개발 중 브라우저 미리보기에서는
// 프레임 경계가 보여야 레이아웃 작업이 쉬우므로 테두리를 그려준다.
export function KioskFrame({ children }: { children: ReactNode }) {
  if (import.meta.env.DEV) {
    return (
      <div className="kiosk-frame">
        <div className="kiosk-frame__screen">{children}</div>
      </div>
    );
  }
  return <div className="kiosk-frame__screen kiosk-frame__screen--full">{children}</div>;
}
