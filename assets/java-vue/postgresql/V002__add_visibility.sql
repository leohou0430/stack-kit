-- Small-table example. For a large table, separate and measure the backfill.
ALTER TABLE exhibit_label ADD COLUMN visibility text;

UPDATE exhibit_label
SET visibility = CASE WHEN published THEN 'public' ELSE 'draft' END
WHERE visibility IS NULL;

ALTER TABLE exhibit_label
    ALTER COLUMN visibility SET DEFAULT 'draft',
    ALTER COLUMN visibility SET NOT NULL,
    ADD CONSTRAINT exhibit_label_visibility_valid CHECK (visibility IN ('draft', 'public'));
