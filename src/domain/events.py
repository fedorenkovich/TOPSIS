"""Доменные события сервиса."""

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any


@dataclass(frozen=True)
class DomainEvent:
    name: str
    payload: dict[str, Any]
    occurred_at: str

    @classmethod
    def create(cls, name: str, payload: dict[str, Any]) -> "DomainEvent":
        return cls(
            name=name,
            payload=payload,
            occurred_at=datetime.now(timezone.utc).isoformat(),
        )
