// Statistik tab (#9): groupings of /api/stats. Plain logic without Svelte, checked by `npm test`.
import type { MonthRow, StockRow, WineType } from "./api";
import { WINE_TYPES } from "./wineTypes.ts";

/** Bottles in the cellar or opened: what is "in the house". */
export const inHouse = (r: StockRow): number => r.cellar + r.opened;

export type ByType = Record<WineType, number>;

export function emptyByType(): ByType {
  return Object.fromEntries(WINE_TYPES.map((t) => [t, 0])) as ByType;
}

export interface Group {
  key: string;
  bottles: number;
  wines: number;
}

/** Group by any key, largest first (ties alphabetically); rows without bottles are skipped. */
export function groupBy(rows: StockRow[], keyOf: (r: StockRow) => string): Group[] {
  const map = new Map<string, Group>();
  for (const r of rows) {
    if (!inHouse(r)) continue;
    const key = keyOf(r);
    const g = map.get(key) ?? { key, bottles: 0, wines: 0 };
    g.bottles += inHouse(r);
    g.wines += 1;
    map.set(key, g);
  }
  return [...map.values()].sort((a, b) => b.bottles - a.bottles || a.key.localeCompare(b.key, "de-CH"));
}

export function byType(rows: StockRow[]): ByType {
  const out = emptyByType();
  for (const r of rows) out[r.type] += inHouse(r);
  return out;
}

export interface VintageBar {
  /** null = non-vintage (NV), always last. */
  vintage: number | null;
  bottles: number;
  byType: ByType;
}

/** Oldest to newest vintage, years in between filled with empty bars. */
export function byVintage(rows: StockRow[]): VintageBar[] {
  const map = new Map<number | null, VintageBar>();
  for (const r of rows) {
    if (!inHouse(r)) continue;
    const bar = map.get(r.vintage) ?? { vintage: r.vintage, bottles: 0, byType: emptyByType() };
    bar.bottles += inHouse(r);
    bar.byType[r.type] += inHouse(r);
    map.set(r.vintage, bar);
  }
  const years = [...map.keys()].filter((y): y is number => y !== null);
  const out: VintageBar[] = [];
  if (years.length) {
    for (let y = Math.min(...years); y <= Math.max(...years); y++) {
      out.push(map.get(y) ?? { vintage: y, bottles: 0, byType: emptyByType() });
    }
  }
  const nv = map.get(null);
  if (nv) out.push(nv);
  return out;
}

export interface MonthPoint {
  month: string;
  /** Bottles in the house at the end of the month (running total). */
  total: number;
  added: number;
  finished: number;
}

function monthKey(year: number, month: number): string {
  return `${year}-${String(month).padStart(2, "0")}`;
}

/**
 * Running stock per month, from the first month with data until `now`'s month;
 * months without changes are filled in so the line has no gaps.
 */
export function overTime(timeline: MonthRow[], now: Date): MonthPoint[] {
  if (!timeline.length) return [];
  const byMonth = new Map<string, { added: number; finished: number }>();
  for (const row of timeline) {
    const m = byMonth.get(row.month) ?? { added: 0, finished: 0 };
    m.added += row.added;
    m.finished += row.finished;
    byMonth.set(row.month, m);
  }
  const first = [...byMonth.keys()].sort()[0];
  const end = monthKey(now.getFullYear(), now.getMonth() + 1);
  let [y, m] = first.split("-").map(Number);
  let total = 0;
  const out: MonthPoint[] = [];
  for (;;) {
    const month = monthKey(y, m);
    const change = byMonth.get(month) ?? { added: 0, finished: 0 };
    total += change.added - change.finished;
    out.push({ month, total, ...change });
    if (month >= end) break;
    m += 1;
    if (m > 12) { m = 1; y += 1; }
  }
  return out;
}

/** Bottles finished in the last 12 months, this month included. */
export function finishedLastYear(points: MonthPoint[]): number {
  return points.slice(-12).reduce((sum, p) => sum + p.finished, 0);
}

export interface CellarValue {
  /** CHF for all bottles in the cellar that have a price or an estimate. */
  total: number;
  /** The part of `total` that comes from AI estimates. */
  estimated: number;
  /** Bottles in the cellar without a price and without an estimate (not in `total`). */
  unpriced: number;
}

/** Value of the bottles in the cellar (#19): paid price, else the AI's estimate. Open bottles don't count. */
export function cellarValue(rows: StockRow[]): CellarValue {
  let total = 0;
  let estimated = 0;
  let unpriced = 0;
  for (const r of rows) {
    if (r.price !== null) {
      total += r.cellar * r.price;
    } else if (r.price_estimate !== null) {
      total += r.cellar * r.price_estimate;
      estimated += r.cellar * r.price_estimate;
    } else {
      unpriced += r.cellar;
    }
  }
  return { total, estimated, unpriced };
}
