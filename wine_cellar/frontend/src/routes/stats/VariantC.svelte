<script lang="ts">
  // PROTOTYPE (#9) variant C, "Geschichte": one column read top to bottom, each
  // section a sentence with the numbers, then one big picture. Bottles shown as dots.
  import type { Stats, WineType } from "../../lib/api";
  import { atlasCountry } from "../../lib/countries";
  import { i18n, t } from "../../lib/i18n.svelte";
  import { WINE_TYPES } from "../../lib/wine";
  import { byType, byVintage, groupBy, inHouse, monthLabel, overTime, typeColor } from "./statsData";
  import WorldMap from "./WorldMap.svelte";

  let { stats }: { stats: Stats } = $props();

  const EUROPE = new Set(["France", "Switzerland", "Italy", "Spain", "Portugal", "Germany", "Austria", "Greece",
    "Hungary", "Slovenia", "Croatia", "Czechia", "Slovakia", "Romania", "Bulgaria", "Luxembourg", "Belgium",
    "Netherlands", "United Kingdom", "Georgia", "Moldova", "Serbia", "Macedonia", "Cyprus", "Turkey", "Lebanon", "Israel"]);

  const rows = $derived(stats.stock);
  const total = $derived(rows.reduce((s, r) => s + inHouse(r), 0));
  const types = $derived(byType(rows));
  const countries = $derived(groupBy(rows, (r) => r.country || "Unbekannt"));
  const far = $derived(countries.filter((c) => !EUROPE.has(atlasCountry(c.key) ?? "")));
  const map = $derived.by(() => {
    const values = new Map<string, number>();
    const labels = new Map<string, string>();
    for (const g of countries) {
      const a = atlasCountry(g.key);
      if (a) { values.set(a, (values.get(a) ?? 0) + g.bottles); labels.set(a, g.key); }
    }
    return { values, labels };
  });

  const vintages = $derived(byVintage(rows));
  const years = $derived(vintages.filter((v) => v.vintage !== null && v.bottles));
  const median = $derived.by(() => {
    const all = rows.flatMap((r) => (r.vintage === null ? [] : Array(inHouse(r)).fill(r.vintage) as number[])).sort();
    return all.length ? all[Math.floor(all.length / 2)] : null;
  });
  const vMax = $derived(Math.max(1, ...vintages.map((v) => v.bottles)));

  const series = $derived(overTime(stats));
  const bought = $derived(series.reduce((s, p) => s + p.added, 0));
  const drunk = $derived(series.reduce((s, p) => s + p.finished, 0));

  // Stacked area per type
  const AW = 640, AH = 220, AL = 30, AT = 10, AB = 22;
  const aMax = $derived(Math.ceil(Math.max(10, ...series.map((p) => p.total)) / 20) * 20);
  const ax = (i: number) => AL + (i * (AW - AL - 8)) / Math.max(1, series.length - 1);
  const ay = (v: number) => AT + (1 - v / aMax) * (AH - AT - AB);
  const areas = $derived.by(() => {
    const out: { type: WineType; d: string }[] = [];
    const base = series.map(() => 0);
    for (const wt of WINE_TYPES) {
      const top = series.map((p, i) => base[i] + p.byType[wt]);
      if (top.every((v, i) => v === base[i])) continue;
      const up = top.map((v, i) => `${i ? "L" : "M"}${ax(i)},${ay(v)}`).join("");
      const down = base.map((v, i) => `L${ax(i)},${ay(v)}`).reverse().join("");
      out.push({ type: wt, d: `${up}${down}Z` });
      top.forEach((v, i) => (base[i] = v));
    }
    return out;
  });
  let hover = $state<number | null>(null);
  function move(e: PointerEvent) {
    const r = (e.currentTarget as SVGSVGElement).getBoundingClientRect();
    const px = ((e.clientX - r.left) / r.width) * AW;
    hover = Math.max(0, Math.min(series.length - 1, Math.round(((px - AL) / (AW - AL - 8)) * (series.length - 1))));
  }

  // In/out bars per month
  const BH = 120, BMID = 60;
  const bMax = $derived(Math.max(1, ...series.flatMap((p) => [p.added, p.finished])));
  const bw = $derived((AW - AL - 8) / Math.max(1, series.length));

  const n = (x: number, one: string, many: string) => `${x} ${x === 1 ? one : many}`;
</script>

<article class="story">
  <section>
    <p class="lead">
      Im Keller liegen <b>{n(total, "Flasche", "Flaschen")}</b> von <b>{n(rows.length, "Wein", "Weinen")}</b>
      aus <b>{n(countries.length, "Land", "Ländern")}</b>.
    </p>
    <div class="units">
      {#each types.filter((x) => x.bottles) as tp (tp.type)}
        <div class="unit-group">
          <div class="dots">
            {#each Array(tp.bottles) as _, i (i)}<span style:background={typeColor(tp.type)}></span>{/each}
          </div>
          <span class="cap"><b>{tp.bottles}</b> {t(`type.${tp.type}`)}</span>
        </div>
      {/each}
    </div>
    <p class="muted note">Jeder Punkt ist eine Flasche.</p>
  </section>

  <section>
    <h2>Woher sie kommen</h2>
    <p>
      Am meisten aus <b>{countries[0]?.key}</b> ({countries[0]?.bottles}){#if countries[1]}, gefolgt von
        <b>{countries[1].key}</b> ({countries[1].bottles}){/if}{#if countries[2]}{" "}und <b>{countries[2].key}</b> ({countries[2].bottles}){/if}.
    </p>
    <div class="mapwrap">
      <WorldMap values={map.values} labels={map.labels} region="europe" unit={(x) => n(x, "Flasche", "Flaschen")} />
      {#if far.length}
        <div class="far">
          <span class="muted">Ausserhalb Europas</span>
          {#each far as c (c.key)}<span>{c.key} <b>{c.bottles}</b></span>{/each}
        </div>
      {/if}
    </div>
  </section>

  <section>
    <h2>Wie alt sie sind</h2>
    {#if years.length}
      <p>
        Der älteste Jahrgang ist <b>{years[0].vintage}</b>, der jüngste <b>{years.at(-1)?.vintage}</b>.
        {#if median}Die Hälfte der Flaschen ist von <b>{median}</b> oder älter.{/if}
      </p>
    {/if}
    <div class="vint" style:--rows={vMax}>
      {#each vintages as v (v.vintage ?? "nv")}
        <div class="col" title="{v.vintage ?? 'Ohne Jahrgang'}: {v.bottles}">
          <div class="stack">
            {#each WINE_TYPES as wt (wt)}
              {#each Array(v.byType[wt]) as _, i (i)}<span style:background={typeColor(wt)}></span>{/each}
            {/each}
          </div>
          <small>{v.vintage ? `'${String(v.vintage).slice(2)}` : "NV"}</small>
        </div>
      {/each}
    </div>
  </section>

  <section>
    <h2>Wie sich der Keller verändert</h2>
    {#if series.length}
      <p>
        Seit {monthLabel(series[0].month, i18n.lang, true)} kamen <b>{n(bought, "Flasche", "Flaschen")}</b> dazu,
        <b>{drunk}</b> wurden getrunken.
      </p>
    {/if}
    <div class="chart">
      <svg viewBox="0 0 {AW} {AH}" onpointermove={move} onpointerleave={() => (hover = null)} role="img" aria-label="Bestand nach Typ über Zeit">
        {#each [0, 0.5, 1] as f (f)}
          <line class="gl" x1={AL} x2={AW - 8} y1={ay(aMax * f)} y2={ay(aMax * f)} />
          <text class="axis" x={AL - 6} y={ay(aMax * f) + 4} text-anchor="end">{aMax * f}</text>
        {/each}
        {#each areas as a (a.type)}<path d={a.d} fill={typeColor(a.type)} class="area" />{/each}
        {#each series as p, i (p.month)}
          {#if i % 4 === 0}<text class="axis" x={ax(i)} y={AH - 5} text-anchor="middle">{monthLabel(p.month, i18n.lang)}</text>{/if}
        {/each}
        {#if hover !== null}<line class="cross" x1={ax(hover)} x2={ax(hover)} y1={AT} y2={AH - AB} />{/if}
      </svg>
      {#if hover !== null}
        {@const p = series[hover]}
        <div class="tip" style:left="{(ax(hover) / AW) * 100}%">
          <strong>{monthLabel(p.month, i18n.lang, true)} · {p.total}</strong>
          {#each [...WINE_TYPES].reverse().filter((wt) => p.byType[wt]) as wt (wt)}
            <span><i style:background={typeColor(wt)}></i>{t(`type.${wt}`)} {p.byType[wt]}</span>
          {/each}
        </div>
      {/if}
    </div>
    <div class="legend">
      {#each WINE_TYPES as wt (wt)}<span><i style:background={typeColor(wt)}></i>{t(`type.${wt}`)}</span>{/each}
    </div>

    <h3>Pro Monat: gekauft und getrunken</h3>
    <svg viewBox="0 0 {AW} {BH}" role="img" aria-label="Gekauft und getrunken pro Monat">
      <line class="gl" x1={AL} x2={AW - 8} y1={BMID} y2={BMID} />
      {#each series as p, i (p.month)}
        {@const x = AL + i * bw}
        <g>
          <title>{monthLabel(p.month, i18n.lang, true)}: +{p.added} gekauft, −{p.finished} getrunken</title>
          <rect x={x} y={0} width={bw} height={BH} fill="transparent" />
          {#if p.added}<rect class="in" x={x + 1} y={BMID - (p.added / bMax) * (BMID - 4)} width={bw - 2} height={(p.added / bMax) * (BMID - 4)} rx="2" />{/if}
          {#if p.finished}<rect class="out" x={x + 1} y={BMID + 1} width={bw - 2} height={(p.finished / bMax) * (BMID - 4)} rx="2" />{/if}
        </g>
      {/each}
      <text class="axis" x={AL - 6} y={14} text-anchor="end">+</text>
      <text class="axis" x={AL - 6} y={BH - 6} text-anchor="end">−</text>
    </svg>
    <div class="legend"><span><i class="in-sw"></i>gekauft</span><span><i class="out-sw"></i>getrunken</span></div>
  </section>
</article>

<style>
  .story { display: grid; grid-template-columns: minmax(0, 1fr); gap: 14px; }
  section { background: var(--surface); border: 1px solid var(--border); border-radius: 16px; padding: 18px 20px; }
  .lead { font-size: 1.45rem; line-height: 1.35; margin: 0 0 16px; }
  h2 { margin: 0 0 4px; font-size: 1.2rem; }
  h3 { margin: 18px 0 6px; font-size: 0.95rem; color: var(--muted); }
  p { margin: 0 0 12px; }
  .note { font-size: 0.85rem; margin-top: 8px; }
  .units { display: flex; flex-wrap: wrap; gap: 18px 26px; align-items: flex-end; }
  .unit-group { display: grid; gap: 6px; }
  .dots { display: grid; grid-template-columns: repeat(10, 12px); gap: 3px; }
  .dots span, .stack span { width: 12px; height: 12px; border-radius: 50%; display: block; }
  .cap { font-size: 0.95rem; }
  .mapwrap { position: relative; }
  .far {
    position: absolute; left: 8px; bottom: 8px; display: grid; gap: 2px; font-size: 0.85rem;
    background: color-mix(in oklab, var(--surface) 88%, transparent); padding: 8px 10px; border-radius: 10px;
    border: 1px solid var(--border);
  }
  .far span { display: flex; justify-content: space-between; gap: 12px; }
  .vint { display: flex; gap: 4px; align-items: flex-end; overflow-x: auto; padding-bottom: 2px; }
  .col { display: grid; justify-items: center; gap: 4px; flex: 1; min-width: 26px; }
  /* 3 dots wide, filled from the bottom (the grid is flipped upside down). */
  .stack { display: grid; grid-template-columns: repeat(3, 10px); gap: 2px; transform: scaleY(-1); }
  .stack span { width: 10px; height: 10px; }
  .col small { color: var(--muted); font-size: 0.75rem; }
  svg { display: block; width: 100%; height: auto; }
  .chart { position: relative; }
  .gl { stroke: var(--border); }
  .axis { fill: var(--muted); font-size: 11px; }
  .area { stroke: var(--surface); stroke-width: 1.5; }
  .cross { stroke: var(--text); stroke-dasharray: 3 3; }
  .in, .in-sw { fill: var(--wine); background: var(--wine); }
  .out, .out-sw { fill: var(--muted); background: var(--muted); }
  .tip {
    position: absolute; top: 0; transform: translateX(-50%); pointer-events: none;
    background: var(--text); color: var(--surface); padding: 6px 10px; border-radius: 8px;
    font-size: 0.85rem; display: grid; line-height: 1.35; white-space: nowrap;
  }
  .tip i, .legend i { width: 10px; height: 10px; border-radius: 3px; display: inline-block; margin-right: 6px; }
  .legend { display: flex; flex-wrap: wrap; gap: 4px 14px; font-size: 0.85rem; color: var(--muted); margin-top: 6px; }
  @media (max-width: 600px) {
    .lead { font-size: 1.2rem; }
    .far { position: static; margin-top: 8px; }
  }
</style>
