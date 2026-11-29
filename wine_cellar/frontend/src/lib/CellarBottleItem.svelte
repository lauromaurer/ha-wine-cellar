<script lang="ts">
  // One Bottle in a cellar card: label thumbnail, producer, wine, vintage, drinking window.
  import type { Snippet } from "svelte";
  import type { CellarBottle } from "./api";
  import { wineLine } from "./cellar";
  import { t } from "./i18n.svelte";
  import TypeDot from "./TypeDot.svelte";
  import { formatSize } from "./wine";

  let { bottle, actions }: { bottle: CellarBottle; actions?: Snippet } = $props();

  const drinkWindow = $derived(
    bottle.drink_from || bottle.drink_until
      ? t("cellar.window", { from: bottle.drink_from ?? "", until: bottle.drink_until ?? "" })
      : "",
  );
</script>

<div class="item">
  <div class="wine">
    {#if bottle.label_url}
      <span class="thumb">
        <img src={bottle.label_url} alt="" loading="lazy" decoding="async" />
        <span class="badge"><TypeDot type={bottle.type} size={14} /></span>
      </span>
    {:else}
      <span class="thumb none"><TypeDot type={bottle.type} size={18} /></span>
    {/if}
    <span class="text">
      <strong>{bottle.producer}</strong>
      <span>{wineLine(bottle)} · {formatSize(bottle.size_ml)}</span>
      {#if drinkWindow}<small class="muted">{drinkWindow}</small>{/if}
    </span>
  </div>
  {#if actions}<div class="actions">{@render actions()}</div>{/if}
</div>

<style>
  .item {
    display: grid; gap: 10px; padding: 12px;
    background: var(--bg); border: 1px solid var(--border); border-radius: 14px;
  }
  .wine { display: flex; align-items: center; gap: 12px; min-width: 0; }
  .thumb { position: relative; width: 48px; height: 48px; flex: none; display: grid; place-items: center; }
  .thumb img { width: 48px; height: 48px; object-fit: cover; border-radius: 8px; }
  .badge { position: absolute; right: -4px; bottom: -4px; display: flex; border: 2px solid var(--bg); border-radius: 50%; }
  .text { display: grid; flex: 1; min-width: 0; }
  .text > * { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .actions { display: flex; flex-wrap: wrap; gap: 8px; }
  .actions :global(> *) { flex: 1 1 0; white-space: nowrap; }
</style>
