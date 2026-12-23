CREATE TABLE runs (
    id TEXT PRIMARY KEY, lab_id TEXT NOT NULL REFERENCES labs(id),
    revision INTEGER NOT NULL, scenario TEXT NOT NULL, started_at TEXT NOT NULL,
    completed INTEGER NOT NULL, snapshot TEXT NOT NULL, result TEXT NOT NULL
);
CREATE INDEX run_time ON runs(lab_id,started_at);
