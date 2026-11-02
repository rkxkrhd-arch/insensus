import type { ButtonHTMLAttributes } from "react";
import "./Button.css";

type Variant = "primary" | "outline" | "subtle";

interface Props extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: Variant;
}

export function Button({ variant = "outline", className = "", ...rest }: Props) {
  return <button className={`btn btn--${variant} ${className}`} {...rest} />;
}
