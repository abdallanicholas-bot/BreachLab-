CREATE TABLE guide_preferences (
    name TEXT PRIMARY KEY COLLATE NOCASE,
    state TEXT NOT NULL CHECK(state IN ('active', 'skipped', 'finished'))
);
