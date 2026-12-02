<script lang="ts">
  // PROTOTYPE tool: flip between design variants (?<param>=...) with the arrows or ←/→.
  // Only in development builds (npm run dev), never in the add-on.
  let { param, variants, current }: { param: string; variants: [string, string][]; current: string } = $props();

  const index = $derived(Math.max(0, variants.findIndex(([k]) => k === current)));
  function step(by: number) {
    const [key] = variants[(index + by + variants.length) % variants.length];
    location.search = `?${param}=${key}`; // reloads the page; the #/ route stays
  }

  function onkey(e: KeyboardEvent) {
    if ((e.target as HTMLElement).closest("input, textarea, select, [contenteditable]")) return;
    if (e.key === "ArrowLeft") step(-1);
    if (e.key === "ArrowRight") step(1);
  }
</script>

<svelte:window onkeydown={onkey} />

{#if import.meta.env.DEV}
  <div class="switcher" role="group" aria-label="Prototype variant">
    <button onclick={() => step(-1)} aria-label="Previous variant">◀</button>
    <span>{variants[index][1]}</span>
    <button onclick={() => step(1)} aria-label="Next variant">▶</button>
  </div>
{/if}

<style>
  .switcher {
    position: fixed; left: 50%; bottom: max(16px, env(safe-area-inset-bottom)); transform: translateX(-50%);
    z-index: 100; display: flex; align-items: center; gap: 4px; padding: 4px;
    background: #111; color: #fff; border-radius: 999px; box-shadow: 0 6px 24px rgb(0 0 0 / 0.35);
    font: 600 0.9rem system-ui, sans-serif;
  }
  .switcher span { padding: 0 10px; white-space: nowrap; }
  .switcher button { min-width: 40px; min-height: 40px; border-radius: 999px; border: 0; background: #333; color: #fff; padding: 0; }
</style>
