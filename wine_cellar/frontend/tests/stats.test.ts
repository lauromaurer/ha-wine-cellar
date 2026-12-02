import assert from "node:assert/strict";
import { test } from "node:test";
import type { MonthRow, StockRow } from "../src/lib/api.ts";
import { byType, byVintage, cellarValue, finishedLastYear, groupBy, overTime } from "../src/lib/stats.ts";

function row(over: Partial<StockRow>): StockRow {
  return {
    wine_id: 1, producer: "P", name: "", type: "red", country: "Schweiz", region: "Wallis",
    vintage: 2020, cellar: 1, opened: 0, price: null, price_estimate: null, ...over,
  };
}

function month(m: string, added: number, finished = 0): MonthRow {
  return { month: m, type: "red", country: "Schweiz", added, finished };
}

test("groupBy counts opened bottles too and sorts the largest first", () => {
  const rows = [
    row({ wine_id: 1, country: "Italien", cellar: 1 }),
    row({ wine_id: 2, country: "Schweiz", cellar: 2, opened: 1 }),
    row({ wine_id: 3, country: "Italien", cellar: 1 }),
  ];
  assert.deepEqual(groupBy(rows, (r) => r.country), [
    { key: "Schweiz", bottles: 3, wines: 1 },
    { key: "Italien", bottles: 2, wines: 2 },
  ]);
});

test("byType has every type, empty ones as 0", () => {
  const t = byType([row({ type: "white", cellar: 4 })]);
  assert.equal(t.white, 4);
  assert.equal(t.red, 0);
  assert.equal(Object.keys(t).length, 5);
});

test("byVintage fills the years in between and puts non-vintage last", () => {
  const bars = byVintage([row({ vintage: 2018 }), row({ vintage: 2020, type: "white", cellar: 2 }), row({ vintage: null })]);
  assert.deepEqual(bars.map((b) => [b.vintage, b.bottles]), [[2018, 1], [2019, 0], [2020, 2], [null, 1]]);
  assert.equal(bars[2].byType.white, 2);
});

test("overTime runs the total up to this month, filling quiet months", () => {
  const points = overTime([month("2026-01", 5), month("2026-03", 2, 3)], new Date(2026, 3, 15));
  assert.deepEqual(points.map((p) => [p.month, p.total]), [["2026-01", 5], ["2026-02", 5], ["2026-03", 4], ["2026-04", 4]]);
});

test("overTime crosses the year and sums all types and countries of a month", () => {
  const rows = [month("2025-12", 1), { ...month("2025-12", 2), type: "white" as const }, month("2026-01", 0, 1)];
  const points = overTime(rows, new Date(2026, 0, 2));
  assert.deepEqual(points.map((p) => [p.month, p.total, p.added]), [["2025-12", 3, 3], ["2026-01", 2, 0]]);
});

test("finishedLastYear looks at the last 12 months only", () => {
  const rows = [month("2025-01", 10, 4), month("2025-06", 0, 1), month("2026-05", 0, 2)];
  assert.equal(finishedLastYear(overTime(rows, new Date(2026, 4, 1))), 3);
});

test("no data, no points", () => {
  assert.deepEqual(overTime([], new Date()), []);
});

test("cellar value: paid price first, else the AI estimate; open bottles and unknown prices left out", () => {
  const value = cellarValue([
    row({ wine_id: 1, cellar: 2, opened: 1, price: 24.5 }),
    row({ wine_id: 2, cellar: 2, price_estimate: 40 }),
    row({ wine_id: 3, cellar: 1, price: 30, price_estimate: 99 }),
    row({ wine_id: 4, cellar: 3 }),
  ]);
  assert.deepEqual(value, { total: 49 + 80 + 30, estimated: 80, unpriced: 3 });
});
