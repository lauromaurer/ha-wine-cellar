// Whether the app may use AI at all (#22). Admins switch it in the settings; when off,
// AI actions are hidden or greyed out and capture starts by hand. The app enforces it too.
import { api } from "./api";

export const ai = $state<{ enabled: boolean }>({ enabled: true });

export async function refreshAiStatus(): Promise<void> {
  try {
    ai.enabled = (await api.aiStatus()).enabled;
  } catch {
    // Unknown: keep showing the AI actions; the app answers "unavailable" if they can't run.
  }
}
