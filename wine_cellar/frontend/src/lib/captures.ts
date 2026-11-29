import type { Capture, WineFields } from "./api";

/** True while the AI has not finished with this pending capture yet. */
export function stillReading(capture: Capture): boolean {
  return capture.status === "pending" || capture.status === "reading";
}

/** "Producer Name Vintage", skipping what is empty. */
export function wineTitle(wine: Partial<Pick<WineFields, "producer" | "name" | "vintage">>): string {
  return [wine.producer, wine.name, wine.vintage].filter(Boolean).join(" ");
}
