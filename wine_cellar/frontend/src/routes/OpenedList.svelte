<script lang="ts">
  // Opened tab: bottles open right now, to put back or finish; same toolbar and views
  // as the Wines tab.
  import type { BottleRatingSaved, WineType } from "../lib/api";
  import BottleCards from "../lib/BottleCards.svelte";
  import BottleLine from "../lib/BottleLine.svelte";
  import BottleRating from "../lib/BottleRating.svelte";
  import BottleTable from "../lib/BottleTable.svelte";
  import { t } from "../lib/i18n.svelte";
  import { filterBottles, placesOf, type BottleItem } from "../lib/listFilter";
  import ListToolbar from "../lib/ListToolbar.svelte";
  import { moveOpened, opened, refreshOpened } from "../lib/opened.svelte";
  import { formatWhen } from "../lib/wine";
  import { listViews } from "../lib/wineView.svelte";

  // App.svelte reloads the list on every page change, this page included.
  let busy = $state<number | null>(null);
  let failed = $state(false);

  async function move(id: number, action: "putBack" | "finish"): Promise<void> {
    if (busy !== null) return;
    busy = id;
    failed = false;
    try {
      await moveOpened(id, action);
    } catch {
      failed = true;
      await refreshOpened();
    } finally {
      busy = null;
    }
  }

  let q = $state("");
  let type = $state<WineType | null>(null);
  let place = $state("");

  const items = $derived<BottleItem[]>(opened.bottles.map((b) => ({ ...b, at: b.opened_at, by: b.opened_by })));
  const places = $derived(placesOf(items, place));
  const shown = $derived(filterBottles(items, q, type, place));

  /** A new rating goes into the list the items come from (#17). */
  function rated(saved: BottleRatingSaved): void {
    const b = opened.bottles.find((x) => x.id === saved.bottle_id);
    if (!b) return;
    b.rating = saved.rating;
    b.rating_note = saved.note;
    b.rated_by = saved.rated_by;
  }

  const note = (b: BottleItem) =>
    b.by ? t("opened.when", { when: formatWhen(b.at), user: b.by }) : t("opened.whenNoUser", { when: formatWhen(b.at) });
</script>

{#snippet actions(bottle: BottleItem)}
  <button onclick={() => move(bottle.id, "putBack")} disabled={busy !== null}>↩ {t("opened.putBack")}</button>
  <button class="primary" onclick={() => move(bottle.id, "finish")} disabled={busy !== null}>✓ {t("opened.finish")}</button>
{/snippet}

{#if opened.failed}
  <p class="error" role="alert">
    {t("load.error")} <button class="link" onclick={refreshOpened}>{t("load.retry")}</button>
  </p>
{:else if opened.loaded && items.length === 0}
  <p class="muted empty">{t("opened.empty")}</p>
{:else if opened.loaded}
  {#if failed}<p class="error" role="alert">{t("opened.error")}</p>{/if}
  <ListToolbar tab="opened" bind:q bind:type bind:place {places} />
  {#if shown.length === 0}
    <p class="muted empty">{t("list.emptyFilteredBottles")}</p>
  {:else}
    <p class="muted summary">{t("list.bottleCount", { count: shown.length })}</p>
    {#if listViews.opened === "cards"}
      <BottleCards items={shown} {note} {actions} onrated={rated} />
    {:else if listViews.opened === "table"}
      <BottleTable items={shown} atLabel={t("table.openedAt")} {actions} />
    {:else}
      <ul class="bottles">
        {#each shown as bottle (bottle.id)}
          <li>
            <div class="main">
              <BottleLine {bottle} note={note(bottle)} />
              <BottleRating {bottle} onsaved={rated} />
            </div>
            <div class="actions">{@render actions(bottle)}</div>
          </li>
        {/each}
      </ul>
    {/if}
  {/if}
{/if}

<style>
  .empty { text-align: center; padding: 48px 0; }
  .summary { font-size: 0.9rem; margin: 0 0 8px; }
  .bottles { list-style: none; padding: 0; margin: 0; display: grid; gap: 8px; }
  li {
    display: grid; gap: 12px; padding: 14px 16px;
    background: var(--surface); border: 1px solid var(--border); border-radius: 14px;
  }
  .main { display: grid; gap: 8px; min-width: 0; }
  .actions { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }
  /* iPad landscape: actions beside the wine, not below it. */
  @media (min-width: 640px) {
    li { grid-template-columns: 1fr auto; align-items: center; }
    .actions { grid-template-columns: auto auto; }
  }
</style>
