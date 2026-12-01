<script lang="ts">
  // Search, view switch, type chips and country/region filter: the same on the
  // Wines, Opened and Drunk tabs, so they feel familiar. `extra` adds chips in front
  // of the country filter (the Wines tab's drinking window).
  import type { Snippet } from "svelte";
  import type { WineType } from "./api";
  import { t } from "./i18n.svelte";
  import type { Place } from "./listFilter";
  import TypeDot from "./TypeDot.svelte";
  import { WINE_TYPES } from "./wine";
  import { setListView, WINE_VIEWS, listViews, type ListTab } from "./wineView.svelte";

  interface Props {
    tab: ListTab;
    q: string;
    type: WineType | null;
    place: Place;
    places: { country: string; regions: string[] }[];
    extra?: Snippet;
  }
  let { tab, q = $bindable(), type = $bindable(), place = $bindable(), places, extra }: Props = $props();
</script>

<div class="toolbar">
  <div class="search-row">
    <input type="search" placeholder={t("list.search")} bind:value={q} aria-label={t("list.search")} />
    <div class="views" role="group" aria-label={t("view.label")}>
      {#each WINE_VIEWS as view (view)}
        <button
          aria-pressed={listViews[tab] === view}
          onclick={() => setListView(tab, view)}
          title={t(`view.${view}`)}
          aria-label={t(`view.${view}`)}
        >
          <svg viewBox="0 0 24 24" aria-hidden="true">
            {#if view === "list"}
              <path d="M4 6h16M4 12h16M4 18h16" />
            {:else if view === "cards"}
              <rect x="4" y="4" width="7" height="7" rx="1.5" /><rect x="13" y="4" width="7" height="7" rx="1.5" />
              <rect x="4" y="13" width="7" height="7" rx="1.5" /><rect x="13" y="13" width="7" height="7" rx="1.5" />
            {:else}
              <rect x="4" y="5" width="16" height="14" rx="1.5" /><path d="M4 10h16M4 14.5h16M10 10v9" />
            {/if}
          </svg>
        </button>
      {/each}
    </div>
  </div>
  <div class="chips" role="group">
    <button class="chip" aria-pressed={type === null} onclick={() => (type = null)}>{t("list.all")}</button>
    {#each WINE_TYPES as wt (wt)}
      <button class="chip" aria-pressed={type === wt} onclick={() => (type = type === wt ? null : wt)}>
        <TypeDot type={wt} size={12} />{t(`type.${wt}`)}
      </button>
    {/each}
  </div>
  {#if extra || places.length}
    <div class="chips">
      {@render extra?.()}
      {#if places.length}
        <select class="place" class:active={place !== ""} bind:value={place} aria-label={t("place.label")}>
          <option value="">{t("place.all")}</option>
          {#each places as p (p.country)}
            <optgroup label={p.country}>
              <option value={p.country}>{t("place.wholeCountry", { country: p.country })}</option>
              {#each p.regions as region (region)}
                <option value={`${p.country}\t${region}`}>{region}</option>
              {/each}
            </optgroup>
          {/each}
        </select>
      {/if}
    </div>
  {/if}
</div>

<style>
  .toolbar { display: grid; gap: 12px; margin-bottom: 16px; }
  .search-row { display: flex; gap: 10px; align-items: center; }
  .search-row input { flex: 1; min-width: 0; }
  .views { display: flex; flex: none; border: 1px solid var(--border); border-radius: 12px; overflow: hidden; }
  .views button {
    border: none; border-radius: 0; min-width: 44px; min-height: 44px; padding: 0 10px;
    display: grid; place-items: center; background: var(--surface);
  }
  .views button + button { border-left: 1px solid var(--border); }
  .views button[aria-pressed="true"] { background: var(--wine-soft); }
  .views svg { width: 20px; height: 20px; fill: none; stroke: currentColor; stroke-width: 1.8; stroke-linecap: round; }
  .chips { display: flex; gap: 8px; overflow-x: auto; padding-bottom: 2px; scrollbar-width: none; }
  .chips :global(.chip) {
    display: inline-flex; align-items: center; gap: 6px; white-space: nowrap; min-height: 40px; border-radius: 20px; padding: 0 14px;
  }
  .chips :global(.chip[aria-pressed="true"]) { border-color: var(--wine); background: var(--wine-soft); font-weight: 600; }
  .place { flex: none; width: auto; min-height: 40px; border-radius: 20px; padding: 0 14px; }
  .place.active { border-color: var(--wine); background: var(--wine-soft); font-weight: 600; }
</style>
