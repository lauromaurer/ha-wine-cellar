<script lang="ts">
  // Info (#21): what the app is, its version, where it lives on GitHub and what changed.
  // For everyone (the footer's version links here).
  import { api } from "../lib/api";
  import { parseChangelog, type ChangelogVersion } from "../lib/changelog";
  import { t } from "../lib/i18n.svelte";

  let { version }: { version: string } = $props();

  const REPO = "https://github.com/lauromaurer/ha-wine-cellar";
  let changes = $state<ChangelogVersion[]>([]);
  let failed = $state(false);
  api.changelog().then((md) => (changes = parseChangelog(md)), () => (failed = true));
</script>

<section class="card about">
  <h3>{t("app.title")}</h3>
  <p>{t("info.about")}</p>
  <dl>
    <dt>{t("info.version")}</dt><dd>{version || "…"}</dd>
    <dt>{t("info.source")}</dt>
    <dd><a href={REPO} target="_blank" rel="noopener noreferrer">github.com/lauromaurer/ha-wine-cellar ↗</a></dd>
    <dt>{t("info.issues")}</dt>
    <dd><a href="{REPO}/issues" target="_blank" rel="noopener noreferrer">{t("info.issuesLink")} ↗</a></dd>
  </dl>
</section>

<section class="card changelog">
  <h3>{t("info.changelog")}</h3>
  {#if failed}
    <p class="error" role="alert">{t("load.error")}</p>
  {:else if !changes.length}
    <p class="muted">…</p>
  {:else}
    {#each changes as change (change.version)}
      <article>
        <h4>{change.version}</h4>
        {#each change.intro as line, i (i)}<p class="muted">{line}</p>{/each}
        {#if change.items.length}
          <ul>{#each change.items as item, i (i)}<li>{item}</li>{/each}</ul>
        {/if}
      </article>
    {/each}
  {/if}
</section>

<style>
  .card { margin-bottom: 14px; }
  h3 { margin: 0 0 8px; }
  .about p { margin: 0 0 12px; }
  dl { display: grid; grid-template-columns: auto 1fr; gap: 6px 14px; margin: 0; }
  dt { color: var(--muted); }
  dd { margin: 0; min-width: 0; overflow-wrap: anywhere; }
  a { color: var(--wine); }
  article + article { margin-top: 14px; padding-top: 14px; border-top: 1px solid var(--border); }
  h4 { margin: 0 0 4px; }
  article p { margin: 0 0 6px; }
  ul { margin: 0; padding-left: 20px; display: grid; gap: 4px; }
</style>
