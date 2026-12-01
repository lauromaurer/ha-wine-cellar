import assert from "node:assert/strict";
import { test } from "node:test";
import { format } from "../src/lib/format.ts";

test("fills placeholders", () => {
  assert.equal(format("{a} · {b}", { a: 1, b: "x" }), "1 · x");
});

test("a missing parameter stays visible", () => {
  assert.equal(format("{a} {b}", { a: 1 }), "1 {b}");
});

test("picks singular for 1, plural otherwise", () => {
  const text = "{wines} {wines|Wein|Weine} · {bottles} {bottles|Flasche|Flaschen}";
  assert.equal(format(text, { wines: 1, bottles: 1 }), "1 Wein · 1 Flasche");
  assert.equal(format(text, { wines: 2, bottles: 0 }), "2 Weine · 0 Flaschen");
});

test("an empty form is allowed", () => {
  assert.equal(format("{n} field{n||s}", { n: 1 }), "1 field");
  assert.equal(format("{n} field{n||s}", { n: 3 }), "3 fields");
});
