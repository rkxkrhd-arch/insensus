import { useSession } from "../../state/sessionStore";
import { useV2T } from "../useV2T";
import "./SetupScreen.css";

export function SetupScreen() {
  const { state, setRole, setLang, join } = useSession();
  const t = useV2T();

  return (
    <div className="v2-setup">
      <div className="v2-setup__grid">
        <OptionCell
          label="ROLE"
          value="진행자"
          selected={state.role === "host"}
          onClick={() => setRole("host")}
        />
        <OptionCell
          label="ROLE"
          value="참여자"
          selected={state.role === "participant"}
          onClick={() => setRole("participant")}
        />
        <OptionCell
          label="LANGUAGE"
          value="한국어"
          selected={state.lang === "KO"}
          onClick={() => setLang("KO")}
        />
        <OptionCell
          label="LANGUAGE"
          value="English"
          selected={state.lang === "EN"}
          onClick={() => setLang("EN")}
        />
      </div>

      <button className="v2-setup__join" onClick={join} disabled={!state.hostDetected}>
        <span>{t.join}</span>
        <span className="v2-setup__join-meta">{t.hostDetected(state.channel)}</span>
      </button>
    </div>
  );
}

function OptionCell({
  label,
  value,
  selected,
  onClick,
}: {
  label: string;
  value: string;
  selected: boolean;
  onClick: () => void;
}) {
  return (
    <button
      type="button"
      className={`v2-setup__cell ${selected ? "v2-setup__cell--selected" : ""}`}
      onClick={onClick}
    >
      <span className="v2-setup__cell-label">
        {label}
        {selected && " ✓"}
      </span>
      <span className="v2-setup__cell-value">{value}</span>
    </button>
  );
}
