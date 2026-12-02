<script lang="ts">
  // "Was passt dazu?" (module 3): say or type what you eat, get up to three bottles from the
  // cellar with taste, why and a rule of thumb; open one or see where it lies.
  // The field gets focus at once, so the keyboard (with its dictation microphone) opens.
  // Earlier questions (#14) are listed below: tap one to see its answer again (no AI call).
  import { tick, untrack } from "svelte";
  import { api, type PairingAnswer, type PairingEntry, type PairingPick } from "./api";
  import { i18n, t } from "./i18n.svelte";
  import { ai } from "./aiStatus.svelte";
  import { refreshOpened } from "./opened.svelte";
  import { hasChip, PAIRING_CHIPS, toggleChip } from "./pairing";
  import { pairingSheet } from "./pairingState.svelte";
  import { go } from "./router.svelte";
  import Sheet from "./Sheet.svelte";
  import TypeDot from "./TypeDot.svelte";
  import { formatWhen } from "./wine";

  /** `entry`: a saved answer to show at once (e.g. back from the Keller tab). Read once:
   *  the pop-up is created anew each time it opens. */
  let { entry = null, onclose }: { entry?: number | null; onclose: () => void } = $props();
  const startEntry = untrack(() => entry);

  let question = $state("");
  let asking = $state(false);
  let answer = $state<PairingAnswer | null>(null);
  /** The history entry shown; `savedMeta` is set when it is an earlier answer, not a fresh one. */
  let currentId = $state<number | null>(null);
  let savedMeta = $state<{ when: string; user: string } | null>(null);
  let history = $state<PairingEntry[]>([]);
  let networkError = $state(false);

  async function loadHistory(): Promise<void> {
    try {
      history = await api.pairingHistory();
    } catch {
      // The list is a convenience; asking still works without it.
    }
  }

  async function showSaved(id: number): Promise<void> {
    networkError = false;
    openedHere = [];
    try {
      const saved = await api.savedPairing(id);
      question = saved.question;
      answer = { status: "ok", picks: saved.picks, detail: "", id: saved.id };
      currentId = saved.id;
      savedMeta = { when: formatWhen(saved.asked_at), user: saved.asked_by };
    } catch {
      answer = null;
      networkError = true;
    }
    await tick();
    answerEl?.scrollIntoView({ block: "start", behavior: "smooth" });
  }

  async function deleteEntry(id: number): Promise<void> {
    history = history.filter((h) => h.id !== id);
    if (currentId === id) currentId = null;
    if (pairingSheet.returnTo === id) pairingSheet.returnTo = null;
    try {
      await api.deletePairing(id);
    } catch {
      await loadHistory(); // show the truth again
    }
  }

  /** Wines opened from this answer (button turns into "✓ Geöffnet"). */
  let openedHere = $state<number[]>([]);
  let opening = $state<number | null>(null);
  let openFailed = $state(false);

  async function ask(): Promise<void> {
    if (!question.trim() || asking) return;
    asking = true;
    networkError = false;
    openedHere = [];
    try {
      answer = await api.pair(question.trim(), i18n.lang);
      currentId = answer.id;
      savedMeta = null;
      if (answer.id !== null) loadHistory();
    } catch {
      answer = null;
      networkError = true;
    } finally {
      asking = false;
    }
    // The answer starts below the field and chips: bring it into view.
    await tick();
    answerEl?.scrollIntoView({ block: "start", behavior: "smooth" });
  }

  let answerEl = $state<HTMLElement>();

  function keydown(event: KeyboardEvent): void {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      ask();
    }
  }

  /** Focus the field (keyboard opens) only for a new question, not when showing an earlier answer. */
  function focus(node: HTMLTextAreaElement, enabled: boolean): void {
    if (enabled) node.focus();
  }

  async function openOne(pick: PairingPick): Promise<void> {
    if (opening !== null) return;
    opening = pick.wine_id;
    openFailed = false;
    try {
      const wine = await api.openBottle(pick.wine_id);
      pick.cellar = wine.bottle_count;
      openedHere = [...openedHere, pick.wine_id];
      await refreshOpened();
    } catch {
      openFailed = true;
    } finally {
      opening = null;
    }
  }

  function showInCellar(pick: PairingPick): void {
    pairingSheet.returnTo = currentId; // the Keller bar offers "↩ Vorschläge" back to this answer
    onclose();
    go(`/cellar/wine/${pick.wine_id}`);
  }

  /** "Regal A · Reihe 2 (2), Kiste Barolo (6) · 1 nicht platziert" */
  function where(pick: PairingPick): string {
    const places = pick.places.map((p) => {
      const name = p.rack !== null && p.row !== null
        ? t("cellar.rowTitle", { rack: p.rack, row: p.row })
        : t("cellar.box", { name: p.box ?? "" });
      return `${name} (${p.count})`;
    });
    if (pick.not_placed) places.push(t("cellar.highlightNotPlaced", { count: pick.not_placed }));
    return places.join(" · ");
  }

  // Start-up (last, so every variable above exists).
  loadHistory();
  if (startEntry !== null) showSaved(startEntry);
</script>

<Sheet title={t("pairing.title")} {onclose}>
  {#if !ai.enabled}
    <div class="ai-off" role="status">
      <strong>{t("aiOff.title")}</strong>
      <p>{t("aiOff.text")}</p>
    </div>
  {:else}
  <p class="intro">{t("pairing.intro")}</p>
  <form class="ask" onsubmit={(e) => { e.preventDefault(); ask(); }}>
    <textarea
      rows="2"
      bind:value={question}
      onkeydown={keydown}
      placeholder={t("pairing.placeholder")}
      aria-label={t("pairing.title")}
      use:focus={startEntry === null}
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
    <button class="primary submit" type="submit" disabled={!question.trim() || asking}>
      <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3l1.8 4.7 4.7 1.8-4.7 1.8L12 16l-1.8-4.7-4.7-1.8 4.7-1.8Z M18.5 14.5l.8 2 2 .8-2 .8-.8 2-.8-2-2-.8 2-.8Z" /></svg>
      {asking ? t("pairing.asking") : answer ? t("pairing.askAgain") : t("pairing.ask")}
    </button>
  </form>
  {/if}

  <div class="answer" aria-live="polite" bind:this={answerEl}>
    {#if asking}
      <p class="muted status"><span class="spinner" aria-hidden="true"></span>{t("pairing.thinking")}</p>
    {:else if networkError}
      <p class="error" role="alert">{t("pairing.networkError")}</p>
    {:else if answer && answer.status !== "ok"}
      <p class={answer.status === "empty" ? "muted status" : "error"} role="alert">{t(`pairing.status.${answer.status}`)}</p>
    {:else if answer && answer.picks.length === 0}
      <p class="muted status">{t("pairing.none")}</p>
    {:else if answer}
      {#if openFailed}<p class="error" role="alert">{t("error.generic")}</p>{/if}
      {#if savedMeta}
        <p class="muted meta">{savedMeta.user ? t("pairing.askedBy", savedMeta) : t("pairing.askedAt", savedMeta)}</p>
      {/if}
      <ol class="picks">
        {#each answer.picks as pick (pick.wine_id)}
          {@const done = openedHere.includes(pick.wine_id)}
          <li class="pick">
            <div class="wine">
              {#if pick.label_url}
                <span class="thumb">
                  <img src={pick.label_url} alt="" loading="lazy" decoding="async" />
                  <span class="badge"><TypeDot type={pick.type} size={14} /></span>
                </span>
              {:else}
                <span class="thumb none"><TypeDot type={pick.type} size={20} /></span>
              {/if}
              <span class="title">
                <strong>{pick.producer}</strong>
                <span>{[pick.name, pick.vintage].filter(Boolean).join(" ")}</span>
                <small class="muted">{pick.cellar === 0 && !done ? t("pairing.notInCellar") : where(pick)}</small>
              </span>
            </div>
            <dl>
              {#if pick.taste}<dt>{t("pairing.taste")}</dt><dd>{pick.taste}</dd>{/if}
              {#if pick.why}<dt>{t("pairing.why")}</dt><dd>{pick.why}</dd>{/if}
            </dl>
            {#if pick.rule}<p class="rule"><span aria-hidden="true">💡</span> <span><b>{t("pairing.rule")}:</b> {pick.rule}</span></p>{/if}
            <div class="actions">
              <button class="primary" onclick={() => openOne(pick)} disabled={done || opening !== null || pick.cellar === 0}>
                {done ? `✓ ${t("pairing.opened")}` : t("cellar.open")}
              </button>
              <button onclick={() => showInCellar(pick)} disabled={!pick.places.length}>{t("pairing.showInCellar")}</button>
            </div>
            {#if done}<a class="to-opened" href="#/opened" onclick={onclose}>{t("nav.opened")} ›</a>{/if}
          </li>
        {/each}
      </ol>
    {/if}
  </div>

  {#if history.length}
    <section class="history" aria-label={t("pairing.history")}>
      <h4>{t("pairing.history")}</h4>
      <ul>
        {#each history as item (item.id)}
          <li class:current={item.id === currentId}>
            <button class="entry" onclick={() => showSaved(item.id)}>
              <span class="q">{item.question}</span>
              <small class="muted">{formatWhen(item.asked_at)}{item.asked_by ? ` · ${item.asked_by}` : ""}</small>
            </button>
            <button class="delete" onclick={() => deleteEntry(item.id)} aria-label={t("pairing.delete")} title={t("pairing.delete")}>✕</button>
          </li>
        {/each}
      </ul>
    </section>
  {/if}
</Sheet>

<style>
  .ai-off { display: grid; gap: 6px; padding: 14px; border-radius: 12px; background: var(--wine-soft); margin-bottom: 14px; }
  .ai-off p { margin: 0; }
  .intro { margin: -4px 0 14px; color: var(--muted); font-size: 0.95rem; line-height: 1.45; }
  .ask { display: grid; gap: 14px; }
  textarea { width: 100%; resize: vertical; min-height: 3.2em; font: inherit; }
  .chips { display: flex; flex-wrap: wrap; gap: 8px; }
  .chip { min-height: 40px; border-radius: 20px; padding: 0 14px; }
  .chip[aria-pressed="true"] { border-color: var(--wine); background: var(--wine-soft); font-weight: 600; }
  .submit { display: inline-flex; align-items: center; justify-content: center; gap: 8px; min-height: 48px; }
  .submit svg { width: 20px; height: 20px; fill: currentColor; }
  .answer { margin-top: 14px; }
  .answer:empty { display: none; }
  .status { display: flex; align-items: center; justify-content: center; gap: 10px; text-align: center; padding: 8px 0; }
  .spinner {
    width: 18px; height: 18px; border-radius: 50%; border: 2px solid var(--border); border-top-color: var(--wine);
    animation: spin 0.9s linear infinite; flex: none;
  }
  @keyframes spin { to { transform: rotate(360deg); } }
  @media (prefers-reduced-motion: reduce) { .spinner { animation-duration: 3s; } }
  .picks { list-style: none; margin: 0; padding: 0; display: grid; gap: 12px; }
  .pick { display: grid; gap: 10px; padding: 14px; border: 1px solid var(--border); border-radius: 14px; background: var(--bg); }
  .wine { display: flex; align-items: center; gap: 12px; min-width: 0; }
  .thumb { position: relative; width: 48px; height: 48px; flex: none; display: grid; place-items: center; }
  .thumb img { width: 48px; height: 48px; object-fit: cover; border-radius: 8px; }
  .badge { position: absolute; right: -4px; bottom: -4px; display: flex; border: 2px solid var(--bg); border-radius: 50%; }
  .title { display: grid; min-width: 0; }
  .title > * { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  dl { margin: 0; display: grid; grid-template-columns: auto 1fr; gap: 4px 10px; }
  dt { color: var(--muted); font-size: 0.85rem; padding-top: 2px; }
  dd { margin: 0; }
  .rule { margin: 0; display: flex; gap: 6px; padding: 8px 10px; border-radius: 10px; background: var(--wine-soft); font-size: 0.95rem; }
  .actions { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }
  .actions button { min-height: 44px; }
  .meta { margin: 0 0 8px; font-size: 0.85rem; }
  .history { margin-top: 18px; padding-top: 14px; border-top: 1px solid var(--border); }
  .history h4 { margin: 0 0 8px; font-size: 0.95rem; color: var(--muted); }
  .history ul { list-style: none; margin: 0; padding: 0; display: grid; gap: 4px; }
  .history li { display: flex; align-items: center; gap: 6px; border-radius: 10px; }
  .history li.current { background: var(--wine-soft); }
  .entry {
    flex: 1; min-width: 0; display: grid; justify-content: stretch; justify-items: start; text-align: left; gap: 1px;
    border: 0; background: none; padding: 8px 10px; min-height: 48px; font: inherit; color: inherit;
  }
  .entry .q { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .entry small { font-size: 0.8rem; }
  .delete { flex: none; width: 44px; min-height: 44px; padding: 0; border: 0; background: none; color: var(--muted); }
  .to-opened { justify-self: end; font-size: 0.9rem; color: var(--wine); }
  @media (max-width: 420px) { dl { grid-template-columns: 1fr; } dt { padding-top: 0; } }
</style>
