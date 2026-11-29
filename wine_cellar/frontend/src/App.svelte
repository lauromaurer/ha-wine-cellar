<script lang="ts">
  import { api } from "./lib/api";
  import { i18n, LANGS, setLang, t } from "./lib/i18n.svelte";
  import { router } from "./lib/router.svelte";
  import AiSettings from "./routes/AiSettings.svelte";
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
      {#if route.name === "list"}
        <a class="button primary" href="#/add">+ {t("nav.add")}</a>
      {:else}
        <button onclick={() => history.back()}>‹ {t("nav.back")}</button>
      {/if}
    </nav>
  </header>

  {#if route.name === "list"}
    <WineList />
  {:else if route.name === "add"}
    <WineForm />
  {:else if route.name === "edit"}
    {#key route.id}<WineForm wineId={route.id} />{/key}
  {:else if route.name === "wine"}
    {#key route.id}<WineDetail id={route.id} />{/key}
  {:else if route.name === "system"}
    <SystemCheck />
  {:else if route.name === "settings"}
    <AiSettings />
  {/if}

  <footer class="muted">
    <div class="lang" role="group" aria-label={t("lang.label")}>
      {#each LANGS as lang (lang)}
        <button aria-pressed={i18n.lang === lang} onclick={() => setLang(lang)}>{lang.toUpperCase()}</button>
      {/each}
    </div>
    <a href="#/system">{t("nav.system")}</a>
    {#if isAdmin}<a href="#/settings">⚙ {t("nav.settings")}</a>{/if}
    {#if version}<span>{t("app.version", { version })}</span>{/if}
  </footer>
</main>

<style>
  header { display: flex; align-items: center; justify-content: space-between; gap: 12px; margin-bottom: 20px; }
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
