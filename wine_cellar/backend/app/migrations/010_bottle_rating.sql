-- Ratings (module 4, #17): 1-5 stars per Bottle, one for the household; the last rating counts.
ALTER TABLE bottle ADD COLUMN rating INTEGER CHECK (rating IS NULL OR rating BETWEEN 1 AND 5);
ALTER TABLE bottle ADD COLUMN rating_note TEXT NOT NULL DEFAULT '';
ALTER TABLE bottle ADD COLUMN rated_by TEXT NOT NULL DEFAULT '';
ALTER TABLE bottle ADD COLUMN rated_at TEXT;
