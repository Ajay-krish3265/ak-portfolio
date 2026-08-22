from __future__ import annotations

import argparse
import sqlite3
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser(description="NEO tray control stub")
    parser.add_argument("--db", default="neo/data/neo.db")
    parser.add_argument("--view", action="store_true", help="show latest event + anomaly count")
    args = parser.parse_args()

    db = Path(args.db)
    if not db.exists():
        print("NEO database not found. Start watchdog first.")
        return

    conn = sqlite3.connect(db)
    cur = conn.cursor()
    if args.view:
        row = cur.execute("SELECT id, ts_utc, summary FROM events ORDER BY id DESC LIMIT 1").fetchone()
        ac = cur.execute("SELECT COUNT(*) FROM anomalies").fetchone()[0]
        print("latest_event=", row)
        print("anomaly_count=", ac)
    conn.close()


if __name__ == "__main__":
    main()
