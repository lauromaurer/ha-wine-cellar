# Weinkeller / Wine Cellar

Open the app from the sidebar (**Weinkeller**). Every Home Assistant user can open it.

## Configuration

| Option | Meaning |
| --- | --- |
| `ai_daily_limit` | Maximum AI calls per day (label reading, profiles, system check). When reached, the app keeps working without AI. `0` turns AI off. Default 30. |
| `ai_task_entity` | AI Task entity used for AI features, e.g. `ai_task.claude_ai_task`. Leave empty if Home Assistant has exactly one AI Task entity; with several, choose one here. |

## System check

The start page has a **System check** button. It verifies:

1. Home Assistant is reachable from the app.
2. The AI Task entity exists.
3. The AI returns structured answers (`ai_task.generate_data` with `structure`).
4. The AI can read an image attachment. The app writes a small test image to
   `/media/wine_cellar/` and attaches it.

Steps 3 and 4 make two small AI calls.
