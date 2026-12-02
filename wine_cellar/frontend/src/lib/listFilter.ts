// Filters shared by the Wines, Opened and Drunk tabs (search, country/region) and the
// bottle table's sorting. Plain logic without Svelte, checked by `npm test`.
import type { WineType } from "./api";

interface Placed {
  country: string;
  region: string;
}

/** A Bottle as the Opened and Drunk tabs show it; `at`/`by` = opened or finished, when and by whom. */
export interface BottleItem extends Placed {
  id: number;
  wine_id: number;
  size_ml: number;
  producer: string;
  name: string;
  vintage: number | null;
  type: WineType;
  label_url: string | null;
  /** SQLite UTC "YYYY-MM-DD HH:MM:SS", so it also sorts as text. */
  at: string;
  by: string;
  rating: number | null;
  rating_note: string;
  rated_by: string;
}

/**
 * The country/region dropdown's value: "" = everywhere, "Frankreich" = a country,
 * "Frankreich\tBordeaux" = a region in it.
 */
export type Place = string;

export function matchesPlace(item: Placed, place: Place): boolean {
  if (!place) return true;
  const [country, region] = place.split("\t");
  return item.country === country && (region === undefined || item.region === region);
}

/** Countries with their regions, sorted; the chosen place always stays in the list. */
export function placesOf(items: Placed[], chosen: Place = ""): { country: string; regions: string[] }[] {
  const map = new Map<string, Set<string>>();
  const add = (country: string, region?: string) => {
    if (!country) return;
    if (!map.has(country)) map.set(country, new Set());
    if (region) map.get(country)!.add(region);
  };
  for (const item of items) add(item.country, item.region);
  if (chosen) add(...(chosen.split("\t") as [string, string?]));
  const byName = (a: string, b: string) => a.localeCompare(b, "de-CH");
  return [...map]
    .sort(([a], [b]) => byName(a, b))
    .map(([country, regions]) => ({ country, regions: [...regions].sort(byName) }));
}

function fold(text: string): string {
  return text.toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, "");
}

/** Every word of the query appears in producer, name, vintage, region or country (accents ignored). */
export function matchesText(
  item: Placed & { producer: string; name: string; vintage: number | null },
  query: string,
): boolean {
  const words = fold(query).split(/\s+/).filter(Boolean);
  if (!words.length) return true;
  const haystack = fold([item.producer, item.name, item.vintage ?? "", item.region, item.country].join(" "));
  return words.every((w) => haystack.includes(w));
}

export type BottleSortKey = "type" | "producer" | "name" | "vintage" | "region" | "at" | "by" | "rating";

const TYPE_ORDER: WineType[] = ["red", "white", "rose", "sparkling", "sweet"];

function sortValue(b: BottleItem, key: BottleSortKey): string | number | null {
  switch (key) {
    case "type": return TYPE_ORDER.indexOf(b.type);
    case "vintage": return b.vintage;
    case "region": return [b.region, b.country].filter(Boolean).join(", ").toLocaleLowerCase();
    case "at": return b.at;
    case "rating": return b.rating;
    default: return b[key].toLocaleLowerCase();
  }
}

/** Sorted copy; empty values always go last, whichever the direction. */
export function sortBottles(items: BottleItem[], key: BottleSortKey, ascending: boolean): BottleItem[] {
  return [...items].sort((a, b) => {
    const x = sortValue(a, key);
    const y = sortValue(b, key);
    if (x === y) return 0;
    if (x === null || x === "") return 1;
    if (y === null || y === "") return -1;
    const order = typeof x === "number" && typeof y === "number" ? x - y : String(x).localeCompare(String(y), "de-CH");
    return ascending ? order : -order;
  });
}

/** The Opened and Drunk tabs' filter: search text, wine type and country/region together. */
export function filterBottles(items: BottleItem[], query: string, type: WineType | null, place: Place): BottleItem[] {
  return items.filter((b) => (type === null || b.type === type) && matchesPlace(b, place) && matchesText(b, query));
}

/** The Drunk tab's stars filter (#18): null = all, 5/4/3 = at least that many stars, "none" = unrated. */
export type RatingFilter = null | 5 | 4 | 3 | "none";
export const RATING_FILTERS: Exclude<RatingFilter, null>[] = [5, 4, 3, "none"];

export function matchesRating(item: { rating: number | null }, filter: RatingFilter): boolean {
  if (filter === null) return true;
  if (filter === "none") return item.rating === null;
  return item.rating !== null && item.rating >= filter;
}
