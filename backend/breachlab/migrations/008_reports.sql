CREATE TABLE run_links (
    run_id TEXT NOT NULL REFERENCES runs(id), case_id TEXT NOT NULL REFERENCES investigations(id),
    evidence_id TEXT NOT NULL REFERENCES evidence(id), mail_id TEXT REFERENCES analyses(id),
    PRIMARY KEY(run_id,case_id)
);
CREATE TABLE reports (
    case_id TEXT PRIMARY KEY REFERENCES investigations(id),
    revision INTEGER NOT NULL, sections TEXT NOT NULL, updated_at TEXT NOT NULL
);
