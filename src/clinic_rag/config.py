"""Typed application settings (pydantic-settings, ``CLINIC_`` prefix).

The full settings model is introduced in the storage task. This first slice
only resolves the data directory so the scaffold can be exercised safely.
"""

from __future__ import annotations

from pathlib import Path

from platformdirs import user_data_dir
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

APP_NAME = "rag-clinica-evaluado"


class Settings(BaseSettings):
    """Minimal settings object owned by the composition root."""

    model_config = SettingsConfigDict(
        env_prefix="CLINIC_",
        env_file=None,
        extra="ignore",
        frozen=True,
    )

    home: Path | None = Field(
        default=None,
        description="Data directory (CLINIC_HOME). Defaults to the platform user data dir.",
    )

    @property
    def data_dir(self) -> Path:
        """Return the resolved data directory without creating it."""
        if self.home is not None:
            return self.home.expanduser()
        return Path(user_data_dir(APP_NAME, appauthor=False))
