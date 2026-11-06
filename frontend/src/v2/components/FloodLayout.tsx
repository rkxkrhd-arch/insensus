import type { ReactNode } from "react";
import "./FloodLayout.css";

type Tone = "requesting" | "speaking" | "danger";

export function FloodScreen({ tone, children }: { tone: Tone; children: ReactNode }) {
  return <div className={`flood-screen flood-screen--${tone}`}>{children}</div>;
}

export function FloodTopRow({ left, right }: { left: ReactNode; right: ReactNode }) {
  return (
    <div className="flood-top-row">
      <span className="flood-top-row__left">{left}</span>
      <span className="flood-top-row__right">{right}</span>
    </div>
  );
}

export function FloodBottomBar({ left, right }: { left: ReactNode; right?: ReactNode }) {
  return (
    <div className="flood-bottom-bar">
      <span className="flood-bottom-bar__left">{left}</span>
      {right && <span className="flood-bottom-bar__right">{right}</span>}
    </div>
  );
}
