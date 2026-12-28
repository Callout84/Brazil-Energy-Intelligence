PRAGMA foreign_keys = ON;
CREATE TABLE dim_subsystem (
 subsystem_id TEXT PRIMARY KEY CHECK (subsystem_id IN ('N','NE','SE','S','SIN')),
 subsystem TEXT NOT NULL,
 is_rollup INTEGER NOT NULL CHECK (is_rollup IN (0,1))
);
CREATE TABLE dim_date (
 date TEXT PRIMARY KEY,
 month TEXT NOT NULL,
 year INTEGER NOT NULL,
 weekday INTEGER NOT NULL CHECK (weekday BETWEEN 0 AND 6),
 expected_hours INTEGER NOT NULL CHECK (expected_hours = 24)
);
CREATE TABLE dim_corridor (
 origin TEXT NOT NULL REFERENCES dim_subsystem(subsystem_id),
 destination TEXT NOT NULL REFERENCES dim_subsystem(subsystem_id),
 PRIMARY KEY (origin,destination),
 CHECK (origin <> destination)
);
-- Verified source interval average MWmed; absent rows are not invented.
CREATE TABLE fact_hourly (
 timestamp TEXT NOT NULL,
 date TEXT NOT NULL REFERENCES dim_date(date),
 hour INTEGER NOT NULL CHECK (hour BETWEEN 0 AND 23),
 subsystem_id TEXT NOT NULL REFERENCES dim_subsystem(subsystem_id),
 load_mw REAL CHECK (load_mw >= 0),
 hydro_mw REAL CHECK (hydro_mw >= 0),
 thermal_mw REAL CHECK (thermal_mw >= 0),
 wind_mw REAL CHECK (wind_mw >= 0),
 solar_mw REAL CHECK (solar_mw >= 0),
 net_interchange_mw REAL,
 source_file TEXT NOT NULL,
 PRIMARY KEY (subsystem_id,timestamp)
) WITHOUT ROWID;
CREATE INDEX ix_hourly_date_subsystem ON fact_hourly(date,subsystem_id,hour);
CREATE TABLE fact_interchange_hourly (
 timestamp TEXT NOT NULL,
 date TEXT NOT NULL REFERENCES dim_date(date),
 origin TEXT NOT NULL,
 destination TEXT NOT NULL,
 signed_flow_mw REAL,
 source_file TEXT NOT NULL,
 FOREIGN KEY (origin,destination) REFERENCES dim_corridor(origin,destination),
 PRIMARY KEY (origin,destination,timestamp)
) WITHOUT ROWID;
CREATE INDEX ix_interchange_date ON fact_interchange_hourly(date,origin,destination);
CREATE TABLE source_provenance (
 file_name TEXT PRIMARY KEY,
 url TEXT NOT NULL,
 retrieval_date TEXT NOT NULL,
 raw_sha256 TEXT NOT NULL,
 size_bytes INTEGER NOT NULL,
 licence TEXT NOT NULL,
 dataset TEXT NOT NULL
);
CREATE TABLE etl_quality (
 dataset TEXT NOT NULL,
 year INTEGER NOT NULL,
 item TEXT NOT NULL,
 value REAL NOT NULL,
 PRIMARY KEY(dataset,year,item)
);
