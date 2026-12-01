<script lang="ts">
  // Drunk tab: finished bottles, newest first; same toolbar and views as the Wines tab.
  import { api, type DrunkBottle, type WineType } from "../lib/api";
  import BottleCards from "../lib/BottleCards.svelte";
  import BottleLine from "../lib/BottleLine.svelte";
  import BottleTable from "../lib/BottleTable.svelte";
  import { t } from "../lib/i18n.svelte";
  import { filterBottles, placesOf, type BottleItem } from "../lib/listFilter";
  import ListToolbar from "../lib/ListToolbar.svelte";
  import { formatWhen } from "../lib/wine";
  import { listViews } from "../lib/wineView.svelte";

  let bottles = $state<DrunkBottle[]>([]);
  let loaded = $state(false);
  let failed = $state(false);

  async function load(): Promise<void> {
    failed = false;
    try {
      bottles = await api.listDrunk();
    } catch {
      failed = true;
    } finally {
      loaded = true;
    }
  }
  load();

  let q = $state("");
  let type = $state<WineType | null>(null);
  let place = $state("");

  const items = $derived<BottleItem[]>(bottles.map((b) => ({ ...b, at: b.finished_at, by: b.finished_by })));
  const places = $derived(placesOf(items, place));
  const shown = $derived(filterBottles(items, q, type, place));

  const note = (b: BottleItem) =>
    b.by ? t("drunk.when", { when: formatWhen(b.at), user: b.by }) : t("drunk.whenNoUser", { when: formatWhen(b.at) });
</script>

<h2 class="page-title">{t("drunk.title")}</h2>

{#if failed}
  <p class="error" role="alert">
    {t("load.error")} <button class="link" onclick={load}>{t("load.retry")}</button>
  </p>
{:else if loaded && items.length === 0}
  <p class="muted empty">{t("drunk.empty")}</p>
{:else if loaded}
  <ListToolbar tab="drunk" bind:q bind:type bind:place {places} />
  {#if shown.length === 0}
    <p class="muted empty">{t("list.emptyFilteredBottles")}</p>
  {:else}
    <p class="muted summary">{t("list.bottleCount", { count: shown.length })}</p>
    {#if listViews.drunk === "cards"}
      <BottleCards items={shown} {note} />
    {:else if listViews.drunk === "table"}
      <BottleTable items={shown} atLabel={t("table.finishedAt")} />
    {:else}
      <ul class="bottles">
        {#each shown as bottle (bottle.id)}
          <li><BottleLine {bottle} note={note(bottle)} /></li>
        {/each}
      </ul>
    {/if}
  {/if}
{/if}

<style>
  .page-title { margin: 0 0 12px; font-size: 1.4rem; }
  .empty { text-align: center; padding: 48px 0; }
  .summary { font-size: 0.9rem; margin: 0 0 8px; }
  .bottles { list-style: none; padding: 0; margin: 0; display: grid; gap: 8px; }
  li { padding: 14px 16px; background: var(--surface); border: 1px solid var(--border); border-radius: 14px; }
</style>
