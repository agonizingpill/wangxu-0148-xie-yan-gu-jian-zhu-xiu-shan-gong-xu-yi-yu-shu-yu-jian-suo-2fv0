-- Opened review sheets: immutable snapshots of citable terms, evidence and the submitted doubtful term.
CREATE TABLE review_sheets (
    code TEXT PRIMARY KEY NOT NULL
        CHECK (length(code) BETWEEN 1 AND 60),
    context TEXT NOT NULL REFERENCES survey_contexts(code) CHECK (length(context) BETWEEN 1 AND 500),
    actor_role TEXT NOT NULL
        CHECK (actor_role IN ('admin','operator','viewer')),
    status TEXT NOT NULL
        CHECK (status IN ('ready', 'review_only', 'empty', 'empty_query', 'archive_context')),
    request_digest TEXT NOT NULL,
    sheet TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX review_sheets_lookup
    ON review_sheets (context, code);
CREATE TRIGGER review_sheets_no_update
BEFORE UPDATE ON review_sheets
BEGIN
    SELECT RAISE(ABORT, 'review sheets are read-only');
END;
CREATE TRIGGER review_sheets_no_delete
BEFORE DELETE ON review_sheets
BEGIN
    SELECT RAISE(ABORT, 'review sheets are read-only');
END;
