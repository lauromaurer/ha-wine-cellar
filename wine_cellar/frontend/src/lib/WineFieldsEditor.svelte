<script lang="ts">
  import { t } from "./i18n.svelte";
  import TypeDot from "./TypeDot.svelte";
  import { WINE_TYPES } from "./wine";
  import type { WineFormValues } from "./wineForm";

  /** The wine's own fields (type, producer … grapes), shared by every wine form. */
  let { form = $bindable() }: { form: WineFormValues } = $props();
</script>

<fieldset>
  <legend>{t("field.type")}</legend>
  <div class="types">
    {#each WINE_TYPES as wt (wt)}
      <button type="button" aria-pressed={form.type === wt} onclick={() => (form.type = wt)}>
        <TypeDot type={wt} size={14} />{t(`type.${wt}`)}
      </button>
    {/each}
  </div>
</fieldset>

<label>{t("field.producer")} *
  <input bind:value={form.producer} required autocomplete="off" />
</label>
<label>{t("field.name")}
  <input bind:value={form.name} autocomplete="off" />
</label>
<div class="row">
  <label>{t("field.vintage")}
    <input bind:value={form.vintage} inputmode="numeric" pattern="[0-9]{'{4}'}" placeholder={t("field.vintageHint")} />
  </label>
  <label>{t("field.price")}
    <input bind:value={form.price} inputmode="decimal" pattern="[0-9]+([.,][0-9]{'{1,2}'})?" />
  </label>
</div>
<div class="row">
  <label>{t("field.country")}<input bind:value={form.country} autocomplete="off" /></label>
  <label>{t("field.region")}<input bind:value={form.region} autocomplete="off" /></label>
</div>
<label>{t("field.grapes")}
  <input bind:value={form.grapes} placeholder={t("field.grapesHint")} autocomplete="off" />
</label>

<style>
  .row { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
  @media (max-width: 480px) { .row { grid-template-columns: 1fr; } }
  .types { display: grid; grid-template-columns: repeat(auto-fill, minmax(118px, 1fr)); gap: 8px; }
  .types button { display: flex; align-items: center; justify-content: center; gap: 8px; }
  .types button[aria-pressed="true"] { border-color: var(--wine); background: var(--wine-soft); font-weight: 600; }
</style>
