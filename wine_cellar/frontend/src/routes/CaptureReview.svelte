<script lang="ts">
  import { api, type Capture, type Duplicate } from "../lib/api";
  import BottlesPicker from "../lib/BottlesPicker.svelte";
  import { stillReading } from "../lib/captures";
  import { watchDuplicate } from "../lib/duplicateCheck.svelte";
  import DuplicateNotice from "../lib/DuplicateNotice.svelte";
  import { t } from "../lib/i18n.svelte";
  import ProfileView from "../lib/ProfileView.svelte";
  import { go } from "../lib/router.svelte";
  import WineFieldsEditor from "../lib/WineFieldsEditor.svelte";
  import { emptyForm, toFields, withReading } from "../lib/wineForm";

  /** Check one pending capture: correct what the AI read, then save or add to its duplicate. */
  let { id }: { id: number } = $props();

  let capture = $state<Capture | null>(null);
  let form = $state(emptyForm());
  let count = $state(1);
  let sizeMl = $state(0);
  let busy = $state(false);
  let failed = $state(false);
  let confirmingDiscard = $state(false);

  let duplicate = $state<Duplicate | null>(null);
  let filled = false; // the form is filled once, so later updates never overwrite the user's edits

  function show(c: Capture): void {
    capture = c;
    if (!filled) {
      count = c.count;
      sizeMl = c.size_ml;
    }
    if (!filled && !stillReading(c)) {
      form = withReading(emptyForm(), c.fields);
      filled = true;
    }
  }
  watchDuplicate(() => form, (d) => (duplicate = d));

  $effect(() => {
    api.getCapture(id).then(show, () => go("/captures"));
  });

  // While the AI is still reading this bottle, check back every few seconds.
  const waiting = $derived(capture !== null && stillReading(capture));
  $effect(() => {
    if (!waiting) return;
    const timer = setInterval(() => api.getCapture(id).then(show), 3000);
    return () => clearInterval(timer);
  });

  /** After saving, go straight to the next capture that is ready, else back to the list. */
  async function toNext(): Promise<void> {
    const rest = await api.listCaptures();
    const next = rest.find((c) => c.status === "ready");
    go(next ? `/captures/${next.id}` : "/captures");
  }

  async function finish(action: () => Promise<unknown>): Promise<void> {
    busy = true;
    failed = false;
    try {
      await action();
      await toNext();
    } catch {
      failed = true;
    } finally {
      busy = false;
    }
  }

  function save(event: SubmitEvent): void {
    event.preventDefault();
    finish(() => api.saveCapture(id, toFields(form), { count, size_ml: sizeMl }));
  }

  const addToDuplicate = () =>
    duplicate && finish(() => api.addCaptureTo(id, duplicate!.id, { count, size_ml: sizeMl }));
  const discard = () => finish(() => api.deleteCapture(id));
  const retry = () => api.retryCapture(id).then(show);
</script>

{#if capture}
  <form class="card" onsubmit={save}>
    <h2>{t("captures.review")}</h2>

    <div class="photos">
      <img class="preview" src={capture.label_url} alt="" />
      {#if capture.back_label_url}<img class="preview" src={capture.back_label_url} alt="" />{/if}
    </div>

    {#if waiting}
      <p class="notice" aria-live="polite">{t("captures.status.reading")} …</p>
    {:else if capture.status !== "ready"}
      <p class="notice warn" role="status">{t(`capture.ai.${capture.status}`)}</p>
      <button type="button" onclick={retry}>{t("captures.retry")}</button>
    {/if}

    {#if duplicate}
      <DuplicateNotice {duplicate} {count} {sizeMl} {busy} onadd={addToDuplicate} />
    {/if}

    <WineFieldsEditor bind:form />
    <BottlesPicker bind:count bind:sizeMl />

    {#if capture.profile}
      <section class="profile">
        <h3>{t("profile.title")}</h3>
        <ProfileView profile={capture.profile.profile} drinkFrom={capture.profile.drink_from} drinkUntil={capture.profile.drink_until} />
      </section>
    {/if}

    <label>{t("field.notes")}
      <textarea bind:value={form.notes} rows="2"></textarea>
    </label>

    {#if failed}<p class="error" role="alert">{t("form.error")}</p>{/if}

    <div class="actions">
      {#if confirmingDiscard}
        <button type="button" onclick={() => (confirmingDiscard = false)}>{t("form.cancel")}</button>
        <button type="button" class="danger" onclick={discard} disabled={busy}>{t("captures.discardYes")}</button>
      {:else}
        <button type="button" class="quiet-danger" onclick={() => (confirmingDiscard = true)}>{t("captures.discard")}</button>
        <button class="primary" type="submit" disabled={busy || waiting}>{busy ? t("form.saving") : t("form.save")}</button>
      {/if}
    </div>
  </form>
{/if}

<style>
  form { display: grid; gap: 14px; }
  h2 { margin: 0; }
  .photos { display: flex; gap: 8px; }
  .preview { flex: 1; min-width: 0; width: 100%; max-height: 240px; object-fit: contain; border-radius: 12px; background: var(--bg); }
  .notice { margin: 0; padding: 10px 14px; border-radius: 12px; background: var(--wine-soft); }
  .notice.warn { background: transparent; border: 1px solid var(--fail); color: var(--fail); }
  .profile { display: grid; gap: 10px; padding: 14px; border-radius: 12px; background: var(--bg); }
  .profile h3 { margin: 0; font-size: 1.05rem; }
  .actions { display: grid; grid-template-columns: 1fr 2fr; gap: 10px; margin-top: 6px; }
</style>
