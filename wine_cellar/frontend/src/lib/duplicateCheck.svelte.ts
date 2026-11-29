import { api, type Duplicate } from "./api";
import type { WineFormValues } from "./wineForm";
import { toFields } from "./wineForm";

/**
 * Keep `duplicate` up to date while the user corrects producer, name or vintage:
 * asks the app (debounced) whether that wine is already in the cellar.
 */
export function watchDuplicate(
  getForm: () => WineFormValues,
  setDuplicate: (duplicate: Duplicate | null) => void,
): void {
  $effect(() => {
    const { producer, name, vintage } = toFields(getForm());
    if (!producer) {
      setDuplicate(null);
      return;
    }
    const timer = setTimeout(() => {
      api.findDuplicate(producer, name, vintage).then(setDuplicate, () => {});
    }, 400);
    return () => clearTimeout(timer);
  });
}
