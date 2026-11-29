-- Daily AI limit: number of AI calls made per (local) day.
CREATE TABLE ai_call (
    day    TEXT    PRIMARY KEY,  -- YYYY-MM-DD
    count  INTEGER NOT NULL
);
