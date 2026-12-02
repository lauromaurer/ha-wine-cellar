<script lang="ts">
  // Drunk tab: finished bottles, newest first; same toolbar and views as the Wines tab.
  import { api, type BottleRatingSaved, type DrunkBottle, type WineType } from "../lib/api";
  import BottleCards from "../lib/BottleCards.svelte";
  import BottleLine from "../lib/BottleLine.svelte";
  import BottleRating from "../lib/BottleRating.svelte";
  import BottleTable from "../lib/BottleTable.svelte";
  import { t } from "../lib/i18n.svelte";
  import { filterBottles, matchesRating, placesOf, RATING_FILTERS, type BottleItem, type RatingFilter } from "../lib/listFilter";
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
  let ratingFilter = $state<RatingFilter>(null);

  const items = $derived<BottleItem[]>(bottles.map((b) => ({ ...b, at: b.finished_at, by: b.finished_by })));
  const places = $derived(placesOf(items, place));
  const shown = $derived(filterBottles(items, q, type, place).filter((b) => matchesRating(b, ratingFilter)));

  /** A new rating goes into the list the items come from (#17). */
  function rated(saved: BottleRatingSaved): void {
    const b = bottles.find((x) => x.id === saved.bottle_id);
    if (!b) return;
    b.rating = saved.rating;
    b.rating_note = saved.note;
    b.rated_by = saved.rated_by;
  }

  const note = (b: BottleItem) =>
    b.by ? t("drunk.when", { when: formatWhen(b.at), user: b.by }) : t("drunk.whenNoUser", { when: formatWhen(b.at) });
</script>

{#if failed}
  <p class="error" role="alert">
    {t("load.error")} <button class="link" onclick={load}>{t("load.retry")}</button>
  </p>
{:else if loaded && items.length === 0}
  <p class="muted empty">{t("drunk.empty")}</p>
{:else if loaded}
  <ListToolbar tab="drunk" bind:q bind:type bind:place {places}>
    {#snippet extra()}
      <button class="chip" aria-pressed={ratingFilter === null} onclick={() => (ratingFilter = null)}>{t("rating.filterAll")}</button>
      {#each RATING_FILTERS as f (f)}
        <button class="chip" aria-pressed={ratingFilter === f} onclick={() => (ratingFilter = ratingFilter === f ? null : f)}>
          {f === "none" ? t("rating.unrated") : f === 5 ? "★★★★★" : t("rating.atLeast", { stars: "★".repeat(f) })}
        </button>
      {/each}
    {/snippet}
  </ListToolbar>
  {#if shown.length === 0}
    <p class="muted empty">{t("list.emptyFilteredBottles")}</p>
  {:else}
    <p class="muted summary">{t("list.bottleCount", { count: shown.length })}</p>
    {#if listViews.drunk === "cards"}
      <BottleCards items={shown} {note} onrated={rated} />
    {:else if listViews.drunk === "table"}
      <BottleTable items={shown} atLabel={t("table.finishedAt")} />
    {:else}
      <ul class="bottles">
        {#each shown as bottle (bottle.id)}
          <li>
            <BottleLine {bottle} note={note(bottle)} />
            <BottleRating {bottle} onsaved={rated} />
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
  li { display: grid; gap: 8px; padding: 14px 16px; background: var(--surface); border: 1px solid var(--border); border-radius: 14px; }
</style>
