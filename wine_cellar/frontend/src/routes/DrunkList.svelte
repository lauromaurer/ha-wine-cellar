<script lang="ts">
  import { api, type DrunkBottle } from "../lib/api";
  import BottleLine from "../lib/BottleLine.svelte";
  import { t } from "../lib/i18n.svelte";
  import { formatWhen } from "../lib/wine";

  let bottles = $state<DrunkBottle[]>([]);
  let loaded = $state(false);
  let failed = $state(false);

  async function load(): Promise<void> {
    failed = false;
    try {
      bottles = await api.listDrunk();
    } catch {
      failed = true;
    } finally {
      loaded = true;
    }
  }
  load();
</script>

<h2 class="page-title">{t("drunk.title")}</h2>

{#if failed}
  <p class="error" role="alert">
    {t("load.error")} <button class="link" onclick={load}>{t("load.retry")}</button>
  </p>
{:else if loaded && bottles.length === 0}
  <p class="muted empty">{t("drunk.empty")}</p>
{:else}
  <ul class="bottles">
    {#each bottles as bottle (bottle.id)}
      <li>
        <BottleLine
          {bottle}
          note={bottle.finished_by
            ? t("drunk.when", { when: formatWhen(bottle.finished_at), user: bottle.finished_by })
            : t("drunk.whenNoUser", { when: formatWhen(bottle.finished_at) })}
        />
      </li>
    {/each}
  </ul>
{/if}

<style>
  .page-title { margin: 0 0 12px; font-size: 1.4rem; }
  .empty { text-align: center; padding: 48px 0; }
  .bottles { list-style: none; padding: 0; margin: 0; display: grid; gap: 8px; }
  li { padding: 14px 16px; background: var(--surface); border: 1px solid var(--border); border-radius: 14px; }
</style>
