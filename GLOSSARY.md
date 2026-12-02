# Weinkeller / Wine Cellar

A home wine cellar inside Home Assistant: what is in the cellar, where it lies, and which bottle fits tonight's dinner.
Terms are given as **German / English**; the UI uses both, the code uses the English term.

## Wine and bottles

**Wein / Wine**:
One wine as it appears on the label: producer, name and vintage. Two vintages of the same wine are two Wines.
_Avoid_: Artikel, item, product, entry

**Flasche / Bottle**:
One physical bottle of a Wine in the cellar, with its own size. A Wine has zero or more Bottles.
_Avoid_: Stück, unit, quantity, stock

**Im Keller / In cellar**:
The state of a Bottle that is lying in the cellar, unopened. Only these Bottles count towards a Wine's Bottle count.
_Avoid_: Vorrat, in stock, available

**Geöffnet / Opened**:
The state of a Bottle that has been opened but not finished. It can be put back (Zurücklegen / Put back) into the cellar, e.g. when the wine was chosen but not drunk, or finished.
_Avoid_: Angebrochen, in use, active

**Getrunken / Drunk**:
The state of a finished Bottle (Ausgetrunken / Finished). It no longer counts anywhere, but stays in the database so its Wine can be rated later.
_Avoid_: Konsumiert, consumed, deleted, removed

**Flaschengrösse / Bottle size**:
The volume of one Bottle (e.g. 0.375 l, 0.75 l, 1.5 l). Belongs to the Bottle, not to the Wine.
_Avoid_: Format, volume

**Typ / Type**:
The category a Wine is shown and filtered by: Rot, Weiss, Rosé, Schaumwein or Süsswein. Exactly one per Wine.
_Avoid_: Farbe, colour, style, kind

**Jahrgang / Vintage**:
The harvest year on the label. Empty for non-vintage wines.
_Avoid_: Year, Jahr

**Etikett / Label**:
The photo of a Wine's front label, taken during Capture. Shown in the cellar list.
_Avoid_: Bild, picture, image, Frontetikett

**Rückenetikett / Back label**:
An optional second photo of the label on the back of the bottle, often with grapes, region and producer details.
_Avoid_: Rückseite, back side, second label

**Profil / Profile**:
A short description of how a Wine tastes and what it goes with: body, acidity, tannin, sweetness, aromas, typical food and Drinking window. Written once by the AI, in German and English.
_Avoid_: Tasting note, Beschreibung, description

**Trinkfenster / Drinking window**:
The years in which a Wine is at its best (from, until).
_Avoid_: Reife, maturity, best before

## Cellar layout

**Regal / Rack**:
A wooden rack of numbered Rows, each holding the same number of Bottles. Named by letter (A, B, …).
_Avoid_: Shelf, Gestell

**Reihe / Row**:
One numbered row of a Rack (1 at the top), holding up to N Bottles; the finest location the app tracks (ADR 0003).
_Avoid_: Fach, Ebene, level, shelf

**Loch / Hole**:
One place in a Rack for a single Bottle. Not an addressable location: the app only knows the Row.
_Avoid_: Slot, Fach, position

**Kiste / Box**:
A wooden case on the floor holding up to its capacity of Bottles of exactly one Wine, never mixed.
_Avoid_: Case, Karton, crate

**Nicht platziert / Not placed**:
A Bottle in the cellar that has no Row or Box yet, e.g. right after Capture.
_Avoid_: Unassigned, ohne Platz

## Activities

**Erfassung / Capture**:
Adding Bottles to the cellar: photo of the Label, AI reads it, user confirms, Bottles are saved.
_Avoid_: Import, Eingabe, entry

**Schnellerfassung / Quick capture**:
Capture in two steps for many bottles: in the cellar only photos and quantities, the AI reads them in the background; the user checks each one later.
_Avoid_: Batch, bulk import, scan mode

**Zu prüfen / Pending capture**:
A quick-capture entry (photos, quantity, AI reading) that is not yet saved as Bottles of a Wine.
_Avoid_: Draft, inbox, queue item

**Doppelter Wein / Duplicate**:
A captured wine that already exists in the cellar (same producer, name and vintage); its Bottles are added to the existing Wine instead.
_Avoid_: Match, copy

**Ereignis / Event**:
A record that something happened to a Bottle (opened, put back, finished), with when and by which household member.
_Avoid_: Log, history entry, transaction

**Was passt dazu? / Pairing**:
Asking which Wines from the cellar go with a dish. One AI call; only Wines with Bottles in the cellar are offered (not Opened ones). Answers with up to three Suggestions.
_Avoid_: Recommendation engine, matching, sommelier

**Vorschlag / Suggestion**:
One Wine a Pairing proposes, with how it tastes, why it fits, a rule of thumb and where its Bottles lie. Called `Pick` in the code.
_Avoid_: Result, hit, match

**KI-Aufruf / AI call**:
One request to the AI. Counts against the Daily AI limit.
_Avoid_: Request, query, prompt

**KI-Anbieter / AI provider**:
The service that answers AI calls: Home Assistant's AI Task, or Anthropic directly with the app's own API key.
_Avoid_: Backend, LLM, model (a model is what a provider runs)

**Tageslimit / Daily AI limit**:
The maximum number of AI calls per day, set in the app options. When reached, the app keeps working without AI.
_Avoid_: Quota, budget, cap
