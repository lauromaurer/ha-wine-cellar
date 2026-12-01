// Drinking window groups for the Wines tab filter (#7).
// Plain logic without Svelte, so `npm test` can check it with Node alone.

export type DrinkWindow = "ready" | "soon" | "keep" | "past";
export const DRINK_WINDOWS: DrinkWindow[] = ["ready", "soon", "keep", "past"];

interface Years {
  drink_from: number | null;
  drink_until: number | null;
}

/**
 * Does the wine belong to this group in `year`? A missing bound counts as open;
 * a wine without any window belongs to no group. "soon" is part of "ready":
 * ready, and the window ends this year or next (last chance).
 */
export function inWindow(wine: Years, group: DrinkWindow, year: number): boolean {
  const { drink_from: from, drink_until: until } = wine;
  if (from === null && until === null) return false;
  const ready = (from ?? -Infinity) <= year && year <= (until ?? Infinity);
  switch (group) {
    case "ready": return ready;
    case "soon": return ready && until !== null && until <= year + 1;
    case "keep": return from !== null && from > year;
    case "past": return until !== null && until < year;
  }
}
