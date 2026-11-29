<script lang="ts">
  import { api, ApiError, type WineDetail } from "../lib/api";
  import { i18n, t } from "../lib/i18n.svelte";
  import { go } from "../lib/router.svelte";
  import LabelPhoto from "../lib/LabelPhoto.svelte";
  import TypeDot from "../lib/TypeDot.svelte";
  import { bottleSummary } from "../lib/wine";

  let { id }: { id: number } = $props();

  let wine = $state<WineDetail | null>(null);
  let status = $state<"loading" | "ready" | "missing" | "failed">("loading");
  let confirming = $state(false);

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
    <LabelPhoto {wine} onchange={(updated) => (wine = updated)} />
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
        {bottleSummary(wine.bottles.map((b) => b.size_ml))}
        {#each additions as line (line)}<small class="muted">{line}</small>{/each}
      </dd>
      {#if wine.notes}<dt>{t("field.notes")}</dt><dd class="notes">{wine.notes}</dd>{/if}
    </dl>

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
  header { display: flex; gap: 14px; align-items: center; margin-bottom: 16px; }
  h2 { margin: 0; font-size: 1.5rem; }
  .sub { margin: 0; color: var(--muted); font-size: 1.1rem; }
  dl { display: grid; grid-template-columns: max-content 1fr; gap: 10px 18px; margin: 0 0 20px; }
  dt { color: var(--muted); }
  dd { margin: 0; display: grid; gap: 2px; }
  .notes { white-space: pre-wrap; }
  .actions { display: grid; gap: 10px; }
  .confirm { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }
  .actions .error { margin: 0; }
</style>
