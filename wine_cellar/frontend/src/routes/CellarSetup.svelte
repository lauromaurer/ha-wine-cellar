<script lang="ts">
  // "Keller einrichten": create, change, order and delete Racks and Boxes (admins only;
  // the app refuses everyone else, this page only hides the forms).
  import { api, type BoxView, type Cellar, type RackView, type Wine } from "../lib/api";
  import { errorText } from "../lib/cellar";
  import { t } from "../lib/i18n.svelte";
  import TypeDot from "../lib/TypeDot.svelte";

  let cellar = $state<Cellar | null>(null);
  let wines = $state<Wine[]>([]);
  let status = $state<"loading" | "ready" | "forbidden" | "failed">("loading");
  let busy = $state(false);
  let message = $state("");
  /** The Rack or Box whose form is open, and the one waiting for "really delete?". */
  let editing = $state<string | null>(null);
  let deleting = $state<string | null>(null);
  let draft = $state({ name: "", rows: 13, per_row: 8, wine_id: 0, capacity: 6 });

  async function load(): Promise<void> {
    try {
      const me = await api.me();
      if (!me.is_admin) {
        status = "forbidden";
        return;
      }
      [cellar, wines] = await Promise.all([api.getCellar(), api.listWines()]);
      status = "ready";
    } catch {
      status = "failed";
    }
  }
  load();

  async function act(work: () => Promise<unknown>): Promise<void> {
    if (busy) return;
    busy = true;
    message = "";
    try {
      await work();
      editing = null;
      deleting = null;
      cellar = await api.getCellar();
    } catch (err) {
      message = errorText(err);
    } finally {
      busy = false;
    }
  }

  function editRack(rack: RackView): void {
    draft = { ...draft, name: rack.name, rows: rack.rows, per_row: rack.per_row };
    editing = `rack-${rack.id}`;
    message = "";
  }

  function editBox(box: BoxView | null): void {
    draft = box
      ? { ...draft, name: box.name, wine_id: box.wine_id, capacity: box.capacity }
      : { ...draft, name: "", wine_id: 0, capacity: 6 };
    editing = box ? `box-${box.id}` : "box-new";
    message = "";
  }

  function wineLabel(wine: Wine): string {
    return [wine.producer, wine.name, wine.vintage].filter(Boolean).join(" ");
  }

  /** A new Box is named after its Wine unless the user typed a name. */
  function pickWine(event: Event): void {
    const id = Number((event.currentTarget as HTMLSelectElement).value);
    const wine = wines.find((w) => w.id === id);
    if (wine && !draft.name.trim()) draft.name = wine.name || wine.producer;
  }

  function moved<T extends { id: number }>(items: T[], index: number, by: -1 | 1): number[] {
    const ids = items.map((item) => item.id);
    [ids[index], ids[index + by]] = [ids[index + by], ids[index]];
    return ids;
  }

  function saveRack(rack: RackView): void {
    act(() => api.updateRack(rack.id, { name: draft.name.trim(), rows: draft.rows, per_row: draft.per_row }));
  }

  function saveBox(id: number | null): void {
    const box = { name: draft.name.trim(), wine_id: draft.wine_id, capacity: draft.capacity };
    act(() => (id === null ? api.createBox(box) : api.updateBox(id, box)));
  }
</script>

<h2 class="page-title">{t("setup.title")}</h2>

{#if status === "forbidden"}
  <p class="muted">{t("setup.forbidden")}</p>
{:else if status === "failed"}
  <p class="error" role="alert">{t("load.error")} <button class="link" onclick={load}>{t("load.retry")}</button></p>
{:else if cellar}
  {#if message}<p class="error" role="alert">{message}</p>{/if}

  <section class="card">
    <h3>{t("setup.racks")}</h3>
    <p class="muted hint">{t("setup.racksHint")}</p>
    <ul>
      {#each cellar.racks as rack, i (rack.id)}
        <li>
          {#if editing === `rack-${rack.id}`}
            <form class="form" onsubmit={(e) => (e.preventDefault(), saveRack(rack))}>
              <label>{t("setup.name")}<input bind:value={draft.name} required maxlength="40" /></label>
              <label>{t("setup.rows")}<input type="number" bind:value={draft.rows} min="1" max="50" required /></label>
              <label>{t("setup.perRow")}<input type="number" bind:value={draft.per_row} min="1" max="50" required /></label>
              <div class="buttons">
                <button type="button" onclick={() => (editing = null)}>{t("form.cancel")}</button>
                <button class="primary" disabled={busy}>{t("form.save")}</button>
              </div>
            </form>
          {:else}
            <div class="line">
              <span class="what">
                <strong>{t("cellar.rack", { name: rack.name })}</strong>
                <small class="muted">
                  {t("setup.rackSize", { rows: rack.rows, perRow: rack.per_row })} ·
                  {t("setup.inUse", { count: rack.bottles.flat().length })}
                </small>
              </span>
              <div class="tools">
                <button onclick={() => act(() => api.orderRacks(moved(cellar!.racks, i, -1)))} disabled={i === 0 || busy} aria-label={t("setup.up")}>↑</button>
                <button onclick={() => act(() => api.orderRacks(moved(cellar!.racks, i, 1)))} disabled={i === cellar.racks.length - 1 || busy} aria-label={t("setup.down")}>↓</button>
                <button onclick={() => editRack(rack)}>{t("setup.edit")}</button>
                {#if deleting === `rack-${rack.id}`}
                  <button class="danger" onclick={() => act(() => api.deleteRack(rack.id))} disabled={busy}>{t("setup.deleteYes")}</button>
                {:else}
                  <button class="quiet-danger" onclick={() => ((deleting = `rack-${rack.id}`), (message = ""))}>{t("setup.delete")}</button>
                {/if}
              </div>
            </div>
          {/if}
        </li>
      {/each}
    </ul>
    <button class="dashed" onclick={() => act(() => api.createRack({ rows: 13, per_row: 8 }))} disabled={busy}>
      + {t("setup.addRack")}
    </button>
  </section>

  <section class="card">
    <h3>{t("setup.boxes")}</h3>
    <p class="muted hint">{t("setup.boxesHint")}</p>
    {#snippet boxForm(id: number | null)}
      <form class="form" onsubmit={(e) => (e.preventDefault(), saveBox(id))}>
        <label>
          {t("setup.wine")}
          <select bind:value={draft.wine_id} onchange={pickWine} required>
            <option value={0} disabled>{t("setup.chooseWine")}</option>
            {#each wines as wine (wine.id)}<option value={wine.id}>{wineLabel(wine)}</option>{/each}
          </select>
        </label>
        <label>{t("setup.name")}<input bind:value={draft.name} required maxlength="40" /></label>
        <label>{t("setup.capacity")}<input type="number" bind:value={draft.capacity} min="1" max="500" required /></label>
        <div class="buttons">
          <button type="button" onclick={() => (editing = null)}>{t("form.cancel")}</button>
          <button class="primary" disabled={busy || !draft.wine_id}>{t("form.save")}</button>
        </div>
      </form>
    {/snippet}
    <ul>
      {#each cellar.boxes as box, i (box.id)}
        <li>
          {#if editing === `box-${box.id}`}
            {@render boxForm(box.id)}
          {:else}
            <div class="line">
              <TypeDot type={box.type} size={18} />
              <span class="what">
                <strong>{t("cellar.box", { name: box.name })}</strong>
                <small class="muted">
                  {[box.producer, box.wine_name, box.vintage].filter(Boolean).join(" ")} ·
                  {t("cellar.fill", { count: box.bottles.length, capacity: box.capacity })}
                </small>
              </span>
              <div class="tools">
                <button onclick={() => act(() => api.orderBoxes(moved(cellar!.boxes, i, -1)))} disabled={i === 0 || busy} aria-label={t("setup.up")}>↑</button>
                <button onclick={() => act(() => api.orderBoxes(moved(cellar!.boxes, i, 1)))} disabled={i === cellar.boxes.length - 1 || busy} aria-label={t("setup.down")}>↓</button>
                <button onclick={() => editBox(box)}>{t("setup.edit")}</button>
                {#if deleting === `box-${box.id}`}
                  <button class="danger" onclick={() => act(() => api.deleteBox(box.id))} disabled={busy}>{t("setup.deleteYes")}</button>
                {:else}
                  <button class="quiet-danger" onclick={() => ((deleting = `box-${box.id}`), (message = ""))}>{t("setup.delete")}</button>
                {/if}
              </div>
            </div>
          {/if}
        </li>
      {/each}
    </ul>
    {#if editing === "box-new"}
      {@render boxForm(null)}
    {:else}
      <button class="dashed" onclick={() => editBox(null)} disabled={!wines.length}>+ {t("setup.addBox")}</button>
    {/if}
  </section>

  <a class="button wide" href="#/cellar">{t("setup.done")}</a>
{/if}

<style>
  .page-title { margin: 0 0 12px; font-size: 1.4rem; }
  section { display: grid; gap: 12px; margin-bottom: 16px; }
  h3 { margin: 0; font-size: 1.15rem; }
  .hint { font-size: 0.9rem; }
  ul { list-style: none; margin: 0; padding: 0; display: grid; gap: 8px; }
  li { padding: 10px 12px; border-radius: 12px; background: var(--bg); border: 1px solid var(--border); }
  .line { display: flex; flex-wrap: wrap; align-items: center; gap: 10px; }
  .what { display: grid; flex: 1 1 180px; min-width: 0; }
  .tools { display: flex; flex-wrap: wrap; gap: 6px; }
  .tools button[aria-label] { width: 48px; padding: 0; }
  .form { display: grid; gap: 10px; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); align-items: end; }
  .buttons { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; grid-column: 1 / -1; }
  select {
    font: inherit; font-size: max(1rem, 16px); color: var(--text); background: var(--bg);
    border: 1px solid var(--border); border-radius: 12px; padding: 0 10px; min-height: 48px; width: 100%;
  }
  .dashed { border-style: dashed; }
</style>
