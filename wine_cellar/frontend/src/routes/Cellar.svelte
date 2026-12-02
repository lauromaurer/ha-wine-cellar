<script lang="ts">
  // The Keller tab: Racks side by side (one line of circles per Row), Boxes below.
  // Tap a filled circle: the Bottles of that Row. Tap an empty one: put a Bottle there.
  import { api, type BoxView, type Cellar, type CellarBottle, type Place, type RackView } from "../lib/api";
  import { Action } from "../lib/action.svelte";
  import { matches } from "../lib/cellar";
  import CellarBottleItem from "../lib/CellarBottleItem.svelte";
  import { t } from "../lib/i18n.svelte";
  import { refreshOpened } from "../lib/opened.svelte";
  import { openPairing, pairingSheet } from "../lib/pairingState.svelte";
  import Sheet from "../lib/Sheet.svelte";
  import TypeDot from "../lib/TypeDot.svelte";

  /** `highlight`: a Wine whose Bottles stand out, all others dimmed (from pairing, #13). */
  let { isAdmin = false, highlight = null }: { isAdmin?: boolean; highlight?: number | null } = $props();

  type Open =
    | { kind: "row"; rackId: number; row: number }
    | { kind: "box"; boxId: number }
    | { kind: "pick"; place: Place; title: string; wineId: number | null }
    | { kind: "notPlaced" };

  let cellar = $state<Cellar | null>(null);
  let failed = $state(false);
  let open = $state<Open | null>(null);
  /** The Bottle being moved: the next tap on a Row or Box puts it there. */
  let moving = $state<CellarBottle | null>(null);
  const action = new Action();
  let notice = $state("");
  let query = $state("");

  async function load(): Promise<void> {
    try {
      cellar = await api.getCellar();
      failed = false;
    } catch {
      failed = true;
    }
  }
  load();

  /** The highlighted Wine's name and how many of its Bottles have no place. */
  const highlighted = $derived.by(() => {
    if (highlight === null || !cellar) return null;
    const every = [
      ...cellar.racks.flatMap((r) => r.bottles.flat()),
      ...cellar.boxes.flatMap((b) => b.bottles),
      ...cellar.not_placed,
    ].filter((b) => b.wine_id === highlight);
    if (!every.length) return null;
    const b = every[0];
    return {
      name: [b.producer, b.name, b.vintage].filter(Boolean).join(" "),
      notPlaced: cellar.not_placed.filter((x) => x.wine_id === highlight).length,
    };
  });

  // Bring the first highlighted Row or Box into view once the cellar is drawn.
  let racksEl = $state<HTMLElement>();
  $effect(() => {
    if (!highlighted || !racksEl) return;
    requestAnimationFrame(() =>
      document.querySelector(".hl-row, .box.hl")?.scrollIntoView({ block: "center", behavior: "smooth" }),
    );
  });

  const openRack = $derived.by(() => {
    const o = open;
    return o?.kind === "row" ? cellar?.racks.find((r) => r.id === o.rackId) : undefined;
  });
  const openBox = $derived.by(() => {
    const o = open;
    return o?.kind === "box" ? cellar?.boxes.find((b) => b.id === o.boxId) : undefined;
  });
  const rowBottles = $derived(open?.kind === "row" && openRack ? openRack.bottles[open.row - 1] : []);
  const pickable = $derived.by(() => {
    if (!cellar || open?.kind !== "pick") return [];
    const wineId = open.wineId;
    return cellar.not_placed.filter((b) => (wineId === null || b.wine_id === wineId) && matches(b, query));
  });

  function close(): void {
    open = null;
    action.message = "";
    query = "";
  }

  /** After a refusal the cellar is loaded again: someone else may have changed it. */
  function act(work: () => Promise<void>): Promise<void> {
    if (!action.busy) notice = "";
    return action.run(work, load);
  }

  function placeBottle(bottle: CellarBottle, place: Place): Promise<void> {
    return act(async () => {
      cellar = await api.placeBottle(bottle.id, place);
      moving = null;
      close();
    });
  }

  function openBottle(bottle: CellarBottle): Promise<void> {
    return act(async () => {
      await api.openBottleById(bottle.id);
      refreshOpened();
      await load();
      close();
      notice = t("detail.openDone");
    });
  }

  function startMove(bottle: CellarBottle): void {
    moving = bottle;
    close();
    notice = "";
  }

  function rowIsFull(rack: RackView, row: number): boolean {
    const bottles = rack.bottles[row - 1];
    return bottles.length >= rack.per_row && !bottles.some((b) => b.id === moving?.id);
  }

  function boxRefuses(box: BoxView): boolean {
    if (!moving) return false;
    if (box.wine_id !== moving.wine_id) return true;
    return box.bottles.length >= box.capacity && !box.bottles.some((b) => b.id === moving?.id);
  }

  function tapSlot(rack: RackView, row: number, filled: boolean): void {
    action.message = "";
    if (moving) {
      placeBottle(moving, { rack_id: rack.id, row });
    } else if (filled) {
      open = { kind: "row", rackId: rack.id, row };
    } else {
      const title = t("cellar.rowTitle", { rack: rack.name, row });
      open = { kind: "pick", place: { rack_id: rack.id, row }, title, wineId: null };
    }
  }

  function tapBox(box: BoxView): void {
    action.message = "";
    if (moving) placeBottle(moving, { box_id: box.id });
    else open = { kind: "box", boxId: box.id };
  }

  function rowsOf(rack: RackView): number[] {
    return Array.from({ length: rack.rows }, (_, i) => i + 1);
  }

  function slotsOf(rack: RackView): number[] {
    return Array.from({ length: rack.per_row }, (_, i) => i);
  }
</script>

{#snippet bottleActions(bottle: CellarBottle)}
  <button class="primary" onclick={() => openBottle(bottle)} disabled={action.busy}>{t("cellar.open")}</button>
  <button onclick={() => startMove(bottle)} disabled={action.busy}>{t("cellar.move")}</button>
  <a class="button" href="#/wine/{bottle.wine_id}">{t("cellar.details")}</a>
{/snippet}

{#if failed}
  <p class="error" role="alert">{t("load.error")} <button class="link" onclick={load}>{t("load.retry")}</button></p>
{:else if cellar}
  <div class="toolbar">
    {#if cellar.not_placed.length}
      <button onclick={() => (open = { kind: "notPlaced" })}>
        <span class="count">{cellar.not_placed.length}</span>
        {t("cellar.notPlaced")}
      </button>
    {/if}
    {#if isAdmin}<a class="button" href="#/cellar/setup">⚙ {t("cellar.setup")}</a>{/if}
  </div>

  {#if moving}
    <div class="moving" role="status">
      <span>{t("cellar.moving", { wine: `${moving.producer} ${moving.name}`.trim() })}</span>
      <button onclick={() => (moving = null)}>{t("form.cancel")}</button>
    </div>
  {/if}
  {#if action.message && !open}<p class="error" role="alert">{action.message}</p>{/if}
  {#if highlighted}
    <div class="highlight" role="status">
      <span>{t("cellar.highlight", { wine: highlighted.name })}{#if highlighted.notPlaced}
        · {t("cellar.highlightNotPlaced", { count: highlighted.notPlaced })}{/if}</span>
      <span class="highlight-actions">
        {#if pairingSheet.returnTo !== null}
          <button class="back-to-pairing" onclick={() => openPairing(pairingSheet.returnTo)}>↩ {t("cellar.backToPairing")}</button>
        {/if}
        <a class="button" href="#/cellar" aria-label={t("cellar.highlightClear")} title={t("cellar.highlightClear")}>✕</a>
      </span>
    </div>
  {/if}
  {#if notice}<p class="notice" role="status">{notice} <a href="#/opened">{t("nav.opened")} ›</a></p>{/if}

  {#if !cellar.racks.length && !cellar.boxes.length}
    <p class="muted empty">{t("cellar.empty")}</p>
  {/if}

  <div class="racks" bind:this={racksEl}>
    {#each cellar.racks as rack (rack.id)}
      <section class="rack" aria-label={t("cellar.rack", { name: rack.name })}>
        <h2>{t("cellar.rack", { name: rack.name })}</h2>
        {#each rowsOf(rack) as row (row)}
          {@const bottles = rack.bottles[row - 1]}
          {@const full = !!moving && rowIsFull(rack, row)}
          {@const lit = highlight !== null && bottles.some((b) => b.wine_id === highlight)}
          <div class="row" class:full class:hl-row={lit}>
            <span class="number">{row}</span>
            <div class="slots" style:--per-row={rack.per_row}>
              {#each slotsOf(rack) as slot (slot)}
                {@const bottle = bottles[slot]}
                <button
                  class="slot"
                  disabled={full || action.busy}
                  onclick={() => tapSlot(rack, row, !!bottle)}
                  aria-label={bottle
                    ? `${t("cellar.rowTitle", { rack: rack.name, row })}: ${bottle.producer}`
                    : `${t("cellar.rowTitle", { rack: rack.name, row })}: ${t("cellar.putHere")}`}
                >
                  <span
                    class="circle {bottle?.type ?? 'vacant'}"
                    class:hl={highlight !== null && bottle?.wine_id === highlight}
                    class:dim={highlight !== null && bottle?.wine_id !== highlight}
                  ></span>
                </button>
              {/each}
            </div>
          </div>
        {/each}
      </section>
    {/each}
  </div>

  {#if cellar.boxes.length}
    <div class="boxes">
      {#each cellar.boxes as box (box.id)}
        <button
          class="box"
          class:hl={highlight !== null && box.wine_id === highlight}
          class:dim={highlight !== null && box.wine_id !== highlight}
          onclick={() => tapBox(box)} disabled={boxRefuses(box) || action.busy}>
          <TypeDot type={box.type} size={22} />
          <span class="box-text">
            <strong>{t("cellar.box", { name: box.name })}</strong>
            <small class="muted">{[box.producer, box.wine_name, box.vintage].filter(Boolean).join(" ")}</small>
          </span>
          <span class="fill">{t("cellar.fill", { count: box.bottles.length, capacity: box.capacity })}</span>
        </button>
      {/each}
    </div>
  {/if}
{/if}

{#if open?.kind === "row" && openRack}
  <Sheet title={t("cellar.rowTitle", { rack: openRack.name, row: open.row })} onclose={close}>
    {#if action.message}<p class="error" role="alert">{action.message}</p>{/if}
    {#each rowBottles as bottle (bottle.id)}
      <CellarBottleItem {bottle}>
        {#snippet actions()}{@render bottleActions(bottle)}{/snippet}
      </CellarBottleItem>
    {/each}
    {#if rowBottles.length < openRack.per_row}
      {@const place = { rack_id: openRack.id, row: open.row }}
      {@const title = t("cellar.rowTitle", { rack: openRack.name, row: open.row })}
      <button class="dashed" onclick={() => (open = { kind: "pick", place, title, wineId: null })}>
        + {t("cellar.putHere")}
      </button>
    {/if}
  </Sheet>
{:else if open?.kind === "box" && openBox}
  <Sheet title={t("cellar.box", { name: openBox.name })} onclose={close}>
    {#if action.message}<p class="error" role="alert">{action.message}</p>{/if}
    {#each openBox.bottles as bottle (bottle.id)}
      <CellarBottleItem {bottle}>
        {#snippet actions()}{@render bottleActions(bottle)}{/snippet}
      </CellarBottleItem>
    {/each}
    {#if openBox.bottles.length < openBox.capacity}
      {@const place = { box_id: openBox.id }}
      {@const title = t("cellar.box", { name: openBox.name })}
      {@const wineId = openBox.wine_id}
      <button class="dashed" onclick={() => (open = { kind: "pick", place, title, wineId })}>
        + {t("cellar.putHere")}
      </button>
    {/if}
  </Sheet>
{:else if open?.kind === "pick"}
  {@const place = open.place}
  <Sheet title={`${open.title}: ${t("cellar.putHere")}`} onclose={close}>
    {#if action.message}<p class="error" role="alert">{action.message}</p>{/if}
    <input type="search" bind:value={query} placeholder={t("cellar.search")} aria-label={t("cellar.search")} />
    {#each pickable as bottle (bottle.id)}
      <CellarBottleItem {bottle}>
        {#snippet actions()}
          <button class="primary" onclick={() => placeBottle(bottle, place)} disabled={action.busy}>
            {t("cellar.place")}
          </button>
        {/snippet}
      </CellarBottleItem>
    {:else}
      <p class="muted">{cellar?.not_placed.length ? t("cellar.noMatch") : t("cellar.allPlaced")}</p>
    {/each}
  </Sheet>
{:else if open?.kind === "notPlaced" && cellar}
  <Sheet title={t("cellar.notPlacedTitle")} onclose={close}>
    <input type="search" bind:value={query} placeholder={t("cellar.search")} aria-label={t("cellar.search")} />
    {#each cellar.not_placed.filter((b) => matches(b, query)) as bottle (bottle.id)}
      <CellarBottleItem {bottle}>
        {#snippet actions()}
          <button class="primary" onclick={() => startMove(bottle)}>{t("cellar.place")}</button>
          <a class="button" href="#/wine/{bottle.wine_id}">{t("cellar.details")}</a>
        {/snippet}
      </CellarBottleItem>
    {:else}
      <p class="muted">{t("cellar.noMatch")}</p>
    {/each}
  </Sheet>
{/if}

<style>
  .highlight {
    display: flex; align-items: center; justify-content: space-between; gap: 10px; margin-bottom: 12px;
    padding: 6px 6px 6px 14px; border-radius: 14px; border: 1px solid var(--wine); background: var(--wine-soft); font-weight: 600;
  }
  .highlight .button { min-height: 40px; width: 40px; padding: 0; display: grid; place-items: center; }
  .highlight-actions { display: flex; gap: 6px; flex: none; }
  .back-to-pairing { min-height: 40px; padding: 0 12px; white-space: nowrap; }
  .circle.dim, .box.dim { opacity: 0.25; }
  .circle.hl { box-shadow: 0 0 0 3px var(--surface), 0 0 0 5px var(--wine); }
  .hl-row .number { color: var(--wine); font-weight: 700; }
  .box.hl { border-color: var(--wine); box-shadow: 0 0 0 2px var(--wine); }
  .toolbar { display: flex; flex-wrap: wrap; gap: 8px; justify-content: space-between; margin-bottom: 12px; }
  .toolbar:empty { display: none; }
  .toolbar .count {
    min-width: 24px; height: 24px; padding: 0 7px; margin-right: 8px; border-radius: 12px;
    display: inline-grid; place-items: center; background: var(--wine); color: var(--wine-contrast);
    font-size: 0.85rem; font-variant-numeric: tabular-nums;
  }
  .moving {
    position: sticky; top: 8px; z-index: 5; margin-bottom: 12px;
    display: flex; gap: 12px; align-items: center; justify-content: space-between;
    padding: 8px 8px 8px 14px; border-radius: 14px; background: var(--wine-soft); border: 1px solid var(--wine);
  }
  .notice { color: var(--muted); }
  .notice a { color: var(--wine); font-weight: 600; text-decoration: none; }
  .empty { text-align: center; padding: 48px 0; }

  /* iPad landscape: two Racks side by side; iPhone portrait: one below the other. */
  .racks { display: grid; grid-template-columns: repeat(auto-fit, minmax(290px, 1fr)); gap: 16px; }
  .rack {
    padding: 10px 10px 12px; border-radius: 14px;
    background: var(--surface); border: 1px solid var(--border);
  }
  .rack h2 { margin: 0 0 6px; font-size: 1.05rem; text-align: center; }
  .row { display: grid; grid-template-columns: 26px 1fr; align-items: center; border-top: 1px solid var(--border); }
  .row.full { opacity: 0.4; }
  .number { color: var(--muted); font-size: 0.8rem; font-variant-numeric: tabular-nums; text-align: right; padding-right: 6px; }
  .slots { display: grid; grid-template-columns: repeat(var(--per-row), minmax(0, 1fr)); }
  .slot {
    min-height: 0; height: 30px; padding: 0; border: 0; border-radius: 0; background: none;
    display: flex; align-items: center; justify-content: center;
  }
  .slot:disabled { opacity: 1; }
  .circle {
    display: block; flex: none; width: min(24px, 86%); aspect-ratio: 1; border-radius: 50%;
    border: 1px solid rgb(0 0 0 / 0.15); background: var(--type-color);
  }
  .circle.vacant { background: none; border: 1.5px dashed var(--border); }
  /* Same colours as TypeDot (see app.css: wine types). */
  .circle.red { --type-color: var(--wine-red); }
  .circle.white { --type-color: var(--wine-white); }
  .circle.rose { --type-color: var(--wine-rose); }
  .circle.sparkling { --type-color: var(--wine-sparkling); }
  .circle.sweet { --type-color: var(--wine-sweet); }

  .boxes { display: grid; grid-template-columns: repeat(auto-fill, minmax(220px, 1fr)); gap: 10px; margin-top: 16px; }
  .box {
    justify-content: flex-start; gap: 12px; padding: 10px 14px; text-align: left; min-height: 64px;
    border-width: 2px; border-color: #a77b4f;
  }
  .box-text { display: grid; flex: 1; min-width: 0; }
  .box-text > * { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .fill { font-variant-numeric: tabular-nums; font-weight: 600; }
  .dashed { border-style: dashed; }
</style>
