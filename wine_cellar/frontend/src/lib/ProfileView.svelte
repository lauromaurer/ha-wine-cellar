<script lang="ts">
  import type { Profile } from "./api";
  import { i18n, t } from "./i18n.svelte";

  /** Shows a Profile and its Drinking window; used on the detail view and during capture. */
  let {
    profile,
    drinkFrom,
    drinkUntil,
  }: { profile: Profile; drinkFrom: number | null; drinkUntil: number | null } = $props();

  const lang = $derived(i18n.lang);
  const scales = $derived(
    ([
      ["body", profile.body],
      ["acidity", profile.acidity],
      ["tannin", profile.tannin],
      ["sweetness", profile.sweetness],
    ] as const).filter(([, value]) => value !== null),
  );

  /** Where today falls in the Drinking window. */
  const readiness = $derived.by(() => {
    const year = new Date().getFullYear();
    if (drinkFrom === null && drinkUntil === null) return null;
    if (drinkFrom !== null && year < drinkFrom) return "young";
    if (drinkUntil !== null && year > drinkUntil) return "past";
    return "ready";
  });
</script>

{#if profile.summary[lang]}<p class="summary">{profile.summary[lang]}</p>{/if}

{#if drinkFrom !== null || drinkUntil !== null}
  <p class="window">
    <span>{t("profile.window")}: {drinkFrom ?? "…"}–{drinkUntil ?? "…"}</span>
    {#if readiness}<span class="badge {readiness}">{t(`profile.${readiness}`)}</span>{/if}
  </p>
{/if}

{#if profile.price_chf}
  <p class="price">
    {t("profile.price")}: {profile.price_chf.low === profile.price_chf.high
      ? `CHF ${profile.price_chf.low}`
      : `CHF ${profile.price_chf.low}–${profile.price_chf.high}`}
    <small class="muted">({t("profile.estimate")})</small>
  </p>
{/if}

{#if scales.length}
  <dl class="scales">
    {#each scales as [name, value] (name)}
      <dt>{t(`profile.${name}`)}</dt>
      <dd aria-label="{value} / 5">
        {#each [1, 2, 3, 4, 5] as step (step)}<span class="pip" class:on={step <= (value ?? 0)}></span>{/each}
      </dd>
    {/each}
  </dl>
{/if}

{#if profile.aromas[lang].length}
  <h4>{t("profile.aromas")}</h4>
  <ul class="tags">{#each profile.aromas[lang] as aroma (aroma)}<li>{aroma}</li>{/each}</ul>
{/if}
{#if profile.food[lang].length}
  <h4>{t("profile.food")}</h4>
  <ul class="tags">{#each profile.food[lang] as dish (dish)}<li>{dish}</li>{/each}</ul>
{/if}

<style>
  h4 { margin: 4px 0 0; font-size: 0.9rem; color: var(--muted); font-weight: 600; }
  .summary { margin: 0; font-style: italic; }
  .price { margin: 0; }
  .window { margin: 0; display: flex; flex-wrap: wrap; gap: 10px; align-items: center; }
  .badge { font-size: 0.8rem; padding: 2px 10px; border-radius: 10px; border: 1px solid var(--border); }
  .badge.ready { background: var(--ok); border-color: var(--ok); color: var(--surface); }
  .badge.past { color: var(--fail); border-color: var(--fail); }
  .scales { display: grid; grid-template-columns: max-content 1fr; gap: 6px 16px; margin: 0; align-items: center; }
  .scales dt { color: var(--muted); }
  .scales dd { margin: 0; display: flex; gap: 6px; }
  .pip { width: 14px; height: 14px; border-radius: 50%; border: 1.5px solid var(--wine); }
  .pip.on { background: var(--wine); }
  .tags { list-style: none; padding: 0; margin: 0; display: flex; flex-wrap: wrap; gap: 6px; }
  .tags li { padding: 4px 12px; border-radius: 14px; background: var(--wine-soft); font-size: 0.9rem; }
</style>
