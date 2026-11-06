import type { ReactNode } from "react";
import type { Lang, Role } from "../types/protocol";
import { roleText } from "../i18n/strings";
import "./StatusHeader.css";

interface Props {
  deviceNo: string;
  role: Role;
  lang: Lang;
  right: ReactNode;
}

export function StatusHeader({ deviceNo, role, lang, right }: Props) {
  return (
    <header className="status-header">
      <span className="status-header__channel">{deviceNo}</span>
      <span className={`status-header__role ${role === "moderator" ? "status-header__role--host" : ""}`}>
        {roleText(role, lang)}
      </span>
      <span className="status-header__chip">{lang.toUpperCase()}</span>
      <span className="status-header__right">{right}</span>
    </header>
  );
}
