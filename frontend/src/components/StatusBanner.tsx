import type { ReactNode } from "react";
import "./StatusBanner.css";

export type BannerTone = "idle" | "requesting" | "speaking" | "danger";

interface Props {
  tone: BannerTone;
  title: string;
  subtitle?: ReactNode;
  right?: ReactNode;
  progress?: number; // 0~1, speaking 상태의 남은 시간 바
}

export function StatusBanner({ tone, title, subtitle, right, progress }: Props) {
  return (
    <div className={`status-banner status-banner--${tone}`}>
      <div className="status-banner__row">
        <span className="status-banner__dot" />
        <span className="status-banner__title">{title}</span>
        {subtitle && <span className="status-banner__subtitle">{subtitle}</span>}
        {right && <span className="status-banner__right">{right}</span>}
      </div>
      {progress !== undefined && (
        <div className="status-banner__progress-track">
          <div className="status-banner__progress-fill" style={{ width: `${Math.max(0, Math.min(1, progress)) * 100}%` }} />
        </div>
      )}
    </div>
  );
}
