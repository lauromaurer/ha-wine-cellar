// Pairing sheet (module 3): quick chips that put a word into the question or take it out.
// Plain logic without Svelte, checked by `npm test`.

/** The chips, as translation keys under "pairing.chip.". */
export const PAIRING_CHIPS = ["fish", "meat", "poultry", "cheese", "pasta", "vegetarian", "apero", "dessert"] as const;

function escape(word: string): string {
  return word.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

/** The word on its own (not inside another word), any case; letters include umlauts. */
function wordPattern(word: string): RegExp {
  return new RegExp(`(^|[^\\p{L}])${escape(word)}(?=$|[^\\p{L}])`, "iu");
}

export function hasChip(text: string, word: string): boolean {
  return wordPattern(word).test(text);
}

/** Add the chip's word ("…, Fisch") or, if it is already there, remove it. */
export function toggleChip(text: string, word: string): string {
  if (hasChip(text, word)) {
    return text
      .replace(wordPattern(word), "$1")
      .replace(/\s*,\s*(,\s*)+/g, ", ") // a comma left twice
      .replace(/\s{2,}/g, " ")
      .replace(/^[\s,]+|[\s,]+$/g, "");
  }
  const rest = text.replace(/[\s,]+$/, "");
  return rest ? `${rest}, ${word}` : word;
}
