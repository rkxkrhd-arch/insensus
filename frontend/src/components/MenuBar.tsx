import type { ReactNode } from "react";
import "./MenuBar.css";

// 화면 아래 메뉴줄 (S15P31E111-247 비터치 시안). 다이얼로 고르는 이 화면의 버튼을 가로로 꽉 채워 둔다
export function MenuBar({ children }: { children: ReactNode }) {
  return <div className="menu-bar">{children}</div>;
}
