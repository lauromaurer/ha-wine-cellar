-- Pairing history (#14): earlier questions and the AI's suggestions, shared by the household.
-- Only the AI's texts are kept; location and bottle count are looked up when shown.
CREATE TABLE pairing (
    id        INTEGER PRIMARY KEY,
    asked_at  TEXT    NOT NULL DEFAULT CURRENT_TIMESTAMP,
    asked_by  TEXT    NOT NULL DEFAULT '',
    question  TEXT    NOT NULL,
    lang      TEXT    NOT NULL,
    picks     TEXT    NOT NULL DEFAULT '[]'  -- JSON: [{wine_id, taste, why, rule}], best first
);
