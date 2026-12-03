# Weinkeller / Wine Cellar

Open the app from the sidebar (**Weinkeller**). Every Home Assistant user can use it; the
settings (gear ⚙ at the top right) are for Home Assistant administrators.

A step-by-step guide with screenshots is in the
[README on GitHub](https://github.com/lauromaurer/ha-wine-cellar#how-to-use-it).

## Configuration

| Option | Meaning |
| --- | --- |
| `ai_daily_limit` | Maximum AI calls per day (label reading, profiles, rack from photo, pairing, system check). When reached, the app keeps working without AI. `0` allows none. Default 30. |
| `ai_task_entity` | AI Task entity used for AI features, e.g. `ai_task.claude_ai_task`. Leave empty if Home Assistant has exactly one AI Task entity; with several, choose one here. |

## Settings (administrators)

The gear ⚙ opens three tabs.

**AI**
- **Use AI**: off = the app makes no AI calls at all; wines are captured by hand and AI
  actions are hidden or greyed out.
- **Home Assistant AI Task**: uses the AI set up in Home Assistant (option `ai_task_entity`).
- **Anthropic (own API key)**: talks to Claude directly with a key just for this app, so its
  costs are visible separately. Create the key at console.anthropic.com → API Keys and paste
  it here. It is stored in the app's data folder (included in Home Assistant backups) and
  never shown again in full.
- **Model**: Claude Haiku 5.5 (default, cheapest), Sonnet 5.5 or Opus 5.5.
- **Test connection** and the **System check** (Home Assistant reachable, AI Task entity
  present, structured answers, image attachments; two small AI calls) help when something
  does not work.

**Data**
- **Download backup**: a ZIP with wines, bottles, ratings, history, label photos and AI
  settings. The API key is never included.
- **Download Excel**: wines and bottles as two sheets.
- **Restore**: choose a ZIP backup of this app. It is checked first; after you confirm, the
  current state is saved as a safety copy in the app's data folder (`restore-safety`, the
  newest three are kept) and then everything is replaced. Your API key stays.

**Info** (also for everyone, via the version at the bottom): version, links and changelog.
