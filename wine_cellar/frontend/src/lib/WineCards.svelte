<script lang="ts">
  // Wines tab, cards view: a grid with a large label photo per wine.
  import type { Wine } from "./api";
  import { t } from "./i18n.svelte";
  import TypeDot from "./TypeDot.svelte";

  let { wines }: { wines: Wine[] } = $props();
</script>

<ul class="cards">
  {#each wines as wine (wine.id)}
    <li>
      <a href="#/wine/{wine.id}">
        <span class="photo">
          {#if wine.label_url}
            <img src={wine.label_url} alt="" loading="lazy" decoding="async" />
            <span class="badge"><TypeDot type={wine.type} size={16} /></span>
          {:else}
            <TypeDot type={wine.type} size={40} />
          {/if}
        </span>
        <span class="text">
          <strong>{wine.producer}</strong>
          <span>{[wine.name, wine.vintage].filter(Boolean).join(" ")}</span>
          <small class="muted">
            {t("list.bottles", { count: wine.bottle_count })}{#if wine.opened_count}
              · {t("list.opened", { count: wine.opened_count })}{/if}
          </small>
        </span>
      </a>
    </li>
  {/each}
</ul>

<style>
  .cards {
    list-style: none; padding: 0; margin: 0;
    display: grid; gap: 12px; grid-template-columns: repeat(auto-fill, minmax(150px, 1fr));
  }
  a {
    display: grid; height: 100%; overflow: hidden; color: inherit; text-decoration: none;
    background: var(--surface); border: 1px solid var(--border); border-radius: 14px;
  }
  a:active { background: var(--wine-soft); }
  .photo {
    position: relative; aspect-ratio: 3 / 4; display: grid; place-items: center;
    background: var(--wine-soft);
  }
  .photo img { width: 100%; height: 100%; object-fit: cover; }
  .badge { position: absolute; right: 8px; bottom: 8px; display: flex; border: 2px solid var(--surface); border-radius: 50%; }
  .text { display: grid; gap: 2px; padding: 10px 12px 12px; min-width: 0; }
  .text > * { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
</style>
