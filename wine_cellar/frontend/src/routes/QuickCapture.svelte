<script lang="ts">
  import { api, type Capture } from "../lib/api";
  import BottlesPicker from "../lib/BottlesPicker.svelte";
  import { i18n, t } from "../lib/i18n.svelte";
  import { toLabelJpeg } from "../lib/image";
  import { go } from "../lib/router.svelte";

  /** Quick capture in the cellar: photo, quantity, next. The AI reads in the background. */

  interface Photo {
    url: string; // preview, shown at once
    draft: Promise<string>; // upload runs while the user sets the quantity
  }

  let camera: HTMLInputElement;
  let backCamera: HTMLInputElement;
  let front = $state<Photo | null>(null);
  let back = $state<Photo | null>(null);
  let count = $state(1);
  let sizeMl = $state(750);
  let sending = $state(false);
  let failed = $state(false);
  let captured = $state(0);
  let queue = $state<Capture[]>([]);

  const reading = $derived(queue.filter((c) => c.status === "pending" || c.status === "reading").length);

  async function refreshQueue(): Promise<void> {
    try {
      queue = await api.listCaptures();
    } catch {
      // the counter is only informative
    }
  }
  refreshQueue();
  $effect(() => {
    const timer = setInterval(refreshQueue, 4000);
    return () => clearInterval(timer);
  });

  /** Preview from the original photo at once; shrink and upload in the background. */
  function take(input: HTMLInputElement): Photo | null {
    const file = input.files?.[0];
    input.value = "";
    if (!file) return null;
    return { url: URL.createObjectURL(file), draft: toLabelJpeg(file).then((j) => api.uploadDraft(j)) };
  }

  function takeFront(): void {
    front = take(camera);
    failed = false;
  }

  function takeBack(): void {
    back = take(backCamera);
  }

  /** Hand the bottle over to the background reading; returns false if the upload failed. */
  async function send(): Promise<boolean> {
    if (!front) return true;
    sending = true;
    failed = false;
    try {
      const frontDraft = await front.draft;
      const backDraft = back ? await back.draft : null;
      await api.createCapture(frontDraft, backDraft, { count, size_ml: sizeMl }, i18n.lang);
      captured += 1;
      for (const photo of [front, back]) if (photo) URL.revokeObjectURL(photo.url);
      front = null;
      back = null;
      count = 1;
      refreshQueue();
      return true;
    } catch {
      failed = true;
      return false;
    } finally {
      sending = false;
    }
  }

  async function next(): Promise<void> {
    if (await send()) camera.click(); // still inside the tap, so iOS allows the camera
  }

  async function done(): Promise<void> {
    if (await send()) go("/captures");
  }
</script>

<input bind:this={camera} type="file" accept="image/*" capture="environment" hidden onchange={takeFront} />
<input bind:this={backCamera} type="file" accept="image/*" capture="environment" hidden onchange={takeBack} />

<section class="card quick">
  <h2>{t("quick.title")}</h2>
  <p class="muted status" aria-live="polite">
    {t("quick.counter", { captured, reading })}
  </p>

  {#if !front}
    <button class="primary shoot" onclick={() => camera.click()}>
      <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 8h3l2-3h6l2 3h3v11H4z" /><circle cx="12" cy="13" r="3.5" /></svg>
      {t("capture.photo")}
    </button>
    <p class="muted">{t("quick.hint")}</p>
    {#if queue.length}
      <a class="button" href="#/captures">{t("quick.toReview", { count: queue.length })}</a>
    {/if}
  {:else}
    <div class="photos">
      <img class="preview" src={front.url} alt="" />
      {#if back}<div class="back-done">✓ {t("quick.backTaken")}</div>{/if}
    </div>
    {#if !back}
      <button class="back-label" onclick={() => backCamera.click()}>+ {t("capture.backLabel")}</button>
    {/if}

    <BottlesPicker bind:count bind:sizeMl />

    {#if failed}<p class="error" role="alert">{t("quick.failed")}</p>{/if}
    <button class="primary big" onclick={next} disabled={sending}>{t("form.next")}</button>
    <button onclick={done} disabled={sending}>{t("quick.done")}</button>
  {/if}
</section>

<style>
  .quick { display: grid; gap: 14px; }
  h2 { margin: 0; }
  .status { margin: -8px 0 0; font-variant-numeric: tabular-nums; }
  .shoot { min-height: 140px; font-size: 1.25rem; gap: 12px; }
  .shoot svg { width: 40px; height: 40px; fill: none; stroke: currentColor; stroke-width: 1.6; stroke-linejoin: round; }
  .photos { display: flex; gap: 8px; align-items: stretch; }
  .preview { flex: 1; min-width: 0; max-height: 240px; object-fit: contain; border-radius: 12px; background: var(--bg); }
  .back-done { flex: 0 0 30%; display: grid; place-items: center; border-radius: 12px; background: var(--wine-soft); text-align: center; padding: 8px; }
  .back-label { border-style: dashed; }
  .big { min-height: 64px; font-size: 1.15rem; }
</style>
