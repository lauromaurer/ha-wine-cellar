<script lang="ts">
  // "Keller einrichten": create, change, order and delete Racks and Boxes (admins only;
  // the app refuses everyone else, this page only hides the forms).
  import { api, type BoxView, type Cellar, type RackView, type Wine } from "../lib/api";
  import { Action } from "../lib/action.svelte";
  import { ai } from "../lib/aiStatus.svelte";
  import { t } from "../lib/i18n.svelte";
  import { toLabelJpeg } from "../lib/image";
  import TypeDot from "../lib/TypeDot.svelte";

  /** A Rack from a photo: the AI's proposal fills the new-Rack form, the photo stays beside it. */
  let camera = $state<HTMLInputElement>();
  let photoUrl = $state<string | null>(null);
  let photoNote = $state("");
  let counting = $state(false);

  let cellar = $state<Cellar | null>(null);
  let wines = $state<Wine[]>([]);
  let status = $state<"loading" | "ready" | "forbidden" | "failed">("loading");
  const action = new Action();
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

  function act(work: () => Promise<unknown>): Promise<void> {
    return action.run(async () => {
      await work();
      closeForm();
      deleting = null;
      cellar = await api.getCellar();
    });
  }

  function editRack(rack: RackView): void {
    draft = { ...draft, name: rack.name, rows: rack.rows, per_row: rack.per_row };
    editing = `rack-${rack.id}`;
    action.message = "";
  }

  function editBox(box: BoxView | null): void {
    draft = box
      ? { ...draft, name: box.name, wine_id: box.wine_id, capacity: box.capacity }
      : { ...draft, name: "", wine_id: 0, capacity: 6 };
    editing = box ? `box-${box.id}` : "box-new";
    action.message = "";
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

  function saveRack(id: number | null): void {
    const rack = { name: draft.name.trim(), rows: draft.rows, per_row: draft.per_row };
    // A new Rack without a name gets the next free letter from the app.
    act(() => (id === null ? api.createRack({ ...rack, name: rack.name || undefined }) : api.updateRack(id, rack)));
  }

  function closeForm(): void {
    editing = null;
    if (photoUrl) URL.revokeObjectURL(photoUrl);
    photoUrl = null;
    photoNote = "";
  }

  /** Photo → one AI call → the new-Rack form, filled in. Any problem leaves the form for typing. */
  async function fromPhoto(): Promise<void> {
    const file = camera?.files?.[0];
    if (camera) camera.value = "";
    if (!file) return;
    closeForm();
    draft = { ...draft, name: "", rows: 13, per_row: 8 };
    photoUrl = URL.createObjectURL(file);
    editing = "rack-new";
    action.message = "";
    counting = true;
    try {
      const proposal = await api.rackFromPhoto(await api.uploadDraft(await toLabelJpeg(file)));
      if (proposal.status === "ok" && proposal.rows && proposal.per_row && proposal.confidence) {
        draft = { ...draft, rows: proposal.rows, per_row: proposal.per_row };
        photoNote = t("setup.photo.ok", { confidence: t(`setup.photo.confidence.${proposal.confidence}`) });
      } else {
        photoNote = t(`setup.photo.${proposal.status === "ok" ? "failed" : proposal.status}`);
      }
    } catch {
      photoNote = t("setup.photo.failed");
    } finally {
      counting = false;
    }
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
  {#if action.message}<p class="error" role="alert">{action.message}</p>{/if}

  <section class="card">
    <h3>{t("setup.racks")}</h3>
    <p class="muted hint">{t("setup.racksHint")}</p>
    {#snippet rackForm(id: number | null)}
      <form class="form" onsubmit={(e) => (e.preventDefault(), saveRack(id))}>
        {#if id === null}
          <label>{t("setup.name")}<input bind:value={draft.name} maxlength="40" placeholder={t("setup.nextLetter")} /></label>
        {:else}
          <label>{t("setup.name")}<input bind:value={draft.name} required maxlength="40" /></label>
        {/if}
        <label>{t("setup.rows")}<input type="number" bind:value={draft.rows} min="1" max="50" required disabled={counting} /></label>
        <label>{t("setup.perRow")}<input type="number" bind:value={draft.per_row} min="1" max="50" required disabled={counting} /></label>
        <div class="buttons">
          <button type="button" onclick={closeForm}>{t("form.cancel")}</button>
          <button class="primary" disabled={action.busy || counting}>{t("form.save")}</button>
        </div>
      </form>
    {/snippet}
    <ul>
      {#each cellar.racks as rack, i (rack.id)}
        <li>
          {#if editing === `rack-${rack.id}`}
            {@render rackForm(rack.id)}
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
                <button onclick={() => act(() => api.orderRacks(moved(cellar!.racks, i, -1)))} disabled={i === 0 || action.busy} aria-label={t("setup.up")}>↑</button>
                <button onclick={() => act(() => api.orderRacks(moved(cellar!.racks, i, 1)))} disabled={i === cellar.racks.length - 1 || action.busy} aria-label={t("setup.down")}>↓</button>
                <button onclick={() => editRack(rack)}>{t("setup.edit")}</button>
                {#if deleting === `rack-${rack.id}`}
                  <button class="danger" onclick={() => act(() => api.deleteRack(rack.id))} disabled={action.busy}>{t("setup.deleteYes")}</button>
                {:else}
                  <button class="quiet-danger" onclick={() => ((deleting = `rack-${rack.id}`), (action.message = ""))}>{t("setup.delete")}</button>
                {/if}
              </div>
            </div>
          {/if}
        </li>
      {/each}
    </ul>
    {#if editing === "rack-new"}
      <div class="from-photo">
        {#if photoUrl}<img src={photoUrl} alt={t("setup.photo.alt")} />{/if}
        <div class="proposal">
          <p class="muted" role="status">{counting ? t("setup.photo.counting") : photoNote}</p>
          {@render rackForm(null)}
        </div>
      </div>
    {:else}
      <div class="add">
        <button class="dashed" onclick={() => act(() => api.createRack({ rows: 13, per_row: 8 }))} disabled={action.busy}>
          + {t("setup.addRack")}
        </button>
        {#if ai.enabled}
          <button class="dashed" onclick={() => camera?.click()} disabled={action.busy}>{t("setup.photo.button")}</button>
        {/if}
      </div>
      <p class="muted hint">{t("setup.photo.hint")}</p>
    {/if}
  </section>
  <!-- capture="environment" opens the rear camera directly on phones. -->
  <input bind:this={camera} type="file" accept="image/*" capture="environment" hidden onchange={fromPhoto} />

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
          <button class="primary" disabled={action.busy || !draft.wine_id}>{t("form.save")}</button>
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
                <button onclick={() => act(() => api.orderBoxes(moved(cellar!.boxes, i, -1)))} disabled={i === 0 || action.busy} aria-label={t("setup.up")}>↑</button>
                <button onclick={() => act(() => api.orderBoxes(moved(cellar!.boxes, i, 1)))} disabled={i === cellar.boxes.length - 1 || action.busy} aria-label={t("setup.down")}>↓</button>
                <button onclick={() => editBox(box)}>{t("setup.edit")}</button>
                {#if deleting === `box-${box.id}`}
                  <button class="danger" onclick={() => act(() => api.deleteBox(box.id))} disabled={action.busy}>{t("setup.deleteYes")}</button>
                {:else}
                  <button class="quiet-danger" onclick={() => ((deleting = `box-${box.id}`), (action.message = ""))}>{t("setup.delete")}</button>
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
  .add { display: grid; gap: 8px; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); }
  .from-photo { display: grid; gap: 12px; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); align-items: start; }
  .from-photo img { width: 100%; max-height: 60vh; object-fit: contain; border-radius: 12px; background: var(--bg); }
  .proposal { display: grid; gap: 10px; }
  .proposal p { margin: 0; }
</style>
