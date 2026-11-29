# Changelog

## 0.2.0b2 (beta)

- Back label: optional second photo, read together with the front label
- Wine profile written by the AI after saving: taste summary, body/acidity/tannin/sweetness,
  aromas, food pairings (German and English), drinking window with "ready to drink" badge
- The profile also fills empty grapes, region and country from the AI's wine knowledge
- "Write profile" button to retry later (e.g. after the daily AI limit)

## 0.2.0b1 (beta)

- Cellar list with search and type filter (Rot, Weiss, Rosé, Schaumwein, Süsswein)
- Capture: photograph the label, AI fills in the form; or add without photo
- Bottles with size (0.375 / 0.75 / 1.5 l); who added them and when
- Wine details: edit, delete, add or replace the label photo, read label to fill empty fields
- New option `ai_daily_limit` (default 30 AI calls per day, 0 = AI off)
- Data in SQLite under /data, label photos in /media/wine_cellar/labels

## 0.1.1

- System check: with no AI Task entity configured, use the only one instead of relying on Home Assistant's preferred entity (which may be unset). With several, ask to choose one.

## 0.1.0

- Skeleton: app runs in Home Assistant via Ingress, German/English start page, system check for Home Assistant AI Task (structured output, image attachment).
