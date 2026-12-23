CREATE TABLE preferences (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    time_zone TEXT NOT NULL CHECK (time_zone IN ('Local', 'UTC')),
    density TEXT NOT NULL CHECK (density IN ('Comfortable', 'Compact')),
    show_activity INTEGER NOT NULL CHECK (show_activity IN (0, 1))
);
INSERT INTO preferences VALUES (1, 'Local', 'Comfortable', 1);

CREATE TABLE investigations (
    id TEXT PRIMARY KEY NOT NULL,
    name TEXT NOT NULL,
    classification TEXT NOT NULL,
    description TEXT NOT NULL,
    notes TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('Open', 'In review', 'Closed')),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    revision INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE labs (
    id TEXT PRIMARY KEY NOT NULL,
    name TEXT NOT NULL,
    topology TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE evidence (
    id TEXT PRIMARY KEY NOT NULL,
    name TEXT NOT NULL,
    source TEXT NOT NULL,
    lab_id TEXT REFERENCES labs(id),
    raw BLOB NOT NULL,
    size INTEGER NOT NULL CHECK (size = length(raw)),
    sha256 TEXT NOT NULL CHECK (length(sha256) = 64),
    created_at TEXT NOT NULL
);
CREATE TABLE case_evidence (
    case_id TEXT NOT NULL REFERENCES investigations(id),
    evidence_id TEXT NOT NULL REFERENCES evidence(id),
    linked_at TEXT NOT NULL,
    PRIMARY KEY (case_id, evidence_id)
);
CREATE INDEX evidence_cases ON case_evidence(evidence_id);

CREATE TABLE analyses (
    id TEXT PRIMARY KEY NOT NULL,
    evidence_id TEXT NOT NULL REFERENCES evidence(id),
    kind TEXT NOT NULL,
    version TEXT NOT NULL,
    title TEXT NOT NULL,
    assessment TEXT NOT NULL,
    result TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE INDEX analysis_evidence ON analyses(evidence_id);
