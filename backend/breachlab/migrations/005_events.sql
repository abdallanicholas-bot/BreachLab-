CREATE TABLE events (
    id INTEGER PRIMARY KEY,
    evidence_id TEXT NOT NULL REFERENCES evidence(id),
    ordinal INTEGER NOT NULL,
    stamp TEXT, original TEXT NOT NULL,
    category TEXT NOT NULL, description TEXT NOT NULL,
    host TEXT NOT NULL, actor TEXT NOT NULL, indicator TEXT NOT NULL,
    pid TEXT NOT NULL, parent TEXT NOT NULL, assumption TEXT NOT NULL,
    UNIQUE(evidence_id, ordinal)
);
CREATE INDEX event_time ON events(stamp);
CREATE INDEX event_category ON events(category, stamp);
CREATE INDEX event_actor ON events(actor, stamp);
CREATE INDEX event_indicator ON events(indicator, stamp);
