CREATE TABLE accounts (
    name TEXT PRIMARY KEY COLLATE NOCASE,
    role TEXT NOT NULL CHECK(role IN ('analyst','reviewer')),
    digest TEXT UNIQUE NOT NULL, created_at TEXT NOT NULL
);
ALTER TABLE audit ADD COLUMN actor TEXT NOT NULL DEFAULT 'Local analyst';
DROP TRIGGER register_import;
DROP TRIGGER register_link;
DROP TRIGGER register_analysis;
CREATE TRIGGER register_import AFTER INSERT ON evidence BEGIN
    INSERT INTO custody(evidence_id, stamp, action, detail, actor)
    VALUES (new.id, new.created_at, 'Imported', new.source, current_actor());
END;
CREATE TRIGGER register_link AFTER INSERT ON case_evidence BEGIN
    INSERT INTO custody(evidence_id, stamp, action, detail, actor)
    VALUES (new.evidence_id, new.linked_at, 'Linked to case', new.case_id, current_actor());
END;
CREATE TRIGGER register_analysis AFTER INSERT ON analyses BEGIN
    INSERT INTO custody(evidence_id, stamp, action, detail, actor)
    VALUES (new.evidence_id, new.created_at, 'Analyzed', new.version, current_actor());
END;
