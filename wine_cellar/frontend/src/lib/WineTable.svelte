<script lang="ts">
  // Wines tab, table view: compact columns, sortable by tapping a header.
  import type { Wine } from "./api";
  import { go } from "./router.svelte";
  import { t } from "./i18n.svelte";
  import TypeDot from "./TypeDot.svelte";
  import { sortWines, type SortKey } from "./wineView.svelte";

  let { wines }: { wines: Wine[] } = $props();

  let key = $state<SortKey>("producer");
  let ascending = $state(true);
  const sorted = $derived(sortWines(wines, key, ascending));

  function sortBy(column: SortKey): void {
    if (key === column) ascending = !ascending;
    else {
      key = column;
      ascending = true;
    }
  }

  // "wide" columns are hidden on a phone.
  const COLUMNS: { key: SortKey; wide?: boolean; number?: boolean }[] = [
    { key: "type" },
    { key: "producer" },
    { key: "name" },
    { key: "vintage", number: true },
    { key: "region", wide: true },
    { key: "window", wide: true },
    { key: "cellar", number: true },
    { key: "opened", number: true, wide: true },
  ];

  function windowText(wine: Wine): string {
    if (wine.drink_from === null && wine.drink_until === null) return "";
    return `${wine.drink_from ?? ""}–${wine.drink_until ?? ""}`;
  }
</script>

<div class="scroll">
  <table>
    <thead>
      <tr>
        {#each COLUMNS as column (column.key)}
          <th
            class:wide={column.wide}
            class:number={column.number}
            aria-sort={key === column.key ? (ascending ? "ascending" : "descending") : undefined}
          >
            <button onclick={() => sortBy(column.key)}>
              {t(`table.${column.key}`)}{#if key === column.key}<span aria-hidden="true">{ascending ? " ▲" : " ▼"}</span>{/if}
            </button>
          </th>
        {/each}
      </tr>
    </thead>
    <tbody>
      {#each sorted as wine (wine.id)}
        <tr onclick={() => go(`/wine/${wine.id}`)}>
          <td><TypeDot type={wine.type} size={14} /><span class="sr-only">{t(`type.${wine.type}`)}</span></td>
          <td><a href="#/wine/{wine.id}">{wine.producer}</a></td>
          <td>{wine.name}</td>
          <td class="number">{wine.vintage ?? ""}</td>
          <td class="wide">{[wine.region, wine.country].filter(Boolean).join(", ")}</td>
          <td class="wide">{windowText(wine)}</td>
          <td class="number">{wine.bottle_count}</td>
          <td class="number wide">{wine.opened_count || ""}</td>
        </tr>
      {/each}
    </tbody>
  </table>
</div>

<style>
  .scroll { overflow-x: auto; background: var(--surface); border: 1px solid var(--border); border-radius: 14px; }
  table { width: 100%; border-collapse: collapse; font-size: 0.95rem; }
  th, td { padding: 10px 12px; text-align: left; white-space: nowrap; border-bottom: 1px solid var(--border); }
  tbody tr:last-child td { border-bottom: none; }
  th { position: sticky; top: 0; background: var(--surface); }
  th button {
    all: unset; cursor: pointer; font-weight: 600; font-size: 0.85rem; color: var(--muted);
    min-height: 32px; display: inline-flex; align-items: center;
  }
  th[aria-sort] button { color: var(--text); }
  .number { text-align: right; font-variant-numeric: tabular-nums; }
  th.number button { justify-content: flex-end; width: 100%; }
  td:nth-child(2), td:nth-child(3) { max-width: 18em; overflow: hidden; text-overflow: ellipsis; }
  td a { color: inherit; text-decoration: none; font-weight: 600; }
  tbody tr { cursor: pointer; }
  tbody tr:active { background: var(--wine-soft); }
  .sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); }
  @media (max-width: 639px) {
    .wide { display: none; }
  }
</style>
