-- Cellar layout: Racks (rows x bottles per row) and Boxes (one Wine each). See GLOSSARY.md
-- and ADR 0003: a Bottle's finest location is a Row of a Rack, not a single Hole.
CREATE TABLE rack (
    id       INTEGER PRIMARY KEY,
    name     TEXT    NOT NULL,
    rows     INTEGER NOT NULL CHECK (rows BETWEEN 1 AND 50),
    per_row  INTEGER NOT NULL CHECK (per_row BETWEEN 1 AND 50),
    sort     INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE box (
    id        INTEGER PRIMARY KEY,
    name      TEXT    NOT NULL,
    wine_id   INTEGER NOT NULL REFERENCES wine (id) ON DELETE CASCADE,
    capacity  INTEGER NOT NULL CHECK (capacity BETWEEN 1 AND 500),
    sort      INTEGER NOT NULL DEFAULT 0
);

-- Where a Bottle lies: a Row of a Rack, a Box, or nowhere yet ("not placed").
ALTER TABLE bottle ADD COLUMN rack_id INTEGER REFERENCES rack (id);
ALTER TABLE bottle ADD COLUMN rack_row INTEGER;
-- The last check spans the location columns: a Rack always with a Row (1 or more), never a
-- Rack and a Box together, and only Bottles in the cellar have a place.
ALTER TABLE bottle ADD COLUMN box_id INTEGER REFERENCES box (id) CHECK (
    (rack_id IS NULL) = (rack_row IS NULL)
    AND NOT (rack_id IS NOT NULL AND box_id IS NOT NULL)
    AND (rack_row IS NULL OR rack_row >= 1)
    AND (state = 'cellar' OR (rack_id IS NULL AND box_id IS NULL))
);

-- The place an opened Bottle came from, so Put back can return it there.
ALTER TABLE bottle ADD COLUMN prev_rack_id INTEGER REFERENCES rack (id) ON DELETE SET NULL;
ALTER TABLE bottle ADD COLUMN prev_rack_row INTEGER;
ALTER TABLE bottle ADD COLUMN prev_box_id INTEGER REFERENCES box (id) ON DELETE SET NULL;

CREATE INDEX bottle_rack ON bottle (rack_id, rack_row);
CREATE INDEX bottle_box_id ON bottle (box_id);

-- The Row must exist in its Rack (a CHECK cannot look at another table).
CREATE TRIGGER bottle_row_in_rack_insert BEFORE INSERT ON bottle
WHEN NEW.rack_id IS NOT NULL
     AND NEW.rack_row > (SELECT rows FROM rack WHERE id = NEW.rack_id)
BEGIN
    SELECT RAISE(ABORT, 'row outside the rack');
END;

CREATE TRIGGER bottle_row_in_rack_update BEFORE UPDATE OF rack_id, rack_row ON bottle
WHEN NEW.rack_id IS NOT NULL
     AND NEW.rack_row > (SELECT rows FROM rack WHERE id = NEW.rack_id)
BEGIN
    SELECT RAISE(ABORT, 'row outside the rack');
END;
