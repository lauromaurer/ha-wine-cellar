<script lang="ts">
  import type { WineType } from "./api";

  let { type, size = 16 }: { type: WineType; size?: number } = $props();
</script>

<span class="dot {type}" style:width="{size}px" style:height="{size}px" aria-hidden="true"></span>

<style>
  .dot {
    display: inline-block;
    flex: none;
    border-radius: 50%;
    border: 1px solid rgb(0 0 0 / 0.15);
    background: var(--type-color);
  }
  .red { --type-color: var(--wine-red); }
  .white { --type-color: var(--wine-white); }
  .rose { --type-color: var(--wine-rose); }
  .sparkling {
    --type-color: var(--wine-sparkling);
    background-image: radial-gradient(circle at 35% 35%, #fff9 0 12%, transparent 13%),
      radial-gradient(circle at 65% 60%, #fff9 0 9%, transparent 10%);
  }
  .sweet { --type-color: var(--wine-sweet); }
</style>
