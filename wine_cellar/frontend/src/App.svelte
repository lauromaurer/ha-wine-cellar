<script lang="ts">
  import { getHealth, runSystemCheck, type Check } from "./lib/api";
  import { i18n, setLang, t, type Lang } from "./lib/i18n.svelte";

  let version = $state("");
  let checks = $state<Check[]>([]);
  let running = $state(false);
  let failed = $state(false);

  getHealth()
    .then((health) => (version = health.version))
    .catch(() => (version = "?"));

  async function check(): Promise<void> {
    running = true;
    failed = false;
    try {
      checks = await runSystemCheck();
    } catch {
      failed = true;
    } finally {
      running = false;
    }
  }

  const languages: Lang[] = ["de", "en"];
  const icon = { ok: "✓", fail: "✕", skipped: "–" } as const;
</script>

<main>
  <header>
    <div class="brand">
      <svg class="glass" viewBox="0 0 24 24" aria-hidden="true">
        <path d="M7 3h10l-.6 6.2a4.4 4.4 0 0 1-8.8 0L7 3Zm5 11v5m-3.5 2h7" />
      </svg>
      <div>
        <h1>{t("app.title")}</h1>
        <p class="tagline">{t("app.tagline")}</p>
      </div>
    </div>
    <div class="lang" role="group" aria-label={t("lang.label")}>
      {#each languages as lang (lang)}
        <button aria-pressed={i18n.lang === lang} onclick={() => setLang(lang)}>
          {lang.toUpperCase()}
        </button>
      {/each}
    </div>
  </header>

  <section class="card">
    <h2>{t("check.title")}</h2>
    <p class="muted">{t("check.intro")}</p>
    <button class="primary" onclick={check} disabled={running}>
      {running ? t("check.running") : t("check.run")}
    </button>

    {#if failed}
      <p class="error" role="alert">{t("check.error")}</p>
    {/if}

    {#if checks.length}
      <ul class="checks">
        {#each checks as item (item.id)}
          <li class={item.status}>
            <span class="icon" aria-hidden="true">{icon[item.status]}</span>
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

  {#if version}
    <footer class="muted">{t("app.version", { version })}</footer>
  {/if}
</main>
