// Fills a translated text. Plain logic without Svelte, so `npm test` can check it.

/**
 * `{name}` is replaced by params.name; `{name|one|other}` picks the singular
 * when params.name is 1, else the plural: "{wines} {wines|Wein|Weine}" → "1 Wein".
 */
export function format(text: string, params: Record<string, string | number> = {}): string {
  return text.replace(/\{(\w+)(?:\|([^|}]*)\|([^}]*))?\}/g, (whole, name: string, one?: string, other?: string) => {
    const value = params[name];
    if (value === undefined) return whole;
    if (one === undefined) return String(value);
    return Number(value) === 1 ? one : (other ?? "");
  });
}
