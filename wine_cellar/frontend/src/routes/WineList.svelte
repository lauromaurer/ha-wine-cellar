<script lang="ts">
  import { api, type Wine, type WineType } from "../lib/api";
  import { t } from "../lib/i18n.svelte";
  import { DRINK_WINDOWS, inWindow, type DrinkWindow } from "../lib/drinkWindow";
  import TypeDot from "../lib/TypeDot.svelte";
  import { WINE_TYPES } from "../lib/wine";
  import WineCards from "../lib/WineCards.svelte";
  import WineTable from "../lib/WineTable.svelte";
  import { setWineView, WINE_VIEWS, wineView } from "../lib/wineView.svelte";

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

  /** Countries with their regions, from the wines in the list (the chosen place always stays). */
  const places = $derived.by(() => {
    const map = new Map<string, Set<string>>();
    for (const w of wines) {
      if (!w.country) continue;
      if (!map.has(w.country)) map.set(w.country, new Set());
      if (w.region) map.get(w.country)!.add(w.region);
    }
    const [c, r] = place.split("\t");
    if (c && !map.has(c)) map.set(c, new Set());
    if (r) map.get(c)!.add(r);
    const byName = (a: string, b: string) => a.localeCompare(b, "de-CH");
    return [...map].sort(([a], [b]) => byName(a, b)).map(([country, regions]) => ({
      country,
      regions: [...regions].sort(byName),
    }));
  });

  const shown = $derived.by(() => {
    const [country, region] = place.split("\t");
    return wines.filter(
      (w) =>
        (!drinkWindow || inWindow(w, drinkWindow, year)) &&
        (!country || w.country === country) &&
        (!region || w.region === region),
    );
  });

  const bottles = $derived(shown.reduce((sum, w) => sum + w.bottle_count, 0));
  const filtering = $derived(q !== "" || type !== null || drinkWindow !== null || place !== "");
</script>

{#if toReview}
  <a class="review" href="#/captures">📷 {t("captures.banner", { count: toReview })} ›</a>
{/if}

<div class="toolbar">
  <div class="search-row">
    <input type="search" placeholder={t("list.search")} bind:value={q} aria-label={t("list.search")} />
    <div class="views" role="group" aria-label={t("view.label")}>
      {#each WINE_VIEWS as view (view)}
        <button
          aria-pressed={wineView.current === view}
          onclick={() => setWineView(view)}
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
  <div class="chips" role="group" aria-label={t("window.label")}>
    <button class="chip" aria-pressed={drinkWindow === null} onclick={() => (drinkWindow = null)}>{t("list.all")}</button>
    {#each DRINK_WINDOWS as w (w)}
      <button class="chip" aria-pressed={drinkWindow === w} onclick={() => (drinkWindow = drinkWindow === w ? null : w)}>
        {t(`window.${w}`)}
      </button>
    {/each}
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
</div>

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
  {#if wineView.current === "cards"}
    <WineCards wines={shown} />
  {:else if wineView.current === "table"}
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
  .review {
    display: block; margin-bottom: 14px; padding: 14px 16px; border-radius: 14px;
    background: var(--wine-soft); border: 1px solid var(--wine); color: inherit;
    text-decoration: none; font-weight: 600;
  }
  .chips { display: flex; gap: 8px; overflow-x: auto; padding-bottom: 2px; scrollbar-width: none; }
  .chip { display: inline-flex; align-items: center; gap: 6px; white-space: nowrap; min-height: 40px; border-radius: 20px; padding: 0 14px; }
  .chip[aria-pressed="true"] { border-color: var(--wine); background: var(--wine-soft); font-weight: 600; }
  .place { flex: none; width: auto; min-height: 40px; border-radius: 20px; padding: 0 14px; }
  .place.active { border-color: var(--wine); background: var(--wine-soft); font-weight: 600; }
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
