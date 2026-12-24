CREATE TABLE case_indicators (
    case_id TEXT NOT NULL REFERENCES investigations(id), indicator INTEGER NOT NULL REFERENCES indicators(id),
    context TEXT NOT NULL, actor TEXT NOT NULL, stamp TEXT NOT NULL, PRIMARY KEY(case_id,indicator)
);
CREATE VIEW indicator_cases AS
    SELECT DISTINCT c.case_id,s.indicator FROM sightings s JOIN case_evidence c ON s.evidence=c.evidence_id
    UNION SELECT case_id,indicator FROM case_indicators;
CREATE TABLE procedures (
    case_id TEXT NOT NULL REFERENCES investigations(id), name TEXT NOT NULL, revision INTEGER NOT NULL,
    steps TEXT NOT NULL, findings TEXT NOT NULL, actor TEXT NOT NULL, stamp TEXT NOT NULL,
    PRIMARY KEY(case_id,name)
);
