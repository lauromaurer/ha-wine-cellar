// Run with `npm test` (Node's own test runner; Node strips the types itself).
import assert from "node:assert/strict";
import { test } from "node:test";
import { inWindow } from "../src/lib/drinkWindow.ts";

const YEAR = 2026;
const wine = (drink_from: number | null, drink_until: number | null) => ({ drink_from, drink_until });

test("ready: this year lies inside the window, bounds included", () => {
  assert.equal(inWindow(wine(2024, 2030), "ready", YEAR), true);
  assert.equal(inWindow(wine(2026, 2026), "ready", YEAR), true);
  assert.equal(inWindow(wine(2027, 2030), "ready", YEAR), false);
  assert.equal(inWindow(wine(2020, 2025), "ready", YEAR), false);
});

test("a missing bound counts as open", () => {
  assert.equal(inWindow(wine(null, 2030), "ready", YEAR), true);
  assert.equal(inWindow(wine(2020, null), "ready", YEAR), true);
  assert.equal(inWindow(wine(2028, null), "keep", YEAR), true);
  assert.equal(inWindow(wine(null, 2024), "past", YEAR), true);
});

test("soon: ready and the window ends this year or next", () => {
  assert.equal(inWindow(wine(2020, 2026), "soon", YEAR), true);
  assert.equal(inWindow(wine(2020, 2027), "soon", YEAR), true);
  assert.equal(inWindow(wine(2020, 2028), "soon", YEAR), false);
  assert.equal(inWindow(wine(2020, null), "soon", YEAR), false);
  assert.equal(inWindow(wine(2027, 2027), "soon", YEAR), false); // not ready yet
});

test("keep and past", () => {
  assert.equal(inWindow(wine(2027, 2035), "keep", YEAR), true);
  assert.equal(inWindow(wine(2026, 2035), "keep", YEAR), false);
  assert.equal(inWindow(wine(2015, 2025), "past", YEAR), true);
  assert.equal(inWindow(wine(2015, 2026), "past", YEAR), false);
});

test("a wine without any window matches no group", () => {
  for (const w of ["ready", "soon", "keep", "past"] as const) {
    assert.equal(inWindow(wine(null, null), w, YEAR), false);
  }
});
