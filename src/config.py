"""Environment-driven settings and Gemini client factory."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Self

from google import genai
from pydantic import AliasChoices, Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_PROJECT_ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """Load `.env` from the `landscape_ai_hw` project root (not only process cwd)."""

    model_config = SettingsConfigDict(
        env_file=str(_PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    google_api_key: str | None = Field(
        default=None,
        validation_alias=AliasChoices("GOOGLE_API_KEY", "GEMINI_API_KEY"),
    )
    gemini_text_model: str = Field(default="gemini-2.5-flash", alias="GEMINI_TEXT_MODEL")
    gemini_image_model: str = Field(
        default="gemini-3.1-flash-image-preview",
        alias="GEMINI_IMAGE_MODEL",
    )
    demo_mode: bool = Field(default=False, alias="DEMO_MODE")
    use_whisper_transcription: bool = Field(
        default=False,
        alias="USE_WHISPER_TRANSCRIPTION",
    )
    openai_api_key: str | None = Field(default=None, alias="OPENAI_API_KEY")

    @field_validator("google_api_key", mode="before")
    @classmethod
    def _empty_key_to_none(cls, v: object) -> str | None:
        if v is None:
            return None
        if isinstance(v, str):
            s = v.strip()
            return s if s else None
        return v

    @model_validator(mode="after")
    def _fallback_gemini_env_key(self) -> Self:
        """If `.env` has blank `GOOGLE_API_KEY=`, still allow `GEMINI_API_KEY` in the shell."""
        if self.google_api_key:
            return self
        alt = os.getenv("GEMINI_API_KEY", "").strip()
        if alt:
            return self.model_copy(update={"google_api_key": alt})
        return self

    @property
    def project_root(self) -> Path:
        return _PROJECT_ROOT

    @property
    def outputs_dir(self) -> Path:
        p = self.project_root / "outputs"
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def assets_dir(self) -> Path:
        p = self.project_root / "assets"
        p.mkdir(parents=True, exist_ok=True)
        return p


def get_settings() -> Settings:
    """Fresh load each call so edits to `.env` apply after a Streamlit rerun (R key)."""
    return Settings()


def get_gemini_client() -> genai.Client | None:
    """Return a configured client, or None if no API key (caller shows UI message)."""
    s = get_settings()
    if not s.google_api_key or not s.google_api_key.strip():
        return None
    return genai.Client(api_key=s.google_api_key.strip())
