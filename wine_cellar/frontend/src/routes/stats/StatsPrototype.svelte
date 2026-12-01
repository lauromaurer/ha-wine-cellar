<script lang="ts">
  // PROTOTYPE (#9): three Statistik designs on #/stats, picked with ?v=A|B|C.
  // Texts are German only here; the chosen design gets proper DE/EN texts and tests.
  import { api, type Stats } from "../../lib/api";
  import PrototypeSwitcher from "../../lib/PrototypeSwitcher.svelte";
  import VariantA from "./VariantA.svelte";
  import VariantB from "./VariantB.svelte";
  import VariantC from "./VariantC.svelte";

  let { variant }: { variant: string } = $props();

  let stats = $state<Stats | null>(null);
  let failed = $state(false);
  api.getStats().then((s) => (stats = s), () => (failed = true));

  const VARIANTS: [string, string][] = [
    ["A", "Dashboard"],
    ["B", "Karten-Explorer"],
    ["C", "Geschichte"],
  ];
</script>

{#if failed}
  <p class="error" role="alert">Statistik konnte nicht geladen werden.</p>
{:else if stats}
  {#if variant === "B"}
    <VariantB {stats} />
  {:else if variant === "C"}
    <VariantC {stats} />
  {:else}
    <VariantA {stats} />
  {/if}
{/if}

<PrototypeSwitcher variants={VARIANTS} current={variant} path="/stats" />
