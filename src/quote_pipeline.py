"""Structured ballpark quote via Gemini JSON schema."""

from __future__ import annotations

import logging

from google import genai
from google.genai import types

from src.config import get_settings
from src.prompts import LEGAL_DISCLAIMER, quote_system_prompt, quote_user_message
from src.schemas import QuoteEstimate, UserProjectInputs
from src.utils import parse_json_lenient

logger = logging.getLogger(__name__)


def generate_quote(
    client: genai.Client,
    design_brief: str,
    inputs: UserProjectInputs,
) -> tuple[QuoteEstimate | None, str | None]:
    s = get_settings()
    summary = inputs.model_dump_json(indent=2)
    try:
        config = types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=QuoteEstimate,
            system_instruction=quote_system_prompt(),
        )
        response = client.models.generate_content(
            model=s.gemini_text_model,
            contents=quote_user_message(design_brief, summary),
            config=config,
        )
        parsed = getattr(response, "parsed", None)
        if parsed is not None:
            if isinstance(parsed, QuoteEstimate):
                return parsed, None
            if isinstance(parsed, dict):
                return QuoteEstimate.model_validate(parsed), None
        if response.text:
            data = parse_json_lenient(response.text)
            return QuoteEstimate.model_validate(data), None
        return None, "Empty quote response."
    except Exception as exc:  # noqa: BLE001
        logger.exception("Quote generation failed")
        return None, _friendly(exc)


def mock_quote(inputs: UserProjectInputs) -> QuoteEstimate:
    low = 12000.0
    high = 28000.0
    if "luxury" in inputs.budget_range.lower():
        low, high = 45000.0, 95000.0
    elif "economy" in inputs.budget_range.lower() or "starter" in inputs.budget_range.lower():
        low, high = 5000.0, 14000.0
    return QuoteEstimate(
        project_summary=(
            f"Demo estimate for {inputs.project_type} in {inputs.style} style "
            f"with selected add-ons."
        ),
        labor=(
            f"Rough-in, finish, and coordination for {inputs.project_type}: "
            f"approximately ${low * 0.45:,.0f}–${high * 0.5:,.0f} depending on access and season."
        ),
        materials=(
            "Pavers or stone, soil amendments, plants, edging, and fixture allowances — "
            f"about ${low * 0.35:,.0f}–${high * 0.38:,.0f}."
        ),
        permits=(
            "Jurisdiction-dependent permits / inspections (if any): often $0–$2,500 for "
            "minor work; higher if walls or electrical exceed thresholds."
        ),
        equipment=(
            "Skid steer / mini-excavator / dump fees for a few days: about $800–$3,500."
        ),
        contingency=(
            "10–15% recommended for unknowns (utilities, drainage, rework)."
        ),
        estimated_total_low=low,
        estimated_total_high=high,
        assumptions=[
            "Demo mode — figures are illustrative.",
            "No site verification, soils test, or HOA review.",
            "Labor markets vary widely by metro.",
        ],
        disclaimer=LEGAL_DISCLAIMER,
    )


def _friendly(exc: BaseException) -> str:
    msg = str(exc).lower()
    if "429" in msg or "quota" in msg:
        return "Rate limited while building the quote — try Demo mode or wait."
    return f"Quote failed: {exc}"
