<script lang="ts">
  import { api, ApiError, type AiProvider, type AiSettings, type AiStatus } from "../lib/api";
  import { ai } from "../lib/aiStatus.svelte";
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
        enabled: settings?.enabled ?? true,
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

  /** The switch saves at once and keeps provider, model and key as stored. */
  let switching = $state(false);
  async function setEnabled(enabled: boolean): Promise<void> {
    if (!settings) return;
    switching = true;
    testResult = null;
    saved = false;
    try {
      settings = await api.saveAiSettings({ enabled, provider: settings.provider, anthropic_model: settings.anthropic_model });
      ai.enabled = settings.enabled;
    } catch {
      status = "failed";
    } finally {
      switching = false;
    }
  }
</script>

<section class="card">
  <h2>{t("settings.title")}</h2>

  {#if status === "forbidden"}
    <p class="muted">{t("settings.forbidden")}</p>
  {:else if status === "failed"}
    <p class="error" role="alert">{t("load.error")}</p>
  {:else if settings}
    <label class="switch">
      <input type="checkbox" checked={settings.enabled} disabled={switching} onchange={(e) => setEnabled(e.currentTarget.checked)} />
      <span class="track" aria-hidden="true"></span>
      <span class="switch-text"><strong>{t("settings.aiEnabled")}</strong><small class="muted">{settings.enabled ? t("settings.aiEnabled.on") : t("settings.aiEnabled.off")}</small></span>
    </label>
  {/if}
  {#if settings && settings.enabled && status !== "forbidden" && status !== "failed"}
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
          {testResult.status === "ok" ? "✓ " : ""}{t(`settings.test.${testResult.status}`)}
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
  .switch { display: flex; align-items: center; gap: 14px; cursor: pointer; margin-bottom: 16px; color: var(--text); font-size: 1rem; }
  .switch input { position: absolute; opacity: 0; width: 1px; height: 1px; }
  .track {
    flex: none; width: 52px; height: 32px; border-radius: 16px; background: var(--border); position: relative; transition: background 0.2s;
  }
  .track::after {
    content: ""; position: absolute; top: 3px; left: 3px; width: 26px; height: 26px; border-radius: 50%;
    background: var(--surface); box-shadow: 0 1px 3px rgb(0 0 0 / 0.3); transition: transform 0.2s;
  }
  .switch input:checked + .track { background: var(--wine); }
  .switch input:checked + .track::after { transform: translateX(20px); }
  .switch input:focus-visible + .track { outline: 3px solid var(--wine); outline-offset: 2px; }
  .switch-text { display: grid; gap: 2px; }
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
