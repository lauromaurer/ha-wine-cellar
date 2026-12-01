<script lang="ts">
  // Opened and Drunk tabs, cards view: a grid with a large label photo per bottle.
  import type { Snippet } from "svelte";
  import type { BottleItem } from "./listFilter";
  import TypeDot from "./TypeDot.svelte";

  interface Props {
    items: BottleItem[];
    /** The small line on each card, e.g. "Geöffnet am … von …". */
    note: (item: BottleItem) => string;
    /** Buttons under the card (Opened tab). */
    actions?: Snippet<[BottleItem]>;
  }
  let { items, note, actions }: Props = $props();
</script>

<ul class="cards">
  {#each items as item (item.id)}
    <li>
      <a href="#/wine/{item.wine_id}">
        <span class="photo">
          {#if item.label_url}
            <img src={item.label_url} alt="" loading="lazy" decoding="async" />
            <span class="badge"><TypeDot type={item.type} size={16} /></span>
          {:else}
            <TypeDot type={item.type} size={40} />
          {/if}
        </span>
        <span class="text">
          <strong>{item.producer}</strong>
          <span>{[item.name, item.vintage].filter(Boolean).join(" ")}</span>
          <small class="muted">{note(item)}</small>
        </span>
      </a>
      {#if actions}<div class="actions">{@render actions(item)}</div>{/if}
    </li>
  {/each}
</ul>

<style>
  .cards {
    list-style: none; padding: 0; margin: 0;
    display: grid; gap: 12px; grid-template-columns: repeat(auto-fill, minmax(150px, 1fr));
  }
  li {
    display: grid; grid-template-rows: 1fr auto; overflow: hidden;
    background: var(--surface); border: 1px solid var(--border); border-radius: 14px;
  }
  a { display: grid; grid-template-rows: auto 1fr; color: inherit; text-decoration: none; min-width: 0; }
  a:active { background: var(--wine-soft); }
  .photo { position: relative; aspect-ratio: 3 / 4; display: grid; place-items: center; background: var(--wine-soft); }
  .photo img { width: 100%; height: 100%; object-fit: cover; }
  .badge { position: absolute; right: 8px; bottom: 8px; display: flex; border: 2px solid var(--surface); border-radius: 50%; }
  .text { display: grid; gap: 2px; padding: 10px 12px 12px; min-width: 0; align-content: start; }
  .text > * { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  /* One button per row: "Zurücklegen" / "Ausgetrunken" do not fit side by side on a card. */
  .actions { display: grid; gap: 6px; padding: 0 8px 8px; }
  .actions :global(button) { padding: 0 6px; min-height: 40px; font-size: 0.9rem; }
</style>
