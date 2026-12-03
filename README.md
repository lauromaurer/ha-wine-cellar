# <img src="wine_cellar/icon.png" width="44" height="44" alt="" align="top"> Weinkeller / Wine Cellar for Home Assistant

Keep track of your home wine cellar inside Home Assistant: what you have, **where it lies**,
when it is ready to drink, and **which bottle goes with tonight's dinner**. Made for a
wall-mounted kitchen tablet and the phone in your pocket, in German and English.

<p align="center"><img src="docs/screenshots/wines.png" width="760" alt="The Wines tab: label photos as cards, with type, drinking window and country filters"></p>

> Status: **0.6.0 beta**. Works day to day; details may still change before 1.0.
> All screenshots show a made-up demo cellar (fictional wineries and labels).

## What it does

- **Capture by photo** – photograph the label; the AI reads producer, wine, vintage, region
  and grapes and writes a short profile (taste, drinking window, typical price).
  For stocking up there is **quick capture**: just photos and quantities, checked later.
- **See your real racks** – racks and boxes are drawn like in the cellar, so whoever fetches
  a bottle knows where to look.
- **"What goes with it?"** – tell the app what you are cooking; it suggests up to three
  bottles **from your own cellar** with how they taste, why they fit and a rule of thumb.
- **Open, rate, finish** – open a bottle, give it 1–5 stars and a note, mark it finished.
- **Statistics** – bottles by type, country and vintage, stock over time, a map of where
  your wines come from, and the value of your cellar.
- **Your data stays yours** – everything lives in Home Assistant; backup as ZIP, export to
  Excel. AI can be switched off completely.

## How to use it

### 1. Install and set up the AI

Add this repository to Home Assistant, install **Weinkeller / Wine Cellar**, and open it
from the sidebar (see [Install](#install)). Administrators find the settings behind the
**⚙ gear**. Choose the AI there: the **AI Task of Home Assistant** (no extra key) or
**Anthropic with an own API key** (costs visible separately). The **System check** in the
same tab tests the connection. Prefer no AI at all? Switch **Use AI** off and capture by hand.

### 2. Set up your racks

In the **Cellar** tab, **Set up cellar** lets you add racks (rows × bottles per row) and
boxes (one wine each, e.g. a case of Bordeaux). Tip: photograph a rack and the AI counts
rows and holes for you.

<p align="center"><img src="docs/screenshots/cellar.png" width="560" alt="The Cellar tab: two racks drawn row by row, coloured by wine type, and a box"></p>

### 3. Add wines

Tap **+**. Photograph the label (front and back if you like); the AI fills in the form, you
check it and choose how many bottles. A wine you already have is recognised, and the bottles
are added to it. Many bottles at once? Use **Quick capture**: photos and quantities now,
checking later in **To check**.

<p align="center"><img src="docs/screenshots/add.png" width="560" alt="Adding a wine: photograph the label, quick capture, or add without photo"></p>

### 4. Put bottles in their place

Tap a free spot in a rack (or a box) to place a bottle there; tap a filled row to open, move
or look at its bottles. Each wine's page lists where every bottle lies.

### 5. Find the right bottle

The **Wines** tab shows everything as a list, cards or table. Filter by type, by
**drinking window** (ready, drink soon, keep, past its best) and by country or region.
Each wine has its own page with label, profile, bottles and ratings.

<p align="center"><img src="docs/screenshots/wine.png" width="560" alt="A wine's page: details, bottles with dates, ratings with notes"></p>

### 6. Ask "What goes with it?"

Tap the **fork and knife** at the top, then type or dictate the dish, or tap a quick choice
(fish, meat, cheese …). The AI picks from your cellar, prefers wines that are ready, and
explains its choice. **Open** takes a bottle out; **Show in cellar** highlights where it
lies. Earlier questions stay in the list below, so you can look at an answer again any time.

<p align="center">
  <img src="docs/screenshots/pairing-ask.png" width="400" alt="The pairing pop-up: the dish, quick choices and the button to ask">
  <img src="docs/screenshots/pairing-answer.png" width="400" alt="Suggestions with taste, why it fits, a rule of thumb, Open and Show in cellar">
</p>

### 7. Open, rate, finish

Open bottles appear under **Opened** (the glass with the number). Rate them with stars and a
short note while they are open, then mark them **Finished**. The **Drunk** tab keeps every
finished bottle; filter it by stars to find your favourites again.

<p align="center">
  <img src="docs/screenshots/opened.png" width="400" alt="Opened bottles with star ratings and a note">
  <img src="docs/screenshots/drunk.png" width="400" alt="Drunk bottles filtered to four stars and up">
</p>

### 8. Look at the statistics

The **Statistics** tab sums it up: bottles, wines, countries, bottles drunk in the last 12
months and the **cellar value** (price paid, or the AI's estimate). Tap a country on the map
or in the list to see the same for that country only.

<p align="center">
  <img src="docs/screenshots/stats-top.png" width="560" alt="Key figures and cellar value"><br>
  <img src="docs/screenshots/stats-map.png" width="400" alt="Map of Europe shaded by bottles per country, Switzerland selected">
  <img src="docs/screenshots/stats-panels.png" width="400" alt="Bottles by type and by country, stock over time">
</p>

### 9. Back up and export

Under **⚙ → Data**: download a **ZIP backup** (everything, including label photos; never the
API key) or an **Excel list** of wines and bottles. A ZIP backup can be restored there too:
it is checked first, and the current state is saved as a safety copy before anything is
replaced. **Info** (tap the version at the bottom) shows what is new.

<p align="center"><img src="docs/screenshots/settings-data.png" width="560" alt="Settings, Data tab: download backup or Excel, restore a backup"></p>

### On the phone

The same app, sized for one hand: cards and racks fit the narrow screen, and pop-ups open
from the bottom.

<p align="center"><img src="docs/screenshots/phone.png" width="600" alt="The Wines and Cellar tabs on a phone"></p>

## Install

1. In Home Assistant go to **Settings → Apps → App store → ⋮ → Repositories**.
2. Add `https://github.com/lauromaurer/ha-wine-cellar`.
3. Install **Weinkeller / Wine Cellar**, start it, and open it from the sidebar.

Every Home Assistant user can use the app; settings, cellar setup, backup and restore are for
administrators. Make a Home Assistant backup before updating, as with any app.

## AI, privacy and cost

- AI is used for reading labels, writing profiles, counting a rack from a photo and pairing.
  Every AI action is optional; the app works fully without AI, and **Use AI** switches it off.
- Only wine information is sent to the AI (labels, wine names, your dish). No names of
  household members.
- A **daily AI limit** (app option `ai_daily_limit`, default 30) protects your budget. With
  Claude Haiku, a label reading or a pairing question costs a fraction of a cent.
- Label photos are stored in `/media/wine_cellar`, everything else in the app's data folder;
  both are part of Home Assistant backups.

## Development

| Part | Stack | Run locally |
| --- | --- | --- |
| Backend | Python 3.14, FastAPI, SQLite | `cd wine_cellar/backend && uv run uvicorn app.server:app --port 8099` |
| Frontend | Svelte 5, Vite | `cd wine_cellar/frontend && npm install && npm run dev` |

Tests: `uv run pytest` and `uv run mypy` in `backend/`; `npm test` and `npm run check` in
`frontend/`. After changing backend dependencies, refresh the pinned list used by the image:
`uv export --no-dev --no-emit-project --format requirements-txt > requirements.txt`.

Images are built by GitHub Actions on every push to `main` and published to
`ghcr.io/lauromaurer/wine-cellar`. Bump `version` in `wine_cellar/config.yaml` to release.

## License

[MIT](LICENSE)
