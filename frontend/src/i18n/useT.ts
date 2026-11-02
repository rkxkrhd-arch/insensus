import { useSession } from "../state/sessionStore";
import { strings } from "./strings";

export function useT() {
  const { state } = useSession();
  return strings[state.lang];
}
