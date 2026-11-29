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

export interface Wine extends WineFields {
  id: number;
  bottle_count: number;
  created_at: string;
  /** Relative URL of the label photo, null = no photo yet. */
  label_url: string | null;
}

export interface Bottle {
  id: number;
  size_ml: number;
  added_at: string;
  added_by: string;
}

export interface WineDetail extends Wine {
  bottles: Bottle[];
}

export interface BottlesIn {
  count: number;
  size_ml: number;
}

export type AiStatus = "ok" | "limit" | "failed" | "unavailable";

/** The AI's reading of a capture photo, stored as a draft until the wine is saved. */
export interface LabelReading {
  status: AiStatus;
  draft: string;
  fields: Partial<WineFields>;
  detail: string;
}

export interface FillResult {
  status: AiStatus;
  filled: string[];
  wine: WineDetail;
  detail: string;
}

export class ApiError extends Error {
  constructor(public status: number) {
    super(`HTTP ${status}`);
  }
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const json = typeof init.body === "string";
  const response = await fetch(path, {
    ...init,
    headers: init.headers ?? (json ? { "Content-Type": "application/json" } : undefined),
  });
  if (!response.ok) throw new ApiError(response.status);
  return response.status === 204 ? (undefined as T) : response.json();
}

export const api = {
  health: () => request<{ status: string; version: string }>("api/health"),
  systemCheck: async () =>
    (await request<{ checks: Check[] }>("api/system-check", { method: "POST" })).checks,

  listWines: (q = "", type: WineType | null = null) => {
    const params = new URLSearchParams();
    if (q) params.set("q", q);
    if (type) params.set("type", type);
    return request<Wine[]>(`api/wines?${params}`);
  },
  getWine: (id: number) => request<WineDetail>(`api/wines/${id}`),
  createWine: (wine: WineFields, bottles: BottlesIn, draftLabel: string | null = null) =>
    request<WineDetail>("api/wines", {
      method: "POST",
      body: JSON.stringify({ ...wine, bottles, draft_label: draftLabel }),
    }),
  updateWine: (id: number, wine: WineFields) =>
    request<WineDetail>(`api/wines/${id}`, { method: "PUT", body: JSON.stringify(wine) }),
  deleteWine: (id: number) => request<void>(`api/wines/${id}`, { method: "DELETE" }),
  readLabel: (jpeg: Blob, lang: string) =>
    request<LabelReading>(`api/labels/read?lang=${lang}`, {
      method: "POST",
      body: jpeg,
      headers: { "Content-Type": "image/jpeg" },
    }),
  fillFromLabel: (id: number, lang: string) =>
    request<FillResult>(`api/wines/${id}/label/read?lang=${lang}`, { method: "POST" }),
  uploadLabel: (id: number, jpeg: Blob) =>
    request<WineDetail>(`api/wines/${id}/label`, {
      method: "PUT",
      body: jpeg,
      headers: { "Content-Type": "image/jpeg" },
    }),
};
