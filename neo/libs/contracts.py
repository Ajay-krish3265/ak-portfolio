from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any
import uuid


ALLOWED_SOURCES = {"sensor_service", "brain", "tray", "watchdog"}
ALLOWED_TYPES = {
    "heartbeat",
    "event_batch_available",
    "anomaly_detected",
    "incident_request",
    "analysis_result",
    "user_query",
    "voice_command",
    "control_command",
    "error",
}
ALLOWED_PRIORITIES = {"low", "normal", "high", "critical"}


@dataclass(slots=True)
class Message:
    schema_version: str
    message_id: str
    timestamp_utc: str
    source: str
    message_type: str
    priority: str
    payload: dict[str, Any]
    correlation_id: str | None = None
    timeout_ms: int | None = None

    @staticmethod
    def now_iso() -> str:
        return datetime.now(timezone.utc).isoformat()

    @classmethod
    def create(
        cls,
        *,
        source: str,
        message_type: str,
        priority: str = "normal",
        payload: dict[str, Any] | None = None,
        correlation_id: str | None = None,
        timeout_ms: int | None = None,
    ) -> "Message":
        return cls(
            schema_version="v1.0",
            message_id=str(uuid.uuid4()),
            timestamp_utc=cls.now_iso(),
            source=source,
            message_type=message_type,
            priority=priority,
            payload=payload or {},
            correlation_id=correlation_id,
            timeout_ms=timeout_ms,
        )

    def validate(self) -> None:
        if self.source not in ALLOWED_SOURCES:
            raise ValueError(f"invalid source: {self.source}")
        if self.message_type not in ALLOWED_TYPES:
            raise ValueError(f"invalid message_type: {self.message_type}")
        if self.priority not in ALLOWED_PRIORITIES:
            raise ValueError(f"invalid priority: {self.priority}")
        if self.timeout_ms is not None and not (100 <= self.timeout_ms <= 120_000):
            raise ValueError("timeout_ms out of allowed range")

    def to_dict(self) -> dict[str, Any]:
        out = {
            "schema_version": self.schema_version,
            "message_id": self.message_id,
            "timestamp_utc": self.timestamp_utc,
            "source": self.source,
            "message_type": self.message_type,
            "priority": self.priority,
            "payload": self.payload,
        }
        if self.correlation_id:
            out["correlation_id"] = self.correlation_id
        if self.timeout_ms is not None:
            out["timeout_ms"] = self.timeout_ms
        return out

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Message":
        msg = cls(
            schema_version=data["schema_version"],
            message_id=data["message_id"],
            timestamp_utc=data["timestamp_utc"],
            source=data["source"],
            message_type=data["message_type"],
            priority=data["priority"],
            payload=data["payload"],
            correlation_id=data.get("correlation_id"),
            timeout_ms=data.get("timeout_ms"),
        )
        msg.validate()
        return msg
