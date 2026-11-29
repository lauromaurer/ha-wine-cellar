// Tiny i18n: every UI text comes from locales/<lang>.json, never hard-coded.
import de from "../locales/de.json";
import en from "../locales/en.json";

export type Lang = "de" | "en";
const messages: Record<Lang, Record<string, string>> = { de, en };
const STORAGE_KEY = "wine_cellar.lang";

function initialLang(): Lang {
  try {
    const saved = localStorage.getItem(STORAGE_KEY);
    if (saved === "de" || saved === "en") return saved;
  } catch {
    // storage blocked: fall through to the browser language
  }
  return navigator.language.toLowerCase().startsWith("de") ? "de" : "en";
}

export const i18n = $state({ lang: initialLang() });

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
export function t(key: string, params: Record<string, string> = {}): string {
  const text = messages[i18n.lang][key] ?? messages.en[key] ?? key;
  return text.replace(/\{(\w+)\}/g, (_, name: string) => params[name] ?? `{${name}}`);
}
