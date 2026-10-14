import type { ReactNode } from "react";
import type { Lang, Role } from "../types/protocol";
import "./StatusHeader.css";

interface Props {
  channel: string;
  role: Role;
  lang: Lang;
  right: ReactNode;
}

export function StatusHeader({ channel, role, lang, right }: Props) {
  return (
    <header className="status-header">
      <span className="status-header__channel">{channel}</span>
      <span className={`status-header__role ${role === "host" ? "status-header__role--host" : ""}`}>
        {role === "host" ? "진행자" : "참여자"}
      </span>
      <span className="status-header__chip">{lang}</span>
      <span className="status-header__right">{right}</span>
    </header>
  );
}
