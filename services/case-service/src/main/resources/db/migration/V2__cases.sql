-- The monthly list from Databricks. Another program fills it. See recall-radar.warnings-table.
-- Lakebase turns a list of texts into jsonb when it copies a table, so it is jsonb here too.
CREATE TABLE warnings (
    make text, model text, model_year int, component_group text, month date,
    place int, score double precision, reasons jsonb,
    last_3_months int, last_12_months int, crashes int, fires int, injured int
);

-- One case for each part of a vehicle, no matter how many months it stays on the list.
CREATE TABLE cases (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    make text NOT NULL, model text NOT NULL, model_year int NOT NULL, part text NOT NULL,
    month date NOT NULL, place int NOT NULL, score double precision NOT NULL, reasons text[] NOT NULL,
    last_3_months int NOT NULL, last_12_months int NOT NULL,
    crashes int NOT NULL, fires int NOT NULL, injured int NOT NULL,
    status text NOT NULL DEFAULT 'NEW'
        CHECK (status IN ('NEW', 'DRAFTED', 'SENT_BACK', 'OPENED', 'CLOSED')),
    -- The number of the newest draft.
    draft int NOT NULL DEFAULT 0,
    UNIQUE (make, model, model_year, part)
);

CREATE TABLE drafts (
    case_id bigint NOT NULL REFERENCES cases,
    number int NOT NULL,
    content jsonb NOT NULL,
    -- The meaning of the failure as numbers, to find cases with a similar failure.
    embedding vector(384) NOT NULL,
    PRIMARY KEY (case_id, number)
);

-- The audit trail: who did what, when, about which draft, and why.
CREATE TABLE events (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    case_id bigint NOT NULL REFERENCES cases,
    at timestamptz NOT NULL DEFAULT now(),
    actor text NOT NULL,
    action text NOT NULL,
    draft int NOT NULL,
    note text
);
CREATE INDEX ON events (case_id);

-- Rules in the program can have mistakes. This one holds for every program.
CREATE FUNCTION refuse() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION '% can only grow', TG_TABLE_NAME;
END $$;
CREATE TRIGGER only_grows BEFORE UPDATE OR DELETE OR TRUNCATE ON events
    FOR EACH STATEMENT EXECUTE FUNCTION refuse();
CREATE TRIGGER only_grows BEFORE UPDATE OR DELETE OR TRUNCATE ON drafts
    FOR EACH STATEMENT EXECUTE FUNCTION refuse();
