<script lang="ts">
  import { untrack } from "svelte";
  import {
    api,
    type AiStatus,
    type ProfileDraft,
    type WineDetail,
    type WineFields,
    type WineType,
  } from "../lib/api";
  import { i18n, t } from "../lib/i18n.svelte";
  import { toLabelJpeg } from "../lib/image";
  import ProfileView from "../lib/ProfileView.svelte";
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

  // Capture: front photo → (optional back photo) → one AI call → form.
  // Editing goes straight to the form. The component is re-created per wine
  // ({#key} in App), so the initial wineId is enough.
  type Step = "photo" | "front" | "reading" | "form";
  let step = $state<Step>(untrack(() => wineId) === undefined ? "photo" : "form");
  let camera: HTMLInputElement;
  let backCamera: HTMLInputElement;
  let photoUrl = $state<string | null>(null);
  let backPhotoUrl = $state<string | null>(null);
  let draft = $state<string | null>(null);
  let backDraft = $state<string | null>(null);
  let aiStatus = $state<AiStatus | "upload-failed" | null>(null);
  let profile = $state<ProfileDraft | null>(null);

  function openCamera(): void {
    camera.click();
  }

  /** Shrink and store a photo; returns its preview URL and draft name. */
  async function store(input: HTMLInputElement): Promise<{ url: string; draft: string } | null> {
    const file = input.files?.[0];
    input.value = "";
    if (!file) return null;
    const jpeg = await toLabelJpeg(file);
    return { url: URL.createObjectURL(jpeg), draft: await api.uploadDraft(jpeg) };
  }

  async function takeFront(): Promise<void> {
    try {
      const photo = await store(camera);
      if (!photo) return;
      ({ url: photoUrl, draft } = photo);
      step = "front";
    } catch {
      aiStatus = "upload-failed";
      step = "form";
    }
  }

  async function takeBack(): Promise<void> {
    try {
      const photo = await store(backCamera);
      if (!photo) return;
      ({ url: backPhotoUrl, draft: backDraft } = photo);
    } catch {
      aiStatus = "upload-failed";
    }
    await readLabels();
  }

  /** One AI call for all photos of the bottle; fills the form, never blocks it. */
  async function readLabels(): Promise<void> {
    const drafts = [draft, backDraft].filter((d): d is string => d !== null);
    step = "reading";
    try {
      const reading = await api.readLabels(drafts, i18n.lang);
      aiStatus = reading.status;
      profile = reading.profile;
      const f = reading.fields;
      form = {
        ...form,
        producer: f.producer ?? form.producer,
        name: f.name ?? form.name,
        vintage: f.vintage?.toString() ?? form.vintage,
        type: f.type ?? form.type,
        country: f.country ?? form.country,
        region: f.region ?? form.region,
        grapes: f.grapes?.join(", ") ?? form.grapes,
      };
    } catch {
      aiStatus = aiStatus ?? "failed";
    }
    step = "form";
  }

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
        saved = await api.createWine(toFields(), { count, size_ml: sizeMl }, { front: draft, back: backDraft }, i18n.lang, profile);
      }
    } catch {
      failed = true;
    } finally {
      saving = false;
    }
  }

  /** Ready for the next wine; opens the camera right away (this runs in a tap, so iOS allows it). */
  function next(): void {
    form = { ...empty };
    count = 1;
    saved = null;
    draft = null;
    backDraft = null;
    aiStatus = null;
    profile = null;
    for (const url of [photoUrl, backPhotoUrl]) if (url) URL.revokeObjectURL(url);
    photoUrl = null;
    backPhotoUrl = null;
    step = "photo";
    window.scrollTo(0, 0);
    openCamera();
  }
</script>

<!-- capture="environment" opens the rear camera directly on phones. -->
<input bind:this={camera} type="file" accept="image/*" capture="environment" hidden onchange={takeFront} />
<input bind:this={backCamera} type="file" accept="image/*" capture="environment" hidden onchange={takeBack} />

{#if step === "photo"}
  <section class="card start">
    <h2>{t("form.addTitle")}</h2>
    <button class="primary shoot" onclick={openCamera}>
      <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 8h3l2-3h6l2 3h3v11H4z" /><circle cx="12" cy="13" r="3.5" /></svg>
      {t("capture.photo")}
    </button>
    <p class="muted">{t("capture.photoHint")}</p>
    <button onclick={() => (step = "form")}>{t("capture.withoutPhoto")}</button>
  </section>
{:else if step === "front"}
  <section class="card start">
    {#if photoUrl}<img class="preview" src={photoUrl} alt="" />{/if}
    <p class="muted">{t("capture.backHint")}</p>
    <button class="back-label" onclick={() => backCamera.click()}>+ {t("capture.backLabel")}</button>
    <button class="primary" onclick={readLabels}>{t("capture.readNow")}</button>
  </section>
{:else if step === "reading"}
  <section class="card start" aria-live="polite">
    <div class="photos">
      {#if photoUrl}<img class="preview" src={photoUrl} alt="" />{/if}
      {#if backPhotoUrl}<img class="preview" src={backPhotoUrl} alt="" />{/if}
    </div>
    <p class="big">{t("capture.analysing")}</p>
    <p class="muted">{t("capture.analysingHint")}</p>
  </section>
{:else if saved}
  <section class="card done">
    <p class="big">✓ {t("form.saved", { wine: [saved.producer, saved.name, saved.vintage].filter(Boolean).join(" ") })}</p>
    <p class="muted">{t(saved.bottle_count === 1 ? "form.savedBottle" : "form.savedBottles", { count: saved.bottle_count, size: formatSize(sizeMl) })}</p>
    <button class="primary" onclick={next}>{t("form.next")}</button>
    <a class="button" href="#/">{t("form.toList")}</a>
  </section>
{:else}
  <form class="card" onsubmit={save}>
    <h2>{wineId === undefined ? t("form.addTitle") : t("form.editTitle")}</h2>

    {#if photoUrl}
      <div class="photos">
        <img class="preview" src={photoUrl} alt="" />
        {#if backPhotoUrl}<img class="preview" src={backPhotoUrl} alt="" />{/if}
      </div>
    {/if}
    {#if aiStatus}
      <p class="notice" class:warn={aiStatus !== "ok"} role="status">{t(`capture.ai.${aiStatus}`)}</p>
    {/if}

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

    {#if profile}
      <section class="profile">
        <h3>{t("profile.title")}</h3>
        <ProfileView profile={profile.profile} drinkFrom={profile.drink_from} drinkUntil={profile.drink_until} />
      </section>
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
  .done .big, .start .big { font-size: 1.2rem; font-weight: 600; margin: 0; }
  .start { display: grid; gap: 14px; text-align: center; }
  .shoot { min-height: 120px; font-size: 1.2rem; gap: 12px; }
  .shoot svg { width: 36px; height: 36px; fill: none; stroke: currentColor; stroke-width: 1.6; stroke-linejoin: round; }
  .photos { display: flex; gap: 8px; }
  .profile { display: grid; gap: 10px; padding: 14px; border-radius: 12px; background: var(--bg); }
  .profile h3 { margin: 0; font-size: 1.05rem; }
  .photos .preview { flex: 1; min-width: 0; }
  .back-label { border-style: dashed; }
  .preview { width: 100%; max-height: 260px; object-fit: contain; border-radius: 12px; background: var(--bg); }
  .notice { margin: 0; padding: 10px 14px; border-radius: 12px; background: var(--wine-soft); }
  .notice.warn { background: transparent; border: 1px solid var(--fail); color: var(--fail); }
  .done .muted { margin: 0 0 6px; }
</style>
