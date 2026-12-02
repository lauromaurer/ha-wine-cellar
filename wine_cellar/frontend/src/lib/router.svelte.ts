// Hash routing (#/wine/5): works inside Home Assistant's Ingress iframe,
// and the browser back button / iPad back swipe behaves as expected.

export type Route =
  | { name: "list" }
  | { name: "cellar"; wineId: number | null }
  | { name: "cellarSetup" }
  | { name: "opened" }
  | { name: "drunk" }
  | { name: "stats" }
  | { name: "add" }
  | { name: "wine"; id: number }
  | { name: "edit"; id: number }
  | { name: "system" }
  | { name: "settings" }
  | { name: "quick" }
  | { name: "captures" }
  | { name: "capture"; id: number };

function parse(hash: string): Route {
  const parts = hash.replace(/^#\/?/, "").split("/").filter(Boolean);
  const id = Number(parts[1]);
  if (parts[0] === "add") return { name: "add" };
  if (parts[0] === "opened") return { name: "opened" };
  if (parts[0] === "drunk") return { name: "drunk" };
  if (parts[0] === "stats") return { name: "stats" };
  if (parts[0] === "cellar") {
    if (parts[1] === "setup") return { name: "cellarSetup" };
    // "#/cellar/wine/12": the Keller tab with Wine 12's Bottles highlighted (from pairing).
    const wineId = parts[1] === "wine" ? Number(parts[2]) : NaN;
    return { name: "cellar", wineId: Number.isInteger(wineId) ? wineId : null };
  }
  if (parts[0] === "system") return { name: "system" };
  if (parts[0] === "settings") return { name: "settings" };
  if (parts[0] === "quick") return { name: "quick" };
  if (parts[0] === "captures") {
    return Number.isInteger(id) ? { name: "capture", id } : { name: "captures" };
  }
  if (parts[0] === "wine" && Number.isInteger(id)) {
    return parts[2] === "edit" ? { name: "edit", id } : { name: "wine", id };
  }
  return { name: "list" };
}

/** The top-level areas shown as tabs. Sub-pages (wine, capture, settings ...) have none. */
export type Tab = "cellar" | "wines" | "opened" | "drunk" | "stats";

function tabOf(route: Route): Tab | null {
  if (route.name === "cellar" || route.name === "cellarSetup") return "cellar";
  if (route.name === "list") return "wines";
  if (route.name === "opened") return "opened";
  if (route.name === "drunk") return "drunk";
  if (route.name === "stats") return "stats";
  return null;
}

const initial = parse(location.hash);

/** `tab` is the area the user is in; it stays set while they visit a sub-page from there. */
export const router = $state<{ route: Route; tab: Tab }>({
  route: initial,
  tab: tabOf(initial) ?? "wines",
});

window.addEventListener("hashchange", () => {
  router.route = parse(location.hash);
  router.tab = tabOf(router.route) ?? router.tab;
  window.scrollTo(0, 0);
});

export function go(path: string): void {
  location.hash = path;
}
