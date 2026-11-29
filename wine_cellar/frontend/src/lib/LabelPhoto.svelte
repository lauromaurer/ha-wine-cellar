<script lang="ts">
  import { api, type LabelSide, type WineDetail } from "./api";
  import { t } from "./i18n.svelte";
  import { toLabelJpeg } from "./image";

  /** Shows a wine's label photo (front or back) and lets the user add or replace it. */
  let {
    wine,
    side = "front",
    onchange,
  }: { wine: WineDetail; side?: LabelSide; onchange: (wine: WineDetail) => void } = $props();

  const url = $derived(side === "front" ? wine.label_url : wine.back_label_url);

  let input: HTMLInputElement;
  let uploading = $state(false);
  let failed = $state(false);

  async function upload(): Promise<void> {
    const file = input.files?.[0];
    input.value = ""; // allow picking the same file again
    if (!file) return;
    uploading = true;
    failed = false;
    try {
      onchange(await api.uploadLabel(wine.id, await toLabelJpeg(file), side));
    } catch {
      failed = true;
    } finally {
      uploading = false;
    }
  }
</script>

<!-- No `capture` attribute: iOS then offers both camera and photo library. -->
<input bind:this={input} type="file" accept="image/*" hidden onchange={upload} />

{#if url}
  <figure class={side}>
    <img src={url} alt={t(side === "front" ? "label.alt" : "label.altBack", { wine: wine.producer })} />
    <button class="replace" onclick={() => input.click()} disabled={uploading}>
      {uploading ? t("label.uploading") : t("label.replace")}
    </button>
  </figure>
{:else}
  <button class="add {side}" onclick={() => input.click()} disabled={uploading}>
    <svg viewBox="0 0 24 24" aria-hidden="true">
      <path d="M4 8h3l2-3h6l2 3h3v11H4z" /><circle cx="12" cy="13" r="3.5" />
    </svg>
    {uploading ? t("label.uploading") : t(side === "front" ? "label.add" : "label.addBack")}
  </button>
{/if}
{#if failed}<p class="error" role="alert">{t("label.error")}</p>{/if}

<style>
  figure { margin: 0 0 16px; position: relative; }
  img {
    display: block; width: 100%; max-height: 320px; object-fit: contain;
    background: var(--bg); border-radius: 12px;
  }
  .replace { position: absolute; right: 8px; bottom: 8px; min-height: 40px; background: color-mix(in srgb, var(--surface) 88%, transparent); }
  .add {
    width: 100%; min-height: 96px; margin-bottom: 16px; gap: 10px;
    border-style: dashed; color: var(--muted); background: var(--bg);
  }
  .add svg { width: 28px; height: 28px; fill: none; stroke: currentColor; stroke-width: 1.6; stroke-linejoin: round; }
  .error { margin: -8px 0 16px; }
  /* The back label is secondary: smaller photo, slim add button. */
  figure.back img { max-height: 200px; }
  .add.back { min-height: 52px; border-style: dashed; }
</style>
