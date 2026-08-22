PRAGMA journal_mode = WAL;

CREATE TABLE IF NOT EXISTS events (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  ts_utc TEXT NOT NULL,
  event_type TEXT NOT NULL,
  severity TEXT NOT NULL,
  source TEXT NOT NULL,
  process_name TEXT,
  process_id INTEGER,
  parent_process_id INTEGER,
  service_name TEXT,
  host TEXT,
  summary TEXT NOT NULL,
  raw_payload_json TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_events_ts ON events(ts_utc);
CREATE INDEX IF NOT EXISTS idx_events_type ON events(event_type);
CREATE INDEX IF NOT EXISTS idx_events_sev ON events(severity);

CREATE TABLE IF NOT EXISTS system_snapshots (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  ts_utc TEXT NOT NULL,
  cpu_pct REAL,
  ram_used_mb REAL,
  ram_total_mb REAL,
  disk_active_pct REAL,
  disk_queue_len REAL,
  net_in_kbps REAL,
  net_out_kbps REAL,
  gpu_pct REAL,
  payload_json TEXT
);

CREATE TABLE IF NOT EXISTS anomalies (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  ts_utc TEXT NOT NULL,
  detector TEXT NOT NULL,
  metric_name TEXT NOT NULL,
  score REAL NOT NULL,
  confidence REAL NOT NULL,
  threshold REAL NOT NULL,
  severity TEXT NOT NULL,
  explanation TEXT,
  related_event_ids TEXT
);

CREATE TABLE IF NOT EXISTS incidents (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  opened_ts_utc TEXT NOT NULL,
  closed_ts_utc TEXT,
  title TEXT NOT NULL,
  status TEXT NOT NULL,
  risk_level TEXT,
  summary TEXT,
  recommended_actions_json TEXT,
  related_event_ids_json TEXT
);

CREATE TABLE IF NOT EXISTS conversations (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  ts_utc TEXT NOT NULL,
  role TEXT NOT NULL,
  mode TEXT NOT NULL,
  content TEXT NOT NULL,
  related_incident_id INTEGER,
  FOREIGN KEY(related_incident_id) REFERENCES incidents(id)
);

CREATE TABLE IF NOT EXISTS startup_entries (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  ts_utc TEXT NOT NULL,
  entry_name TEXT NOT NULL,
  location TEXT NOT NULL,
  command TEXT,
  signer TEXT,
  change_type TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS security_state (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  ts_utc TEXT NOT NULL,
  control_name TEXT NOT NULL,
  state TEXT NOT NULL,
  details_json TEXT
);

CREATE TABLE IF NOT EXISTS model_runs (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  ts_utc TEXT NOT NULL,
  model_name TEXT NOT NULL,
  trigger_type TEXT NOT NULL,
  duration_ms INTEGER,
  timed_out INTEGER NOT NULL DEFAULT 0,
  cancelled INTEGER NOT NULL DEFAULT 0,
  success INTEGER NOT NULL DEFAULT 0,
  error_message TEXT
);
