import "./ToggleOption.css";

interface Props {
  label: string;
  sub: string;
  selected: boolean;
  onClick: () => void;
}

export function ToggleOption({ label, sub, selected, onClick }: Props) {
  return (
    <button
      type="button"
      className={`toggle-option ${selected ? "toggle-option--selected" : ""}`}
      onClick={onClick}
    >
      <span className="toggle-option__label">{label}</span> <span className="toggle-option__sub">{sub}</span>
    </button>
  );
}
