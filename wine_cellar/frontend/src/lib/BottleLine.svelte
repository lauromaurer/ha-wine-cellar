<script lang="ts">
  // One Bottle with its Wine, as the Opened and Drunk tabs list them; links to the Wine.
  import type { WineType } from "./api";
  import TypeDot from "./TypeDot.svelte";
  import { formatSize } from "./wine";

  interface Props {
    bottle: {
      wine_id: number;
      size_ml: number;
      producer: string;
      name: string;
      vintage: number | null;
      type: WineType;
      label_url: string | null;
    };
    /** The small line below the wine, e.g. "Geöffnet am … von …". */
    note: string;
  }
  let { bottle, note }: Props = $props();
</script>

<a class="wine" href="#/wine/{bottle.wine_id}">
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
    <span>{[bottle.name, bottle.vintage].filter(Boolean).join(" ")} · {formatSize(bottle.size_ml)}</span>
    <small class="muted">{note}</small>
  </span>
</a>

<style>
  .wine { display: flex; align-items: center; gap: 14px; color: inherit; text-decoration: none; min-width: 0; }
  .thumb { position: relative; width: 48px; height: 48px; flex: none; display: grid; place-items: center; }
  .thumb img { width: 48px; height: 48px; object-fit: cover; border-radius: 8px; }
  .badge { position: absolute; right: -4px; bottom: -4px; display: flex; border: 2px solid var(--surface); border-radius: 50%; }
  .text { display: grid; flex: 1; min-width: 0; }
  .text > * { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
</style>
