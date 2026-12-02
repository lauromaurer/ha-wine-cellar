// CHANGELOG.md → versions with their text and bullet points, for the Info page.
// Only the shapes this changelog uses; builds data (not HTML), so nothing in it can inject markup.

export interface ChangelogVersion {
  version: string;
  intro: string[];
  items: string[];
}

export function parseChangelog(markdown: string): ChangelogVersion[] {
  const versions: ChangelogVersion[] = [];
  let current: ChangelogVersion | null = null;
  let inItem = false;
  for (const raw of markdown.split("\n")) {
    const line = raw.trimEnd();
    if (line.startsWith("## ")) {
      current = { version: line.slice(3).trim(), intro: [], items: [] };
      versions.push(current);
      inItem = false;
    } else if (!current || line.startsWith("# ")) {
      continue;
    } else if (line.startsWith("- ")) {
      current.items.push(line.slice(2).trim());
      inItem = true;
    } else if (inItem && /^\s+\S/.test(line)) {
      current.items[current.items.length - 1] += ` ${line.trim()}`;
    } else if (line.trim()) {
      current.intro.push(line.trim());
      inItem = false;
    } else {
      inItem = false;
    }
  }
  return versions;
}
