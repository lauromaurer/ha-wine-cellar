<script lang="ts">
  import { api, type Wine, type WineType } from "../lib/api";
  import { t } from "../lib/i18n.svelte";
  import { DRINK_WINDOWS, inWindow, type DrinkWindow } from "../lib/drinkWindow";
  import ListToolbar from "../lib/ListToolbar.svelte";
  import { matchesPlace, placesOf } from "../lib/listFilter";
  import TypeDot from "../lib/TypeDot.svelte";
  import WineCards from "../lib/WineCards.svelte";
  import WineTable from "../lib/WineTable.svelte";
  import { listViews } from "../lib/wineView.svelte";

  let wines = $state<Wine[]>([]);
  let toReview = $state(0);
  // Bottles (not entries) waiting in quick capture.
  api.listCaptures().then((c) => (toReview = c.reduce((sum, x) => sum + x.count, 0)), () => (toReview = 0));
  let q = $state("");
  let type = $state<WineType | null>(null);
  let loaded = $state(false);
  let failed = $state(false);

  // Reload whenever search or filter change; a short delay avoids one request per keystroke.
  $effect(() => {
    const query = q;
    const filter = type;
    const timer = setTimeout(() => load(query, filter), query ? 200 : 0);
    return () => clearTimeout(timer);
  });

  async function load(query: string, filter: WineType | null): Promise<void> {
    try {
      wines = await api.listWines(query, filter);
      failed = false;
    } catch {
      failed = true;
    } finally {
      loaded = true;
    }
  }

  // Drinking window and country/region filter in the browser, on what the server sent.
  let drinkWindow = $state<DrinkWindow | null>(null);
  /** "" = everywhere, "Frankreich" = a country, "Frankreich\tBordeaux" = a region in it. */
  let place = $state("");
  const year = new Date().getFullYear();

  const places = $derived(placesOf(wines, place));
  const shown = $derived(wines.filter((w) => (!drinkWindow || inWindow(w, drinkWindow, year)) && matchesPlace(w, place)));

  const bottles = $derived(shown.reduce((sum, w) => sum + w.bottle_count, 0));
  const filtering = $derived(q !== "" || type !== null || drinkWindow !== null || place !== "");
</script>

{#if toReview}
  <a class="review" href="#/captures">📷 {t("captures.banner", { count: toReview })} ›</a>
{/if}

<ListToolbar tab="wines" bind:q bind:type bind:place {places}>
  {#snippet extra()}
    <button class="chip" aria-pressed={drinkWindow === null} onclick={() => (drinkWindow = null)}>{t("window.all")}</button>
    {#each DRINK_WINDOWS as w (w)}
      <button class="chip" aria-pressed={drinkWindow === w} onclick={() => (drinkWindow = drinkWindow === w ? null : w)}>
        {t(`window.${w}`)}
      </button>
    {/each}
  {/snippet}
</ListToolbar>

{#if failed}
  <p class="error" role="alert">
    {t("load.error")} <button class="link" onclick={() => load(q, type)}>{t("load.retry")}</button>
  </p>
{:else if loaded && shown.length === 0}
  <div class="empty">
    <p class="muted">{filtering ? t("list.emptyFiltered") : t("list.empty")}</p>
    {#if !filtering}<a class="button primary" href="#/add">{t("list.addFirst")}</a>{/if}
  </div>
{:else if shown.length}
  <p class="muted summary">{t("list.summary", { wines: shown.length, bottles })}</p>
  {#if listViews.wines === "cards"}
    <WineCards wines={shown} />
  {:else if listViews.wines === "table"}
    <WineTable wines={shown} />
  {:else}
  <ul class="wines">
    {#each shown as wine (wine.id)}
      <li>
        <a href="#/wine/{wine.id}">
          {#if wine.label_url}
            <span class="thumb">
              <img src={wine.label_url} alt="" loading="lazy" decoding="async" />
              <span class="badge"><TypeDot type={wine.type} size={14} /></span>
            </span>
          {:else}
            <span class="thumb none"><TypeDot type={wine.type} size={18} /></span>
          {/if}
          <span class="text">
            <strong>{wine.producer}</strong>
            <span>{[wine.name, wine.vintage].filter(Boolean).join(" ")}</span>
            <small class="muted">{[wine.region, wine.country].filter(Boolean).join(", ")}</small>
          </span>
          <span class="count">
            {t("list.bottles", { count: wine.bottle_count })}
            {#if wine.opened_count}<small>{t("list.opened", { count: wine.opened_count })}</small>{/if}
          </span>
        </a>
      </li>
    {/each}
  </ul>
  {/if}
{/if}

<style>
  .review {
    display: block; margin-bottom: 14px; padding: 14px 16px; border-radius: 14px;
    background: var(--wine-soft); border: 1px solid var(--wine); color: inherit;
    text-decoration: none; font-weight: 600;
  }
  .summary { font-size: 0.9rem; margin: 0 0 8px; }
  .wines { list-style: none; padding: 0; margin: 0; display: grid; gap: 8px; }
  .wines a {
    display: flex; align-items: center; gap: 14px;
    padding: 14px 16px; min-height: 64px;
    background: var(--surface); border: 1px solid var(--border); border-radius: 14px;
    color: inherit; text-decoration: none;
  }
  .wines a:active { background: var(--wine-soft); }
  .thumb { position: relative; width: 48px; height: 48px; flex: none; display: grid; place-items: center; }
  .thumb img { width: 48px; height: 48px; object-fit: cover; border-radius: 8px; }
  .badge { position: absolute; right: -4px; bottom: -4px; display: flex; border: 2px solid var(--surface); border-radius: 50%; }
  .text { display: grid; flex: 1; min-width: 0; }
  .text > * { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .count { display: grid; justify-items: end; font-variant-numeric: tabular-nums; color: var(--muted); white-space: nowrap; }
  .empty { text-align: center; padding: 48px 0; display: grid; gap: 16px; justify-items: center; }
</style>
