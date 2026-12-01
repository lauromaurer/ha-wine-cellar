// How the Wines, Opened and Drunk tabs show their items: list, cards or table.
// Remembered per tab and per device.
import type { Wine } from "./api";

export type WineView = "list" | "cards" | "table";
export const WINE_VIEWS: WineView[] = ["list", "cards", "table"];

export type ListTab = "wines" | "opened" | "drunk";
const STORAGE_KEYS: Record<ListTab, string> = {
  wines: "wine_cellar.wine_view", // the name from before the other tabs had views
  opened: "wine_cellar.opened_view",
  drunk: "wine_cellar.drunk_view",
};

function saved(tab: ListTab): WineView {
  try {
    const value = localStorage.getItem(STORAGE_KEYS[tab]);
    if (value && (WINE_VIEWS as string[]).includes(value)) return value as WineView;
  } catch {
    // Private mode or blocked storage: fall back to the list.
  }
  return "list";
}

export const listViews = $state<Record<ListTab, WineView>>({
  wines: saved("wines"),
  opened: saved("opened"),
  drunk: saved("drunk"),
});

export function setListView(tab: ListTab, view: WineView): void {
  listViews[tab] = view;
  try {
    localStorage.setItem(STORAGE_KEYS[tab], view);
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
