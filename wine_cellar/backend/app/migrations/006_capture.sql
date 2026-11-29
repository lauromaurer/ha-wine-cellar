-- Quick capture (see GLOSSARY.md): photos and quantity taken in the cellar,
-- read by the AI in the background, checked and saved later.
CREATE TABLE capture (
    id          INTEGER PRIMARY KEY,
    created_at  TEXT    NOT NULL DEFAULT CURRENT_TIMESTAMP,
    created_by  TEXT    NOT NULL DEFAULT '',
    front       TEXT    NOT NULL,           -- capture photo file name (labels folder)
    back        TEXT,
    count       INTEGER NOT NULL,
    size_ml     INTEGER NOT NULL,
    lang        TEXT    NOT NULL DEFAULT 'de',
    status      TEXT    NOT NULL DEFAULT 'pending',  -- pending | reading | ready | failed | limit | unavailable
    fields      TEXT    NOT NULL DEFAULT '{}',       -- JSON: suggested wine fields
    profile     TEXT,                                -- JSON: ProfileDraft
    detail      TEXT    NOT NULL DEFAULT ''
);
