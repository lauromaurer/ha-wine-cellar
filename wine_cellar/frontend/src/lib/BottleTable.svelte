<script lang="ts">
  // Opened and Drunk tabs, table view: compact columns, sortable by tapping a header.
  // Starts newest first, like the list.
  import type { Snippet } from "svelte";
  import { t } from "./i18n.svelte";
  import { sortBottles, type BottleItem, type BottleSortKey } from "./listFilter";
  import { go } from "./router.svelte";
  import StarRating from "./StarRating.svelte";
  import TypeDot from "./TypeDot.svelte";
  import { formatWhen } from "./wine";

  interface Props {
    items: BottleItem[];
    /** Header of the date column, e.g. "Geöffnet am". */
    atLabel: string;
    /** Buttons at the end of each row (Opened tab). */
    actions?: Snippet<[BottleItem]>;
  }
  let { items, atLabel, actions }: Props = $props();

  let key = $state<BottleSortKey>("at");
  let ascending = $state(false);
  const sorted = $derived(sortBottles(items, key, ascending));

  function sortBy(column: BottleSortKey): void {
    if (key === column) ascending = !ascending;
    else {
      key = column;
      ascending = column !== "at" && column !== "rating"; // dates newest, ratings best first
    }
  }

  // "wide" columns are hidden on a phone.
  const COLUMNS: { key: BottleSortKey; wide?: boolean; number?: boolean }[] = [
    { key: "type" },
    { key: "producer" },
    { key: "name" },
    { key: "vintage", number: true },
    { key: "region", wide: true },
    { key: "at" },
    { key: "by", wide: true },
    { key: "rating" },
  ];
  const label = (k: BottleSortKey) => (k === "at" ? atLabel : t(`table.${k}`));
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
              {label(column.key)}{#if key === column.key}<span aria-hidden="true">{ascending ? " ▲" : " ▼"}</span>{/if}
            </button>
          </th>
        {/each}
        {#if actions}<th><span class="sr-only">{t("table.actions")}</span></th>{/if}
      </tr>
    </thead>
    <tbody>
      {#each sorted as item (item.id)}
        <tr onclick={() => go(`/wine/${item.wine_id}`)}>
          <td><TypeDot type={item.type} size={14} /><span class="sr-only">{t(`type.${item.type}`)}</span></td>
          <td><a href="#/wine/{item.wine_id}">{item.producer}</a></td>
          <td>{item.name}</td>
          <td class="number">{item.vintage ?? ""}</td>
          <td class="wide">{[item.region, item.country].filter(Boolean).join(", ")}</td>
          <td>{formatWhen(item.at)}</td>
          <td class="wide">{item.by}</td>
          <td><StarRating value={item.rating} readonly size={14} /></td>
          {#if actions}
            <!-- Buttons must not also open the wine. -->
            <td class="actions" onclick={(e) => e.stopPropagation()}>{@render actions(item)}</td>
          {/if}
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
  td:nth-child(2), td:nth-child(3) { max-width: 16em; overflow: hidden; text-overflow: ellipsis; }
  td a { color: inherit; text-decoration: none; font-weight: 600; }
  tbody tr { cursor: pointer; }
  tbody tr:active { background: var(--wine-soft); }
  .actions { padding: 4px 8px; cursor: default; }
  .actions :global(button) { min-height: 40px; padding: 0 10px; font-size: 0.9rem; }
  .sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); }
  @media (max-width: 639px) {
    .wide { display: none; }
  }
</style>
