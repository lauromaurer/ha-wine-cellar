-- Profile (see GLOSSARY.md), written once by the AI after saving.
ALTER TABLE wine ADD COLUMN profile TEXT;         -- JSON, NULL = none yet
ALTER TABLE wine ADD COLUMN profile_status TEXT;  -- pending | ok | failed | limit | unavailable
-- Drinking window, separate columns so the cellar can be filtered by "ready now".
ALTER TABLE wine ADD COLUMN drink_from INTEGER;
ALTER TABLE wine ADD COLUMN drink_until INTEGER;
