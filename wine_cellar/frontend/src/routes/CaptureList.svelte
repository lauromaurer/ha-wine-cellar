<script lang="ts">
  import { api, type Capture } from "../lib/api";
  import { stillReading, wineTitle } from "../lib/captures";
  import { ai } from "../lib/aiStatus.svelte";
  import { t } from "../lib/i18n.svelte";
  import { formatSize } from "../lib/wine";

  /** Pending captures from quick capture, waiting to be checked. */
  let captures = $state<Capture[]>([]);
  let loaded = $state(false);

  async function load(): Promise<void> {
    try {
      captures = await api.listCaptures();
    } finally {
      loaded = true;
    }
  }
  load();

  // While the AI is still reading, check back every few seconds.
  const busy = $derived(captures.some(stillReading));
  const bottles = $derived(captures.reduce((sum, c) => sum + c.count, 0));
  const unread = $derived(captures.filter((c) => !stillReading(c) && c.status !== "ready").length);

  async function retryAll(): Promise<void> {
    captures = await api.retryAllCaptures();
  }
  $effect(() => {
    if (!busy) return;
    const timer = setInterval(load, 4000);
    return () => clearInterval(timer);
  });

</script>

<section class="card">
  <h2>{t("captures.title")}{#if captures.length}<small class="muted count">{t("list.bottles", { count: bottles })}</small>{/if}</h2>
  {#if !ai.enabled}<p class="muted">{t("aiOff.short")}</p>{/if}
  {#if unread && ai.enabled}
    <button onclick={retryAll}>{t("captures.retryAll", { count: unread })}</button>
  {/if}
  {#if loaded && !captures.length}
    <p class="muted">{t("captures.empty")}</p>
    {#if ai.enabled}<a class="button" href="#/quick">{t("quick.start")}</a>{/if}
  {:else}
    <ul>
      {#each captures as c (c.id)}
        <li>
          <a href="#/captures/{c.id}">
            <img src={c.label_url} alt="" loading="lazy" />
            <span class="text">
              <strong>{wineTitle(c.fields) || t(`captures.status.${c.status}`)}</strong>
              <small class="muted">
                {c.count} × {formatSize(c.size_ml)}
                {#if c.status === "ready" && c.duplicate} · {t("captures.isDuplicate")}{/if}
              </small>
            </span>
            <span class="state {c.status}">{t(`captures.status.${c.status}`)}</span>
          </a>
        </li>
      {/each}
    </ul>
    {#if ai.enabled}<a class="button" href="#/quick">+ {t("quick.title")}</a>{/if}
  {/if}
</section>

<style>
  .card { display: grid; gap: 12px; }
  h2 { margin: 0; }
  .count { margin-left: 8px; font-size: 0.9rem; font-weight: 400; }
  ul { list-style: none; padding: 0; margin: 0; display: grid; gap: 8px; }
  li a {
    display: flex; align-items: center; gap: 12px; padding: 10px 12px; min-height: 64px;
    border: 1px solid var(--border); border-radius: 12px; color: inherit; text-decoration: none;
  }
  img { width: 48px; height: 48px; object-fit: cover; border-radius: 8px; flex: none; background: var(--bg); }
  .text { display: grid; flex: 1; min-width: 0; }
  .text > * { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .state { font-size: 0.8rem; padding: 2px 10px; border-radius: 10px; border: 1px solid var(--border); white-space: nowrap; }
  .state.ready { background: var(--ok); border-color: var(--ok); color: var(--surface); }
  .state.failed, .state.limit, .state.unavailable { color: var(--fail); border-color: var(--fail); }
</style>
