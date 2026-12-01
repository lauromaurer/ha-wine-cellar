<script lang="ts">
  // The five main tabs. Weine first: the main tab for reviewing; Keller is for fetching a bottle.
  // PROTOTYPE (tab bar on the iPhone): variant "icons" = icons only, "short" = "Getrunken".
  import { t } from "./i18n.svelte";
  import { opened } from "./opened.svelte";
  import { router, type Tab } from "./router.svelte";

  let { variant = "" }: { variant?: string } = $props();

  const TABS: { tab: Tab; href: string; label: string }[] = [
    { tab: "wines", href: "#/", label: "nav.wines" },
    { tab: "cellar", href: "#/cellar", label: "nav.cellar" },
    { tab: "opened", href: "#/opened", label: "nav.opened" },
    { tab: "drunk", href: "#/drunk", label: "nav.drunk" },
    { tab: "stats", href: "#/stats", label: "nav.stats" },
  ];
  const label = (key: string) => t(variant === "short" && key === "nav.drunk" ? "nav.drunkShort" : key);

  // On a narrow phone the bar may scroll: keep the current tab visible.
  let nav: HTMLElement;
  $effect(() => {
    void router.tab;
    nav?.querySelector('[aria-current="page"]')?.scrollIntoView({ block: "nearest", inline: "nearest" });
  });
</script>

<nav class="tabs" class:icons={variant === "icons"} aria-label={t("nav.tabs")} bind:this={nav}>
  {#each TABS as item (item.tab)}
    <a
      href={item.href}
      aria-current={router.tab === item.tab ? "page" : undefined}
      aria-label={variant === "icons" ? label(item.label) : undefined}
      title={variant === "icons" ? label(item.label) : undefined}
    >
      {#if variant === "icons"}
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
      {:else}
        {label(item.label)}
      {/if}
      {#if item.tab === "opened" && opened.bottles.length}<span class="count">{opened.bottles.length}</span>{/if}
    </a>
  {/each}
</nav>

<style>
  .tabs {
    display: flex; gap: 4px; margin-bottom: 18px; padding: 4px;
    background: var(--surface); border: 1px solid var(--border); border-radius: 14px;
    /* If the tabs do not fit, the bar scrolls sideways rather than overlapping. */
    overflow-x: auto; scrollbar-width: none;
  }
  .tabs a {
    flex: 1 0 auto; padding: 0 10px; min-height: 48px; display: flex; align-items: center; justify-content: center; gap: 8px;
    border-radius: 10px; color: var(--muted); text-decoration: none; font-weight: 600; white-space: nowrap;
  }
  .tabs a[aria-current="page"] { background: var(--wine-soft); color: var(--text); }
  .count {
    min-width: 24px; height: 24px; padding: 0 7px; border-radius: 12px; display: inline-grid; place-items: center;
    background: var(--wine); color: var(--wine-contrast); font-size: 0.85rem; font-variant-numeric: tabular-nums;
  }
  .icons a { position: relative; flex: 1 1 0; min-width: 0; }
  .icons svg {
    width: 26px; height: 26px; fill: none; stroke: currentColor; stroke-width: 1.6;
    stroke-linecap: round; stroke-linejoin: round;
  }
  .icons svg circle { fill: currentColor; stroke: none; }
  .icons svg .fill { fill: currentColor; stroke: none; }
  .icons a[aria-current="page"] svg { color: var(--wine); }
  /* Icons only: the Opened count sits on the glass like an app badge. */
  .icons .count { position: absolute; top: 2px; left: calc(50% + 6px); min-width: 20px; height: 20px; padding: 0 5px; font-size: 0.75rem; }
  @media (max-width: 480px) {
    .tabs { gap: 0; }
    .tabs:not(.icons) a { padding: 0 8px; font-size: 0.88rem; gap: 4px; }
    .tabs:not(.icons) .count { min-width: 20px; height: 20px; padding: 0 5px; font-size: 0.75rem; }
  }
</style>
