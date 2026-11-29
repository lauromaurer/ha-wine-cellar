<script lang="ts">
  import { api, type WineDetail, type WineFields, type WineType } from "../lib/api";
  import { t } from "../lib/i18n.svelte";
  import { go } from "../lib/router.svelte";
  import TypeDot from "../lib/TypeDot.svelte";
  import { BOTTLE_SIZES, formatSize, WINE_TYPES } from "../lib/wine";

  /** Without `wineId` the form captures a new wine; with it, it edits that wine. */
  let { wineId }: { wineId?: number } = $props();

  // Inputs hold text; they are converted to WineFields only on save.
  const empty = {
    producer: "", name: "", vintage: "", type: "red" as WineType,
    country: "", region: "", grapes: "", price: "", notes: "",
  };
  let form = $state({ ...empty });
  let count = $state(1);
  let sizeMl = $state(750);
  let saving = $state(false);
  let failed = $state(false);
  let saved = $state<WineDetail | null>(null);

  $effect(() => {
    if (wineId === undefined) return;
    api.getWine(wineId).then((wine) => {
      form = {
        producer: wine.producer, name: wine.name, vintage: wine.vintage?.toString() ?? "",
        type: wine.type, country: wine.country, region: wine.region,
        grapes: wine.grapes.join(", "), price: wine.price?.toString() ?? "", notes: wine.notes,
      };
    });
  });

  function toFields(): WineFields {
    const number = (text: string) => (text.trim() === "" ? null : Number(text.replace(",", ".")));
    return {
      producer: form.producer.trim(),
      name: form.name.trim(),
      vintage: number(form.vintage),
      type: form.type,
      country: form.country.trim(),
      region: form.region.trim(),
      grapes: form.grapes.split(",").map((g) => g.trim()).filter(Boolean),
      price: number(form.price),
      notes: form.notes.trim(),
    };
  }

  async function save(event: SubmitEvent): Promise<void> {
    event.preventDefault();
    saving = true;
    failed = false;
    try {
      if (wineId !== undefined) {
        await api.updateWine(wineId, toFields());
        go(`/wine/${wineId}`);
      } else {
        saved = await api.createWine(toFields(), { count, size_ml: sizeMl });
      }
    } catch {
      failed = true;
    } finally {
      saving = false;
    }
  }

  function next(): void {
    form = { ...empty };
    count = 1;
    saved = null;
    window.scrollTo(0, 0);
  }
</script>

{#if saved}
  <section class="card done">
    <p class="big">✓ {t("form.saved", { wine: [saved.producer, saved.name, saved.vintage].filter(Boolean).join(" ") })}</p>
    <p class="muted">{t("form.savedBottles", { count: saved.bottle_count, size: formatSize(sizeMl) })}</p>
    <button class="primary" onclick={next}>{t("form.next")}</button>
    <a class="button" href="#/">{t("form.toList")}</a>
  </section>
{:else}
  <form class="card" onsubmit={save}>
    <h2>{wineId === undefined ? t("form.addTitle") : t("form.editTitle")}</h2>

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

    {#if wineId === undefined}
      <div class="row">
        <fieldset>
          <legend>{t("field.count")}</legend>
          <div class="stepper">
            <button type="button" onclick={() => (count = Math.max(1, count - 1))} aria-label="−1">−</button>
            <input type="number" min="1" max="100" bind:value={count} inputmode="numeric" aria-label={t("field.count")} />
            <button type="button" onclick={() => (count = Math.min(100, count + 1))} aria-label="+1">+</button>
          </div>
        </fieldset>
        <fieldset>
          <legend>{t("field.size")}</legend>
          <div class="segmented">
            {#each BOTTLE_SIZES as size (size)}
              <button type="button" aria-pressed={sizeMl === size} onclick={() => (sizeMl = size)}>{formatSize(size)}</button>
            {/each}
          </div>
        </fieldset>
      </div>
    {/if}

    <label>{t("field.notes")}
      <textarea bind:value={form.notes} rows="2"></textarea>
    </label>

    {#if failed}<p class="error" role="alert">{t("form.error")}</p>{/if}

    <div class="actions">
      <a class="button" href={wineId === undefined ? "#/" : `#/wine/${wineId}`}>{t("form.cancel")}</a>
      <button class="primary" type="submit" disabled={saving}>{saving ? t("form.saving") : t("form.save")}</button>
    </div>
  </form>
{/if}

<style>
  form, .done { display: grid; gap: 14px; }
  h2 { margin: 0; }
  .row { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
  @media (max-width: 480px) { .row { grid-template-columns: 1fr; } }
  .types { display: grid; grid-template-columns: repeat(auto-fill, minmax(118px, 1fr)); gap: 8px; }
  .types button { display: flex; align-items: center; justify-content: center; gap: 8px; }
  .types button[aria-pressed="true"], .segmented button[aria-pressed="true"] {
    border-color: var(--wine); background: var(--wine-soft); font-weight: 600;
  }
  .stepper { display: grid; grid-template-columns: 48px 1fr 48px; gap: 6px; }
  .stepper input { text-align: center; font-variant-numeric: tabular-nums; }
  .stepper button { padding: 0; font-size: 1.4rem; }
  .segmented { display: grid; grid-template-columns: repeat(3, 1fr); gap: 6px; }
  .segmented button { padding: 0 6px; }
  .actions { display: grid; grid-template-columns: 1fr 2fr; gap: 10px; margin-top: 6px; }
  .done .big { font-size: 1.2rem; font-weight: 600; margin: 0; }
  .done .muted { margin: 0 0 6px; }
</style>
