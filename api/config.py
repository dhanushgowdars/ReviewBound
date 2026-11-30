from __future__ import annotations

import os

from pydantic import BaseModel, ConfigDict, Field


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
