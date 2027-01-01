-- One warning can cover several model years. The other columns are facts for a person. They do not
-- change the order of the list, and none of our programs decides anything with them.
ALTER TABLE warnings
    ADD model_years jsonb,
    ADD built int, ADD built_until date, ADD usual double precision,
    ADD investigation text, ADD investigation_opened date, ADD investigation_subject text;

-- All of that in one column, because this service only passes it on to the page.
ALTER TABLE cases ADD context jsonb NOT NULL DEFAULT '{}';
