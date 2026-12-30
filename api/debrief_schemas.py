"""HTTP contracts for the debrief of a completed run (step 4 of D-028; T4 and FA-29).

One shape for both sources. The historical answer is served at `/replays/{id}/debrief`, the
synthetic one at `/demo/runs/{id}/debrief`. Field names are neutral (`found`, `unnecessary`,
`missed`); `wording` gives the words each source shows. Only given after completion.
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from api.evidence_source import (
    HISTORICAL_CONTEXT, HISTORICAL_RELEASE, HISTORICAL_SCORE, SYNTHETIC_CONTEXT,
    SYNTHETIC_RELEASE, SYNTHETIC_SCORE,
)
from api.schemas import ApiModel, PermittedFacts, Provenance


Action = Literal["dismiss", "investigate", "escalate"]


class DebriefTotals(ApiModel):
    """The saved review list against the outcomes released at completion."""

    payments: int
    positives: int
    reviewed: int
    found: int
    unnecessary: int
    missed: int
    decided: int
    undecided: int
    revealed: int


class DebriefDecisionCount(ApiModel):
    """For one saved action: how many of those cases were positive, and how many not."""

    action: Action
    found: int
    unnecessary: int


class DebriefBudget(ApiModel):
    """The daily list `floor(budget x that day's payments)` from the run's own saved scores."""

    budget: Literal["0.005", "0.01", "0.02", "0.05"]
    active: bool
    reviewed: int
    found: int
    unnecessary: int
    missed: int


class DebriefExample(ApiModel):
    transaction_id: int
    event_ordinal: int
    transaction_dt: int
    relative_day: int
    permitted_facts: PermittedFacts
    missing_fields: list[str]
    risk_score: float
    recommendation_id: UUID | None
    daily_rank: int | None
    decision_action: Action | None
    day_rank: int
    day_payments: int


class DebriefExamples(ApiModel):
    found: list[DebriefExample]
    unnecessary: list[DebriefExample]
    missed: list[DebriefExample]


class DebriefReconciliation(ApiModel):
    """The active budget worked out again must give the saved review list."""

    saved_queue: int
    recomputed_active_queue: int
    same_cases: bool


class DebriefWording(ApiModel):
    found: str
    unnecessary: str
    missed: str
    scorer: str
    note: str


class DebriefBase(ApiModel):
    replay_id: UUID
    declared_start_day: int
    declared_end_day: int
    completed_at: datetime
    active_budget: Literal["0.01"]
    totals: DebriefTotals
    decisions: list[DebriefDecisionCount]
    budgets: list[DebriefBudget]
    example_limit: int
    examples: DebriefExamples
    reconciliation: DebriefReconciliation
    wording: DebriefWording
    provenance: Provenance


class DebriefResponse(DebriefBase):
    """The historical replay's debrief."""

    evidence_source: Literal["historical"] = "historical"
    context: str = HISTORICAL_CONTEXT
    release_context: str = HISTORICAL_RELEASE
    risk_score_interpretation: str = HISTORICAL_SCORE


class DemoDebriefResponse(DebriefBase):
    """The synthetic demo's debrief. Invented payments and outcomes, scored by the points formula."""

    evidence_source: Literal["synthetic"] = "synthetic"
    context: str = SYNTHETIC_CONTEXT
    release_context: str = SYNTHETIC_RELEASE
    risk_score_interpretation: str = SYNTHETIC_SCORE
    outcome_basis: Literal["invented_for_demo"] = "invented_for_demo"
