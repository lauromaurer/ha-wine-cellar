<script lang="ts">
  // 1-5 stars (#17). Tap a star to set it; tap the current one again to remove the rating.
  // `readonly` just shows them (e.g. in the table).
  import { t } from "./i18n.svelte";

  interface Props {
    value: number | null;
    onchange?: (value: number | null) => void;
    readonly?: boolean;
    size?: number;
    disabled?: boolean;
  }
  let { value, onchange, readonly = false, size = 28, disabled = false }: Props = $props();
</script>

{#if readonly}
  <span class="stars readonly" style:--size="{size}px" role="img" aria-label={value ? t("rating.stars", { count: value }) : t("rating.none")}>
    {#each [1, 2, 3, 4, 5] as n (n)}<span class="star" class:on={value !== null && n <= value} aria-hidden="true">★</span>{/each}
  </span>
{:else}
  <span class="stars" style:--size="{size}px" role="group" aria-label={t("rating.label")}>
    {#each [1, 2, 3, 4, 5] as n (n)}
      <button
        type="button"
        class="star"
        class:on={value !== null && n <= value}
        aria-pressed={value === n}
        aria-label={t("rating.stars", { count: n })}
        title={t("rating.stars", { count: n })}
        {disabled}
        onclick={() => onchange?.(value === n ? null : n)}
      >★</button>
    {/each}
  </span>
{/if}

<style>
  .stars { display: inline-flex; align-items: center; gap: 2px; line-height: 1; }
  .star { color: var(--border); font-size: var(--size); }
  .star.on { color: var(--wine); }
  button.star {
    border: 0; background: none; padding: 0; min-height: 0; width: calc(var(--size) + 12px); height: calc(var(--size) + 12px);
    display: grid; place-items: center; border-radius: 8px;
  }
  button.star:disabled { opacity: 1; }
  .readonly .star { font-size: var(--size); }
</style>
