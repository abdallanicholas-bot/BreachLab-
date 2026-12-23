CREATE INDEX events_by_source_time ON events(evidence_id, stamp, id);
CREATE INDEX events_by_source_category ON events(evidence_id, category);
CREATE INDEX custody_verifications ON custody(evidence_id, id DESC)
    WHERE action IN ('Verified','Mismatch');
