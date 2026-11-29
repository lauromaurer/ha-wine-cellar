<script lang="ts">
  import type { Duplicate } from "./api";
  import { wineTitle } from "./captures";
  import { t } from "./i18n.svelte";
  import { formatSize } from "./wine";

  /** "This wine is already in the cellar": one tap adds the bottles to it. */
  let {
    duplicate,
    count,
    sizeMl,
    busy = false,
    onadd,
  }: { duplicate: Duplicate; count: number; sizeMl: number; busy?: boolean; onadd: () => void } =
    $props();

  const wine = $derived(wineTitle(duplicate));
</script>

<div class="duplicate" role="status">
  <p>
    <strong>{t("duplicate.exists")}</strong>
    <a href="#/wine/{duplicate.id}">{wine}</a>
    ({t("list.bottles", { count: duplicate.bottle_count })})
  </p>
  <button type="button" class="primary" onclick={onadd} disabled={busy}>
    + {t(count === 1 ? "bottles.addOne" : "bottles.add", { count, size: formatSize(sizeMl) })}
  </button>
  <small class="muted">{t("duplicate.orNew")}</small>
</div>

<style>
  .duplicate {
    display: grid; gap: 8px; padding: 12px 14px; border-radius: 12px;
    border: 1px solid var(--wine); background: var(--wine-soft);
  }
  p { margin: 0; }
  a { color: inherit; }
</style>
