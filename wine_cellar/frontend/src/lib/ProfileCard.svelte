<script lang="ts">
  import { api, type WineDetail } from "./api";
  import { ai } from "./aiStatus.svelte";
  import { i18n, t } from "./i18n.svelte";
  import ProfileView from "./ProfileView.svelte";

  /** The wine's Profile on the detail view; while the AI writes it, checks back every few seconds. */
  let { wine, onchange }: { wine: WineDetail; onchange: (wine: WineDetail) => void } = $props();

  const POLL_MS = 3000;
  const MAX_POLLS = 70; // a bit longer than the backend's 3-minute AI timeout

  $effect(() => {
    if (wine.profile_status !== "pending") return;
    let polls = 0;
    const timer = setInterval(async () => {
      polls += 1;
      try {
        const fresh = await api.getWine(wine.id);
        if (fresh.profile_status !== "pending" || polls >= MAX_POLLS) {
          clearInterval(timer);
          onchange(fresh);
        }
      } catch {
        if (polls >= MAX_POLLS) clearInterval(timer);
      }
    }, POLL_MS);
    return () => clearInterval(timer);
  });

  async function request(): Promise<void> {
    onchange(await api.requestProfile(wine.id, i18n.lang));
  }
</script>

<section class="profile">
  <h3>{t("profile.title")}</h3>

  {#if wine.profile_status === "pending"}
    <p class="muted" aria-live="polite">{t("profile.pending")}</p>
  {:else if wine.profile}
    <ProfileView profile={wine.profile} drinkFrom={wine.drink_from} drinkUntil={wine.drink_until} />
    {#if ai.enabled}<button class="link again" onclick={request}>{t("profile.again")}</button>{/if}
  {:else}
    {#if wine.profile_status && wine.profile_status !== "ok"}
      <p class="muted">{t(`profile.status.${wine.profile_status}`)}</p>
    {:else}
      <p class="muted">{t("profile.hint")}</p>
    {/if}
    {#if ai.enabled}
      <button onclick={request}>✨ {t("profile.create")}</button>
    {:else}
      <p class="muted">{t("aiOff.short")}</p>
    {/if}
  {/if}
</section>

<style>
  .profile { display: grid; gap: 10px; margin: 0 0 20px; padding-top: 16px; border-top: 1px solid var(--border); }
  h3 { margin: 0; font-size: 1.1rem; }
  .again { justify-self: start; font-size: 0.85rem; }
</style>
