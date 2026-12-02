// All API URLs are relative ("api/...", no leading slash) so they resolve
// under Home Assistant's Ingress prefix.

export type CheckStatus = "ok" | "fail" | "skipped";
export interface Check {
  id: string;
  status: CheckStatus;
  detail: string;
}

export type WineType = "red" | "white" | "rose" | "sparkling" | "sweet";

/** The editable fields of a Wine (see GLOSSARY.md). */
export interface WineFields {
  producer: string;
  name: string;
  vintage: number | null;
  type: WineType;
  country: string;
  region: string;
  grapes: string[];
  price: number | null;
  notes: string;
}

export type ProfileStatus = "pending" | "ok" | "failed" | "limit" | "unavailable";

/** What a Wine tastes like and goes with (see GLOSSARY.md), in German and English. */
export interface Profile {
  body: number | null;
  acidity: number | null;
  tannin: number | null;
  sweetness: number | null;
  aromas: { de: string[]; en: string[] };
  food: { de: string[]; en: string[] };
  summary: { de: string; en: string };
  /** The AI's rough retail price estimate in CHF, not what was paid. */
  price_chf: { low: number; high: number } | null;
}

export interface Wine extends WineFields {
  id: number;
  /** Bottles in the cellar only (not opened, not drunk). */
  bottle_count: number;
  opened_count: number;
  created_at: string;
  /** Relative URL of the label photo, null = no photo yet. */
  label_url: string | null;
  back_label_url: string | null;
  profile: Profile | null;
  profile_status: ProfileStatus | null;
  drink_from: number | null;
  drink_until: number | null;
}

export interface Bottle {
  id: number;
  size_ml: number;
  added_at: string;
  added_by: string;
  /** Where it lies (ADR 0003): a Rack and Row, a Box, or all null = not placed. */
  rack_id: number | null;
  rack_name: string | null;
  rack_row: number | null;
  box_id: number | null;
  box_name: string | null;
}

/** One rated Bottle of a Wine (#18). */
export interface WineRating {
  bottle_id: number;
  rating: number;
  note: string;
  rated_by: string;
  rated_at: string;
}

export interface WineDetail extends Wine {
  /** In the cellar only. */
  bottles: Bottle[];
  /** Rated Bottles (opened or drunk), newest first; average stars, null = none yet. */
  ratings: WineRating[];
  rating_avg: number | null;
}

/** An opened Bottle (see GLOSSARY.md) with what the Opened tab shows of its Wine. */
export interface OpenedBottle {
  id: number;
  wine_id: number;
  size_ml: number;
  opened_at: string;
  opened_by: string;
  producer: string;
  name: string;
  vintage: number | null;
  type: WineType;
  country: string;
  region: string;
  label_url: string | null;
  /** 1-5 stars, null = not rated (#17). */
  rating: number | null;
  rating_note: string;
  rated_by: string;
}

/** A drunk (finished) Bottle with what the Drunk tab shows of its Wine. */
export interface DrunkBottle {
  id: number;
  wine_id: number;
  size_ml: number;
  finished_at: string;
  finished_by: string;
  producer: string;
  name: string;
  vintage: number | null;
  type: WineType;
  country: string;
  region: string;
  label_url: string | null;
  /** 1-5 stars, null = not rated (#17). */
  rating: number | null;
  rating_note: string;
  rated_by: string;
}

/** A Rack (see GLOSSARY.md): numbered Rows from 1 at the top, each for `per_row` Bottles. */
export interface Rack {
  id: number;
  name: string;
  rows: number;
  per_row: number;
  sort: number;
}

/** A Box (see GLOSSARY.md): Bottles of exactly one Wine, up to its capacity. */
export interface Box {
  id: number;
  name: string;
  wine_id: number;
  capacity: number;
  sort: number;
}

/** A Bottle in the cellar with what the cellar view shows of its Wine. */
export interface CellarBottle {
  id: number;
  wine_id: number;
  size_ml: number;
  producer: string;
  name: string;
  vintage: number | null;
  type: WineType;
  label_url: string | null;
  drink_from: number | null;
  drink_until: number | null;
}

export interface RackView extends Rack {
  /** One list per Row, Row 1 (top) first. */
  bottles: CellarBottle[][];
}

export interface BoxView extends Box {
  producer: string;
  wine_name: string;
  vintage: number | null;
  type: WineType;
  bottles: CellarBottle[];
}

export interface Cellar {
  racks: RackView[];
  boxes: BoxView[];
  /** In the cellar, but without a place yet. */
  not_placed: CellarBottle[];
}

/** Where to put a Bottle; an empty object takes it out of its place. */
export type Place = { rack_id: number; row: number } | { box_id: number } | Record<string, never>;

export interface RackChange {
  name: string;
  rows: number;
  per_row: number;
}

export interface BoxChange {
  name: string;
  wine_id: number;
  capacity: number;
}

export interface BottlesIn {
  count: number;
  size_ml: number;
}

export type LabelSide = "front" | "back";

export type AiStatus = "ok" | "limit" | "failed" | "unavailable";

/** A Profile with its Drinking window, written during capture. */
export interface ProfileDraft {
  profile: Profile;
  drink_from: number | null;
  drink_until: number | null;
}

/** An existing Wine that a capture is the same as (see GLOSSARY.md). */
export interface Duplicate {
  id: number;
  producer: string;
  name: string;
  vintage: number | null;
  bottle_count: number;
}

/** The AI's count of a Rack photo; rows, per_row and confidence are null unless status is "ok". */
export interface RackProposal {
  status: AiStatus;
  rows: number | null;
  per_row: number | null;
  confidence: "high" | "medium" | "low" | null;
  detail: string;
}

/** The AI's reading of a bottle's label photos (drafts until the wine is saved), with profile. */
export interface LabelReading {
  status: AiStatus;
  fields: Partial<WineFields>;
  profile: ProfileDraft | null;
  duplicate: Duplicate | null;
  detail: string;
}

export type CaptureStatus = "pending" | "reading" | "ready" | "failed" | "limit" | "unavailable";

/** A pending capture from quick capture: photos + quantity, read by the AI in the background. */
export interface Capture {
  id: number;
  status: CaptureStatus;
  count: number;
  size_ml: number;
  created_at: string;
  label_url: string;
  back_label_url: string | null;
  fields: Partial<WineFields>;
  profile: ProfileDraft | null;
  detail: string;
  duplicate: Duplicate | null;
}

export interface FillResult {
  status: AiStatus;
  filled: string[];
  wine: WineDetail;
  detail: string;
}

export type AiProvider = "ha" | "anthropic";

export interface AiSettings {
  /** Off (#22): no AI call at all. */
  enabled: boolean;
  provider: AiProvider;
  anthropic_model: string;
  /** e.g. "sk-ant-…1234"; the key itself never comes back from the app. */
  anthropic_key_hint: string | null;
  calls_today: number;
  daily_limit: number;
}

export interface AiSettingsChange {
  enabled: boolean;
  provider: AiProvider;
  anthropic_model: string;
  /** Only when the user typed a new key; otherwise the stored key is kept. */
  anthropic_api_key?: string;
}

export class ApiError extends Error {
  /** `detail` is the app's reason, e.g. "row_full" (see locales: error.*). */
  constructor(
    public status: number,
    public detail: string = "",
  ) {
    super(`HTTP ${status}`);
  }
}

async function errorDetail(response: Response): Promise<string> {
  try {
    const body = await response.json();
    return typeof body?.detail === "string" ? body.detail : "";
  } catch {
    return "";
  }
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const json = typeof init.body === "string";
  const response = await fetch(path, {
    ...init,
    headers: init.headers ?? (json ? { "Content-Type": "application/json" } : undefined),
  });
  if (!response.ok) throw new ApiError(response.status, await errorDetail(response));
  return response.status === 204 ? (undefined as T) : response.json();
}

/** Statistics (#9): wines with stock, and bottles added/finished per month, type and country. */
export interface StockRow {
  wine_id: number;
  producer: string;
  name: string;
  type: WineType;
  country: string;
  region: string;
  vintage: number | null;
  cellar: number;
  opened: number;
  /** Paid per bottle; else the middle of the AI's price range (CHF); null = unknown. */
  price: number | null;
  price_estimate: number | null;
}
export interface MonthRow {
  month: string; // "YYYY-MM"
  type: WineType;
  country: string;
  added: number;
  finished: number;
}
export interface Stats {
  stock: StockRow[];
  timeline: MonthRow[];
}

/** Pairing (module 3): where Bottles of a picked Wine lie. */
export interface PairingPlace {
  rack_id: number | null;
  rack: string | null;
  row: number | null;
  box_id: number | null;
  box: string | null;
  count: number;
}
export interface PairingPick {
  wine_id: number;
  producer: string;
  name: string;
  vintage: number | null;
  type: WineType;
  label_url: string | null;
  taste: string;
  why: string;
  rule: string;
  /** Bottles in the cellar. */
  cellar: number;
  places: PairingPlace[];
  not_placed: number;
}
/** "empty" = no Bottle in the cellar (no AI call); the rest as for other AI calls. */
export type PairingStatus = AiStatus | "empty";
export interface PairingAnswer {
  status: PairingStatus;
  picks: PairingPick[];
  detail: string;
  /** The saved history entry (#14); null when nothing was saved (failure, limit ...). */
  id: number | null;
}
/** An earlier question in the shared pairing history. */
export interface PairingEntry {
  id: number;
  asked_at: string;
  asked_by: string;
  question: string;
}
/** An earlier answer, with today's locations and counts. */
export interface SavedPairing extends PairingEntry {
  picks: PairingPick[];
}

/** A Bottle's rating as saved (#17). */
export interface BottleRatingSaved {
  bottle_id: number;
  rating: number | null;
  note: string;
  rated_by: string;
  rated_at: string | null;
}

/** What a checked backup contains (#24); nothing is changed yet. */
export interface RestoreSummary {
  created: string;
  version: string;
  wines: number;
  bottles: number;
  photos: number;
}
export interface RestoreResult {
  wines: number;
  bottles: number;
  photos: number;
  /** The safety copy of the state before, in /data/restore-safety. */
  safety: string;
}

export const api = {
  restoreCheck: (zip: Blob) =>
    request<RestoreSummary>("api/restore/check", { method: "POST", body: zip, headers: { "Content-Type": "application/zip" } }),
  restoreApply: () => request<RestoreResult>("api/restore/apply", { method: "POST" }),
  restoreCancel: () => request<void>("api/restore/pending", { method: "DELETE" }),
  changelog: async () => (await request<{ markdown: string }>("api/changelog")).markdown,
  rateBottle: (bottleId: number, rating: number | null, note = "") =>
    request<BottleRatingSaved>(`api/bottles/${bottleId}/rating`, {
      method: "PUT",
      body: JSON.stringify({ rating, note }),
    }),
  pair: (question: string, lang: string) =>
    request<PairingAnswer>("api/pairing", { method: "POST", body: JSON.stringify({ question, lang }) }),
  pairingHistory: () => request<PairingEntry[]>("api/pairings"),
  savedPairing: (id: number) => request<SavedPairing>(`api/pairings/${id}`),
  deletePairing: (id: number) => request<void>(`api/pairings/${id}`, { method: "DELETE" }),
  getStats: () => request<Stats>("api/stats"),
  health: () => request<{ status: string; version: string }>("api/health"),
  me: () => request<{ is_admin: boolean }>("api/me"),
  getAiSettings: () => request<AiSettings>("api/ai-settings"),
  aiStatus: () => request<{ enabled: boolean }>("api/ai-status"),
  saveAiSettings: (change: AiSettingsChange) =>
    request<AiSettings>("api/ai-settings", { method: "PUT", body: JSON.stringify(change) }),
  testAi: () =>
    request<{ status: AiStatus; detail: string }>("api/ai-settings/test", { method: "POST" }),
  systemCheck: async () =>
    (await request<{ checks: Check[] }>("api/system-check", { method: "POST" })).checks,

  listWines: (q = "", type: WineType | null = null) => {
    const params = new URLSearchParams();
    if (q) params.set("q", q);
    if (type) params.set("type", type);
    return request<Wine[]>(`api/wines?${params}`);
  },
  getWine: (id: number) => request<WineDetail>(`api/wines/${id}`),
  createWine: (
    wine: WineFields,
    bottles: BottlesIn,
    drafts: { front: string | null; back: string | null },
    lang: string,
    profile: ProfileDraft | null = null,
  ) =>
    request<WineDetail>(`api/wines?lang=${lang}`, {
      method: "POST",
      body: JSON.stringify({
        ...wine,
        bottles,
        draft_label: drafts.front,
        draft_back_label: drafts.back,
        profile,
      }),
    }),
  updateWine: (id: number, wine: WineFields) =>
    request<WineDetail>(`api/wines/${id}`, { method: "PUT", body: JSON.stringify(wine) }),
  findDuplicate: (producer: string, name: string, vintage: number | null) => {
    const params = new URLSearchParams({ producer, name });
    if (vintage !== null) params.set("vintage", String(vintage));
    return request<Duplicate | null>(`api/wines/duplicate?${params}`);
  },
  addBottles: (id: number, bottles: BottlesIn) =>
    request<WineDetail>(`api/wines/${id}/bottles`, { method: "POST", body: JSON.stringify(bottles) }),

  // Bottle state: open, put back, finish
  openBottle: (wineId: number) =>
    request<WineDetail>(`api/wines/${wineId}/open`, { method: "POST" }),
  listOpened: () => request<OpenedBottle[]>("api/bottles/opened"),
  listDrunk: () => request<DrunkBottle[]>("api/bottles/drunk"),
  putBack: (bottleId: number) =>
    request<OpenedBottle[]>(`api/bottles/${bottleId}/put-back`, { method: "POST" }),
  finishBottle: (bottleId: number) =>
    request<OpenedBottle[]>(`api/bottles/${bottleId}/finish`, { method: "POST" }),

  openBottleById: (bottleId: number) =>
    request<OpenedBottle[]>(`api/bottles/${bottleId}/open`, { method: "POST" }),

  // Cellar: layout (admins only) and where bottles lie
  getCellar: () => request<Cellar>("api/cellar"),
  placeBottle: (bottleId: number, place: Place) =>
    request<Cellar>(`api/bottles/${bottleId}/location`, { method: "PUT", body: JSON.stringify(place) }),
  createRack: (rack: { rows: number; per_row: number; name?: string }) =>
    request<Rack>("api/racks", { method: "POST", body: JSON.stringify(rack) }),
  /** One AI call: count the Rows and Bottles per Row on a photo (a draft). Saves nothing. */
  rackFromPhoto: (draft: string) =>
    request<RackProposal>("api/racks/from-photo", { method: "POST", body: JSON.stringify({ draft }) }),
  updateRack: (id: number, rack: RackChange) =>
    request<Rack>(`api/racks/${id}`, { method: "PUT", body: JSON.stringify(rack) }),
  deleteRack: (id: number) => request<void>(`api/racks/${id}`, { method: "DELETE" }),
  orderRacks: (ids: number[]) =>
    request<Cellar>("api/racks/order", { method: "PUT", body: JSON.stringify({ ids }) }),
  createBox: (box: BoxChange) => request<Box>("api/boxes", { method: "POST", body: JSON.stringify(box) }),
  updateBox: (id: number, box: BoxChange) =>
    request<Box>(`api/boxes/${id}`, { method: "PUT", body: JSON.stringify(box) }),
  deleteBox: (id: number) => request<void>(`api/boxes/${id}`, { method: "DELETE" }),
  orderBoxes: (ids: number[]) =>
    request<Cellar>("api/boxes/order", { method: "PUT", body: JSON.stringify({ ids }) }),

  // Quick capture
  createCapture: (front: string, back: string | null, bottles: BottlesIn, lang: string) =>
    request<Capture>(`api/captures?lang=${lang}`, {
      method: "POST",
      body: JSON.stringify({ front, back, ...bottles }),
    }),
  listCaptures: () => request<Capture[]>("api/captures"),
  getCapture: (id: number) => request<Capture>(`api/captures/${id}`),
  retryAllCaptures: () => request<Capture[]>("api/captures/retry-all", { method: "POST" }),
  retryCapture: (id: number) => request<Capture>(`api/captures/${id}/retry`, { method: "POST" }),
  saveCapture: (id: number, wine: WineFields, bottles: BottlesIn) =>
    request<WineDetail>(`api/captures/${id}/save`, {
      method: "POST",
      body: JSON.stringify({ ...wine, bottles }),
    }),
  addCaptureTo: (id: number, wineId: number, bottles: BottlesIn) =>
    request<WineDetail>(`api/captures/${id}/add-to/${wineId}`, {
      method: "POST",
      body: JSON.stringify(bottles),
    }),
  deleteCapture: (id: number) => request<void>(`api/captures/${id}`, { method: "DELETE" }),

  requestProfile: (id: number, lang: string) =>
    request<WineDetail>(`api/wines/${id}/profile?lang=${lang}`, { method: "POST" }),
  deleteWine: (id: number) => request<void>(`api/wines/${id}`, { method: "DELETE" }),
  /** Capture step 1: store a photo (front or back), no AI call. */
  uploadDraft: async (jpeg: Blob) =>
    (
      await request<{ draft: string }>("api/labels/drafts", {
        method: "POST",
        body: jpeg,
        headers: { "Content-Type": "image/jpeg" },
      })
    ).draft,
  /** Capture step 2: one AI call reading all photos of the bottle (front first). */
  readLabels: (drafts: string[], lang: string) =>
    request<LabelReading>(`api/labels/read?lang=${lang}`, {
      method: "POST",
      body: JSON.stringify({ drafts }),
    }),
  fillFromLabel: (id: number, lang: string) =>
    request<FillResult>(`api/wines/${id}/label/read?lang=${lang}`, { method: "POST" }),
  uploadLabel: (id: number, jpeg: Blob, side: LabelSide = "front") =>
    request<WineDetail>(`api/wines/${id}/label?side=${side}`, {
      method: "PUT",
      body: jpeg,
      headers: { "Content-Type": "image/jpeg" },
    }),
};
