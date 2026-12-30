from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class DatabaseSettings(BaseModel):
    """Validated local database configuration without implicit secrets."""

    model_config = ConfigDict(frozen=True)

    url: str = Field(min_length=1)

    @classmethod
    def from_environment(
        cls, variable: str = "REVIEWBOUND_DATABASE_URL"
    ) -> "DatabaseSettings":
        value = os.environ.get(variable)
        if not value:
            raise RuntimeError(f"{variable} must be set")
        return cls(url=value)


class PolicyLabSettings(BaseModel):
    """Server-controlled location of the immutable P4-T6 release."""

    model_config = ConfigDict(frozen=True)

    release_path: Path = Field()

    @classmethod
    def from_environment(cls) -> "PolicyLabSettings":
        value = os.environ.get("REVIEWBOUND_POLICY_LAB_RELEASE_PATH")
        if not value:
            raise RuntimeError("REVIEWBOUND_POLICY_LAB_RELEASE_PATH must be set")
        return cls(release_path=Path(value))


class DemoSettings(BaseModel):
    """The synthetic demo's own database, cookie rules and limits. See docs/DEMO_API.md."""

    model_config = ConfigDict(frozen=True)

    url: str = Field(min_length=1)
    expected_database: str = Field(default="reviewbound_demo", min_length=1)
    # Secure unless someone turns it off, and then only this computer is served.
    cookie_secure: bool = True
    allowed_origins: tuple[str, ...] = ()
    session_seconds: int = Field(default=86_400, gt=0)
    start_key_seconds: int = Field(default=600, gt=0)
    max_active_sessions: int = Field(default=200, gt=0)
    max_stored_runs: int = Field(default=1_000, gt=0)
    max_runs_per_session: int = Field(default=5, gt=0)
    max_starts_per_minute: int = Field(default=30, gt=0)
    max_parallel_starts: int = Field(default=4, gt=0, le=20)
    # TB-1: one address may not start more than this, beside the limits for everyone above.
    max_starts_per_address_per_minute: int = Field(default=6, gt=0)
    max_starts_per_address_per_hour: int = Field(default=20, gt=0)
    max_tracked_addresses: int = Field(default=10_000, gt=0, le=1_000_000)
    # TB-1: a session with no saved decision gives up its place after this.
    unused_session_seconds: int = Field(default=3_600, gt=0)
    # TB-2: how long one preparation may take, and how long a start waits for a free slot.
    preparation_seconds: int = Field(default=60, gt=0, le=600)
    preparation_slot_wait_seconds: float = Field(default=5.0, gt=0, le=60)

    @classmethod
    def from_environment(cls) -> "DemoSettings | None":
        """None means the demo is switched off. Every other screen still works."""
        prefix = "REVIEWBOUND_DEMO_"
        if not os.environ.get(f"{prefix}DATABASE_URL"):
            return None
        names = {"url": "DATABASE_URL", "expected_database": "DATABASE_NAME"}
        values: dict[str, object] = {}
        for field in cls.model_fields:
            value = os.environ.get(prefix + names.get(field, field.upper()))
            if value:
                values[field] = (
                    tuple(part.strip() for part in value.split(",") if part.strip())
                    if field == "allowed_origins" else value)
        return cls(**values)


class TestModeSettings(BaseModel):
    """Server-controlled Test Mode identity and secret configuration."""

    model_config = ConfigDict(frozen=True)

    environment: Literal["test"] = "test"
    evidence_source: Literal["local_fixture", "provider_test_mode"]
    account_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    webhook_secret: str = Field(min_length=16)
    razorpay_key_id: str | None = None
    razorpay_key_secret: str | None = None
    ingress_budget_seconds: float = Field(default=4.0, gt=0, le=4.0)
    connection_timeout_seconds: int = Field(default=2, ge=1, le=2)

    @model_validator(mode="after")
    def validate_provider_configuration(self) -> "TestModeSettings":
        if self.evidence_source == "provider_test_mode" and (
            not self.razorpay_key_id or not self.razorpay_key_secret
        ):
            raise ValueError("provider Test Mode credentials are incomplete")
        if self.razorpay_key_id and not re.fullmatch(
            r"rzp_test_[A-Za-z0-9]+", self.razorpay_key_id
        ):
            raise ValueError("only a Test Mode key ID is accepted")
        return self

    @classmethod
    def from_environment(cls) -> "TestModeSettings":
        source = os.environ.get("REVIEWBOUND_TEST_MODE_EVIDENCE_SOURCE")
        fingerprint = os.environ.get("REVIEWBOUND_TEST_MODE_ACCOUNT_FINGERPRINT")
        webhook_secret = os.environ.get("REVIEWBOUND_RAZORPAY_WEBHOOK_SECRET")
        if not source or not fingerprint or not webhook_secret:
            raise RuntimeError("Test Mode server configuration is incomplete")
        settings = cls(
            evidence_source=source,
            environment=os.environ.get("REVIEWBOUND_TEST_MODE_ENVIRONMENT", "test"),
            account_fingerprint=fingerprint,
            webhook_secret=webhook_secret,
            razorpay_key_id=os.environ.get("REVIEWBOUND_RAZORPAY_KEY_ID"),
            razorpay_key_secret=os.environ.get("REVIEWBOUND_RAZORPAY_KEY_SECRET"),
        )
        return settings
