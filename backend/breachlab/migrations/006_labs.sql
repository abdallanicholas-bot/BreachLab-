ALTER TABLE labs ADD COLUMN revision INTEGER NOT NULL DEFAULT 1;
ALTER TABLE labs ADD COLUMN updated_at TEXT;
UPDATE labs SET updated_at=created_at;
