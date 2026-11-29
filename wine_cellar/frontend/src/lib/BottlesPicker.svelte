<script lang="ts">
  import { t } from "./i18n.svelte";
  import { BOTTLE_SIZES, formatSize } from "./wine";

  /** How many Bottles of which Bottle size: a stepper and the common sizes. */
  let { count = $bindable(), sizeMl = $bindable() }: { count: number; sizeMl: number } = $props();
</script>

<div class="row">
  <fieldset>
    <legend>{t("field.count")}</legend>
    <div class="stepper">
      <button type="button" onclick={() => (count = Math.max(1, count - 1))} aria-label="−1">−</button>
      <input type="number" min="1" max="100" bind:value={count} inputmode="numeric" aria-label={t("field.count")} />
      <button type="button" onclick={() => (count = Math.min(100, count + 1))} aria-label="+1">+</button>
    </div>
  </fieldset>
  <fieldset>
    <legend>{t("field.size")}</legend>
    <div class="segmented">
      {#each BOTTLE_SIZES as size (size)}
        <button type="button" aria-pressed={sizeMl === size} onclick={() => (sizeMl = size)}>{formatSize(size)}</button>
      {/each}
    </div>
  </fieldset>
</div>

<style>
  .row { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
  @media (max-width: 480px) { .row { grid-template-columns: 1fr; } }
  .stepper { display: grid; grid-template-columns: 48px 1fr 48px; gap: 6px; }
  .stepper input { text-align: center; font-variant-numeric: tabular-nums; }
  .stepper button { padding: 0; font-size: 1.4rem; }
  .segmented { display: grid; grid-template-columns: repeat(3, 1fr); gap: 6px; }
  .segmented button { padding: 0 6px; }
  .segmented button[aria-pressed="true"] { border-color: var(--wine); background: var(--wine-soft); font-weight: 600; }
</style>
