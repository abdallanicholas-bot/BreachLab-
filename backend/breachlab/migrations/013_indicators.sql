CREATE TABLE indicators (
    id INTEGER PRIMARY KEY, kind TEXT NOT NULL, value TEXT NOT NULL, severity TEXT NOT NULL DEFAULT 'Informational',
    label TEXT NOT NULL DEFAULT '', revision INTEGER NOT NULL DEFAULT 0, UNIQUE(kind,value)
);
CREATE TABLE sightings (
    id INTEGER PRIMARY KEY, indicator INTEGER NOT NULL REFERENCES indicators,
    evidence TEXT REFERENCES evidence(id), event INTEGER REFERENCES events(id),
    observed TEXT NOT NULL, source TEXT NOT NULL, detail TEXT NOT NULL, actor TEXT NOT NULL
);
CREATE INDEX seen_indicator ON sightings(indicator,observed);
CREATE INDEX seen_evidence ON sightings(evidence,indicator);
CREATE INDEX seen_event ON sightings(event);
CREATE TABLE indicator_notes (
    indicator INTEGER NOT NULL REFERENCES indicators, stamp TEXT NOT NULL, actor TEXT NOT NULL,
    label TEXT NOT NULL, severity TEXT NOT NULL, note TEXT NOT NULL
);
CREATE TABLE indicator_links (
    subject INTEGER NOT NULL REFERENCES indicators, related INTEGER NOT NULL REFERENCES indicators,
    source TEXT NOT NULL, PRIMARY KEY(subject,related,source)
);
CREATE TABLE indicator_indexed(evidence TEXT PRIMARY KEY REFERENCES evidence(id));
CREATE TRIGGER immutable_seen BEFORE UPDATE ON sightings BEGIN SELECT RAISE(ABORT, 'Historical observation'); END;
CREATE TRIGGER keep_seen BEFORE DELETE ON sightings BEGIN SELECT RAISE(ABORT, 'Historical observation'); END;
