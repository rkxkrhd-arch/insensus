import type { ReactNode } from "react";
import "./FooterBar.css";

interface Props {
  left: ReactNode;
  right?: ReactNode;
}

export function FooterBar({ left, right }: Props) {
  return (
    <footer className="footer-bar">
      <span className="footer-bar__left">{left}</span>
      {right && <span className="footer-bar__right">{right}</span>}
    </footer>
  );
}
