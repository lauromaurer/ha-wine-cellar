// PROTOTYPE (#9): groupings shared by the three Statistik design variants.
import type { Stats, StockRow, WineType } from "../../lib/api";
import { WINE_TYPES } from "../../lib/wine";

/** Bottles in the cellar or opened: what is "in the house". */
export const inHouse = (r: StockRow) => r.cellar + r.opened;

export interface Group {
  key: string;
  bottles: number;
  wines: number;
  byType: Record<WineType, number>;
}

function emptyTypes(): Record<WineType, number> {
  return Object.fromEntries(WINE_TYPES.map((t) => [t, 0])) as Record<WineType, number>;
}

/** Group by any key; sorted by bottles, largest first. */
export function groupBy(rows: StockRow[], keyOf: (r: StockRow) => string): Group[] {
  const map = new Map<string, Group>();
  for (const r of rows) {
    const key = keyOf(r);
    const g = map.get(key) ?? { key, bottles: 0, wines: 0, byType: emptyTypes() };
    g.bottles += inHouse(r);
    g.wines += 1;
    g.byType[r.type] += inHouse(r);
    map.set(key, g);
  }
  return [...map.values()].sort((a, b) => b.bottles - a.bottles);
}

export function byType(rows: StockRow[]): { type: WineType; bottles: number }[] {
  const g = groupBy(rows, (r) => r.type);
  return WINE_TYPES.map((type) => ({ type, bottles: g.find((x) => x.key === type)?.bottles ?? 0 }));
}

/** Vintages from oldest to newest, gaps filled with 0; "" = non-vintage. */
export function byVintage(rows: StockRow[]): { vintage: number | null; bottles: number; byType: Record<WineType, number> }[] {
  const g = groupBy(rows, (r) => (r.vintage === null ? "" : String(r.vintage)));
  const years = g.filter((x) => x.key !== "").map((x) => Number(x.key));
  const out: { vintage: number | null; bottles: number; byType: Record<WineType, number> }[] = [];
  if (years.length) {
    for (let y = Math.min(...years); y <= Math.max(...years); y++) {
      const found = g.find((x) => x.key === String(y));
      out.push({ vintage: y, bottles: found?.bottles ?? 0, byType: found?.byType ?? emptyTypes() });
    }
  }
  const nv = g.find((x) => x.key === "");
  if (nv) out.push({ vintage: null, bottles: nv.bottles, byType: nv.byType });
  return out;
}

export interface MonthPoint {
  month: string;
  /** Bottles in the house at the end of the month (running total). */
  total: number;
  byType: Record<WineType, number>;
  added: number;
  finished: number;
}

/** Running stock per month, from the first month with data until this month. */
export function overTime(stats: Stats): MonthPoint[] {
  if (!stats.timeline.length) return [];
  const months: string[] = [];
  const now = new Date();
  const end = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}`;
  let [y, m] = stats.timeline[0].month.split("-").map(Number);
  for (;;) {
    const key = `${y}-${String(m).padStart(2, "0")}`;
    months.push(key);
    if (key >= end) break;
    m += 1;
    if (m > 12) { m = 1; y += 1; }
  }
  const running = emptyTypes();
  return months.map((month) => {
    let added = 0;
    let finished = 0;
    for (const row of stats.timeline.filter((r) => r.month === month)) {
      running[row.type] += row.added - row.finished;
      added += row.added;
      finished += row.finished;
    }
    const total = Object.values(running).reduce((a, b) => a + b, 0);
    return { month, total, byType: { ...running }, added, finished };
  });
}

/** "2026-03" → "Mär 26" in the UI language. */
export function monthLabel(month: string, lang: string, long = false): string {
  const [y, m] = month.split("-").map(Number);
  return new Date(y, m - 1, 1).toLocaleDateString(`${lang}-CH`, long ? { month: "long", year: "numeric" } : { month: "short", year: "2-digit" });
}

export const typeColor = (t: WineType) => `var(--chart-${t})`;
