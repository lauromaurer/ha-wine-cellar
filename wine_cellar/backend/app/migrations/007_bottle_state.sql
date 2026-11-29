-- Bottle state: in the cellar, opened (not finished yet) or drunk. See GLOSSARY.md.
ALTER TABLE bottle ADD COLUMN state TEXT NOT NULL DEFAULT 'cellar'
    CHECK (state IN ('cellar', 'opened', 'drunk'));
ALTER TABLE bottle ADD COLUMN opened_at TEXT;
ALTER TABLE bottle ADD COLUMN opened_by TEXT NOT NULL DEFAULT '';

-- Event: something happened to a Bottle, when and by whom. Read by statistics (module 4).
CREATE TABLE event (
    id         INTEGER PRIMARY KEY,
    bottle_id  INTEGER NOT NULL REFERENCES bottle (id) ON DELETE CASCADE,
    type       TEXT    NOT NULL CHECK (type IN ('opened', 'put_back', 'finished')),
    at         TEXT    NOT NULL DEFAULT CURRENT_TIMESTAMP,
    by_user    TEXT    NOT NULL DEFAULT ''
);

CREATE INDEX event_bottle_id ON event (bottle_id);
