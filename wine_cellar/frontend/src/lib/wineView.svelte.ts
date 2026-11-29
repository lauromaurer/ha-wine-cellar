// How the Wines tab shows the wines: list, cards or table. Remembered per device.
import type { Wine } from "./api";

export type WineView = "list" | "cards" | "table";
export const WINE_VIEWS: WineView[] = ["list", "cards", "table"];

const STORAGE_KEY = "wine_cellar.wine_view";

function saved(): WineView {
  try {
    const value = localStorage.getItem(STORAGE_KEY);
    if (value && (WINE_VIEWS as string[]).includes(value)) return value as WineView;
  } catch {
    // Private mode or blocked storage: fall back to the list.
  }
  return "list";
}

export const wineView = $state<{ current: WineView }>({ current: saved() });

export function setWineView(view: WineView): void {
  wineView.current = view;
  try {
    localStorage.setItem(STORAGE_KEY, view);
  } catch {
    // Not remembered, but the view still changes.
  }
}

/** The table's sortable columns. */
export type SortKey = "type" | "producer" | "name" | "vintage" | "region" | "window" | "cellar" | "opened";

const TYPE_ORDER = ["red", "white", "rose", "sparkling", "sweet"];

function sortValue(wine: Wine, key: SortKey): string | number | null {
  switch (key) {
    case "type": return TYPE_ORDER.indexOf(wine.type);
    case "producer": return wine.producer.toLocaleLowerCase();
    case "name": return wine.name.toLocaleLowerCase();
    case "vintage": return wine.vintage;
    case "region": return [wine.region, wine.country].filter(Boolean).join(", ").toLocaleLowerCase();
    case "window": return wine.drink_from ?? wine.drink_until;
    case "cellar": return wine.bottle_count;
    case "opened": return wine.opened_count;
  }
}

/** Sorted copy; empty values always go last, whichever the direction. */
export function sortWines(wines: Wine[], key: SortKey, ascending: boolean): Wine[] {
  return [...wines].sort((a, b) => {
    const x = sortValue(a, key);
    const y = sortValue(b, key);
    if (x === y) return 0;
    if (x === null || x === "") return 1;
    if (y === null || y === "") return -1;
    const order = typeof x === "number" && typeof y === "number" ? x - y : String(x).localeCompare(String(y), "de-CH");
    return ascending ? order : -order;
  });
}
