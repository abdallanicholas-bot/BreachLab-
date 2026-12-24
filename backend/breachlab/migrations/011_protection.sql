ALTER TABLE evidence ADD COLUMN phase TEXT NOT NULL DEFAULT 'Active'
    CHECK(phase IN ('Active','Archived','Removed'));
ALTER TABLE evidence ADD COLUMN original_size INTEGER;
CREATE TABLE vault(id TEXT PRIMARY KEY, identity BLOB NOT NULL);
