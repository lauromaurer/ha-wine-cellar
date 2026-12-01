// Hash routing (#/wine/5): works inside Home Assistant's Ingress iframe,
// and the browser back button / iPad back swipe behaves as expected.

export type Route =
  | { name: "list" }
  | { name: "cellar" }
  | { name: "cellarSetup" }
  | { name: "opened" }
  | { name: "drunk" }
  | { name: "stats"; variant: string }
  | { name: "add" }
  | { name: "wine"; id: number }
  | { name: "edit"; id: number }
  | { name: "system" }
  | { name: "settings" }
  | { name: "quick" }
  | { name: "captures" }
  | { name: "capture"; id: number };

function parse(hash: string): Route {
  const [path, query = ""] = hash.replace(/^#\/?/, "").split("?");
  const parts = path.split("/").filter(Boolean);
  const id = Number(parts[1]);
  if (parts[0] === "add") return { name: "add" };
  if (parts[0] === "opened") return { name: "opened" };
  if (parts[0] === "drunk") return { name: "drunk" };
  // PROTOTYPE (#9): ?v=A|B|C picks the design variant.
  if (parts[0] === "stats") return { name: "stats", variant: new URLSearchParams(query).get("v") ?? "A" };
  if (parts[0] === "cellar") return parts[1] === "setup" ? { name: "cellarSetup" } : { name: "cellar" };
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

let keepScroll = false;

/** Change the URL without jumping to the top (e.g. switching a view on the same page). */
export function replaceKeepingScroll(path: string): void {
  keepScroll = true;
  location.replace(`#${path}`);
}

window.addEventListener("hashchange", () => {
  router.route = parse(location.hash);
  router.tab = tabOf(router.route) ?? router.tab;
  if (!keepScroll) window.scrollTo(0, 0);
  keepScroll = false;
});

export function go(path: string): void {
  location.hash = path;
}
