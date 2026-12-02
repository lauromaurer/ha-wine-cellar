<script lang="ts">
  // The pairing button's icon. PROTOTYPE: four candidates (A sparkle, B fork & knife +
  // sparkle, C glass + fork, D speech bubble + sparkle); Lauro picks one.
  let { variant = "B" }: { variant?: string } = $props();
</script>

<svg viewBox="0 0 24 24" aria-hidden="true">
  {#if variant === "A"}
    <path class="spark" d="M12 3l1.8 4.7 4.7 1.8-4.7 1.8L12 16l-1.8-4.7-4.7-1.8 4.7-1.8Z M18.5 14.5l.8 2 2 .8-2 .8-.8 2-.8-2-2-.8 2-.8Z" />
  {:else if variant === "C"}
    <path d="M3.5 3h7l-.4 4.4a3.1 3.1 0 0 1-6.2 0Z M7 10.6V19 M4.6 21h4.8" />
    <path d="M15 3v5a2 2 0 0 0 4 0V3 M17 3v5 M17 10v11" />
  {:else if variant === "D"}
    <path d="M4 4.5h16a1 1 0 0 1 1 1v10a1 1 0 0 1-1 1H10l-5 4v-4H4a1 1 0 0 1-1-1v-10a1 1 0 0 1 1-1Z" />
    <path class="spark" d="M12 6.5l1.1 2.9 2.9 1.1-2.9 1.1L12 14.5l-1.1-2.9-2.9-1.1 2.9-1.1Z" />
  {:else}
    <path d="M5 3v5a2 2 0 0 0 4 0V3 M7 3v5 M7 10v11 M15 21V3c-2.2 1.6-3 5-3 8.5h3" />
    <path class="spark" d="M19.5 2.5l.8 2 2 .8-2 .8-.8 2-.8-2-2-.8 2-.8Z" />
  {/if}
</svg>

<style>
  svg { width: 24px; height: 24px; fill: none; stroke: currentColor; stroke-width: 1.6; stroke-linecap: round; stroke-linejoin: round; }
  .spark { fill: currentColor; stroke: none; }
</style>
