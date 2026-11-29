<script lang="ts">
  import { i18n, t } from "../lib/i18n.svelte";
  import { moveOpened, opened, refreshOpened } from "../lib/opened.svelte";
  import TypeDot from "../lib/TypeDot.svelte";
  import { formatSize } from "../lib/wine";

  // App.svelte reloads the list on every page change, this page included.
  let busy = $state<number | null>(null);
  let failed = $state(false);

  async function move(id: number, action: "putBack" | "finish"): Promise<void> {
    if (busy !== null) return;
    busy = id;
    failed = false;
    try {
      await moveOpened(id, action);
    } catch {
      failed = true;
      await refreshOpened();
    } finally {
      busy = null;
    }
  }

  // SQLite stores UTC "YYYY-MM-DD HH:MM:SS".
  function formatWhen(utc: string): string {
    return new Date(utc.replace(" ", "T") + "Z").toLocaleString(`${i18n.lang}-CH`, {
      dateStyle: "short",
      timeStyle: "short",
    });
  }
</script>

<h2 class="page-title">{t("opened.title")}</h2>

{#if opened.failed}
  <p class="error" role="alert">
    {t("load.error")} <button class="link" onclick={refreshOpened}>{t("load.retry")}</button>
  </p>
{:else if opened.loaded && opened.bottles.length === 0}
  <p class="muted empty">{t("opened.empty")}</p>
{:else}
  {#if failed}<p class="error" role="alert">{t("opened.error")}</p>{/if}
  <ul class="bottles">
    {#each opened.bottles as bottle (bottle.id)}
      <li>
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
            <small class="muted">
              {bottle.opened_by
                ? t("opened.when", { when: formatWhen(bottle.opened_at), user: bottle.opened_by })
                : t("opened.whenNoUser", { when: formatWhen(bottle.opened_at) })}
            </small>
          </span>
        </a>
        <div class="actions">
          <button onclick={() => move(bottle.id, "putBack")} disabled={busy !== null}>
            ↩ {t("opened.putBack")}
          </button>
          <button class="primary" onclick={() => move(bottle.id, "finish")} disabled={busy !== null}>
            ✓ {t("opened.finish")}
          </button>
        </div>
      </li>
    {/each}
  </ul>
{/if}

<style>
  .page-title { margin: 0 0 12px; font-size: 1.4rem; }
  .empty { text-align: center; padding: 48px 0; }
  .bottles { list-style: none; padding: 0; margin: 0; display: grid; gap: 8px; }
  li {
    display: grid; gap: 12px; padding: 14px 16px;
    background: var(--surface); border: 1px solid var(--border); border-radius: 14px;
  }
  .wine { display: flex; align-items: center; gap: 14px; color: inherit; text-decoration: none; min-width: 0; }
  .thumb { position: relative; width: 48px; height: 48px; flex: none; display: grid; place-items: center; }
  .thumb img { width: 48px; height: 48px; object-fit: cover; border-radius: 8px; }
  .badge { position: absolute; right: -4px; bottom: -4px; display: flex; border: 2px solid var(--surface); border-radius: 50%; }
  .text { display: grid; flex: 1; min-width: 0; }
  .text > * { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .actions { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }
  /* iPad landscape: actions beside the wine, not below it. */
  @media (min-width: 640px) {
    li { grid-template-columns: 1fr auto; align-items: center; }
    .actions { grid-template-columns: auto auto; }
  }
</style>
