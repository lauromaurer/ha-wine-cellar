<script lang="ts">
  // The five main tabs as icons (names fit no iPhone; they are in aria-label and title,
  // and App.svelte shows the current tab's title below). Weine first: the main tab for
  // reviewing; Keller is for fetching a bottle. Text variants tried: branch prototype/tabbar-icons.
  import { t } from "./i18n.svelte";
  import { opened } from "./opened.svelte";
  import { router, type Tab } from "./router.svelte";

  const TABS: { tab: Tab; href: string; label: string }[] = [
    { tab: "wines", href: "#/", label: "nav.wines" },
    { tab: "cellar", href: "#/cellar", label: "nav.cellar" },
    { tab: "opened", href: "#/opened", label: "nav.opened" },
    { tab: "drunk", href: "#/drunk", label: "nav.drunk" },
    { tab: "stats", href: "#/stats", label: "nav.stats" },
  ];
</script>

<nav class="tabs" aria-label={t("nav.tabs")}>
  {#each TABS as item (item.tab)}
    <a
      href={item.href}
      aria-current={router.tab === item.tab ? "page" : undefined}
      aria-label={t(item.label)}
      title={t(item.label)}
    >
      <svg viewBox="0 0 24 24" aria-hidden="true">
          {#if item.tab === "wines"}
            <path d="M10 2.5h4v3.8l1.6 2.6V20.5a1 1 0 0 1-1 1H9.4a1 1 0 0 1-1-1V8.9L10 6.3Z M8.4 12.5h7.2 M8.4 17h7.2" />
          {:else if item.tab === "cellar"}
            <path d="M3.5 3.5h17v17h-17Z M3.5 9.2h17 M3.5 14.8h17" />
            <circle cx="7.5" cy="6.4" r="1.4" /><circle cx="12" cy="6.4" r="1.4" /><circle cx="16.5" cy="6.4" r="1.4" />
            <circle cx="7.5" cy="12" r="1.4" /><circle cx="12" cy="12" r="1.4" /><circle cx="9.7" cy="17.7" r="1.4" />
          {:else if item.tab === "opened"}
            <path d="M7 3h10l-.6 6.2a4.4 4.4 0 0 1-8.8 0L7 3Zm5 11v5m-3.5 2h7" />
            <path class="fill" d="M7.6 7.5h8.8l-.2 1.7a4.2 4.2 0 0 1-8.4 0Z" />
          {:else if item.tab === "drunk"}
            <path d="M5 3h10l-.6 6.2a4.4 4.4 0 0 1-8.8 0L5 3Zm5 11v5m-3.5 2h7" />
            <path d="M15.5 17.5l2 2 4-4.5" />
          {:else}
            <path d="M4 20.5h16 M7 17v-5 M12 17V6.5 M17 17V9.5" />
          {/if}
      </svg>
      {#if item.tab === "opened" && opened.bottles.length}<span class="count">{opened.bottles.length}</span>{/if}
    </a>
  {/each}
</nav>

<style>
  .tabs {
    display: flex; gap: 4px; margin-bottom: 14px; padding: 4px;
    background: var(--surface); border: 1px solid var(--border); border-radius: 14px;
  }
  .tabs a {
    position: relative; flex: 1 1 0; min-width: 0; min-height: 48px; display: flex; align-items: center; justify-content: center;
    border-radius: 10px; color: var(--muted); text-decoration: none;
  }
  .tabs a[aria-current="page"] { background: var(--wine-soft); color: var(--wine); }
  svg {
    width: 26px; height: 26px; fill: none; stroke: currentColor; stroke-width: 1.6;
    stroke-linecap: round; stroke-linejoin: round;
  }
  svg circle, svg .fill { fill: currentColor; stroke: none; }
  /* The Opened count sits on the glass like an app badge. */
  .count {
    position: absolute; top: 2px; left: calc(50% + 6px); min-width: 20px; height: 20px; padding: 0 5px;
    border-radius: 10px; display: inline-grid; place-items: center;
    background: var(--wine); color: var(--wine-contrast); font-size: 0.75rem; font-weight: 600; font-variant-numeric: tabular-nums;
  }
</style>
