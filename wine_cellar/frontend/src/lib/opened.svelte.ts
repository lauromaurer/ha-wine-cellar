// The opened bottles, shared by the Opened tab and its count badge in the tab bar.
import { api, type OpenedBottle } from "./api";

export const opened = $state<{ bottles: OpenedBottle[]; loaded: boolean; failed: boolean }>({
  bottles: [],
  loaded: false,
  failed: false,
});

export async function refreshOpened(): Promise<void> {
  try {
    opened.bottles = await api.listOpened();
    opened.failed = false;
  } catch {
    opened.failed = true;
  } finally {
    opened.loaded = true;
  }
}

/** Put back or finish one bottle; the answer is the new list of opened bottles. */
export async function moveOpened(id: number, action: "putBack" | "finish"): Promise<void> {
  opened.bottles = await (action === "putBack" ? api.putBack(id) : api.finishBottle(id));
}
