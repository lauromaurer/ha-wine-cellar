<script lang="ts">
  // Daten (#23): download a ZIP backup (this app's format, restored below in #24) or an
  // Excel file. Plain links: the browser downloads, the app checks admin on the request.
  import { i18n, t } from "../lib/i18n.svelte";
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

<style>
  h3 { margin: 0 0 12px; }
  .item { display: grid; gap: 10px; padding: 12px 0; border-top: 1px solid var(--border); }
  .item p { margin: 4px 0 0; font-size: 0.9rem; }
  .item .button { justify-self: start; }
  @media (min-width: 640px) {
    .item { grid-template-columns: 1fr auto; align-items: center; }
  }
</style>
