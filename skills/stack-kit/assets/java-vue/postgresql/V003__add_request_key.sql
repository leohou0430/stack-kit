-- Link an idempotency key to the single row it created.
ALTER TABLE exhibit_label ADD COLUMN request_key text;

ALTER TABLE exhibit_label
    ADD CONSTRAINT exhibit_label_request_key_unique UNIQUE (request_key),
    ADD CONSTRAINT exhibit_label_request_key_valid
        CHECK (request_key IS NULL OR request_key ~ '^[A-Za-z0-9._-]{8,100}$'),
    ADD CONSTRAINT exhibit_label_title_valid CHECK (char_length(title) BETWEEN 1 AND 100);
