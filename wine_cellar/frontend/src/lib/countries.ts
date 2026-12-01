// Free-text country ("Schweiz", "Suisse", "CH") → the country's name in the world map
// (world-atlas, English). Uses the browser's own country names, so no list to maintain.

/** world-atlas spells some countries differently from Intl.DisplayNames ("en"). */
const ATLAS_ALIAS: Record<string, string> = {
  "United States": "United States of America",
  "Türkiye": "Turkey",
  "North Macedonia": "Macedonia",
  "Bosnia & Herzegovina": "Bosnia and Herz.",
};

/** Common names the browser does not know. */
const EXTRA: Record<string, string> = {
  usa: "US", amerika: "US", england: "GB", schottland: "GB", "südafrika": "ZA", tschechien: "CZ",
};

const LANGS = ["de", "en", "fr", "it", "es"];
let lookup: Map<string, string> | null = null;

function normalise(text: string): string {
  return text.trim().toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, "");
}

function build(): Map<string, string> {
  const map = new Map<string, string>();
  const english = new Intl.DisplayNames(["en"], { type: "region", fallback: "none" });
  const others = LANGS.map((l) => new Intl.DisplayNames([l], { type: "region", fallback: "none" }));
  const letters = "ABCDEFGHIJKLMNOPQRSTUVWXYZ";
  for (const a of letters) {
    for (const b of letters) {
      const code = a + b;
      const en = english.of(code);
      if (!en) continue;
      const atlas = ATLAS_ALIAS[en] ?? en;
      map.set(normalise(code), atlas);
      for (const names of others) {
        const name = names.of(code);
        if (name) map.set(normalise(name), atlas);
      }
    }
  }
  for (const [word, code] of Object.entries(EXTRA)) {
    const en = english.of(code);
    if (en) map.set(normalise(word), ATLAS_ALIAS[en] ?? en);
  }
  return map;
}

/** The world map's name for this country text, or null if unknown. */
export function atlasCountry(text: string): string | null {
  if (!text.trim()) return null;
  lookup ??= build();
  return lookup.get(normalise(text)) ?? null;
}
