<script lang="ts">
  // Statistik tab: bottles in the house at each month's end, one line, hover for details.
  import { i18n, t } from "./i18n.svelte";
  import type { MonthPoint } from "./stats";

  let { points }: { points: MonthPoint[] } = $props();

  const W = 600, H = 220, L = 34, R = 12, T = 12, B = 26;
  const yMax = $derived(Math.max(10, Math.ceil(Math.max(0, ...points.map((p) => p.total)) / 10) * 10));
  const x = (i: number) => L + (i * (W - L - R)) / Math.max(1, points.length - 1);
  const y = (v: number) => T + (1 - v / yMax) * (H - T - B);
  const line = $derived(points.map((p, i) => `${i ? "L" : "M"}${x(i)},${y(p.total)}`).join(""));
  /** About six month labels, whatever the time span. */
  const every = $derived(Math.max(1, Math.ceil(points.length / 6)));

  function label(month: string, long = false): string {
    const [yy, mm] = month.split("-").map(Number);
    return new Date(yy, mm - 1, 1).toLocaleDateString(
      `${i18n.lang}-CH`,
      long ? { month: "long", year: "numeric" } : { month: "short", year: "2-digit" },
    );
  }

  let hover = $state<number | null>(null);
  function move(e: PointerEvent) {
    const r = (e.currentTarget as SVGSVGElement).getBoundingClientRect();
    const px = ((e.clientX - r.left) / r.width) * W;
    hover = Math.max(0, Math.min(points.length - 1, Math.round(((px - L) / (W - L - R)) * (points.length - 1))));
  }
</script>

<div class="chart">
  <svg viewBox="0 0 {W} {H}" onpointermove={move} onpointerleave={() => (hover = null)} role="img" aria-label={t("stats.overTime")}>
    {#each [0, 0.5, 1] as f (f)}
      <line class="grid" x1={L} x2={W - R} y1={y(yMax * f)} y2={y(yMax * f)} />
      <text class="axis" x={L - 6} y={y(yMax * f) + 4} text-anchor="end">{yMax * f}</text>
    {/each}
    {#each points as p, i (p.month)}
      {#if i % every === 0}<text class="axis" x={x(i)} y={H - 6} text-anchor="middle">{label(p.month)}</text>{/if}
    {/each}
    <path d={line} class="line" />
    {#if points.length === 1}<circle cx={x(0)} cy={y(points[0].total)} r="5" class="dot" />{/if}
    {#if hover !== null}
      <line class="cross" x1={x(hover)} x2={x(hover)} y1={T} y2={H - B} />
      <circle cx={x(hover)} cy={y(points[hover].total)} r="5" class="dot" />
    {/if}
  </svg>
  {#if hover !== null}
    {@const p = points[hover]}
    <div class="tip" style:left="{(x(hover) / W) * 100}%">
      <strong>{label(p.month, true)}</strong>
      <span>{t("stats.bottles", { count: p.total })}</span>
      <small>{t("stats.inOut", { added: p.added, finished: p.finished })}</small>
    </div>
  {/if}
</div>

<style>
  .chart { position: relative; }
  svg { display: block; width: 100%; height: auto; touch-action: pan-y; }
  .grid { stroke: var(--border); }
  .axis { fill: var(--muted); font-size: 11px; }
  .line { fill: none; stroke: var(--wine); stroke-width: 2; stroke-linejoin: round; }
  .cross { stroke: var(--muted); stroke-dasharray: 3 3; }
  .dot { fill: var(--wine); stroke: var(--surface); stroke-width: 2; }
  .tip {
    position: absolute; top: 0; transform: translateX(-50%); pointer-events: none;
    background: var(--text); color: var(--surface); padding: 6px 10px; border-radius: 8px;
    font-size: 0.85rem; display: grid; line-height: 1.3; white-space: nowrap;
  }
</style>
