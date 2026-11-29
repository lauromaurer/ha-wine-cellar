<script lang="ts">
  // Choose a place for one Bottle: a Rack, then a Row (full Rows disabled), or a Box of
  // the same Wine with room. The app checks the same rules again.
  import { api, type Bottle, type Cellar, type Place } from "./api";
  import { errorText } from "./cellar";
  import { t } from "./i18n.svelte";
  import Sheet from "./Sheet.svelte";

  let {
    bottle,
    wineId,
    onplaced,
    onclose,
  }: { bottle: Bottle; wineId: number; onplaced: () => void; onclose: () => void } = $props();

  let cellar = $state<Cellar | null>(null);
  let rackId = $state<number | null>(null);
  let busy = $state(false);
  let message = $state("");

  api.getCellar().then(
    (c) => {
      cellar = c;
      rackId = bottle.rack_id ?? (c.racks.length === 1 ? c.racks[0].id : null);
    },
    () => (message = t("load.error")),
  );

  const rack = $derived(cellar?.racks.find((r) => r.id === rackId));
  const boxes = $derived(cellar?.boxes.filter((b) => b.wine_id === wineId) ?? []);

  function taken(bottles: { id: number }[]): number {
    return bottles.filter((b) => b.id !== bottle.id).length;
  }

  async function place(where: Place): Promise<void> {
    if (busy) return;
    busy = true;
    message = "";
    try {
      await api.placeBottle(bottle.id, where);
      onplaced();
    } catch (err) {
      message = errorText(err);
    } finally {
      busy = false;
    }
  }
</script>

<Sheet title={t("place.title")} {onclose}>
  {#if message}<p class="error" role="alert">{message}</p>{/if}
  {#if cellar}
    {#if !cellar.racks.length && !boxes.length}
      <p class="muted">{t("place.nothing")}</p>
    {/if}
    {#if cellar.racks.length}
      <div class="choices" role="group" aria-label={t("setup.racks")}>
        {#each cellar.racks as r (r.id)}
          <button aria-pressed={r.id === rackId} onclick={() => (rackId = r.id)}>{t("cellar.rack", { name: r.name })}</button>
        {/each}
      </div>
    {/if}
    {#if rack}
      <div class="rows" role="group" aria-label={t("cellar.rack", { name: rack.name })}>
        {#each rack.bottles as inRow, i (i)}
          {@const row = i + 1}
          {@const n = taken(inRow)}
          {@const here = bottle.rack_id === rack.id && bottle.rack_row === row}
          <button class:here disabled={busy || n >= rack.per_row} onclick={() => place({ rack_id: rack.id, row })}>
            <strong>{t("cellar.row", { row })}</strong>
            <small>{n >= rack.per_row ? t("cellar.full") : t("cellar.fill", { count: n, capacity: rack.per_row })}</small>
          </button>
        {/each}
      </div>
    {/if}
    {#if boxes.length}
      <h4>{t("setup.boxes")}</h4>
      {#each boxes as box (box.id)}
        {@const n = taken(box.bottles)}
        <button class:here={bottle.box_id === box.id} disabled={busy || n >= box.capacity} onclick={() => place({ box_id: box.id })}>
          {t("cellar.box", { name: box.name })} · {t("cellar.fill", { count: n, capacity: box.capacity })}
        </button>
      {/each}
    {/if}
    {#if bottle.rack_id !== null || bottle.box_id !== null}
      <button class="quiet" onclick={() => place({})} disabled={busy}>{t("place.remove")}</button>
    {/if}
  {/if}
</Sheet>

<style>
  .choices { display: flex; flex-wrap: wrap; gap: 8px; }
  .choices button[aria-pressed="true"] { background: var(--wine); border-color: var(--wine); color: var(--wine-contrast); font-weight: 600; }
  .rows { display: grid; grid-template-columns: repeat(auto-fill, minmax(96px, 1fr)); gap: 8px; }
  .rows button { flex-direction: column; padding: 4px 8px; line-height: 1.2; }
  .rows small { color: var(--muted); }
  .here { border-color: var(--wine); border-width: 2px; }
  h4 { margin: 6px 0 0; }
  .quiet { background: transparent; }
</style>
