import type { WineType } from "./api";

export const WINE_TYPES: WineType[] = ["red", "white", "rose", "sparkling", "sweet"];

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
