import type { ButtonHTMLAttributes } from "react";
import "./Pill.css";

type Tone = "dark" | "light";

interface Props extends ButtonHTMLAttributes<HTMLButtonElement> {
  tone?: Tone;
}

export function Pill({ tone = "dark", className = "", ...rest }: Props) {
  return <button className={`v2-pill v2-pill--${tone} ${className}`} {...rest} />;
}
