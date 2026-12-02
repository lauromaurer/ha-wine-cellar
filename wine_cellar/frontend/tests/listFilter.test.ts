import assert from "node:assert/strict";
import { test } from "node:test";
import { filterBottles, matchesPlace, matchesRating, matchesText, placesOf, sortBottles, type BottleItem } from "../src/lib/listFilter.ts";

function bottle(over: Partial<BottleItem>): BottleItem {
  return {
    id: 1, wine_id: 1, size_ml: 750, producer: "Gantenbein", name: "Pinot Noir", vintage: 2021, type: "red",
    country: "Schweiz", region: "Graubünden", label_url: null, at: "2026-05-01 18:00:00", by: "Lauro",
    rating: null, rating_note: "", rated_by: "", ...over,
  };
}

test("place: everywhere, a whole country, or one region", () => {
  const b = bottle({});
  assert.equal(matchesPlace(b, ""), true);
  assert.equal(matchesPlace(b, "Schweiz"), true);
  assert.equal(matchesPlace(b, "Schweiz\tGraubünden"), true);
  assert.equal(matchesPlace(b, "Schweiz\tWallis"), false);
  assert.equal(matchesPlace(b, "Italien"), false);
});

test("placesOf lists countries with their regions, sorted, without empty countries", () => {
  const items = [
    { country: "Schweiz", region: "Wallis" },
    { country: "Italien", region: "" },
    { country: "Schweiz", region: "Graubünden" },
    { country: "", region: "Irgendwo" },
  ];
  assert.deepEqual(placesOf(items), [
    { country: "Italien", regions: [] },
    { country: "Schweiz", regions: ["Graubünden", "Wallis"] },
  ]);
});

test("placesOf keeps the chosen place even when no item has it any more", () => {
  assert.deepEqual(placesOf([], "Frankreich\tLoire"), [{ country: "Frankreich", regions: ["Loire"] }]);
});

test("text search: every word, any field, accents and case ignored", () => {
  const b = bottle({});
  assert.equal(matchesText(b, ""), true);
  assert.equal(matchesText(b, "pinot graubunden"), true);
  assert.equal(matchesText(b, "2021"), true);
  assert.equal(matchesText(b, "pinot wallis"), false);
});

test("sorting bottles: by date, newest first, empty vintages last both ways", () => {
  const items = [
    bottle({ id: 1, at: "2026-01-01 10:00:00", vintage: null }),
    bottle({ id: 2, at: "2026-03-01 10:00:00", vintage: 2015 }),
    bottle({ id: 3, at: "2026-02-01 10:00:00", vintage: 2019 }),
  ];
  assert.deepEqual(sortBottles(items, "at", false).map((b) => b.id), [2, 3, 1]);
  assert.deepEqual(sortBottles(items, "vintage", true).map((b) => b.id), [2, 3, 1]);
  assert.deepEqual(sortBottles(items, "vintage", false).map((b) => b.id), [3, 2, 1]);
});

test("filterBottles combines search, type and place", () => {
  const items = [
    bottle({ id: 1 }),
    bottle({ id: 2, type: "white", name: "Fendant", region: "Wallis" }),
    bottle({ id: 3, type: "white", country: "Italien", region: "Piemont", producer: "Gaja" }),
  ];
  assert.deepEqual(filterBottles(items, "", "white", "").map((b) => b.id), [2, 3]);
  assert.deepEqual(filterBottles(items, "", "white", "Schweiz").map((b) => b.id), [2]);
  assert.deepEqual(filterBottles(items, "gaja", null, "").map((b) => b.id), [3]);
});

test("sorting by rating: best first, unrated bottles last", () => {
  const items = [bottle({ id: 1, rating: 3 }), bottle({ id: 2, rating: null }), bottle({ id: 3, rating: 5 })];
  assert.deepEqual(sortBottles(items, "rating", false).map((b) => b.id), [3, 1, 2]);
});

test("stars filter: at least that many stars, or only unrated", () => {
  const items = [bottle({ id: 1, rating: 5 }), bottle({ id: 2, rating: 4 }), bottle({ id: 3, rating: 2 }), bottle({ id: 4 })];
  const ids = (f: Parameters<typeof matchesRating>[1]) => items.filter((b) => matchesRating(b, f)).map((b) => b.id);
  assert.deepEqual(ids(null), [1, 2, 3, 4]);
  assert.deepEqual(ids(5), [1]);
  assert.deepEqual(ids(4), [1, 2]);
  assert.deepEqual(ids(3), [1, 2]);
  assert.deepEqual(ids("none"), [4]);
});
