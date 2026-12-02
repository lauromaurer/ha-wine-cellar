<script lang="ts">
  // Daten (#23): download a ZIP backup (this app's format, restored below in #24) or an
  // Excel file. Plain links: the browser downloads, the app checks admin on the request.
  // Import (#24): only this app's own ZIP for now; other formats are backlog #15.
  import { api, ApiError, type RestoreResult, type RestoreSummary } from "../lib/api";
  import { errorText } from "../lib/cellar";
  import { i18n, t } from "../lib/i18n.svelte";

  let picker = $state<HTMLInputElement>();
  let busy = $state(false);
  let summary = $state<RestoreSummary | null>(null);
  let result = $state<RestoreResult | null>(null);
  let error = $state("");

  /** "2026-12-02" → "02.12.2026" (or as the language writes dates). */
  function day(iso: string): string {
    const date = new Date(`${iso}T12:00:00`);
    return Number.isNaN(date.getTime()) ? iso : date.toLocaleDateString(`${i18n.lang}-CH`);
  }

  function refusal(err: unknown): string {
    if (err instanceof ApiError && err.detail) {
      const key = `restore.error.${err.detail}`;
      const text = t(key);
      if (text !== key) return text;
    }
    return errorText(err);
  }

  async function chosen(): Promise<void> {
    const file = picker?.files?.[0];
    if (picker) picker.value = "";
    if (!file) return;
    busy = true;
    error = "";
    result = null;
    summary = null;
    try {
      summary = await api.restoreCheck(file);
    } catch (err) {
      error = refusal(err);
    } finally {
      busy = false;
    }
  }

  async function cancel(): Promise<void> {
    summary = null;
    await api.restoreCancel().catch(() => undefined);
  }

  async function apply(): Promise<void> {
    busy = true;
    error = "";
    try {
      result = await api.restoreApply();
      summary = null;
    } catch (err) {
      error = refusal(err);
    } finally {
      busy = false;
    }
  }
</script>

<section class="card">
  <h3>{t("data.export")}</h3>
  <div class="item">
    <div>
      <strong>{t("data.backup")}</strong>
      <p class="muted">{t("data.backupHint")}</p>
    </div>
    <a class="button primary" href="api/backup" download>⬇ {t("data.backupButton")}</a>
  </div>
  <div class="item">
    <div>
      <strong>{t("data.excel")}</strong>
      <p class="muted">{t("data.excelHint")}</p>
    </div>
    <a class="button" href="api/export.xlsx?lang={i18n.lang}" download>⬇ {t("data.excelButton")}</a>
  </div>
</section>

<section class="card restore">
  <h3>{t("restore.title")}</h3>
  <p class="muted">{t("restore.hint")}</p>
  <input bind:this={picker} type="file" accept=".zip,application/zip" hidden onchange={chosen} />

  {#if result}
    <div class="done" role="status">
      <strong>✓ {t("restore.done", { wines: result.wines, bottles: result.bottles })}</strong>
      <p class="muted">{t("restore.safety", { file: result.safety })}</p>
      <button class="primary" onclick={() => location.reload()}>{t("restore.reload")}</button>
    </div>
  {:else if summary}
    <div class="confirm" role="alertdialog" aria-label={t("restore.confirmTitle")}>
      <strong>{t("restore.confirmTitle")}</strong>
      <p>{t("restore.summary", { created: day(summary.created), version: summary.version, wines: summary.wines, bottles: summary.bottles, photos: summary.photos })}</p>
      <p class="warn">{t("restore.warning")}</p>
      <div class="buttons">
        <button onclick={cancel} disabled={busy}>{t("form.cancel")}</button>
        <button class="danger" onclick={apply} disabled={busy}>{busy ? t("restore.working") : t("restore.apply")}</button>
      </div>
    </div>
  {:else}
    <button onclick={() => picker?.click()} disabled={busy}>⬆ {busy ? t("restore.checking") : t("restore.choose")}</button>
  {/if}
  {#if error}<p class="error" role="alert">{error}</p>{/if}
</section>

<style>
  .restore { margin-top: 14px; display: grid; gap: 10px; justify-items: start; }
  .restore h3, .restore p { margin: 0; }
  .confirm, .done { display: grid; gap: 8px; padding: 14px; border-radius: 12px; width: 100%; }
  .confirm { border: 1px solid var(--fail); background: color-mix(in oklab, var(--fail) 8%, var(--surface)); }
  .done { background: var(--wine-soft); justify-items: start; }
  .warn { font-weight: 600; }
  .buttons { display: flex; gap: 8px; flex-wrap: wrap; }
  h3 { margin: 0 0 12px; }
  .item { display: grid; gap: 10px; padding: 12px 0; border-top: 1px solid var(--border); }
  .item p { margin: 4px 0 0; font-size: 0.9rem; }
  .item .button { justify-self: start; }
  @media (min-width: 640px) {
    .item { grid-template-columns: 1fr auto; align-items: center; }
  }
</style>
