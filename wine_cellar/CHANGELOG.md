# Changelog

## 1.0.0

First stable version. Everything from the betas, now in daily use:

- Capture wines by photo (the AI reads the label and writes a profile) or by hand; quick
  capture for many bottles; duplicates are recognised
- Cellar view with racks and boxes like the real ones; place, move and find bottles
- Wines, Opened and Drunk tabs with search, filters (type, drinking window, country, stars)
  and list, cards or table view
- "What goes with it?": up to three bottles from your cellar for a dish, with taste, why and a
  rule of thumb; earlier questions stay available
- Ratings (stars and a note) per bottle; statistics with map and cellar value
- Settings: choose or switch off the AI, ZIP backup and restore, Excel export, info and changelog
- App store icon and logo

## 0.6.0b1 (beta)

Settings, backup and info.

- Settings (gear, administrators) now have tabs: AI, Data, Info. The system check moved to the AI tab
- Switch "Use AI" off: the app makes no AI calls at all; wines are captured by hand, AI actions are
  hidden and the pairing button is greyed out with an explanation
- Data: download a ZIP backup (wines, bottles, ratings, history, label photos, AI settings; never
  the API key) or an Excel list (wines and bottles)
- Data: restore a ZIP backup of this app. It is checked first; the current state is saved as a
  safety copy before everything is replaced. Your API key stays
- Info for everyone (tap the version at the bottom): version, GitHub links and this changelog
- Statistics: the chosen country now sits right under the map, with ✕ to undo it
- The pairing pop-up closes when you go to another page

## 0.5.0b1 (beta)

Ratings and cellar value (module 4).

- Rate a bottle with 1–5 stars while it is open, or later once it is drunk; tap a star again
  to remove the rating. One rating per bottle (the last counts, shows who rated), with an
  optional short note
- Drunk tab: filter by stars (5, 4 and up, 3 and up, not rated); the table has a sortable
  rating column
- Wine page: average rating and every rating with note, who and when
- Statistics: cellar value of the bottles in the cellar, from the price paid or else the AI's
  price estimate; shows how much is estimated and how many bottles have no price

## 0.4.0b2 (beta)

Pairing history.

- "What goes with it?" lists earlier questions (newest first, with who asked); tap one to see
  its answer again without a new AI call. Locations and bottle counts are current; a wine with
  nothing left says so. ✕ deletes a question. One list for the household, the newest 50 are kept
- After "Show in cellar", the highlight bar offers "Suggestions" to go back to the answer

## 0.4.0b1 (beta)

Pairing (module 3): "What goes with it?"

- New button in the header (fork and knife with an AI sparkle): say or type what you eat, or tap
  quick choices (fish, meat, poultry, cheese, pasta, vegetarian, apéritif, dessert)
- The AI suggests up to three wines from your cellar, each with how it tastes, why it fits and a
  rule of thumb; it prefers wines that are ready to drink. Open bottles are not suggested
- Per suggestion: where the bottles lie, "Open" (opens one bottle) and "Show in cellar" (the
  cellar view with that wine's bottles highlighted)
- The add button in the header is now a + icon
- Updates show up at once: the browser no longer keeps the old app after an update

## 0.3.0b2 (beta)

Filters, statistics and a tab bar that fits the iPhone.

- Tabs as icons (Wines, Cellar, Opened, Drunk, Statistics), with the page title below; Wines first
- Statistics tab: bottles, wines, countries, drunk in the last 12 months; map (Europe or world)
  shaded by bottles per country; by type, by country, stock over time, vintages. Tap a country on
  the map or in the list to see the same for that country only, with its regions and wines
- Wines tab: filter by drinking window (ready, drink soon, keep, past its best) and by country or
  region
- Opened and Drunk tabs: same search, type and country filters and list, cards or table view as
  the Wines tab; the view is remembered per tab
- Texts say "1 wine", "1 bottle" instead of "1 wines"

## 0.3.0b1 (beta)

Cellar view and layout (module 2).

- Tabs: Cellar, Wines, Opened, Drunk
- Open a bottle instead of drinking it straight away: "Opened" lists open bottles; put one back
  (it returns to its old place if there is room) or mark it finished
- "Drunk" lists every finished bottle with when and by whom
- Cellar tab: racks side by side (row 1 at the top), boxes below; tap a row to open, move or see
  its bottles; tap free space to place a bottle that has no place yet
- Set up the cellar (administrators): racks (name, rows, bottles per row) and boxes (one wine
  each); full rows and boxes are refused
- Create a rack from a photo: the AI counts rows and bottles per row, you confirm
- Wines tab: choose list, cards or table (sortable); remembered per device

## 0.2.0

Inventory and capture (module 1) and AI settings (module 1b) complete.

- Quick capture for stocking the cellar: photo, quantity and size in the cellar, the AI reads in
  the background; check and save later in "To check" (also "read all again" after the daily limit)
- Duplicates: a wine already in the cellar is recognised (also after corrections);
  one tap adds the bottles instead of a second entry
- "Add bottles" on the wine's page
- Settings behind a gear icon in the header (administrators)

## 0.2.0b6 (beta)

- Fix: AI answers with many fields failed with "Schema is too complex"; every field is now
  required (empty = unknown). Profiles work again.
- Capture: one AI call reads front and back label and writes the profile; the form shows it
  before saving
- New AI settings page (administrators only): Home Assistant AI Task or Anthropic with an own
  API key, model choice (Claude Haiku 5.5 / Sonnet 5.5 / Opus 5.5), connection test, AI calls today
- Security: inside Home Assistant the app only accepts requests from the Supervisor (Ingress)

## 0.2.0b5 (beta)

- Capture is fast again: front and back photos, one AI call that reads the labels only
- The profile is no longer written automatically; "Write profile" on the wine's page
  writes it in the background (it can still take long or fail, see the app log)
- The log shows when an AI call starts, not only when it ends

## 0.2.0b4 (beta)

- Capture: one AI call reads front and back label and writes the profile; the form shows
  everything (fields, profile, drinking window, typical price) before saving
- Fix: profiles timed out after 60 s; the app now waits up to 3 minutes for the AI
- The log shows how long each AI call took; less noise from HTTP requests

## 0.2.0b3 (beta)

- Fix: wine profiles failed on Home Assistant (number fields in the AI answer schema);
  all AI answer fields are now text and checked by the app
- Failed AI calls are written to the app's log with the reason
- Capture: photograph front, optionally back, then one AI call reads both
- Label reading infers typical grapes, country and region from the appellation
- Profile shows a rough typical price range (AI estimate, CHF)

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
