ALTER TABLE events ADD COLUMN fields TEXT NOT NULL DEFAULT '{}';
CREATE INDEX process_lookup ON events(evidence_id,host,pid);
CREATE INDEX indicator_sources ON sightings(indicator,evidence,event);
