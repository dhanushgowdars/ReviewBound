"""HTTP contracts for the synthetic demo. docs/DEMO_API.md explains them."""

from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import Field, StrictBool, field_validator

from api.evidence_source import SYNTHETIC_CONTEXT, SYNTHETIC_RELEASE, SYNTHETIC_SCORE
from api.schemas import (
    ApiModel, DecisionResponse, MissedCaseReconciliation, PermittedFacts, Provenance,
    RevealReceipt,
)


MAX_REASON = 2000


class DemoModel(ApiModel):
    evidence_source: Literal["synthetic"] = "synthetic"


class DemoCaseProgress(ApiModel):
    recommendation_id: UUID
    daily_rank: int
    decision: DecisionResponse | None
    reveal: RevealReceipt | None


class DemoCompletion(ApiModel):
    completed_at: datetime
    audit_event_id: int
    audit_recorded_at: datetime


class DemoRun(DemoModel):
    context: str = SYNTHETIC_CONTEXT
    replay_id: UUID
    run_number: int
    state: Literal["preparing", "in_review", "ready_to_complete", "completed"]
    active_budget: Literal["0.01"] = "0.01"
    payments: int
    released_cases: int
    decisions_recorded: int
    outcomes_revealed: int
    cases: list[DemoCaseProgress]
    completion: DemoCompletion | None


class DemoEarlierRun(ApiModel):
    replay_id: UUID
    run_number: int
    created_at: datetime


class DemoSession(DemoModel):
    context: str = SYNTHETIC_CONTEXT
    status: Literal["not_started", "active", "expired"]
    expires_at: datetime | None = None
    can_start_again: bool = False
    current_run: DemoRun | None = None
    earlier_runs: list[DemoEarlierRun] = []


class EmptyRequest(ApiModel):
    pass


class StartAgainRequest(ApiModel):
    after_replay_id: UUID
    confirm_new_run: StrictBool


class DemoDecisionRequest(ApiModel):
    action: Literal["dismiss", "investigate", "escalate"]
    reason: str = Field(max_length=MAX_REASON)

    @field_validator("reason")
    @classmethod
    def normalize_reason(cls, value: str) -> str:
        normalized = " ".join(value.split())
        if not normalized:
            raise ValueError("reason must be nonblank")
        return normalized


class DemoOutcome(RevealReceipt):
    """The invented answer. It is deliberately not called historical_outcome."""

    evidence_source: Literal["synthetic"] = "synthetic"
    outcome_basis: Literal["invented_for_demo"] = "invented_for_demo"
    synthetic_outcome: Literal[0, 1]


class DemoMissedCase(ApiModel):
    replay_id: UUID
    transaction_id: int
    event_ordinal: int
    transaction_dt: int
    relative_day: int
    permitted_facts: PermittedFacts
    missing_fields: list[str]
    risk_score: float
    risk_score_interpretation: str = SYNTHETIC_SCORE
    outcome_basis: Literal["invented_for_demo"] = "invented_for_demo"
    synthetic_outcome: Literal[1]
    provenance: Provenance


class DemoMissedCasePage(DemoModel):
    context: str = SYNTHETIC_CONTEXT
    release_context: str = SYNTHETIC_RELEASE
    replay_id: UUID
    total: int
    limit: int
    offset: int
    declared_start_day: int
    declared_end_day: int
    completed_at: datetime
    reconciliation: MissedCaseReconciliation
    items: list[DemoMissedCase]


class DemoProblem(ApiModel):
    """Every refused demo request, apart from 422 for a badly formed one."""

    detail: str
    code: str
