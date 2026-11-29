-- Wine: one wine as on the label (producer + name + vintage). See GLOSSARY.md.
CREATE TABLE wine (
    id          INTEGER PRIMARY KEY,
    producer    TEXT    NOT NULL,
    name        TEXT    NOT NULL DEFAULT '',
    vintage     INTEGER,
    type        TEXT    NOT NULL CHECK (type IN ('red', 'white', 'rose', 'sparkling', 'sweet')),
    country     TEXT    NOT NULL DEFAULT '',
    region      TEXT    NOT NULL DEFAULT '',
    grapes      TEXT    NOT NULL DEFAULT '[]',  -- JSON list of grape names
    price       REAL,                           -- per bottle, optional
    notes       TEXT    NOT NULL DEFAULT '',
    created_at  TEXT    NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Bottle: one physical bottle of a wine (ADR 0001). Location comes with racks/boxes.
CREATE TABLE bottle (
    id        INTEGER PRIMARY KEY,
    wine_id   INTEGER NOT NULL REFERENCES wine (id) ON DELETE CASCADE,
    size_ml   INTEGER NOT NULL DEFAULT 750,
    added_at  TEXT    NOT NULL DEFAULT CURRENT_TIMESTAMP,
    added_by  TEXT    NOT NULL DEFAULT ''
);

CREATE INDEX bottle_wine_id ON bottle (wine_id);
