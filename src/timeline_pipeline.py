"""Project phases + Mermaid diagram via structured JSON."""

from __future__ import annotations

import logging

from google import genai
from google.genai import types

from src.config import get_settings
from src.prompts import timeline_system_prompt, timeline_user_message
from src.schemas import TimelineResult, UserProjectInputs
from src.utils import parse_json_lenient

logger = logging.getLogger(__name__)


def generate_timeline(
    client: genai.Client,
    design_brief: str,
    inputs: UserProjectInputs,
) -> tuple[TimelineResult | None, str | None]:
    s = get_settings()
    summary = inputs.model_dump_json(indent=2)
    try:
        config = types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=TimelineResult,
            system_instruction=timeline_system_prompt(),
        )
        response = client.models.generate_content(
            model=s.gemini_text_model,
            contents=timeline_user_message(design_brief, summary),
            config=config,
        )
        parsed = getattr(response, "parsed", None)
        if parsed is not None:
            if isinstance(parsed, TimelineResult):
                return parsed, None
            if isinstance(parsed, dict):
                return TimelineResult.model_validate(parsed), None
        if response.text:
            data = parse_json_lenient(response.text)
            return TimelineResult.model_validate(data), None
        return None, "Empty timeline response."
    except Exception as exc:  # noqa: BLE001
        logger.exception("Timeline generation failed")
        return None, _friendly(exc)


def mock_timeline(inputs: UserProjectInputs) -> TimelineResult:
    mermaid = """graph TD
    A["Kickoff & site photos"] --> B["Design / selections"]
    B --> C["Permits / HOA"]
    C --> D["Procurement"]
    D --> E["Build & install"]
    E --> F["Punch list & walkthrough"]
    style A fill:#e8efe9,stroke:#1a3d2e,stroke-width:2px
    style B fill:#e8efe9,stroke:#1a3d2e,stroke-width:2px
    style C fill:#e8efe9,stroke:#1a3d2e,stroke-width:2px
    style D fill:#e8efe9,stroke:#1a3d2e,stroke-width:2px
    style E fill:#e8efe9,stroke:#1a3d2e,stroke-width:2px
    style F fill:#e8efe9,stroke:#1a3d2e,stroke-width:2px
"""
    return TimelineResult(
        phases=[
            {
                "id": "kickoff",
                "name": "Kickoff & documentation",
                "duration_text": "3–5 days",
                "description": "Confirm scope, photos, and utility marks.",
                "depends_on": [],
            },
            {
                "id": "design",
                "name": "Design development",
                "duration_text": "1–2 weeks",
                "description": f"Refine layout for {inputs.project_type} / {inputs.style}.",
                "depends_on": ["kickoff"],
            },
            {
                "id": "permits",
                "name": "Permits & approvals",
                "duration_text": "2–6 weeks",
                "description": "City / county / HOA as applicable.",
                "depends_on": ["design"],
            },
            {
                "id": "build",
                "name": "Construction & install",
                "duration_text": "2–5 weeks",
                "description": "Earthwork, hardscape, planting, lighting hookups.",
                "depends_on": ["permits"],
            },
            {
                "id": "closeout",
                "name": "Closeout",
                "duration_text": "3–7 days",
                "description": "Walkthrough, adjustments, warranty review.",
                "depends_on": ["build"],
            },
        ],
        mermaid_code=mermaid,
    )


def _friendly(exc: BaseException) -> str:
    msg = str(exc).lower()
    if "429" in msg or "quota" in msg:
        return "Rate limited while building the timeline — try Demo mode or wait."
    return f"Timeline failed: {exc}"
