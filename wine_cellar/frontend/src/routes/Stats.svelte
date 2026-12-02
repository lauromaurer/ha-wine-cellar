<script lang="ts">
  // Statistik tab (#9): dashboard (key figures + panels) with a map. Choosing a country,
  // on the map or in the country list, turns the whole page into that country's statistics.
  // Designs tried: branch prototype/statistik-9 (Lauro chose A with B's map, 2026-12-01).
  import { tick } from "svelte";
  import { api, type Stats } from "../lib/api";
  import { atlasCountry } from "../lib/countries";
  import { i18n, t } from "../lib/i18n.svelte";
  import { byType, byVintage, cellarValue, finishedLastYear, groupBy, inHouse, overTime } from "../lib/stats";
  import StockChart from "../lib/StockChart.svelte";
  import VintageChart from "../lib/VintageChart.svelte";
  import { WINE_TYPES } from "../lib/wine";
  import WorldMap from "../lib/WorldMap.svelte";

  let stats = $state<Stats | null>(null);
  let failed = $state(false);
  function load() {
    failed = false;
    api.getStats().then((s) => (stats = s), () => (failed = true));
  }
  load();

  /** Most wine comes from Europe, so the map starts there. */
  let mapRegion = $state<"europe" | "world">("europe");
  /** The chosen country as written on the wines ("" = without country); null = whole cellar. */
  let country = $state<string | null>(null);

  const allRows = $derived(stats?.stock ?? []);
  const rows = $derived(country === null ? allRows : allRows.filter((r) => r.country === country));
  const timeline = $derived(
    country === null ? (stats?.timeline ?? []) : (stats?.timeline ?? []).filter((m) => m.country === country),
  );

  const total = $derived(rows.reduce((s, r) => s + inHouse(r), 0));
  const opened = $derived(rows.reduce((s, r) => s + r.opened, 0));
  const wines = $derived(rows.filter((r) => inHouse(r)).length);
  const types = $derived(byType(rows));
  const countries = $derived(groupBy(allRows, (r) => r.country));
  const regions = $derived(groupBy(rows, (r) => r.region));
  const points = $derived(overTime(timeline, new Date()));
  const drunk = $derived(finishedLastYear(points));
  const vintages = $derived(byVintage(rows));
  const value = $derived(cellarValue(rows));
  const chf = (amount: number) =>
    new Intl.NumberFormat(`${i18n.lang}-CH`, { style: "currency", currency: "CHF", maximumFractionDigits: 0 }).format(amount);
  const topWines = $derived([...rows].filter((r) => inHouse(r)).sort((a, b) => inHouse(b) - inHouse(a)));

  /** Map shading is always for the whole cellar, so the chosen country stays in context. */
  const map = $derived.by(() => {
    const values = new Map<string, number>();
    const labels = new Map<string, string>();
    for (const g of countries) {
      const name = atlasCountry(g.key);
      if (!name) continue;
      values.set(name, (values.get(name) ?? 0) + g.bottles);
      labels.set(name, g.key);
    }
    return { values, labels };
  });

  const countryName = (key: string) => key || t("stats.noCountry");
  const regionName = (key: string) => key || t("stats.noRegion");
  const bottles = (count: number) => t("stats.bottles", { count });

  let scopeEl = $state<HTMLElement>();
  /** From the list further down: bring the chip under the map into view, to see and undo it. */
  async function choose(key: string | null, scroll = false) {
    country = key;
    if (!scroll) return;
    await tick();
    scopeEl?.scrollIntoView({ block: "center", behavior: "smooth" });
  }
</script>

{#if failed}
  <p class="error" role="alert">{t("load.error")} <button class="link" onclick={load}>{t("load.retry")}</button></p>
{:else if stats && allRows.length === 0 && stats.timeline.length === 0}
  <p class="muted empty">{t("stats.empty")}</p>
{:else if stats}
  <section class="kpis">
    <div class="kpi"><span class="n">{total}</span><span>{t("stats.inHouse", { count: total })}</span><small>{t("stats.openedCount", { count: opened })}</small></div>
    <div class="kpi"><span class="n">{wines}</span><span>{t("stats.wines", { count: wines })}</span><small>{t("stats.different")}</small></div>
    {#if country === null}
      <div class="kpi"><span class="n">{countries.length}</span><span>{t("stats.countries", { count: countries.length })}</span><small>{t("stats.regionsCount", { count: regions.length })}</small></div>
    {:else}
      <div class="kpi"><span class="n">{regions.length}</span><span>{t("stats.regions", { count: regions.length })}</span><small>{countryName(country)}</small></div>
    {/if}
    <div class="kpi"><span class="n">{drunk}</span><span>{t("stats.drunk")}</span><small>{t("stats.lastYear")}</small></div>
  </section>

  <section class="panel value">
    <h3>{t("stats.value")}</h3>
    <p class="amount">{chf(value.total)}</p>
    <p class="muted value-notes">
      {#if value.estimated}<span>{t("stats.valueEstimated", { amount: chf(value.estimated) })}</span>{/if}
      {#if value.unpriced}<span>{t("stats.valueUnpriced", { count: value.unpriced })}</span>{/if}
      {#if !value.estimated && !value.unpriced}<span>{t("stats.valueAllPriced")}</span>{/if}
    </p>
  </section>

  <section class="panel">
    <div class="panel-head">
      <h3>{t("stats.origin")}</h3>
      <div class="seg" role="group" aria-label={t("stats.mapRegion")}>
        <button aria-pressed={mapRegion === "europe"} onclick={() => (mapRegion = "europe")}>{t("stats.europe")}</button>
        <button aria-pressed={mapRegion === "world"} onclick={() => (mapRegion = "world")}>{t("stats.world")}</button>
      </div>
    </div>
    <WorldMap
      values={map.values}
      labels={map.labels}
      region={mapRegion}
      selected={country ? atlasCountry(country) : null}
      onselect={(name) => choose(name ? (map.labels.get(name) ?? null) : null)}
      unit={bottles}
    />
    <!-- Right under the map, so a selection is undone where it was made (Lauro, 2026-12-02). -->
    <div class="scope" bind:this={scopeEl}>
      {#if country !== null}
        <button class="chosen" onclick={() => choose(null)} aria-label={t("stats.showAll")}>✕ {countryName(country)}</button>
        <span class="muted">{t("stats.onlyCountry")}</span>
      {:else}
        <span class="muted">{t("stats.hint")}</span>
      {/if}
    </div>
  </section>

  <div class="grid">
    <section class="panel">
      <h3>{t("stats.byType")}</h3>
      {#if total}
        <div class="stackbar" role="img" aria-label={t("stats.byType")}>
          {#each WINE_TYPES.filter((wt) => types[wt]) as wt (wt)}
            <span style:flex={types[wt]} style:background="var(--chart-{wt})" title="{t(`type.${wt}`)}: {types[wt]}"></span>
          {/each}
        </div>
      {/if}
      <ul class="rows">
        {#each WINE_TYPES as wt (wt)}
          <li>
            <span class="sw" style:background="var(--chart-{wt})"></span><span>{t(`type.${wt}`)}</span>
            <b>{types[wt]}</b><small>{total ? Math.round((types[wt] / total) * 100) : 0} %</small>
          </li>
        {/each}
      </ul>
    </section>

    {#if country === null}
      <section class="panel">
        <h3>{t("stats.byCountry")}</h3>
        <ul class="hbars">
          {#each countries as c (c.key)}
            <li>
              <button onclick={() => choose(c.key, true)} title={bottles(c.bottles)}>
                <span class="label">{countryName(c.key)}</span>
                <span class="track"><span class="bar" style:width="{(c.bottles / countries[0].bottles) * 100}%"></span></span>
                <b>{c.bottles}</b>
              </button>
            </li>
          {/each}
        </ul>
      </section>
    {:else}
      <section class="panel">
        <h3>{t("stats.byRegion")}</h3>
        <ul class="hbars">
          {#each regions as r (r.key)}
            <li class="static" title={bottles(r.bottles)}>
              <span class="label">{regionName(r.key)}</span>
              <span class="track"><span class="bar" style:width="{(r.bottles / regions[0].bottles) * 100}%"></span></span>
              <b>{r.bottles}</b>
            </li>
          {/each}
        </ul>
      </section>
    {/if}

    <section class="panel wide">
      <h3>{t("stats.overTime")} <small class="muted">{t("stats.overTimeNote")}</small></h3>
      {#if points.length}<StockChart {points} />{:else}<p class="muted">{t("stats.noHistory")}</p>{/if}
    </section>

    <section class="panel wide">
      <h3>{t("stats.vintages")}</h3>
      <VintageChart bars={vintages} />
      <div class="legend">
        {#each WINE_TYPES as wt (wt)}<span><span class="sw" style:background="var(--chart-{wt})"></span>{t(`type.${wt}`)}</span>{/each}
      </div>
    </section>

    {#if country !== null}
      <section class="panel wide">
        <h3>{t("stats.winesFrom", { country: countryName(country) })}</h3>
        <ul class="wine-list">
          {#each topWines as w (w.wine_id)}
            <li>
              <a href="#/wine/{w.wine_id}">
                <span class="sw" style:background="var(--chart-{w.type})"></span>
                <span class="wn"><b>{w.producer}</b> {[w.name, w.vintage].filter(Boolean).join(" ")}</span>
                <span class="muted">{regionName(w.region)}</span>
                <b class="num">{inHouse(w)}</b>
              </a>
            </li>
          {/each}
        </ul>
      </section>
    {/if}
  </div>
{/if}

<style>
  .empty { text-align: center; padding: 48px 0; }
  .scope { display: flex; flex-wrap: wrap; align-items: center; gap: 6px 10px; min-height: 40px; margin-top: 8px; font-size: 0.9rem; }
  .chosen {
    min-height: 40px; border-radius: 20px; padding: 0 14px; font-weight: 600; font-size: 1rem;
    border-color: var(--wine); background: var(--wine-soft);
  }
  .kpis { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 10px; margin-bottom: 12px; }
  .kpi {
    background: var(--surface); border: 1px solid var(--border); border-radius: 14px; padding: 12px 14px;
    display: grid; line-height: 1.25; min-width: 0;
  }
  .kpi .n { font-size: 2rem; font-weight: 700; font-variant-numeric: tabular-nums; }
  .kpi small { color: var(--muted); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .value { margin-bottom: 12px; }
  .value h3 { margin-bottom: 2px; }
  .amount { margin: 0; font-size: 2rem; font-weight: 700; font-variant-numeric: tabular-nums; }
  .value-notes { display: flex; flex-wrap: wrap; gap: 2px 16px; font-size: 0.9rem; }
  .grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; margin-top: 12px; }
  .panel { background: var(--surface); border: 1px solid var(--border); border-radius: 14px; padding: 14px 16px; min-width: 0; }
  .panel.wide { grid-column: 1 / -1; }
  .panel-head { display: flex; align-items: center; justify-content: space-between; gap: 10px; margin-bottom: 6px; }
  .panel-head h3 { margin: 0; }
  h3 { margin: 0 0 10px; font-size: 1rem; }
  h3 small { font-weight: 400; font-size: 0.85rem; }
  .seg { display: flex; border: 1px solid var(--border); border-radius: 12px; overflow: hidden; }
  .seg button { border: 0; border-radius: 0; min-height: 40px; padding: 0 14px; background: var(--surface); }
  .seg button + button { border-left: 1px solid var(--border); }
  .seg button[aria-pressed="true"] { background: var(--wine-soft); font-weight: 600; }
  .stackbar { display: flex; gap: 2px; height: 14px; border-radius: 4px; overflow: hidden; margin-bottom: 10px; }
  .rows, .hbars, .wine-list { list-style: none; margin: 0; padding: 0; display: grid; gap: 4px; }
  .rows li { display: grid; grid-template-columns: auto 1fr auto 3.2em; gap: 8px; align-items: center; min-height: 28px; }
  .rows b, .hbars b, .num { font-variant-numeric: tabular-nums; text-align: right; }
  .rows small { color: var(--muted); text-align: right; }
  .sw { width: 12px; height: 12px; border-radius: 3px; flex: none; display: inline-block; }
  .hbars button, .hbars li.static {
    width: 100%; display: grid; grid-template-columns: 7em minmax(0, 1fr) 2.2em; gap: 8px; align-items: center;
    border: 0; background: none; min-height: 36px; padding: 0 6px; border-radius: 8px; text-align: left; font: inherit; color: inherit;
  }
  .hbars button:hover { background: var(--wine-soft); }
  .label { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .track { height: 12px; }
  .bar { display: block; height: 100%; min-width: 2px; background: var(--wine); border-radius: 0 4px 4px 0; }
  .legend { display: flex; flex-wrap: wrap; gap: 4px 14px; font-size: 0.85rem; color: var(--muted); margin-top: 6px; }
  .legend > span { display: inline-flex; align-items: center; gap: 6px; }
  .wine-list a { display: flex; align-items: center; gap: 10px; min-height: 40px; color: inherit; text-decoration: none; }
  .wn { flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  @media (max-width: 600px) {
    .kpis { grid-template-columns: repeat(2, minmax(0, 1fr)); }
    .grid { grid-template-columns: minmax(0, 1fr); }
    .wine-list .muted { display: none; }
  }
</style>
