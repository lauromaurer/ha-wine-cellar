// The wine types in display order. Own file without Svelte, so plain-logic modules
// (and their Node tests) can use it.
import type { WineType } from "./api";

export const WINE_TYPES: WineType[] = ["red", "white", "rose", "sparkling", "sweet"];
