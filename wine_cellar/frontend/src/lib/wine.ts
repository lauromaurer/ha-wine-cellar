import type { WineType } from "./api";
import { i18n } from "./i18n.svelte";

export const WINE_TYPES: WineType[] = ["red", "white", "rose", "sparkling", "sweet"];

/** The usual bottle (0.75 l), preselected everywhere. */
export const DEFAULT_SIZE_ML = 750;

/** Common bottle sizes in ml, offered as quick choices. */
export const BOTTLE_SIZES = [375, 750, 1500];

export function formatSize(ml: number): string {
  return `${(ml / 1000).toLocaleString("de-CH", { maximumFractionDigits: 3 })} l`;
}

/** "3 × 0.75 l, 1 × 1.5 l" */
export function bottleSummary(sizes: number[]): string {
  const counts = new Map<number, number>();
  for (const size of sizes) counts.set(size, (counts.get(size) ?? 0) + 1);
  return [...counts]
    .sort(([a], [b]) => a - b)
    .map(([size, count]) => `${count} × ${formatSize(size)}`)
    .join(", ");
}

/** SQLite stores UTC "YYYY-MM-DD HH:MM:SS"; show it as local date and time. */
export function formatWhen(utc: string): string {
  return new Date(utc.replace(" ", "T") + "Z").toLocaleString(`${i18n.lang}-CH`, {
    dateStyle: "short",
    timeStyle: "short",
  });
}
