from __future__ import annotations

import argparse
import asyncio
import json
import math
import random
from datetime import datetime, timezone
from pathlib import Path

from neo.libs.contracts import Message
from neo.libs.storage import NEOStorage


class SensorService:
    def __init__(self, db_path: Path, brain_host: str, brain_port: int) -> None:
        self.storage = NEOStorage(db_path)
        self.brain_host = brain_host
        self.brain_port = brain_port
        self.tick = 0
        self.ema_cpu = 15.0

    async def run(self) -> None:
        self.storage.init_db()
        while True:
            await self.collect_once()
            await asyncio.sleep(1.0)

    async def collect_once(self) -> None:
        self.tick += 1
        cpu = 10 + 5 * math.sin(self.tick / 3) + random.uniform(0, 1)
        if self.tick % 12 == 0:
            cpu += 40
        self.ema_cpu = 0.85 * self.ema_cpu + 0.15 * cpu

        snapshot = {
            "ts_utc": datetime.now(timezone.utc).isoformat(),
            "cpu_pct": round(cpu, 2),
            "ram_used_mb": round(1800 + random.uniform(0, 80), 2),
            "ram_total_mb": 8192,
            "disk_active_pct": round(random.uniform(1, 8), 2),
            "disk_queue_len": round(random.uniform(0, 1), 3),
            "net_in_kbps": round(random.uniform(20, 300), 2),
            "net_out_kbps": round(random.uniform(15, 280), 2),
            "gpu_pct": 0.0,
        }
        self.storage.add_snapshot(snapshot)

        if self.tick % 5 == 0:
            self.storage.add_event({
                "ts_utc": snapshot["ts_utc"],
                "event_type": "health_update",
                "severity": "INFO",
                "source": "sensor_service",
                "summary": f"Periodic health sample: cpu={cpu:.1f}%",
            })

        deviation = cpu - self.ema_cpu
        if deviation > 18:
            event = {
                "ts_utc": snapshot["ts_utc"],
                "event_type": "system_error",
                "severity": "ERROR",
                "source": "sensor_service",
                "summary": f"CPU spike: current={cpu:.1f}% baseline={self.ema_cpu:.1f}%",
            }
            event_id = self.storage.add_event(event)
            anomaly = {
                "ts_utc": snapshot["ts_utc"],
                "detector": "ema-zscore-lite",
                "metric_name": "cpu_pct",
                "score": round(deviation, 3),
                "confidence": 0.81,
                "threshold": 18.0,
                "severity": "high",
                "explanation": "CPU deviated from moving baseline for current interval",
                "related_event_ids": f"[{event_id}]",
            }
            self.storage.add_anomaly(anomaly)
            await self.notify_brain(
                Message.create(
                    source="sensor_service",
                    message_type="anomaly_detected",
                    priority="high",
                    timeout_ms=2000,
                    payload={"event_id": event_id, "score": anomaly["score"]},
                )
            )

    async def notify_brain(self, msg: Message) -> None:
        msg.validate()
        try:
            reader, writer = await asyncio.wait_for(
                asyncio.open_connection(self.brain_host, self.brain_port), timeout=1.0
            )
            writer.write((json.dumps(msg.to_dict()) + "\n").encode("utf-8"))
            await writer.drain()
            _ = await asyncio.wait_for(reader.readline(), timeout=2.0)
            writer.close()
            await writer.wait_closed()
        except TimeoutError:
            return
        except OSError:
            return


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--db", default="neo/data/neo.db")
    parser.add_argument("--brain-host", default="127.0.0.1")
    parser.add_argument("--brain-port", type=int, default=8765)
    args = parser.parse_args()
    asyncio.run(SensorService(Path(args.db), args.brain_host, args.brain_port).run())


if __name__ == "__main__":
    main()
