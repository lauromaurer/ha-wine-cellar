<script lang="ts">
  import { api, ApiError, type Bottle, type FillResult, type WineDetail } from "../lib/api";
  import { placeText } from "../lib/cellar";
  import { ai } from "../lib/aiStatus.svelte";
  import { i18n, t } from "../lib/i18n.svelte";
  import { refreshOpened } from "../lib/opened.svelte";
  import { go } from "../lib/router.svelte";
  import BottlesPicker from "../lib/BottlesPicker.svelte";
  import LabelPhoto from "../lib/LabelPhoto.svelte";
  import PlacePicker from "../lib/PlacePicker.svelte";
  import ProfileCard from "../lib/ProfileCard.svelte";
  import StarRating from "../lib/StarRating.svelte";
  import TypeDot from "../lib/TypeDot.svelte";
  import { bottleSummary, DEFAULT_SIZE_ML, formatSize, formatWhen } from "../lib/wine";

  let { id }: { id: number } = $props();

  let wine = $state<WineDetail | null>(null);
  let status = $state<"loading" | "ready" | "missing" | "failed">("loading");
  let confirming = $state(false);
  let adding = $state(false);
  let addCount = $state(1);
  let addSize = $state(DEFAULT_SIZE_ML);
  let addBusy = $state(false);
  let addFailed = $state(false);

  async function addBottles(): Promise<void> {
    if (!wine || addBusy) return;
    addBusy = true;
    addFailed = false;
    try {
      wine = await api.addBottles(wine.id, { count: addCount, size_ml: addSize });
      adding = false;
      addCount = 1;
    } catch {
      addFailed = true;
    } finally {
      addBusy = false;
    }
  }
  let opening = $state(false);
  let openResult = $state<"done" | "failed" | null>(null);

  /** Open one bottle (the first in the cellar); it then waits on the Opened tab. */
  async function openBottle(): Promise<void> {
    if (!wine || opening) return;
    opening = true;
    openResult = null;
    try {
      wine = await api.openBottle(wine.id);
      openResult = "done";
      refreshOpened();
    } catch {
      openResult = "failed";
    } finally {
      opening = false;
    }
  }
  /** The Bottle whose place is being chosen (Platzieren / Verschieben). */
  let placing = $state<Bottle | null>(null);

  async function placed(): Promise<void> {
    placing = null;
    wine = await api.getWine(id);
  }

  let reading = $state(false);
  let fillResult = $state<FillResult | null>(null);

  /** Offer label reading only if there is a photo and something left to fill. */
  const canFill = $derived.by(() => {
    if (!wine || !(wine.label_url || wine.back_label_url)) return false;
    return !wine.name || wine.vintage === null || !wine.country || !wine.region || !wine.grapes.length;
  });

  async function fillFromLabel(): Promise<void> {
    if (!wine) return;
    reading = true;
    try {
      fillResult = await api.fillFromLabel(wine.id, i18n.lang);
      wine = fillResult.wine;
    } catch {
      fillResult = null;
    } finally {
      reading = false;
    }
  }

  const fillMessage = $derived.by(() => {
    if (!fillResult) return "";
    if (fillResult.status !== "ok") return t(`capture.ai.${fillResult.status}`);
    const n = fillResult.filled.length;
    return n ? t("fill.done", { count: n }) : t("fill.nothing");
  });

  $effect(() => {
    api.getWine(id).then(
      (w) => ((wine = w), (status = "ready")),
      (err) => (status = err instanceof ApiError && err.status === 404 ? "missing" : "failed"),
    );
  });

  // SQLite stores UTC "YYYY-MM-DD HH:MM:SS".
  function formatDate(utc: string): string {
    return new Date(utc.replace(" ", "T") + "Z").toLocaleDateString(`${i18n.lang}-CH`);
  }

  /** One line per (date, user) in which bottles were added. */
  const additions = $derived.by(() => {
    if (!wine) return [];
    const lines = new Set<string>();
    for (const b of wine.bottles) {
      const date = formatDate(b.added_at);
      lines.add(b.added_by ? t("detail.added", { date, user: b.added_by }) : t("detail.addedNoUser", { date }));
    }
    return [...lines];
  });

  async function remove(): Promise<void> {
    await api.deleteWine(id);
    go("/");
  }
</script>

{#if status === "missing"}
  <p class="muted">{t("detail.notFound")}</p>
{:else if status === "failed"}
  <p class="error" role="alert">{t("load.error")}</p>
{:else if wine}
  <article class="card">
    <LabelPhoto {wine} onchange={(updated) => ((wine = updated), (fillResult = null))} />
    {#if wine.label_url || wine.back_label_url}
      <LabelPhoto {wine} side="back" onchange={(updated) => ((wine = updated), (fillResult = null))} />
    {/if}
    {#if canFill && ai.enabled}
      <button class="fill" onclick={fillFromLabel} disabled={reading}>
        ✨ {reading ? t("capture.reading") : t("fill.button")}
      </button>
    {/if}
    {#if fillMessage}<p class="fill-message" role="status">{fillMessage}</p>{/if}
    <header>
      <TypeDot type={wine.type} size={28} />
      <div>
        <h2>{wine.producer}</h2>
        <p class="sub">{wine.name} {wine.vintage ?? t("detail.noVintage")}</p>
      </div>
    </header>

    <dl>
      <dt>{t("field.type")}</dt><dd>{t(`type.${wine.type}`)}</dd>
      {#if wine.region || wine.country}
        <dt>{t("field.region")}</dt><dd>{[wine.region, wine.country].filter(Boolean).join(", ")}</dd>
      {/if}
      {#if wine.grapes.length}<dt>{t("field.grapes")}</dt><dd>{wine.grapes.join(", ")}</dd>{/if}
      {#if wine.price !== null}<dt>{t("field.price")}</dt><dd>{wine.price.toFixed(2)}</dd>{/if}
      <dt>{t("detail.bottles")}</dt>
      <dd>
        {wine.bottles.length ? bottleSummary(wine.bottles.map((b) => b.size_ml)) : t("detail.noneInCellar")}
        {#if wine.opened_count}
          <a class="opened" href="#/opened">{t("detail.openedCount", { count: wine.opened_count })} ›</a>
        {/if}
        {#each additions as line (line)}<small class="muted">{line}</small>{/each}
      </dd>
      {#if wine.notes}<dt>{t("field.notes")}</dt><dd class="notes">{wine.notes}</dd>{/if}
    </dl>

    {#if wine.ratings.length && wine.rating_avg !== null}
      <section class="ratings" aria-label={t("rating.title")}>
        <h3>
          {t("rating.title")}
          <StarRating value={Math.round(wine.rating_avg)} readonly size={18} />
          <span class="muted">{t("rating.average", { avg: wine.rating_avg.toLocaleString(`${i18n.lang}-CH`), count: wine.ratings.length })}</span>
        </h3>
        <ul>
          {#each wine.ratings as r (r.bottle_id)}
            <li>
              <StarRating value={r.rating} readonly size={14} />
              {#if r.note}<span class="note">«{r.note}»</span>{/if}
              <small class="muted">{r.rated_by ? `${r.rated_by} · ` : ""}{formatWhen(r.rated_at)}</small>
            </li>
          {/each}
        </ul>
      </section>
    {/if}

    {#if wine.bottles.length}
      <ul class="places" aria-label={t("detail.places")}>
        {#each wine.bottles as bottle (bottle.id)}
          <li>
            <span class:muted={bottle.rack_id === null && bottle.box_id === null}>
              {formatSize(bottle.size_ml)} · {placeText(bottle)}
            </span>
            <button onclick={() => (placing = bottle)}>
              {bottle.rack_id === null && bottle.box_id === null ? t("cellar.place") : t("cellar.move")}
            </button>
          </li>
        {/each}
      </ul>
    {/if}
    {#if placing}
      <PlacePicker bottle={placing} wineId={wine.id} onplaced={placed} onclose={() => (placing = null)} />
    {/if}

    {#if wine.bottle_count}
      <button class="open primary" onclick={openBottle} disabled={opening}>{t("detail.open")}</button>
    {/if}
    {#if openResult === "done"}
      <p class="open-message" role="status">{t("detail.openDone")} <a href="#/opened">{t("nav.opened")} ›</a></p>
    {:else if openResult === "failed"}
      <p class="error" role="alert">{t("detail.openFailed")}</p>
    {/if}

    {#if adding}
      <div class="add-bottles">
        <BottlesPicker bind:count={addCount} bind:sizeMl={addSize} />
        <div class="confirm">
          <button onclick={() => (adding = false)}>{t("form.cancel")}</button>
          <button class="primary" onclick={addBottles} disabled={addBusy}>{t(addCount === 1 ? "bottles.addOne" : "bottles.add", { count: addCount, size: formatSize(addSize) })}</button>
        </div>
        {#if addFailed}<p class="error" role="alert">{t("form.error")}</p>{/if}
      </div>
    {:else}
      <button class="add-more" onclick={() => (adding = true)}>+ {t("detail.addBottles")}</button>
    {/if}

    <ProfileCard {wine} onchange={(updated) => (wine = updated)} />

    <div class="actions">
      <a class="button primary" href="#/wine/{wine.id}/edit">{t("detail.edit")}</a>
      {#if confirming}
        <p class="error">{t("detail.deleteConfirm", { count: wine.bottle_count })}</p>
        <div class="confirm">
          <button onclick={() => (confirming = false)}>{t("form.cancel")}</button>
          <button class="danger" onclick={remove}>{t("detail.deleteYes")}</button>
        </div>
      {:else}
        <button class="quiet-danger" onclick={() => (confirming = true)}>{t("detail.delete")}</button>
      {/if}
    </div>
  </article>
{/if}

<style>
  .ratings { margin: 4px 0 14px; }
  .ratings h3 { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; margin: 0 0 8px; font-size: 1rem; }
  .ratings h3 .muted { font-weight: 400; font-size: 0.9rem; }
  .ratings ul { list-style: none; margin: 0; padding: 0; display: grid; gap: 6px; }
  .ratings li { display: flex; flex-wrap: wrap; align-items: baseline; gap: 4px 10px; }
  .ratings .note { font-style: italic; }
  .fill { width: 100%; margin-bottom: 12px; }
  .fill-message { margin: -4px 0 12px; color: var(--muted); text-align: center; }
  header { display: flex; gap: 14px; align-items: center; margin-bottom: 16px; }
  h2 { margin: 0; font-size: 1.5rem; }
  .sub { margin: 0; color: var(--muted); font-size: 1.1rem; }
  dl { display: grid; grid-template-columns: max-content 1fr; gap: 10px 18px; margin: 0 0 20px; }
  dt { color: var(--muted); }
  dd { margin: 0; display: grid; gap: 2px; }
  .notes { white-space: pre-wrap; }
  .actions { display: grid; gap: 10px; }
  .open { width: 100%; margin: -8px 0 16px; }
  .open-message { margin: -8px 0 16px; color: var(--muted); text-align: center; }
  .opened { color: var(--wine); font-weight: 600; text-decoration: none; }
  .places { list-style: none; padding: 0; margin: -8px 0 16px; display: grid; gap: 6px; }
  .places li {
    display: flex; align-items: center; justify-content: space-between; gap: 10px;
    padding: 4px 4px 4px 12px; border-radius: 12px; background: var(--bg);
  }
  .add-more { width: 100%; margin: -8px 0 16px; border-style: dashed; }
  .add-bottles { display: grid; gap: 10px; margin: -8px 0 16px; padding: 12px; border-radius: 12px; background: var(--bg); }
  .confirm { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }
  .actions .error { margin: 0; }
</style>
