<script lang="ts">
  // "Was passt dazu?" (module 3): say or type what you eat, get bottles from the cellar.
  // The field gets focus at once, so the keyboard (with its dictation microphone) opens.
  import { t } from "./i18n.svelte";
  import { hasChip, PAIRING_CHIPS, toggleChip } from "./pairing";
  import Sheet from "./Sheet.svelte";

  let { onclose }: { onclose: () => void } = $props();

  let question = $state("");
  /** Slice 1 (#11): asking does nothing yet; the AI answer follows in #12/#13. */
  let askedOnce = $state(false);

  function ask(): void {
    if (!question.trim()) return;
    askedOnce = true;
  }

  function keydown(event: KeyboardEvent): void {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      ask();
    }
  }

  function focus(node: HTMLTextAreaElement): void {
    node.focus();
  }
</script>

<Sheet title={t("pairing.title")} {onclose}>
  <p class="intro">{t("pairing.intro")}</p>
  <form class="ask" onsubmit={(e) => { e.preventDefault(); ask(); }}>
    <textarea
      rows="2"
      bind:value={question}
      onkeydown={keydown}
      placeholder={t("pairing.placeholder")}
      aria-label={t("pairing.title")}
      use:focus
    ></textarea>
    <div class="chips" role="group" aria-label={t("pairing.chips")}>
      {#each PAIRING_CHIPS as chip (chip)}
        {@const word = t(`pairing.chip.${chip}`)}
        <button
          type="button"
          class="chip"
          aria-pressed={hasChip(question, word)}
          onclick={() => (question = toggleChip(question, word))}
        >{word}</button>
      {/each}
    </div>
    <button class="primary submit" type="submit" disabled={!question.trim()}>
      <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3l1.8 4.7 4.7 1.8-4.7 1.8L12 16l-1.8-4.7-4.7-1.8 4.7-1.8Z M18.5 14.5l.8 2 2 .8-2 .8-.8 2-.8-2-2-.8 2-.8Z" /></svg>
      {t("pairing.ask")}
    </button>
    {#if askedOnce}<p class="muted soon" role="status">{t("pairing.comingSoon")}</p>{/if}
  </form>
</Sheet>

<style>
  .intro { margin: -4px 0 14px; color: var(--muted); font-size: 0.95rem; line-height: 1.45; }
  .ask { display: grid; gap: 14px; }
  textarea { width: 100%; resize: vertical; min-height: 3.2em; font: inherit; }
  .chips { display: flex; flex-wrap: wrap; gap: 8px; }
  .chip { min-height: 40px; border-radius: 20px; padding: 0 14px; }
  .chip[aria-pressed="true"] { border-color: var(--wine); background: var(--wine-soft); font-weight: 600; }
  .submit { display: inline-flex; align-items: center; justify-content: center; gap: 8px; min-height: 48px; }
  .submit svg { width: 20px; height: 20px; fill: currentColor; }
  .soon { text-align: center; font-size: 0.9rem; }
</style>
