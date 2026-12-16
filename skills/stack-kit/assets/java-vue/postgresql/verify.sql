\set ON_ERROR_STOP on

BEGIN;
CREATE SCHEMA fixture_empty;
SET LOCAL search_path TO fixture_empty;
\ir V001__create_exhibit_label.sql
\ir V002__add_visibility.sql
\ir V003__add_request_key.sql

INSERT INTO exhibit_label (title) VALUES ('蓝色立方体');

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM exhibit_label WHERE title = '蓝色立方体' AND visibility = 'draft') THEN
        RAISE EXCEPTION 'Fresh install did not apply the visibility default';
    END IF;
    BEGIN
        INSERT INTO exhibit_label (title, visibility) VALUES ('无效展品', 'invalid');
        RAISE EXCEPTION 'Invalid visibility was accepted';
    EXCEPTION WHEN check_violation THEN
        NULL;
    END;
    BEGIN
        INSERT INTO exhibit_label (title, request_key) VALUES ('重复一', 'request-key-1');
        INSERT INTO exhibit_label (title, request_key) VALUES ('重复二', 'request-key-1');
        RAISE EXCEPTION 'Duplicate request key was accepted';
    EXCEPTION WHEN unique_violation THEN
        NULL;
    END;
END
$$;
ROLLBACK;

BEGIN;
CREATE SCHEMA fixture_upgrade;
SET LOCAL search_path TO fixture_upgrade;
\ir V001__create_exhibit_label.sql

INSERT INTO exhibit_label (title, published) VALUES ('蓝色立方体', true), ('纸月亮', false);

\ir V002__add_visibility.sql
\ir V003__add_request_key.sql

DO $$
BEGIN
    IF (SELECT array_agg(visibility ORDER BY id) FROM exhibit_label)
            IS DISTINCT FROM ARRAY['public', 'draft'] THEN
        RAISE EXCEPTION 'Existing exhibit visibility did not survive migration';
    END IF;
END
$$;
ROLLBACK;
