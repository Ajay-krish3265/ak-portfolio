from __future__ import annotations

import argparse
import asyncio
import json
import time
from datetime import datetime, timezone
from pathlib import Path

from neo.libs.contracts import Message
from neo.libs.storage import NEOStorage


class BrainServer:
    def __init__(self, db_path: Path, host: str, port: int, mode: str) -> None:
        self.storage = NEOStorage(db_path)
        self.host = host
        self.port = port
        self.mode = mode

    async def handle(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        while not reader.at_eof():
            raw = await reader.readline()
            if not raw:
                break
            try:
                msg = Message.from_dict(json.loads(raw.decode("utf-8")))
                if msg.message_type in {"anomaly_detected", "user_query", "event_batch_available"}:
                    response = await self.run_analysis(msg)
                    writer.write((json.dumps(response.to_dict()) + "\n").encode("utf-8"))
                    await writer.drain()
            except Exception as exc:
                err = Message.create(
                    source="brain",
                    message_type="error",
                    priority="high",
                    payload={"error": str(exc)},
                )
                writer.write((json.dumps(err.to_dict()) + "\n").encode("utf-8"))
                await writer.drain()
        writer.close()
        await writer.wait_closed()

    async def run_analysis(self, trigger: Message) -> Message:
        start = time.perf_counter()
        timed_out = False
        success = False
        error_message = None
        summary = ""
        try:
            summary = await asyncio.wait_for(self._deterministic_analysis(trigger), timeout=2.0)
            success = True
        except asyncio.TimeoutError:
            timed_out = True
            summary = "Analysis timed out. NEO stayed in safe mode and did not execute actions."
        except Exception as exc:
            error_message = str(exc)
            summary = "Analysis failed safely; data capture continues."

        duration_ms = int((time.perf_counter() - start) * 1000)
        self.storage.add_model_run(
            {
                "ts_utc": datetime.now(timezone.utc).isoformat(),
                "model_name": "local-offline-stub",
                "trigger_type": trigger.message_type,
                "duration_ms": duration_ms,
                "timed_out": timed_out,
                "cancelled": False,
                "success": success,
                "error_message": error_message,
            }
        )
        tone = self._render_tone(summary)
        return Message.create(
            source="brain",
            message_type="analysis_result",
            priority="normal",
            correlation_id=trigger.message_id,
            payload={"mode": self.mode, "summary": tone, "recent": self.storage.recent_events(5)},
        )

    async def _deterministic_analysis(self, trigger: Message) -> str:
        await asyncio.sleep(0.15)
        if trigger.message_type == "anomaly_detected":
            return "Detected sustained deviation from baseline. Recommended: inspect responsible process and recent service errors."
        if trigger.message_type == "user_query":
            return "I reviewed recent events and anomalies. No autonomous changes were made; suggestions are available on request."
        return "New event batch observed. Monitoring remains active with no direct system modifications."

    def _render_tone(self, summary: str) -> str:
        if self.mode == "technical":
            return f"[Technical] {summary}"
        if self.mode == "companion":
            return f"[Companion] {summary}"
        if self.mode == "silent":
            return "[Silent] Logged analysis only."
        return f"[Guardian] {summary}"

    async def run(self) -> None:
        self.storage.init_db()
        server = await asyncio.start_server(self.handle, self.host, self.port)
        async with server:
            await server.serve_forever()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--db", default="neo/data/neo.db")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--mode", default="guardian", choices=["guardian", "technical", "silent", "companion"])
    args = parser.parse_args()
    asyncio.run(BrainServer(Path(args.db), args.host, args.port, args.mode).run())


if __name__ == "__main__":
    main()
