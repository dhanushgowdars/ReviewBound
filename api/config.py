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
