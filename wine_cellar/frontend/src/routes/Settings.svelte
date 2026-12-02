<script lang="ts">
  // Settings (#21): tabs KI · Daten · Info. KI and Daten are for HA administrators (the app
  // checks it again on every request); everyone else only gets Info.
  import { t } from "../lib/i18n.svelte";
  import { type SettingsTab } from "../lib/router.svelte";
  import AiSettings from "./AiSettings.svelte";
  import DataSettings from "./DataSettings.svelte";
  import Info from "./Info.svelte";
  import SystemCheck from "./SystemCheck.svelte";

  let { tab, isAdmin, version }: { tab: SettingsTab; isAdmin: boolean; version: string } = $props();

  const TABS: { tab: SettingsTab; href: string }[] = [
    { tab: "ai", href: "#/settings" },
    { tab: "data", href: "#/settings/data" },
    { tab: "info", href: "#/settings/info" },
  ];
  const shown = $derived(isAdmin ? tab : "info");
</script>

<h2 class="page-title">{isAdmin ? t("settings.page") : t("info.title")}</h2>

{#if isAdmin}
  <nav class="tabs" aria-label={t("settings.page")}>
    {#each TABS as item (item.tab)}
      <a href={item.href} aria-current={shown === item.tab ? "page" : undefined}>{t(`settings.tab.${item.tab}`)}</a>
    {/each}
  </nav>
{/if}

{#if shown === "ai"}
  <AiSettings />
  <div class="check"><SystemCheck /></div>
{:else if shown === "data"}
  <DataSettings />
{:else}
  <Info {version} />
{/if}

<style>
  .page-title { margin: 0 0 12px; font-size: 1.4rem; }
  .tabs { display: flex; gap: 4px; margin-bottom: 16px; padding: 4px; border-radius: 12px; background: var(--surface); border: 1px solid var(--border); }
  .tabs a {
    flex: 1; min-height: 44px; display: grid; place-items: center; border-radius: 9px;
    color: var(--muted); text-decoration: none; font-weight: 600;
  }
  .tabs a[aria-current="page"] { background: var(--wine-soft); color: var(--text); }
  .check { margin-top: 16px; }
</style>
