<script lang="ts">
  // Statistik tab: bottles per vintage, stacked by wine type.
  import { t } from "./i18n.svelte";
  import type { VintageBar } from "./stats";
  import { WINE_TYPES } from "./wineTypes";

  let { bars }: { bars: VintageBar[] } = $props();

  const W = 600, H = 200, B = 24, TOP = 16;
  const max = $derived(Math.max(1, ...bars.map((b) => b.bottles)));
  const bw = $derived((W - 20) / Math.max(1, bars.length));
  const h = (n: number) => (n / max) * (H - B - TOP);
  /** Show every year when there is room, else every second (NV always). */
  const every = $derived(bars.length > 14 ? 2 : 1);

  function segments(bar: VintageBar) {
    let y0 = H - B;
    return WINE_TYPES.filter((wt) => bar.byType[wt]).map((wt) => {
      const height = h(bar.byType[wt]);
      y0 -= height;
      return { type: wt, y: y0, height };
    });
  }
</script>

<svg viewBox="0 0 {W} {H}" role="img" aria-label={t("stats.vintages")}>
  {#each bars as bar, i (bar.vintage ?? "nv")}
    {@const bx = 10 + i * bw}
    {@const name = bar.vintage ?? t("stats.nonVintage")}
    <g>
      <title>{name}: {t("stats.bottles", { count: bar.bottles })}</title>
      <rect x={bx} y={TOP} width={bw} height={H - B - TOP} fill="transparent" />
      {#each segments(bar) as seg (seg.type)}
        <rect x={bx + 2} y={seg.y + 1} width={Math.max(1, bw - 4)} height={Math.max(0, seg.height - 2)} rx="2" fill="var(--chart-{seg.type})" />
      {/each}
      {#if bar.bottles}
        <text class="val" x={bx + bw / 2} y={H - B - h(bar.bottles) - 4} text-anchor="middle">{bar.bottles}</text>
      {/if}
      {#if i % every === 0 || bar.vintage === null}
        <text class="axis" x={bx + bw / 2} y={H - 6} text-anchor="middle">
          {bar.vintage ? `'${String(bar.vintage).slice(2)}` : t("stats.nv")}
        </text>
      {/if}
    </g>
  {/each}
</svg>

<style>
  svg { display: block; width: 100%; height: auto; }
  .axis { fill: var(--muted); font-size: 11px; }
  .val { fill: var(--text); font-size: 11px; font-variant-numeric: tabular-nums; }
</style>
