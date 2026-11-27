from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class ReplayKind(StrEnum):
    SMOKE = "smoke"
    FULL = "full"


class ReplayState(StrEnum):
    PREPARING = "preparing"
    ACTIVE = "active"
    COMPLETED = "completed"


class DecisionAction(StrEnum):
    DISMISS = "dismiss"
    INVESTIGATE = "investigate"
    ESCALATE = "escalate"


@dataclass(frozen=True)
class MigrationResult:
    version: str
    name: str
    checksum: str
    status: str
