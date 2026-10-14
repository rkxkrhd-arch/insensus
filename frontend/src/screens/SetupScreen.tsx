import { useSession } from "../state/sessionStore";
import { useT } from "../i18n/useT";
import { ToggleOption } from "../components/ToggleOption";
import { Button } from "../components/Button";
import "./SetupScreen.css";

export function SetupScreen() {
  const { state, setRole, setLang, join } = useSession();
  const t = useT();

  return (
    <div className="setup-screen">
      <header className="setup-screen__header">
        <span className="setup-screen__title">{t.setupTitle}</span>
        <span className="setup-screen__device">{t.deviceStatus(state.deviceId)}</span>
      </header>

      <section className="setup-screen__section">
        <div className="setup-screen__section-label">역할 · ROLE</div>
        <div className="setup-screen__row">
          <ToggleOption
            label="진행자"
            sub="Host"
            selected={state.role === "host"}
            onClick={() => setRole("host")}
          />
          <ToggleOption
            label="참여자"
            sub="Guest"
            selected={state.role === "participant"}
            onClick={() => setRole("participant")}
          />
        </div>
      </section>

      <section className="setup-screen__section">
        <div className="setup-screen__section-label">언어 · LANGUAGE</div>
        <div className="setup-screen__row">
          <ToggleOption label="한국어" sub="" selected={state.lang === "KO"} onClick={() => setLang("KO")} />
          <ToggleOption label="English" sub="" selected={state.lang === "EN"} onClick={() => setLang("EN")} />
        </div>
      </section>

      <footer className="setup-screen__footer">
        <div className="setup-screen__footer-text">
          <div>{t.hostDetected(state.channel)}</div>
          <div className="setup-screen__footer-sub">{t.softApWaiting}</div>
        </div>
        <Button variant="primary" onClick={join} disabled={!state.hostDetected}>
          {t.join}
        </Button>
      </footer>
    </div>
  );
}
