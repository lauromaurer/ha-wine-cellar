// Small helpers shared by the cellar view, the layout editor and wine detail.
import { ApiError, type CellarBottle } from "./api";
import { t } from "./i18n.svelte";

/** The app's reason for a refusal ("row_full" ...) as a sentence, or a general error. */
export function errorText(err: unknown): string {
  if (err instanceof ApiError && err.detail) {
    const key = `error.${err.detail}`;
    const text = t(key);
    if (text !== key) return text;
  }
  return t("error.generic");
}

/** "Regal A · Reihe 5", "Kiste Barolo" or "nicht platziert". */
export function placeText(where: {
  rack_name: string | null;
  rack_row: number | null;
  box_name: string | null;
}): string {
  if (where.rack_name !== null && where.rack_row !== null) {
    return t("cellar.rowTitle", { rack: where.rack_name, row: where.rack_row });
  }
  if (where.box_name !== null) return t("cellar.box", { name: where.box_name });
  return t("cellar.notPlaced");
}

/** "Chianti Classico 2019" */
export function wineLine(bottle: Pick<CellarBottle, "name" | "vintage">): string {
  return [bottle.name, bottle.vintage].filter(Boolean).join(" ");
}

/** Case- and accent-insensitive search over producer and wine name. */
export function matches(bottle: CellarBottle, query: string): boolean {
  const fold = (text: string) => text.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase();
  const q = fold(query.trim());
  return !q || fold(`${bottle.producer} ${bottle.name} ${bottle.vintage ?? ""}`).includes(q);
}
