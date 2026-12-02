<script lang="ts">
  import { api } from "./lib/api";
  import { i18n, LANGS, setLang, t } from "./lib/i18n.svelte";
  import { opened, refreshOpened } from "./lib/opened.svelte";
  import { router } from "./lib/router.svelte";
  import PairIcon from "./lib/PairIcon.svelte";
  import PairingSheet from "./lib/PairingSheet.svelte";
  import PrototypeSwitcher from "./lib/PrototypeSwitcher.svelte";
  import TabBar from "./lib/TabBar.svelte";
  import AiSettings from "./routes/AiSettings.svelte";
  import CaptureList from "./routes/CaptureList.svelte";
  import CaptureReview from "./routes/CaptureReview.svelte";
  import Cellar from "./routes/Cellar.svelte";
  import CellarSetup from "./routes/CellarSetup.svelte";
  import DrunkList from "./routes/DrunkList.svelte";
  import OpenedList from "./routes/OpenedList.svelte";
  import QuickCapture from "./routes/QuickCapture.svelte";
  import Stats from "./routes/Stats.svelte";
  import SystemCheck from "./routes/SystemCheck.svelte";
  import WineDetail from "./routes/WineDetail.svelte";
  import WineForm from "./routes/WineForm.svelte";
  import WineList from "./routes/WineList.svelte";

  let version = $state("");
  api.health().then((h) => (version = h.version), () => (version = "?"));

  // Only HA administrators see the AI settings (the app checks it again on every request).
  let isAdmin = $state(false);
  api.me().then((me) => (isAdmin = me.is_admin), () => (isAdmin = false));

  const route = $derived(router.route);
  /** Top-level pages (tabs) get the add button; sub-pages get a back button. */
  const onTab = $derived(route.name === "cellar" || route.name === "list" || route.name === "opened" || route.name === "drunk" || route.name === "stats");

  /** The "Was passt dazu?" pop-up (module 3). */
  let pairing = $state(false);
  // PROTOTYPE: which pairing icon (?icon=A|B|C|D), development builds only.
  const ICONS: [string, string][] = [["A", "A · Sparkle"], ["B", "B · Besteck + ✨"], ["C", "C · Glas + Gabel"], ["D", "D · Sprechblase + ✨"]];
  const pairIcon = import.meta.env.DEV ? (new URLSearchParams(location.search).get("icon") ?? "B") : "B";

  /** The current tab's title, below the icon tab bar. */
  const TAB_TITLES = { wines: "nav.wines", cellar: "nav.cellar", opened: "opened.title", drunk: "drunk.title", stats: "nav.stats" };

  // Keep the Opened badge current: bottles may be opened on another device.
  $effect(() => {
    void router.route;
    refreshOpened();
  });
</script>

<main>
  <header>
    <a class="brand" href="#/">
      <svg class="glass" viewBox="0 0 24 24" aria-hidden="true">
        <path d="M7 3h10l-.6 6.2a4.4 4.4 0 0 1-8.8 0L7 3Zm5 11v5m-3.5 2h7" />
      </svg>
      <h1>{t("app.title")}</h1>
    </a>
    <nav>
      {#if onTab}
        <button class="icon pair" onclick={() => (pairing = true)} aria-label={t("pairing.open")} title={t("pairing.open")}>
          <PairIcon variant={pairIcon} />
        </button>
        <a class="button primary icon" href="#/add" aria-label={t("nav.add")} title={t("nav.add")}>
          <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 5v14M5 12h14" /></svg>
        </a>
      {:else}
        <button onclick={() => history.back()}>‹ {t("nav.back")}</button>
      {/if}
      {#if isAdmin && route.name !== "settings"}
        <a class="button icon" href="#/settings" aria-label={t("nav.settings")} title={t("nav.settings")}>
          <svg viewBox="0 0 24 24" aria-hidden="true">
            <circle cx="12" cy="12" r="3.2" />
            <path d="M19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.8V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z" />
          </svg>
        </a>
      {/if}
    </nav>
  </header>

  <TabBar />
  {#if pairing}<PairingSheet onclose={() => (pairing = false)} />{/if}
  {#if onTab}<h2 class="page-title">{t(TAB_TITLES[router.tab])}</h2>{/if}

  {#if route.name === "cellar"}
    <Cellar {isAdmin} />
  {:else if route.name === "cellarSetup"}
    <CellarSetup />
  {:else if route.name === "list"}
    <WineList />
  {:else if route.name === "opened"}
    <OpenedList />
  {:else if route.name === "drunk"}
    <DrunkList />
  {:else if route.name === "stats"}
    <Stats />
  {:else if route.name === "add"}
    <WineForm />
  {:else if route.name === "edit"}
    {#key route.id}<WineForm wineId={route.id} />{/key}
  {:else if route.name === "wine"}
    {#key route.id}<WineDetail id={route.id} />{/key}
  {:else if route.name === "system"}
    <SystemCheck />
  {:else if route.name === "quick"}
    <QuickCapture />
  {:else if route.name === "captures"}
    <CaptureList />
  {:else if route.name === "capture"}
    {#key route.id}<CaptureReview id={route.id} />{/key}
  {:else if route.name === "settings"}
    <!-- Settings page: AI first; more sections (about, links) can follow. -->
    <h2 class="page-title">{t("settings.page")}</h2>
    <AiSettings />
  {/if}

  <footer class="muted">
    <div class="lang" role="group" aria-label={t("lang.label")}>
      {#each LANGS as lang (lang)}
        <button aria-pressed={i18n.lang === lang} onclick={() => setLang(lang)}>{lang.toUpperCase()}</button>
      {/each}
    </div>
    <a href="#/system">{t("nav.system")}</a>
    {#if version}<span>{t("app.version", { version })}</span>{/if}
  </footer>
  <PrototypeSwitcher param="icon" variants={ICONS} current={pairIcon} />
</main>

<style>
  header { display: flex; align-items: center; justify-content: space-between; gap: 12px; margin-bottom: 14px; }
  header nav { display: flex; gap: 8px; align-items: center; }
  .icon { padding: 0; width: 48px; display: inline-grid; place-items: center; }
  .primary.icon svg { stroke-width: 2.4; stroke-linecap: round; }
  .pair { background: var(--wine-soft); border-color: var(--wine-soft); color: var(--wine); }
  .icon svg { width: 24px; height: 24px; fill: none; stroke: currentColor; stroke-width: 1.6; stroke-linejoin: round; }
  .page-title { margin: 0 0 12px; font-size: 1.4rem; }
  .brand { display: flex; align-items: center; gap: 10px; color: inherit; text-decoration: none; }
  .glass {
    width: 36px; height: 36px; flex: none; fill: none; stroke: var(--wine);
    stroke-width: 1.6; stroke-linecap: round; stroke-linejoin: round;
  }
  h1 { margin: 0; font-size: 1.6rem; letter-spacing: -0.01em; }
  footer {
    margin-top: 32px; display: flex; flex-wrap: wrap; gap: 16px;
    align-items: center; justify-content: center; font-size: 0.9rem;
  }
  footer a { color: inherit; }
  .lang { display: flex; border: 1px solid var(--border); border-radius: 12px; overflow: hidden; }
  .lang button { border: 0; border-radius: 0; min-width: 52px; min-height: 40px; font-weight: 600; }
  .lang button[aria-pressed="true"] { background: var(--wine); color: var(--wine-contrast); }
</style>
