// Tiny i18n: every UI text comes from locales/<lang>.json, never hard-coded.
import de from "../locales/de.json";
import en from "../locales/en.json";

const messages = { de, en } satisfies Record<string, Record<string, string>>;
export type Lang = keyof typeof messages;
export const LANGS = Object.keys(messages) as Lang[];
const STORAGE_KEY = "wine_cellar.lang";

function isLang(value: unknown): value is Lang {
  return typeof value === "string" && (LANGS as string[]).includes(value);
}

/** The HA user's language: Ingress pages share Home Assistant's origin. */
function homeAssistantLang(): string | undefined {
  try {
    const ha = window.parent.document.querySelector("home-assistant") as
      | (Element & { hass?: { language?: string } })
      | null;
    return ha?.hass?.language;
  } catch {
    return undefined; // not inside Home Assistant (local development)
  }
}

function initialLang(): Lang {
  try {
    const saved = localStorage.getItem(STORAGE_KEY);
    if (isLang(saved)) return saved;
  } catch {
    // storage blocked: fall through
  }
  const preferred = (homeAssistantLang() ?? navigator.language).slice(0, 2).toLowerCase();
  return isLang(preferred) ? preferred : "en";
}

export const i18n = $state({ lang: initialLang() });
document.documentElement.lang = i18n.lang;

export function setLang(lang: Lang): void {
  i18n.lang = lang;
  document.documentElement.lang = lang;
  try {
    localStorage.setItem(STORAGE_KEY, lang);
  } catch {
    // not fatal: the choice just isn't remembered
  }
}

/** Look up a text; `{name}` placeholders are filled from `params`. */
export function t(key: string, params: Record<string, string | number> = {}): string {
  const table: Record<string, string> = messages[i18n.lang];
  const text = table[key] ?? (messages.en as Record<string, string>)[key] ?? key;
  return text.replace(/\{(\w+)\}/g, (_, name: string) => String(params[name] ?? `{${name}}`));
}
