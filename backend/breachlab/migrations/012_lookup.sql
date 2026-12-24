CREATE TABLE lookups (
    id INTEGER PRIMARY KEY, provider TEXT NOT NULL, kind TEXT NOT NULL,
    value TEXT NOT NULL, fetched TEXT NOT NULL, result TEXT NOT NULL, actor TEXT NOT NULL
);
CREATE INDEX lookup_history ON lookups(kind,value,provider,fetched);
CREATE TABLE provider_usage(provider TEXT NOT NULL, requested REAL NOT NULL);
