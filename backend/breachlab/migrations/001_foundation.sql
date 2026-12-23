CREATE TABLE audit (
    id INTEGER PRIMARY KEY,
    created_at TEXT NOT NULL,
    action TEXT NOT NULL,
    target TEXT NOT NULL
);
