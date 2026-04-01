"""Pydantic models for structured LLM outputs."""

from __future__ import annotations

from pydantic import BaseModel, Field


class TimelinePhase(BaseModel):
    """One workflow phase with optional dependency IDs."""

    id: str = Field(description="Short snake_case id, e.g. design")
    name: str
    duration_text: str = Field(description='Human-readable duration, e.g. "1–2 weeks"')
    description: str
    depends_on: list[str] = Field(default_factory=list)


class TimelineResult(BaseModel):
    """Phases plus Mermaid diagram source."""

    phases: list[TimelinePhase]
    mermaid_code: str = Field(
        description="Valid Mermaid flowchart or gantt code; use quoted node labels."
    )


class QuoteEstimate(BaseModel):
    """Ballpark estimate — all figures are illustrative for the prototype."""

    project_summary: str
    labor: str
    materials: str
    permits: str
    equipment: str
    contingency: str
    estimated_total_low: float = Field(ge=0)
    estimated_total_high: float = Field(ge=0)
    assumptions: list[str] = Field(default_factory=list)
    disclaimer: str


class UserProjectInputs(BaseModel):
    """Normalized snapshot of form controls for pipelines (not from LLM)."""

    main_prompt: str
    voice_transcript: str
    project_type: str
    style: str
    theme_hex: str
    budget_range: str
    add_ons: list[str]
