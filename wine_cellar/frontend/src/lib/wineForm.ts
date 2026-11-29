import type { WineFields, WineType } from "./api";

/** What the wine form inputs hold: text, converted to WineFields only on save. */
export interface WineFormValues {
  producer: string;
  name: string;
  vintage: string;
  type: WineType;
  country: string;
  region: string;
  grapes: string;
  price: string;
  notes: string;
}

export function emptyForm(): WineFormValues {
  return {
    producer: "", name: "", vintage: "", type: "red",
    country: "", region: "", grapes: "", price: "", notes: "",
  };
}

export function formFromWine(wine: WineFields): WineFormValues {
  return {
    producer: wine.producer, name: wine.name, vintage: wine.vintage?.toString() ?? "",
    type: wine.type, country: wine.country, region: wine.region,
    grapes: wine.grapes.join(", "), price: wine.price?.toString() ?? "", notes: wine.notes,
  };
}

/** Fill the form with what the AI read; `onlyEmpty` keeps everything the user already typed. */
export function withReading(
  form: WineFormValues,
  f: Partial<WineFields>,
  onlyEmpty = false,
): WineFormValues {
  const pick = (current: string, found: string | undefined) =>
    onlyEmpty && current.trim() ? current : (found ?? current);
  return {
    ...form,
    producer: pick(form.producer, f.producer),
    name: pick(form.name, f.name),
    vintage: pick(form.vintage, f.vintage?.toString()),
    type: f.type ?? form.type,
    country: pick(form.country, f.country),
    region: pick(form.region, f.region),
    grapes: pick(form.grapes, f.grapes?.join(", ")),
  };
}

export function toFields(form: WineFormValues): WineFields {
  const number = (text: string) => (text.trim() === "" ? null : Number(text.replace(",", ".")));
  return {
    producer: form.producer.trim(),
    name: form.name.trim(),
    vintage: number(form.vintage),
    type: form.type,
    country: form.country.trim(),
    region: form.region.trim(),
    grapes: form.grapes.split(",").map((g) => g.trim()).filter(Boolean),
    price: number(form.price),
    notes: form.notes.trim(),
  };
}
