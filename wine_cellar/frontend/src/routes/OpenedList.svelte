<script lang="ts">
  import BottleLine from "../lib/BottleLine.svelte";
  import { t } from "../lib/i18n.svelte";
  import { moveOpened, opened, refreshOpened } from "../lib/opened.svelte";
  import { formatWhen } from "../lib/wine";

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
        <BottleLine
          {bottle}
          note={bottle.opened_by
            ? t("opened.when", { when: formatWhen(bottle.opened_at), user: bottle.opened_by })
            : t("opened.whenNoUser", { when: formatWhen(bottle.opened_at) })}
        />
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
  .actions { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }
  /* iPad landscape: actions beside the wine, not below it. */
  @media (min-width: 640px) {
    li { grid-template-columns: 1fr auto; align-items: center; }
    .actions { grid-template-columns: auto auto; }
  }
</style>
