CREATE TABLE scenarios (
    id TEXT PRIMARY KEY, lab_id TEXT NOT NULL REFERENCES labs(id),
    revision INTEGER NOT NULL, goal TEXT NOT NULL, snapshot TEXT NOT NULL,
    created_at TEXT NOT NULL, actor TEXT NOT NULL
);
CREATE INDEX scenarios_lab ON scenarios(lab_id,created_at);
