import type { ReactNode } from "react";
import type { Lang, Role } from "../types/protocol";
import { roleText } from "../i18n/strings";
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
        {roleText(role, lang)}
      </span>
      <span className="status-header__chip">{lang}</span>
      <span className="status-header__right">{right}</span>
    </header>
  );
}
