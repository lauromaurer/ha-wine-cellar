// All API URLs are relative ("api/...", no leading slash) so they resolve
// under Home Assistant's Ingress prefix.

export type CheckStatus = "ok" | "fail" | "skipped";
export interface Check {
  id: string;
  status: CheckStatus;
  detail: string;
}

export async function getHealth(): Promise<{ status: string; version: string }> {
  const response = await fetch("api/health");
  if (!response.ok) throw new Error(`HTTP ${response.status}`);
  return response.json();
}

export async function runSystemCheck(): Promise<Check[]> {
  const response = await fetch("api/system-check", { method: "POST" });
  if (!response.ok) throw new Error(`HTTP ${response.status}`);
  return (await response.json()).checks;
}
