CREATE TABLE exhibit_label (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    title text NOT NULL,
    published boolean NOT NULL DEFAULT false
);
