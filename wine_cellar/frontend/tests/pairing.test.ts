import assert from "node:assert/strict";
import { test } from "node:test";
import { hasChip, toggleChip } from "../src/lib/pairing.ts";

test("a chip is added to an empty field", () => {
  assert.equal(toggleChip("", "Fisch"), "Fisch");
});

test("a chip is appended after what was typed, comma separated", () => {
  assert.equal(toggleChip("mit Zitronenbutter", "Fisch"), "mit Zitronenbutter, Fisch");
  assert.equal(toggleChip("Pasta, ", "Käse"), "Pasta, Käse");
});

test("tapping a chip again removes its word and the extra comma", () => {
  assert.equal(toggleChip("Fisch, Pasta", "Fisch"), "Pasta");
  assert.equal(toggleChip("Pasta, Fisch", "Fisch"), "Pasta");
  assert.equal(toggleChip("Fisch", "Fisch"), "");
  assert.equal(toggleChip("Pasta, Fisch, Käse", "Fisch"), "Pasta, Käse");
});

test("a chip counts as chosen when its word is in the text, ignoring case", () => {
  assert.equal(hasChip("gegrillter fisch mit Gemüse", "Fisch"), true);
  assert.equal(hasChip("Fischsuppe", "Fisch"), false);
  assert.equal(hasChip("Käse", "käse"), true);
});

test("removing a typed word keeps the rest of the sentence", () => {
  assert.equal(toggleChip("gegrillter Fisch mit Gemüse", "Fisch"), "gegrillter mit Gemüse");
});
