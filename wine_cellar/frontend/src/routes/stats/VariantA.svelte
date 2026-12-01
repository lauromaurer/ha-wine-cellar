<script lang="ts">
  // PROTOTYPE (#9) variant A, "Dashboard": key figures on top, then a grid of
  // small panels you can take in at a glance on the iPad.
  import type { Stats } from "../../lib/api";
  import { atlasCountry } from "../../lib/countries";
  import { i18n, t } from "../../lib/i18n.svelte";
  import { WINE_TYPES } from "../../lib/wine";
  import { byType, byVintage, groupBy, inHouse, monthLabel, overTime, typeColor } from "./statsData";
  import WorldMap from "./WorldMap.svelte";

  let { stats }: { stats: Stats } = $props();

  const rows = $derived(stats.stock);
  const total = $derived(rows.reduce((s, r) => s + inHouse(r), 0));
  const opened = $derived(rows.reduce((s, r) => s + r.opened, 0));
  const types = $derived(byType(rows));
  const countries = $derived(groupBy(rows, (r) => r.country || "Unbekannt"));
  const topCountries = $derived.by(() => {
    const top = countries.slice(0, 6);
    const rest = countries.slice(6).reduce((s, g) => s + g.bottles, 0);
    return rest ? [...top, { key: "Andere", bottles: rest }] : top;
  });
  const vintages = $derived(byVintage(rows));
  const series = $derived(overTime(stats));
  const drunkYear = $derived(series.slice(-12).reduce((s, p) => s + p.finished, 0));

  const mapValues = $derived.by(() => {
    const m = new Map<string, number>();
    const l = new Map<string, string>();
    for (const g of countries) {
      const a = atlasCountry(g.key);
      if (a) { m.set(a, (m.get(a) ?? 0) + g.bottles); l.set(a, g.key); }
    }
    return { m, l };
  });

  const bottlesText = (n: number) => `${n} ${n === 1 ? "Flasche" : "Flaschen"}`;

  // Line chart geometry
  const LW = 600, LH = 220, PL = 34, PR = 12, PT = 12, PB = 26;
  const yMax = $derived(Math.max(10, Math.ceil(Math.max(...series.map((p) => p.total), 0) / 10) * 10));
  const x = (i: number) => PL + (i * (LW - PL - PR)) / Math.max(1, series.length - 1);
  const y = (v: number) => PT + (1 - v / yMax) * (LH - PT - PB);
  const line = $derived(series.map((p, i) => `${i ? "L" : "M"}${x(i)},${y(p.total)}`).join(""));
  let hover = $state<number | null>(null);
  function move(e: PointerEvent) {
    const svg = e.currentTarget as SVGSVGElement;
    const r = svg.getBoundingClientRect();
    const px = ((e.clientX - r.left) / r.width) * LW;
    hover = Math.max(0, Math.min(series.length - 1, Math.round(((px - PL) / (LW - PL - PR)) * (series.length - 1))));
  }

  // Vintage chart geometry
  const VW = 600, VH = 200, VB = 24;
  const vMax = $derived(Math.max(1, ...vintages.map((v) => v.bottles)));
  const barW = $derived((VW - 20) / Math.max(1, vintages.length));
</script>

<section class="kpis">
  <div class="kpi"><span class="n">{total}</span><span>Flaschen im Haus</span><small>{opened} geöffnet</small></div>
  <div class="kpi"><span class="n">{rows.length}</span><span>Weine</span><small>verschiedene</small></div>
  <div class="kpi"><span class="n">{countries.length}</span><span>Länder</span><small>{groupBy(rows, (r) => r.region).length} Regionen</small></div>
  <div class="kpi"><span class="n">{drunkYear}</span><span>Getrunken</span><small>letzte 12 Monate</small></div>
</section>

<div class="grid">
  <section class="panel">
    <h3>Nach Typ</h3>
    <div class="stackbar" role="img" aria-label="Anteil nach Typ">
      {#each types.filter((x) => x.bottles) as tp (tp.type)}
        <span style:flex={tp.bottles} style:background={typeColor(tp.type)} title="{t(`type.${tp.type}`)}: {tp.bottles}"></span>
      {/each}
    </div>
    <ul class="rows">
      {#each types as tp (tp.type)}
        <li>
          <span class="sw" style:background={typeColor(tp.type)}></span><span>{t(`type.${tp.type}`)}</span>
          <b>{tp.bottles}</b><small>{total ? Math.round((tp.bottles / total) * 100) : 0} %</small>
        </li>
      {/each}
    </ul>
  </section>

  <section class="panel">
    <h3>Nach Land</h3>
    <ul class="hbars">
      {#each topCountries as c (c.key)}
        <li title="{c.key}: {bottlesText(c.bottles)}">
          <span class="label">{c.key}</span>
          <span class="track"><span class="bar" style:width="{(c.bottles / topCountries[0].bottles) * 100}%"></span></span>
          <b>{c.bottles}</b>
        </li>
      {/each}
    </ul>
  </section>

  <section class="panel wide">
    <h3>Bestand über Zeit <small class="muted">Flaschen im Haus, Monatsende</small></h3>
    <div class="chart">
      <svg viewBox="0 0 {LW} {LH}" onpointermove={move} onpointerleave={() => (hover = null)} role="img" aria-label="Bestand über Zeit">
        {#each [0, 0.5, 1] as f (f)}
          <line class="grid-l" x1={PL} x2={LW - PR} y1={y(yMax * f)} y2={y(yMax * f)} />
          <text class="axis" x={PL - 6} y={y(yMax * f) + 4} text-anchor="end">{yMax * f}</text>
        {/each}
        {#each series as p, i (p.month)}
          {#if i % 3 === 0}<text class="axis" x={x(i)} y={LH - 6} text-anchor="middle">{monthLabel(p.month, i18n.lang)}</text>{/if}
        {/each}
        <path d={line} class="line" />
        {#if hover !== null}
          <line class="cross" x1={x(hover)} x2={x(hover)} y1={PT} y2={LH - PB} />
          <circle cx={x(hover)} cy={y(series[hover].total)} r="5" class="dot" />
        {/if}
      </svg>
      {#if hover !== null}
        <div class="tip" style:left="{(x(hover) / LW) * 100}%">
          <strong>{monthLabel(series[hover].month, i18n.lang, true)}</strong>
          <span>{bottlesText(series[hover].total)}</span>
          <small>+{series[hover].added} gekauft · −{series[hover].finished} getrunken</small>
        </div>
      {/if}
    </div>
  </section>

  <section class="panel wide">
    <h3>Jahrgänge</h3>
    <svg viewBox="0 0 {VW} {VH}" role="img" aria-label="Flaschen nach Jahrgang">
      {#each vintages as v, i (v.vintage ?? "nv")}
        {@const bx = 10 + i * barW}
        {@const h = (v.bottles / vMax) * (VH - VB - 16)}
        <g>
          <title>{v.vintage ?? "Ohne Jahrgang"}: {bottlesText(v.bottles)}</title>
          {#each WINE_TYPES.reduce<{ t: (typeof WINE_TYPES)[number]; y0: number; h: number }[]>((acc, wt) => {
            const hh = (v.byType[wt] / vMax) * (VH - VB - 16);
            const y0 = (acc.at(-1)?.y0 ?? VH - VB) - hh;
            if (hh) acc.push({ t: wt, y0, h: hh });
            return acc;
          }, []) as seg (seg.t)}
            <rect x={bx + 2} y={seg.y0 + 1} width={barW - 4} height={Math.max(0, seg.h - 2)} rx="2" fill={typeColor(seg.t)} />
          {/each}
          {#if v.bottles}<text class="val" x={bx + barW / 2} y={VH - VB - h - 4} text-anchor="middle">{v.bottles}</text>{/if}
          {#if i % 2 === 0 || v.vintage === null}
            <text class="axis" x={bx + barW / 2} y={VH - 6} text-anchor="middle">{v.vintage ? `'${String(v.vintage).slice(2)}` : "NV"}</text>
          {/if}
        </g>
      {/each}
    </svg>
    <div class="legend">
      {#each WINE_TYPES as wt (wt)}<span><span class="sw" style:background={typeColor(wt)}></span>{t(`type.${wt}`)}</span>{/each}
    </div>
  </section>

  <section class="panel wide">
    <h3>Herkunft</h3>
    <WorldMap values={mapValues.m} labels={mapValues.l} unit={bottlesText} />
  </section>
</div>

<style>
  .kpis { display: grid; grid-template-columns: repeat(4, 1fr); gap: 10px; margin-bottom: 12px; }
  .kpi {
    background: var(--surface); border: 1px solid var(--border); border-radius: 14px; padding: 12px 14px;
    display: grid; line-height: 1.25;
  }
  .kpi .n { font-size: 2rem; font-weight: 700; font-variant-numeric: tabular-nums; }
  .kpi small { color: var(--muted); }
  .grid { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
  .panel { background: var(--surface); border: 1px solid var(--border); border-radius: 14px; padding: 14px 16px; min-width: 0; }
  .panel.wide { grid-column: 1 / -1; }
  h3 { margin: 0 0 10px; font-size: 1rem; }
  h3 small { font-weight: 400; font-size: 0.85rem; }
  .stackbar { display: flex; gap: 2px; height: 14px; border-radius: 4px; overflow: hidden; margin-bottom: 10px; }
  .rows, .hbars { list-style: none; margin: 0; padding: 0; display: grid; gap: 6px; }
  .rows li { display: grid; grid-template-columns: auto 1fr auto 3.2em; gap: 8px; align-items: center; }
  .rows b, .hbars b { font-variant-numeric: tabular-nums; text-align: right; }
  .rows small { color: var(--muted); text-align: right; }
  .hbars li { display: grid; grid-template-columns: 6.5em 1fr 2em; gap: 8px; align-items: center; }
  .hbars .label { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .track { height: 12px; }
  .bar { display: block; height: 100%; background: var(--wine); border-radius: 0 4px 4px 0; }
  svg { display: block; width: 100%; height: auto; }
  .chart { position: relative; }
  .grid-l { stroke: var(--border); stroke-width: 1; }
  .axis { fill: var(--muted); font-size: 11px; }
  .val { fill: var(--text); font-size: 11px; font-variant-numeric: tabular-nums; }
  .line { fill: none; stroke: var(--wine); stroke-width: 2; stroke-linejoin: round; }
  .cross { stroke: var(--muted); stroke-dasharray: 3 3; }
  .dot { fill: var(--wine); stroke: var(--surface); stroke-width: 2; }
  .tip {
    position: absolute; top: 0; transform: translateX(-50%); pointer-events: none;
    background: var(--text); color: var(--surface); padding: 6px 10px; border-radius: 8px;
    font-size: 0.85rem; display: grid; line-height: 1.3; white-space: nowrap;
  }
  .sw { width: 12px; height: 12px; border-radius: 3px; flex: none; display: inline-block; }
  .legend { display: flex; flex-wrap: wrap; gap: 4px 14px; font-size: 0.85rem; color: var(--muted); margin-top: 6px; }
  .legend span { display: inline-flex; align-items: center; gap: 6px; }
  @media (max-width: 600px) {
    .kpis { grid-template-columns: 1fr 1fr; }
    .grid { grid-template-columns: 1fr; }
  }
</style>
