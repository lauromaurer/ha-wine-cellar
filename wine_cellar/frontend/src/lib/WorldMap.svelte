<script lang="ts">
  // Statistik tab (#9): world map shaded by bottles per country; tap a country to choose it.
  import type { Feature, FeatureCollection, Geometry } from "geojson";
  import { geoNaturalEarth1, geoPath } from "d3-geo";
  import { feature } from "topojson-client";
  import type { Topology } from "topojson-specification";
  import { t } from "./i18n.svelte";

  interface Props {
    /** Bottles per world-map country name. */
    values: Map<string, number>;
    /** Display names for the tooltip (map name → the user's text). */
    labels?: Map<string, string>;
    region?: "world" | "europe";
    selected?: string | null;
    onselect?: (country: string | null) => void;
    unit: (n: number) => string;
  }
  let { values, labels, region = "world", selected = null, onselect, unit }: Props = $props();

  type Country = Feature<Geometry, { name: string }>;
  let countries = $state<Country[]>([]);
  // Loaded on demand: only the Statistik page needs the 108 KB map.
  import("world-atlas/countries-110m.json").then((m) => {
    const topo = m.default as unknown as Topology;
    const fc = feature(topo, topo.objects.countries) as unknown as FeatureCollection<Geometry, { name: string }>;
    countries = fc.features.filter((f) => f.properties.name !== "Antarctica");
  });

  const W = 960;
  const H = $derived(region === "europe" ? 620 : 480);
  const path = $derived.by(() => {
    const projection = geoNaturalEarth1();
    if (region === "europe") {
      projection.center([12, 48]).scale(900).translate([W / 2, H / 2]);
    } else {
      projection.fitSize([W, H], { type: "FeatureCollection", features: countries });
    }
    return geoPath(projection);
  });

  const max = $derived(Math.max(1, ...values.values()));
  /** Sequential: one hue (the app's wine colour), light → dark, in 5 steps. */
  function fill(name: string): string {
    const v = values.get(name) ?? 0;
    if (!v) return "var(--map-empty)";
    const step = Math.min(4, Math.floor((Math.sqrt(v) / Math.sqrt(max)) * 5 - 0.001));
    return `color-mix(in oklab, var(--wine) ${[30, 48, 64, 80, 100][step]}%, var(--surface))`;
  }

  let tip = $state<{ x: number; y: number; name: string } | null>(null);
  let box: HTMLDivElement;
  function show(e: PointerEvent, name: string) {
    const r = box.getBoundingClientRect();
    tip = { x: e.clientX - r.left, y: e.clientY - r.top, name };
  }
</script>

<div class="map" role="group" aria-label={t("stats.map")} bind:this={box} onpointerleave={() => (tip = null)}>
  {#if countries.length}
    <svg viewBox="0 0 {W} {H}" role="img" aria-label={t("stats.map")}>
      {#each countries as c (c.properties.name)}
        {@const name = c.properties.name}
        <path
          d={path(c)}
          fill={fill(name)}
          class:has={values.has(name)}
          class:sel={selected === name}
          onpointermove={(e) => show(e, name)}
          onclick={() => onselect?.(values.has(name) ? (selected === name ? null : name) : null)}
          role="presentation"
        />
      {/each}
    </svg>
  {:else}
    <div class="loading" style:aspect-ratio="{W} / {H}"></div>
  {/if}
  {#if tip}
    <div class="tip" style:left="{tip.x}px" style:top="{tip.y}px">
      <strong>{labels?.get(tip.name) ?? tip.name}</strong>
      <span>{values.get(tip.name) ? unit(values.get(tip.name)!) : "–"}</span>
    </div>
  {/if}
</div>

<style>
  .map { position: relative; --map-empty: color-mix(in oklab, var(--border) 70%, var(--surface)); }
  svg { display: block; width: 100%; height: auto; }
  path { stroke: var(--surface); stroke-width: 0.6; stroke-linejoin: round; }
  path.has { cursor: pointer; }
  path.sel { stroke: var(--text); stroke-width: 2; }
  .loading { width: 100%; background: var(--map-empty); border-radius: 12px; opacity: 0.4; }
  .tip {
    position: absolute; transform: translate(-50%, calc(-100% - 12px)); pointer-events: none;
    background: var(--text); color: var(--surface); padding: 6px 10px; border-radius: 8px;
    font-size: 0.85rem; white-space: nowrap; display: grid; line-height: 1.3;
  }
</style>
