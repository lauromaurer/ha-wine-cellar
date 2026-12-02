<script lang="ts">
  import { untrack } from "svelte";
  import { api, type AiStatus, type Duplicate, type ProfileDraft, type WineDetail } from "../lib/api";
  import { ai } from "../lib/aiStatus.svelte";
  import BottlesPicker from "../lib/BottlesPicker.svelte";
  import { watchDuplicate } from "../lib/duplicateCheck.svelte";
  import DuplicateNotice from "../lib/DuplicateNotice.svelte";
  import { i18n, t } from "../lib/i18n.svelte";
  import { toLabelJpeg } from "../lib/image";
  import ProfileView from "../lib/ProfileView.svelte";
  import { go } from "../lib/router.svelte";
  import { DEFAULT_SIZE_ML, formatSize } from "../lib/wine";
  import WineFieldsEditor from "../lib/WineFieldsEditor.svelte";
  import { emptyForm, formFromWine, toFields, withReading } from "../lib/wineForm";

  /** Without `wineId` the form captures a new wine; with it, it edits that wine. */
  let { wineId }: { wineId?: number } = $props();

  let form = $state(emptyForm());
  let count = $state(1);
  let sizeMl = $state(DEFAULT_SIZE_ML);
  let saving = $state(false);
  let failed = $state(false);
  let saved = $state<WineDetail | null>(null);

  // Capture: front photo → (optional back photo) → one AI call → form.
  // Editing goes straight to the form. The component is re-created per wine
  // ({#key} in App), so the initial wineId is enough.
  type Step = "photo" | "front" | "reading" | "form";
  // With the AI switched off (#22) there is nothing to read: capture starts in the form.
  let step = $state<Step>(untrack(() => wineId) === undefined && ai.enabled ? "photo" : "form");
  $effect(() => {
    if (!ai.enabled && step === "photo") step = "form";
  });
  let camera: HTMLInputElement;
  let backCamera: HTMLInputElement;
  let photoUrl = $state<string | null>(null);
  let backPhotoUrl = $state<string | null>(null);
  let draft = $state<string | null>(null);
  let backDraft = $state<string | null>(null);
  let aiStatus = $state<AiStatus | "upload-failed" | null>(null);
  let profile = $state<ProfileDraft | null>(null);
  let duplicate = $state<Duplicate | null>(null);
  // New wines only: re-check whenever producer, name or vintage change (also when typed by hand).
  if (untrack(() => wineId) === undefined) watchDuplicate(() => form, (d) => (duplicate = d));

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
      form = withReading(form, reading.fields);
    } catch {
      aiStatus = aiStatus ?? "failed";
    }
    step = "form";
  }

  $effect(() => {
    if (wineId === undefined) return;
    api.getWine(wineId).then((wine) => (form = formFromWine(wine)));
  });

  async function save(event: SubmitEvent): Promise<void> {
    event.preventDefault();
    saving = true;
    failed = false;
    try {
      if (wineId !== undefined) {
        await api.updateWine(wineId, toFields(form));
        go(`/wine/${wineId}`);
      } else {
        saved = await api.createWine(
          toFields(form),
          { count, size_ml: sizeMl },
          { front: draft, back: backDraft },
          i18n.lang,
          profile,
        );
      }
    } catch {
      failed = true;
    } finally {
      saving = false;
    }
  }

  /** A Duplicate: add the bottles to the existing wine instead of saving a new one. */
  async function addToDuplicate(): Promise<void> {
    if (!duplicate) return;
    saving = true;
    failed = false;
    try {
      saved = await api.addBottles(duplicate.id, { count, size_ml: sizeMl });
    } catch {
      failed = true;
    } finally {
      saving = false;
    }
  }

  /** Ready for the next wine; opens the camera right away (this runs in a tap, so iOS allows it). */
  function next(): void {
    form = emptyForm();
    count = 1;
    saved = null;
    draft = null;
    backDraft = null;
    aiStatus = null;
    profile = null;
    duplicate = null;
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
    <a class="button" href="#/quick">{t("quick.start")}</a>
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
    <p class="muted">{t(count === 1 ? "form.savedBottle" : "form.savedBottles", { count, size: formatSize(sizeMl) })}</p>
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
    {#if duplicate && wineId === undefined}
      <DuplicateNotice {duplicate} {count} {sizeMl} busy={saving} onadd={addToDuplicate} />
    {/if}

    <WineFieldsEditor bind:form />
    {#if wineId === undefined}<BottlesPicker bind:count bind:sizeMl />{/if}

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
  .actions { display: grid; grid-template-columns: 1fr 2fr; gap: 10px; margin-top: 6px; }
  .done .big, .start .big { font-size: 1.2rem; font-weight: 600; margin: 0; }
  .done .muted { margin: 0 0 6px; }
  .start { display: grid; gap: 14px; text-align: center; }
  .shoot { min-height: 120px; font-size: 1.2rem; gap: 12px; }
  .shoot svg { width: 36px; height: 36px; fill: none; stroke: currentColor; stroke-width: 1.6; stroke-linejoin: round; }
  .photos { display: flex; gap: 8px; }
  .photos .preview { flex: 1; min-width: 0; }
  .back-label { border-style: dashed; }
  .preview { width: 100%; max-height: 260px; object-fit: contain; border-radius: 12px; background: var(--bg); }
  .notice { margin: 0; padding: 10px 14px; border-radius: 12px; background: var(--wine-soft); }
  .notice.warn { background: transparent; border: 1px solid var(--fail); color: var(--fail); }
  .profile { display: grid; gap: 10px; padding: 14px; border-radius: 12px; background: var(--bg); }
  .profile h3 { margin: 0; font-size: 1.05rem; }
</style>
