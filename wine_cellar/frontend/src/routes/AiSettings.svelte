<script lang="ts">
  import { api, ApiError, type AiProvider, type AiSettings, type AiStatus } from "../lib/api";
  import { t } from "../lib/i18n.svelte";

  /** Models offered on the page; prices per million tokens (input / output, USD). */
  const MODELS = [
    { id: "claude-haiku-5-5", name: "Claude Haiku 5.5", price: "$0.10 / $0.50", hint: "settings.model.haiku" },
    { id: "claude-sonnet-5-5", name: "Claude Sonnet 5.5", price: "$2 / $10", hint: "settings.model.sonnet" },
    { id: "claude-opus-5-5", name: "Claude Opus 5.5", price: "$4 / $20", hint: "settings.model.opus" },
  ];

  let settings = $state<AiSettings | null>(null);
  let provider = $state<AiProvider>("ha");
  let model = $state(MODELS[0].id);
  let newKey = $state("");
  let status = $state<"loading" | "ready" | "forbidden" | "failed">("loading");
  let saving = $state(false);
  let saved = $state(false);
  let testing = $state(false);
  let testResult = $state<{ status: AiStatus; detail: string } | null>(null);

  api.getAiSettings().then(
    (s) => {
      settings = s;
      provider = s.provider;
      model = s.anthropic_model;
      status = "ready";
    },
    (err) => (status = err instanceof ApiError && err.status === 403 ? "forbidden" : "failed"),
  );

  async function save(event: SubmitEvent): Promise<void> {
    event.preventDefault();
    saving = true;
    saved = false;
    testResult = null;
    try {
      settings = await api.saveAiSettings({
        provider,
        anthropic_model: model,
        ...(newKey.trim() ? { anthropic_api_key: newKey.trim() } : {}),
      });
      newKey = "";
      saved = true;
    } catch {
      status = "failed";
    } finally {
      saving = false;
    }
  }

  async function test(): Promise<void> {
    testing = true;
    testResult = null;
    try {
      testResult = await api.testAi();
      settings = await api.getAiSettings();
    } catch {
      testResult = { status: "failed", detail: "" };
    } finally {
      testing = false;
    }
  }

  const providers: AiProvider[] = ["ha", "anthropic"];
</script>

<section class="card">
  <h2>{t("settings.title")}</h2>

  {#if status === "forbidden"}
    <p class="muted">{t("settings.forbidden")}</p>
  {:else if status === "failed"}
    <p class="error" role="alert">{t("load.error")}</p>
  {:else if settings}
    <form onsubmit={save}>
      <fieldset>
        <legend>{t("settings.provider")}</legend>
        <div class="choices">
          {#each providers as p (p)}
            <button type="button" aria-pressed={provider === p} onclick={() => (provider = p)}>
              <strong>{t(`settings.provider.${p}`)}</strong>
              <small>{t(`settings.provider.${p}.hint`)}</small>
            </button>
          {/each}
        </div>
      </fieldset>

      {#if provider === "anthropic"}
        <label>{t("settings.apiKey")}
          <input
            type="password"
            bind:value={newKey}
            autocomplete="off"
            spellcheck="false"
            placeholder={settings.anthropic_key_hint ?? "sk-ant-…"}
          />
          <small class="muted">
            {settings.anthropic_key_hint ? t("settings.apiKey.keep") : t("settings.apiKey.where")}
          </small>
        </label>

        <fieldset>
          <legend>{t("settings.model")}</legend>
          <div class="choices">
            {#each MODELS as m (m.id)}
              <button type="button" aria-pressed={model === m.id} onclick={() => (model = m.id)}>
                <strong>{m.name}</strong>
                <small>{t(m.hint)} · {m.price}</small>
              </button>
            {/each}
          </div>
        </fieldset>
      {/if}

      <button class="primary" type="submit" disabled={saving}>
        {saving ? t("form.saving") : t("form.save")}
      </button>
      {#if saved}<p class="ok" role="status">✓ {t("settings.saved")}</p>{/if}
    </form>

    <div class="test">
      <button onclick={test} disabled={testing}>
        {testing ? t("check.running") : t("settings.test")}
      </button>
      {#if testResult}
        <p class={testResult.status === "ok" ? "ok" : "error"} role="status">
          {testResult.status === "ok" ? `✓ ${t("settings.test.ok")}` : t(`capture.ai.${testResult.status}`)}
          {#if testResult.detail}<small class="detail">{testResult.detail}</small>{/if}
        </p>
      {/if}
    </div>

    <p class="muted usage">
      {t("settings.usage", { calls: settings.calls_today, limit: settings.daily_limit })}
    </p>
  {/if}
</section>

<style>
  h2 { margin: 0 0 12px; }
  form { display: grid; gap: 16px; }
  .choices { display: grid; gap: 8px; }
  .choices button {
    display: grid; justify-items: start; justify-content: start; gap: 2px; text-align: left;
    padding: 10px 14px; min-height: 56px;
  }
  .choices button small { color: var(--muted); font-size: 0.85rem; }
  .choices button[aria-pressed="true"] { border-color: var(--wine); background: var(--wine-soft); }
  label small { font-size: 0.85rem; }
  .test { display: grid; gap: 8px; margin-top: 20px; padding-top: 16px; border-top: 1px solid var(--border); }
  .ok { color: var(--ok); margin: 0; }
  .error { margin: 0; }
  .detail { display: block; color: var(--muted); overflow-wrap: anywhere; }
  .usage { margin-top: 16px; font-size: 0.9rem; }
</style>
