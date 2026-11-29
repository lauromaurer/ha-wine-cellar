<script lang="ts">
  // A card over the page (bottom sheet on the iPhone, centred on the iPad). Esc or ✕ closes it.
  import type { Snippet } from "svelte";
  import { t } from "./i18n.svelte";

  let { title, onclose, children }: { title: string; onclose: () => void; children: Snippet } = $props();

  function keydown(event: KeyboardEvent): void {
    if (event.key === "Escape") onclose();
  }
</script>

<svelte:window onkeydown={keydown} />

<div class="backdrop" onclick={onclose} aria-hidden="true"></div>
<div class="sheet" role="dialog" aria-modal="true" aria-label={title}>
  <header>
    <h3>{title}</h3>
    <button class="close" onclick={onclose} aria-label={t("cellar.close")}>✕</button>
  </header>
  <div class="body">{@render children()}</div>
</div>

<style>
  .backdrop { position: fixed; inset: 0; background: rgb(0 0 0 / 0.4); z-index: 10; }
  .sheet {
    position: fixed; z-index: 11; left: 0; right: 0; bottom: 0; max-height: 85vh;
    display: flex; flex-direction: column;
    background: var(--surface); border-radius: 18px 18px 0 0;
    padding: 16px 16px max(16px, env(safe-area-inset-bottom));
  }
  @media (min-width: 640px) {
    .sheet {
      left: 50%; right: auto; bottom: auto; top: 50%; transform: translate(-50%, -50%);
      width: min(560px, calc(100vw - 32px)); max-height: 80vh; border-radius: 18px;
    }
  }
  header { display: flex; align-items: center; justify-content: space-between; gap: 12px; margin-bottom: 8px; }
  h3 { margin: 0; font-size: 1.2rem; }
  .close { width: 48px; padding: 0; }
  .body { overflow-y: auto; display: grid; gap: 10px; }
</style>
