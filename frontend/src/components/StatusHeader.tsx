import type { ReactNode } from "react";
import type { Lang, Role } from "../types/protocol";
import { roleText } from "../i18n/strings";
import "./StatusHeader.css";

interface Props {
  deviceNo: string;
  role: Role;
  lang: Lang;
  // 언어 칩 옆(왼쪽)에 붙는 칩. 진행자 화면의 참여 단말 수 — 오른쪽 위는 나가기 버튼 자리다
  extra?: ReactNode;
  right: ReactNode;
}

export function StatusHeader({ deviceNo, role, lang, extra, right }: Props) {
  return (
    <header className="status-header">
      <span className="status-header__channel">{deviceNo}</span>
      <span className={`status-header__role ${role === "moderator" ? "status-header__role--host" : ""}`}>
        {roleText(role, lang)}
      </span>
      <span className="status-header__chip status-header__chip--lang">{lang.toUpperCase()}</span>
      {extra && <span className="status-header__chip status-header__chip--extra">{extra}</span>}
      <span className="status-header__right">{right}</span>
    </header>
  );
}
