<script lang="ts">
  import { api, type Check } from "../lib/api";
  import { t } from "../lib/i18n.svelte";

  let checks = $state<Check[]>([]);
  let running = $state(false);
  let failed = $state(false);

  async function runCheck(): Promise<void> {
    running = true;
    failed = false;
    try {
      checks = await api.systemCheck();
    } catch {
      failed = true;
    } finally {
      running = false;
    }
  }

  const statusIcon = { ok: "✓", fail: "✕", skipped: "–" } as const;
</script>

<section class="card">
  <h2>{t("check.title")}</h2>
  <p class="muted">{t("check.intro")}</p>
  <button class="primary wide" onclick={runCheck} disabled={running}>
    {running ? t("check.running") : t("check.run")}
  </button>

  {#if failed}<p class="error" role="alert">{t("check.error")}</p>{/if}

  {#if checks.length}
    <ul class="checks">
      {#each checks as item (item.id)}
        <li class={item.status}>
          <span class="icon" aria-hidden="true">{statusIcon[item.status]}</span>
          <div>
            <strong>{t(`check.item.${item.id}`)}</strong>
            <span class="status">{t(`check.status.${item.status}`)}</span>
            <p class="detail">{item.detail}</p>
          </div>
        </li>
      {/each}
    </ul>
  {/if}
</section>

<style>
  h2 { margin: 0 0 4px; }
  .card .muted { margin-bottom: 16px; }
  .checks { list-style: none; padding: 0; margin: 20px 0 0; display: grid; gap: 12px; }
  .checks li { display: flex; gap: 12px; align-items: flex-start; }
  .icon {
    width: 32px; height: 32px; flex: none; display: grid; place-items: center;
    border-radius: 50%; color: var(--surface); font-weight: 700;
  }
  .ok .icon { background: var(--ok); }
  .fail .icon { background: var(--fail); }
  .skipped .icon { background: var(--skipped); }
  .status { margin-left: 8px; font-size: 0.85rem; color: var(--muted); }
  .fail .status { color: var(--fail); }
  .detail { margin: 2px 0 0; font-size: 0.9rem; color: var(--muted); overflow-wrap: anywhere; }
</style>
