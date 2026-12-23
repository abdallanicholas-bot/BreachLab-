ALTER TABLE evidence ADD COLUMN origin TEXT NOT NULL DEFAULT '';
CREATE TABLE custody (
    id INTEGER PRIMARY KEY,
    evidence_id TEXT NOT NULL REFERENCES evidence(id),
    stamp TEXT NOT NULL,
    actor TEXT NOT NULL DEFAULT 'Local analyst',
    action TEXT NOT NULL,
    detail TEXT NOT NULL
);
CREATE INDEX custody_source ON custody(evidence_id, id);
INSERT INTO custody(evidence_id, stamp, action, detail)
SELECT id, created_at, 'Prior import', source FROM evidence;
INSERT INTO custody(evidence_id, stamp, action, detail)
SELECT evidence_id, linked_at, 'Prior case link', case_id FROM case_evidence;
CREATE TRIGGER register_import AFTER INSERT ON evidence BEGIN
    INSERT INTO custody(evidence_id, stamp, action, detail)
    VALUES (new.id, new.created_at, 'Imported', new.source);
END;
CREATE TRIGGER register_link AFTER INSERT ON case_evidence BEGIN
    INSERT INTO custody(evidence_id, stamp, action, detail)
    VALUES (new.evidence_id, new.linked_at, 'Linked to case', new.case_id);
END;
CREATE TRIGGER register_analysis AFTER INSERT ON analyses BEGIN
    INSERT INTO custody(evidence_id, stamp, action, detail)
    VALUES (new.evidence_id, new.created_at, 'Analyzed', new.version);
END;
CREATE TRIGGER keep_custody BEFORE UPDATE ON custody BEGIN
    SELECT RAISE(ABORT, 'Append-only history');
END;
CREATE TRIGGER retain_custody BEFORE DELETE ON custody BEGIN
    SELECT RAISE(ABORT, 'Append-only history');
END;
