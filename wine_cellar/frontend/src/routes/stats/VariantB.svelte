<script lang="ts">
  // PROTOTYPE (#9) variant B, "Karten-Explorer": the map is the page. Tap a country
  // (on the map or in the ranking) and everything below shows only that country.
  import type { Stats } from "../../lib/api";
  import { atlasCountry } from "../../lib/countries";
  import { i18n, t } from "../../lib/i18n.svelte";
  import { WINE_TYPES } from "../../lib/wine";
  import { byType, groupBy, inHouse, monthLabel, overTime, typeColor } from "./statsData";
  import WorldMap from "./WorldMap.svelte";

  let { stats }: { stats: Stats } = $props();

  let region = $state<"world" | "europe">("europe");
  /** The chosen country as the user wrote it; null = whole cellar. */
  let country = $state<string | null>(null);

  const countries = $derived(groupBy(stats.stock, (r) => r.country || "Unbekannt"));
  const maxCountry = $derived(countries[0]?.bottles ?? 1);
  const mapData = $derived.by(() => {
    const values = new Map<string, number>();
    const labels = new Map<string, string>();
    const back = new Map<string, string>();
    for (const g of countries) {
      const a = atlasCountry(g.key);
      if (!a) continue;
      values.set(a, (values.get(a) ?? 0) + g.bottles);
      labels.set(a, g.key);
      back.set(a, g.key);
    }
    return { values, labels, back };
  });

  const rows = $derived(country ? stats.stock.filter((r) => (r.country || "Unbekannt") === country) : stats.stock);
  const total = $derived(rows.reduce((s, r) => s + inHouse(r), 0));
  const types = $derived(byType(rows).filter((x) => x.bottles));
  const regions = $derived(groupBy(rows, (r) => r.region || "Ohne Region"));
  const wines = $derived([...rows].sort((a, b) => inHouse(b) - inHouse(a)));
  const vintageRange = $derived.by(() => {
    const ys = rows.map((r) => r.vintage).filter((v): v is number => v !== null);
    return ys.length ? [Math.min(...ys), Math.max(...ys)] : null;
  });

  const series = $derived(overTime(stats));
  const yearAgo = $derived(series.at(-13)?.total ?? series[0]?.total ?? 0);
  const now = $derived(series.at(-1)?.total ?? 0);
  const SW = 600, SH = 70;
  const sMax = $derived(Math.max(1, ...series.map((p) => p.total)));
  const spark = $derived(
    series.map((p, i) => `${i ? "L" : "M"}${(i / Math.max(1, series.length - 1)) * SW},${SH - 4 - (p.total / sMax) * (SH - 8)}`).join(""),
  );

  const bottlesText = (n: number) => `${n} ${n === 1 ? "Flasche" : "Flaschen"}`;
  function pick(c: string | null) {
    country = c;
  }
</script>

<div class="top">
  <div class="seg" role="group" aria-label="Kartenausschnitt">
    <button aria-pressed={region === "europe"} onclick={() => (region = "europe")}>Europa</button>
    <button aria-pressed={region === "world"} onclick={() => (region = "world")}>Welt</button>
  </div>
  {#if country}
    <button class="clear" onclick={() => pick(null)}>✕ {country}</button>
  {:else}
    <span class="muted hint">Land antippen zum Filtern</span>
  {/if}
</div>

<div class="mapbox">
  <WorldMap
    values={mapData.values}
    labels={mapData.labels}
    {region}
    selected={country ? atlasCountry(country) : null}
    onselect={(a) => pick(a ? (mapData.back.get(a) ?? null) : null)}
    unit={bottlesText}
  />
</div>

<div class="cols">
  <aside class="rank">
    <h3>Länder</h3>
    <ol>
      {#each countries as c (c.key)}
        <li>
          <button class:sel={country === c.key} onclick={() => pick(country === c.key ? null : c.key)}>
            <span class="name">{c.key}</span>
            <span class="mini"><span style:width="{(c.bottles / maxCountry) * 100}%"></span></span>
            <b>{c.bottles}</b>
          </button>
        </li>
      {/each}
    </ol>
  </aside>

  <section class="detail">
    <header>
      <h2>{country ?? "Ganzer Keller"}</h2>
      <p class="big"><b>{total}</b> {total === 1 ? "Flasche" : "Flaschen"} · {rows.length} {rows.length === 1 ? "Wein" : "Weine"}
        {#if vintageRange}· Jahrgänge {vintageRange[0]}{vintageRange[1] !== vintageRange[0] ? `–${vintageRange[1]}` : ""}{/if}</p>
    </header>

    <div class="typebar" role="img" aria-label="Anteil nach Typ">
      {#each types as tp (tp.type)}
        <span style:flex={tp.bottles} style:background={typeColor(tp.type)} title="{t(`type.${tp.type}`)}: {tp.bottles}"></span>
      {/each}
    </div>
    <div class="legend">
      {#each types as tp (tp.type)}
        <span><span class="sw" style:background={typeColor(tp.type)}></span>{t(`type.${tp.type}`)} <b>{tp.bottles}</b></span>
      {/each}
    </div>

    <h3>Regionen</h3>
    <ul class="regions">
      {#each regions.slice(0, 8) as r (r.key)}
        <li><span>{r.key}</span><b>{r.bottles}</b></li>
      {/each}
    </ul>

    <h3>Weine</h3>
    <ul class="wines">
      {#each wines.slice(0, 8) as w (w.wine_id)}
        <li>
          <a href="#/wine/{w.wine_id}">
            <span class="sw" style:background={typeColor(w.type)}></span>
            <span class="wn"><b>{w.producer}</b> {[w.name, w.vintage].filter(Boolean).join(" ")}</span>
            <span class="muted">{inHouse(w)}</span>
          </a>
        </li>
      {/each}
      {#if wines.length > 8}<li class="muted more">+ {wines.length - 8} weitere</li>{/if}
    </ul>
  </section>
</div>

<section class="trend">
  <div>
    <h3>Bestand</h3>
    <p><b>{now}</b> Flaschen · {now - yearAgo >= 0 ? "+" : ""}{now - yearAgo} in 12 Monaten</p>
    <small class="muted">ganzer Keller, {series.length ? monthLabel(series[0].month, i18n.lang) : ""} bis heute</small>
  </div>
  <svg viewBox="0 0 {SW} {SH}" preserveAspectRatio="none" role="img" aria-label="Bestand über Zeit">
    <path d="{spark}L{SW},{SH}L0,{SH}Z" class="area" />
    <path d={spark} class="line" />
  </svg>
</section>

<style>
  .top { display: flex; align-items: center; justify-content: space-between; gap: 10px; margin-bottom: 8px; }
  .seg { display: flex; border: 1px solid var(--border); border-radius: 12px; overflow: hidden; }
  .seg button { border: 0; border-radius: 0; min-height: 40px; padding: 0 16px; background: var(--surface); }
  .seg button[aria-pressed="true"] { background: var(--wine-soft); font-weight: 600; }
  .clear { min-height: 40px; border-radius: 20px; border-color: var(--wine); background: var(--wine-soft); font-weight: 600; }
  .hint { font-size: 0.9rem; }
  .mapbox { background: var(--surface); border: 1px solid var(--border); border-radius: 16px; overflow: hidden; margin-bottom: 12px; }
  .cols { display: grid; grid-template-columns: 240px minmax(0, 1fr); gap: 12px; align-items: start; }
  .rank, .detail, .trend { background: var(--surface); border: 1px solid var(--border); border-radius: 14px; padding: 12px 14px; }
  h2 { margin: 0; font-size: 1.4rem; }
  h3 { margin: 14px 0 6px; font-size: 0.95rem; color: var(--muted); font-weight: 600; }
  .rank h3 { margin-top: 0; }
  .rank ol { list-style: none; margin: 0; padding: 0; display: grid; gap: 2px; }
  .rank button {
    width: 100%; display: grid; grid-template-columns: 1fr 48px 2em; gap: 8px; align-items: center;
    border: 0; background: none; min-height: 40px; padding: 0 6px; border-radius: 8px; text-align: left;
  }
  .rank button.sel { background: var(--wine-soft); font-weight: 600; }
  .rank .name { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .rank b { text-align: right; font-variant-numeric: tabular-nums; }
  .mini { height: 8px; }
  .mini span { display: block; height: 100%; background: var(--wine); border-radius: 0 3px 3px 0; }
  .big { margin: 2px 0 10px; color: var(--muted); }
  .big b { color: var(--text); font-size: 1.3rem; }
  .typebar { display: flex; gap: 2px; height: 16px; border-radius: 4px; overflow: hidden; }
  .legend { display: flex; flex-wrap: wrap; gap: 4px 14px; margin-top: 6px; font-size: 0.9rem; }
  .legend > span, .wines a { display: inline-flex; align-items: center; gap: 6px; }
  .sw { width: 12px; height: 12px; border-radius: 3px; flex: none; display: inline-block; }
  .regions { list-style: none; margin: 0; padding: 0; columns: 2; column-gap: 20px; }
  .regions li { display: flex; justify-content: space-between; break-inside: avoid; padding: 2px 0; }
  .wines { list-style: none; margin: 0; padding: 0; display: grid; gap: 2px; }
  .wines a { display: flex; color: inherit; text-decoration: none; min-height: 36px; }
  .wn { flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .more { padding: 4px 0 0 18px; font-size: 0.9rem; }
  .trend { margin-top: 12px; display: grid; grid-template-columns: auto 1fr; gap: 16px; align-items: center; }
  .trend h3 { margin: 0; }
  .trend p { margin: 0; }
  .trend svg { width: 100%; height: 70px; display: block; }
  .area { fill: var(--wine-soft); }
  .line { fill: none; stroke: var(--wine); stroke-width: 2; vector-effect: non-scaling-stroke; }
  @media (max-width: 640px) {
    .cols { grid-template-columns: minmax(0, 1fr); }
    .rank ol { display: flex; overflow-x: auto; gap: 6px; }
    .rank button { display: flex; gap: 6px; width: auto; white-space: nowrap; border: 1px solid var(--border); border-radius: 20px; padding: 0 12px; }
    .rank .mini { display: none; }
    .rank .name { overflow: visible; }
    .trend { grid-template-columns: 1fr; }
  }
</style>
