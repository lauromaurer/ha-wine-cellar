<script lang="ts">
  import { api, type Capture } from "../lib/api";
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
  const busy = $derived(captures.some((c) => c.status === "pending" || c.status === "reading"));
  $effect(() => {
    if (!busy) return;
    const timer = setInterval(load, 4000);
    return () => clearInterval(timer);
  });

  function title(c: Capture): string {
    return [c.fields.producer, c.fields.name, c.fields.vintage].filter(Boolean).join(" ");
  }
</script>

<section class="card">
  <h2>{t("captures.title")}</h2>
  {#if loaded && !captures.length}
    <p class="muted">{t("captures.empty")}</p>
    <a class="button" href="#/quick">{t("quick.start")}</a>
  {:else}
    <ul>
      {#each captures as c (c.id)}
        <li>
          <a href="#/captures/{c.id}">
            <img src={c.label_url} alt="" loading="lazy" />
            <span class="text">
              <strong>{title(c) || t(`captures.status.${c.status}`)}</strong>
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
    <a class="button" href="#/quick">+ {t("quick.title")}</a>
  {/if}
</section>

<style>
  .card { display: grid; gap: 12px; }
  h2 { margin: 0; }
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
