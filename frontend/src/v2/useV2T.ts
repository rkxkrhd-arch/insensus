import { useSession } from "../state/sessionStore";
import { v2Strings } from "./i18n";

export function useV2T() {
  const { state } = useSession();
  return v2Strings[state.lang];
}
