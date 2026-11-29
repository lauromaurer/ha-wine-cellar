<script lang="ts">
  import type { Duplicate } from "./api";
  import { t } from "./i18n.svelte";

  /** "This wine is already in the cellar": one tap adds the bottles to it. */
  let {
    duplicate,
    count,
    sizeMl,
    busy = false,
    onadd,
  }: { duplicate: Duplicate; count: number; sizeMl: number; busy?: boolean; onadd: () => void } =
    $props();

  const wine = $derived(
    [duplicate.producer, duplicate.name, duplicate.vintage].filter(Boolean).join(" "),
  );
</script>

<div class="duplicate" role="status">
  <p>
    <strong>{t("duplicate.exists")}</strong>
    <a href="#/wine/{duplicate.id}">{wine}</a>
    ({t("list.bottles", { count: duplicate.bottle_count })})
  </p>
  <button type="button" class="primary" onclick={onadd} disabled={busy}>
    + {t(count === 1 ? "duplicate.addOne" : "duplicate.add", { count })}
  </button>
  <small class="muted">{t("duplicate.orNew")} · {(sizeMl / 1000).toLocaleString("de-CH")} l</small>
</div>

<style>
  .duplicate {
    display: grid; gap: 8px; padding: 12px 14px; border-radius: 12px;
    border: 1px solid var(--wine); background: var(--wine-soft);
  }
  p { margin: 0; }
  a { color: inherit; }
</style>
