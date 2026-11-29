# Weinkeller / Wine Cellar

Open the app from the sidebar (**Weinkeller**). Every Home Assistant user can open it.

## Configuration

| Option | Meaning |
| --- | --- |
| `ai_daily_limit` | Maximum AI calls per day (label reading, profiles, system check). When reached, the app keeps working without AI. `0` turns AI off. Default 30. |
| `ai_task_entity` | AI Task entity used for AI features, e.g. `ai_task.claude_ai_task`. Leave empty if Home Assistant has exactly one AI Task entity; with several, choose one here. |

## AI settings (administrators only)

Open **⚙ KI-Einstellungen / AI settings** at the bottom of the app (shown to Home Assistant
administrators only):

- **Home Assistant AI Task**: uses the AI set up in Home Assistant (option `ai_task_entity`).
- **Anthropic (own API key)**: talks to Claude directly with a key just for this app, so its
  costs are visible separately. Create the key at console.anthropic.com → API Keys and paste
  it here. The key is stored in the app's data folder (included in Home Assistant backups)
  and never shown again in full.
- **Model**: Claude Haiku 5.5 (default, cheapest), Sonnet 5.5 or Opus 5.5.
- **Test connection** makes one small AI call with the saved settings.

## System check

The start page has a **System check** button. It verifies:

1. Home Assistant is reachable from the app.
2. The AI Task entity exists.
3. The AI returns structured answers (`ai_task.generate_data` with `structure`).
4. The AI can read an image attachment. The app writes a small test image to
   `/media/wine_cellar/` and attaches it.

Steps 3 and 4 make two small AI calls.
