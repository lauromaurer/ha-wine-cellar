<script lang="ts">
  // Rate a Bottle (#17): stars save at once; an optional short note below.
  // One rating per Bottle for the household: the last one counts, "von Anna" shows who.
  import { api, type BottleRatingSaved } from "./api";
  import { t } from "./i18n.svelte";
  import StarRating from "./StarRating.svelte";

  interface Props {
    bottle: { id: number; rating: number | null; rating_note: string; rated_by: string };
    /** The parent updates its list with what was saved. */
    onsaved: (saved: BottleRatingSaved) => void;
  }
  let { bottle, onsaved }: Props = $props();

  let busy = $state(false);
  let failed = $state(false);
  let editingNote = $state(false);
  let note = $state("");

  async function save(rating: number | null, newNote: string): Promise<void> {
    busy = true;
    failed = false;
    try {
      onsaved(await api.rateBottle(bottle.id, rating, newNote));
    } catch {
      failed = true;
    } finally {
      busy = false;
    }
  }

  function startNote(): void {
    note = bottle.rating_note;
    editingNote = true;
  }

  async function saveNote(): Promise<void> {
    if (!editingNote) return;
    editingNote = false;
    if (note.trim() !== bottle.rating_note) await save(bottle.rating, note.trim());
  }

  function focus(node: HTMLInputElement): void {
    node.focus();
  }
</script>

<div class="rating">
  <div class="line">
    <StarRating value={bottle.rating} disabled={busy} onchange={(v) => save(v, v === null ? "" : bottle.rating_note)} />
    {#if bottle.rating !== null && !editingNote}
      <button type="button" class="link note-button" onclick={startNote}>
        {bottle.rating_note ? t("rating.editNote") : t("rating.addNote")}
      </button>
    {/if}
  </div>
  {#if editingNote}
    <input
      type="text"
      maxlength="300"
      bind:value={note}
      placeholder={t("rating.notePlaceholder")}
      aria-label={t("rating.note")}
      onblur={saveNote}
      onkeydown={(e) => e.key === "Enter" && (e.currentTarget as HTMLInputElement).blur()}
      use:focus
    />
  {:else if bottle.rating_note}
    <p class="note">«{bottle.rating_note}»</p>
  {/if}
  {#if bottle.rating !== null && bottle.rated_by}<small class="muted">{t("rating.by", { user: bottle.rated_by })}</small>{/if}
  {#if failed}<small class="error" role="alert">{t("error.generic")}</small>{/if}
</div>

<style>
  .rating { display: grid; gap: 4px; justify-items: start; }
  .line { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
  .note-button { font-size: 0.9rem; }
  input { width: 100%; }
  .note { margin: 0; font-style: italic; }
  small { font-size: 0.8rem; }
</style>
