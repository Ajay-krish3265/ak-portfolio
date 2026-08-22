from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator


SCHEMA_SQL = Path("specs/sqlite-schema.sql")


class NEOStorage:
    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.db_path)
        try:
            conn.execute("PRAGMA foreign_keys = ON;")
            yield conn
            conn.commit()
        finally:
            conn.close()

    def init_db(self) -> None:
        schema = SCHEMA_SQL.read_text(encoding="utf-8")
        with self.connect() as conn:
            conn.executescript(schema)

    def add_event(self, event: dict) -> int:
        with self.connect() as conn:
            cursor = conn.execute(
                """
                INSERT INTO events (
                    ts_utc, event_type, severity, source,
                    process_name, process_id, parent_process_id,
                    service_name, host, summary, raw_payload_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    event["ts_utc"],
                    event["event_type"],
                    event["severity"],
                    event["source"],
                    event.get("process_name"),
                    event.get("process_id"),
                    event.get("parent_process_id"),
                    event.get("service_name"),
                    event.get("host", "localhost"),
                    event["summary"],
                    json.dumps(event, separators=(",", ":")),
                ),
            )
            return int(cursor.lastrowid)

    def add_snapshot(self, snapshot: dict) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO system_snapshots (
                    ts_utc, cpu_pct, ram_used_mb, ram_total_mb,
                    disk_active_pct, disk_queue_len, net_in_kbps,
                    net_out_kbps, gpu_pct, payload_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    snapshot["ts_utc"],
                    snapshot["cpu_pct"],
                    snapshot["ram_used_mb"],
                    snapshot["ram_total_mb"],
                    snapshot["disk_active_pct"],
                    snapshot["disk_queue_len"],
                    snapshot["net_in_kbps"],
                    snapshot["net_out_kbps"],
                    snapshot["gpu_pct"],
                    json.dumps(snapshot, separators=(",", ":")),
                ),
            )

    def add_anomaly(self, anomaly: dict) -> int:
        with self.connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO anomalies (
                    ts_utc, detector, metric_name, score, confidence,
                    threshold, severity, explanation, related_event_ids
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    anomaly["ts_utc"],
                    anomaly["detector"],
                    anomaly["metric_name"],
                    anomaly["score"],
                    anomaly["confidence"],
                    anomaly["threshold"],
                    anomaly["severity"],
                    anomaly["explanation"],
                    anomaly.get("related_event_ids", "[]"),
                ),
            )
            return int(cur.lastrowid)

    def add_model_run(self, model_run: dict) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO model_runs (
                    ts_utc, model_name, trigger_type, duration_ms,
                    timed_out, cancelled, success, error_message
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    model_run["ts_utc"],
                    model_run["model_name"],
                    model_run["trigger_type"],
                    model_run["duration_ms"],
                    int(model_run["timed_out"]),
                    int(model_run["cancelled"]),
                    int(model_run["success"]),
                    model_run.get("error_message"),
                ),
            )

    def recent_events(self, limit: int = 20) -> list[dict]:
        with self.connect() as conn:
            cur = conn.execute(
                "SELECT id, ts_utc, severity, summary FROM events ORDER BY id DESC LIMIT ?",
                (limit,),
            )
            return [
                {"id": r[0], "ts_utc": r[1], "severity": r[2], "summary": r[3]}
                for r in cur.fetchall()
            ]
