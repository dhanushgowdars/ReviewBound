from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class ReplayKind(StrEnum):
    SMOKE = "smoke"
    FULL = "full"
    SYNTHETIC_DEMO = "synthetic_demo"


class ReplayState(StrEnum):
    PREPARING = "preparing"
    ACTIVE = "active"
    COMPLETED = "completed"


class DecisionAction(StrEnum):
    DISMISS = "dismiss"
    INVESTIGATE = "investigate"
    ESCALATE = "escalate"


class TestModeProcessingState(StrEnum):
    RECEIVED = "received"
    PROCESSING = "processing"
    APPLIED = "applied"
    EVALUATED_NO_CHANGE = "evaluated_no_change"
    UNRESOLVED_RETRYABLE = "unresolved_retryable"
    UNRESOLVED_TERMINAL = "unresolved_terminal"


@dataclass(frozen=True)
class MigrationResult:
    version: str
    name: str
    checksum: str
    status: str
