"""Design brief → image-edit prompt → Gemini image output (starter notebook pattern)."""

from __future__ import annotations

import logging
from typing import Any

from google import genai
from google.genai import errors, types
from PIL import Image

from src.config import get_settings
from src.gemini_discovery import filter_image_candidate_ids, list_all_model_ids
from src.prompts import (
    DESIGN_BRIEF_SYSTEM,
    IMAGE_EDIT_CONSTRAINTS,
    IMAGE_NEGATIVE_CONSTRAINTS,
    IMAGE_PROMPT_SYSTEM,
    design_brief_user_message,
    image_edit_user_message,
)
from src.schemas import UserProjectInputs
from src.utils import output_timestamped_path

logger = logging.getLogger(__name__)

# Tried in order after GEMINI_IMAGE_MODEL (official Nano Banana family, March 2026 docs).
_IMAGE_MODEL_FALLBACKS: tuple[str, ...] = (
    "gemini-3.1-flash-image-preview",
    "gemini-2.5-flash-image",
    "gemini-3-pro-image-preview",
)


def format_intake_payload(inputs: UserProjectInputs) -> str:
    """Serialize intake: primary prompt first, form selections as supporting context."""
    add_ons = ", ".join(inputs.add_ons) if inputs.add_ons else "(none)"
    voice = inputs.voice_transcript.strip() or "(none)"
    prompt = inputs.main_prompt.strip() or "(none — rely on voice and form context only)"
    return f"""## PRIMARY PROMPT (main creative intent — treat as authoritative)
{prompt}

## Supporting context from form (use only to refine detail; do not override the primary prompt)
- Project type: {inputs.project_type}
- Style direction: {inputs.style}
- Theme accent (hex): {inputs.theme_hex}
- Budget tier: {inputs.budget_range}
- Add-ons: {add_ons}

## Voice transcript (optional; may repeat or extend the primary prompt)
{voice}
"""


def compose_final_image_instruction(main_prompt: str, refined_llm_instruction: str) -> str:
    """
    What we send to the image model: the user's words lead; LLM output adds execution detail.
    """
    mp = (main_prompt or "").strip()
    ref = (refined_llm_instruction or "").strip()
    if not mp and not ref:
        return (
            "Make subtle, realistic improvements appropriate to a residential exterior photo. "
            f"{IMAGE_EDIT_CONSTRAINTS}"
        )
    if not ref:
        return (
            "PRIMARY REQUEST — follow closely; preserve photorealism and original camera/composition:\n"
            f"{mp}\n\n"
            f"{IMAGE_EDIT_CONSTRAINTS}\n\nAvoid: {IMAGE_NEGATIVE_CONSTRAINTS}"
        )
    if not mp:
        return ref
    return (
        "PRIMARY REQUEST (highest priority — what to change in the photo):\n"
        f"{mp}\n\n"
        "EXECUTION DETAIL (how to apply it — materials, realism, palette, guardrails):\n"
        f"{ref}"
    )


def refine_design_brief(client: genai.Client, inputs: UserProjectInputs) -> tuple[str | None, str | None]:
    """Step 1: merge controls + text + transcript into a contractor-style brief."""
    s = get_settings()
    payload = format_intake_payload(inputs)
    try:
        response = client.models.generate_content(
            model=s.gemini_text_model,
            contents=design_brief_user_message(payload),
            config=types.GenerateContentConfig(system_instruction=DESIGN_BRIEF_SYSTEM),
        )
        text = (response.text or "").strip()
        if not text:
            return None, "Design brief model returned empty text."
        return text, None
    except Exception as exc:  # noqa: BLE001
        logger.exception("Design brief generation failed")
        return None, _friendly(exc)


def brief_to_image_prompt(
    client: genai.Client,
    design_brief: str,
    main_prompt: str,
) -> tuple[str | None, str | None]:
    """Step 2: execution detail for the image model (primary prompt passed through separately)."""
    s = get_settings()
    try:
        response = client.models.generate_content(
            model=s.gemini_text_model,
            contents=image_edit_user_message(design_brief, main_prompt),
            config=types.GenerateContentConfig(system_instruction=IMAGE_PROMPT_SYSTEM),
        )
        text = (response.text or "").strip()
        if not text:
            return None, "Image prompt model returned empty text."
        return text, None
    except Exception as exc:  # noqa: BLE001
        logger.exception("Image prompt generation failed")
        return None, _friendly(exc)


def generate_edited_image(
    client: genai.Client,
    source: Image.Image,
    edit_prompt: str,
    out_path: str | None = None,
) -> tuple[Image.Image | None, str | None, str | None]:
    """
    Image edit: ``[prompt, PIL.Image]`` per Google’s image-generation docs.

    Model order: ``GEMINI_IMAGE_MODEL``, then any *image* / *imagen* ids returned by
    ``models.list()`` for this key, then built-in fallbacks. Each model is tried with
    several ``GenerateContentConfig`` shapes (plain, TEXT+IMAGE, IMAGE+aspect).

    Returns ``(pil_image, saved_path, error_message)``.
    """
    s = get_settings()
    if out_path is None:
        out_path = str(output_timestamped_path(s.outputs_dir, "after", ".png"))

    models = _models_to_try(client, s.gemini_image_model)
    last_exc: BaseException | None = None
    no_image_msg = ""

    for model_id in models:
        model_not_found = False
        for cfg in _image_generate_configs():
            try:
                kwargs: dict[str, Any] = {
                    "model": model_id,
                    "contents": [edit_prompt, source],
                }
                if cfg is not None:
                    kwargs["config"] = cfg
                response = client.models.generate_content(**kwargs)
                parts = _iter_response_parts(response)
                for part in parts:
                    if part.inline_data is not None:
                        img = part.as_image()
                        if img is not None:
                            img.save(out_path)
                            return Image.open(out_path), out_path, None
                note = ""
                if response.text:
                    note = f" Model said: {response.text[:500]}"
                no_image_msg = "No image bytes in the API response." + note
            except Exception as exc:  # noqa: BLE001
                last_exc = exc
                logger.warning("Image gen failed model=%s: %s", model_id, exc)
                if _is_auth_or_permission_error(exc):
                    return None, None, _friendly_access(exc)
                if _is_model_not_found(exc):
                    model_not_found = True
                    break
                continue
        if model_not_found:
            continue

    if no_image_msg:
        return None, None, no_image_msg + " " + _model_picker_hint()
    if last_exc is not None:
        return None, None, _friendly(last_exc)
    return None, None, "Image generation failed with no response."


def _models_to_try(client: genai.Client, primary: str) -> list[str]:
    primary = primary.strip()
    discovered, _err = list_all_model_ids(client)
    hinted = filter_image_candidate_ids(discovered)
    pool: list[str] = [primary, *hinted, *_IMAGE_MODEL_FALLBACKS]
    seen: set[str] = set()
    out: list[str] = []
    for m in pool:
        if m and m not in seen:
            seen.add(m)
            out.append(m)
    return out


def _image_generate_configs() -> list[types.GenerateContentConfig | None]:
    """Multiple config shapes: SDK tests and public docs disagree slightly per API surface."""
    return [
        None,
        types.GenerateContentConfig(response_modalities=["TEXT", "IMAGE"]),
        types.GenerateContentConfig(
            response_modalities=["IMAGE"],
            image_config=types.ImageConfig(aspect_ratio="4:3"),
        ),
    ]


def _http_status(exc: BaseException) -> int | None:
    if isinstance(exc, errors.APIError):
        try:
            return int(exc.code)
        except (TypeError, ValueError):
            return None
    return None


def _is_auth_or_permission_error(exc: BaseException) -> bool:
    c = _http_status(exc)
    if c in (401, 403):
        return True
    msg = str(exc).lower()
    return "permission denied" in msg or "api key not valid" in msg


def _is_model_not_found(exc: BaseException) -> bool:
    if _http_status(exc) == 404:
        return True
    msg = str(exc).lower()
    return (
        "invalid model" in msg
        or "does not exist" in msg
        or "unknown model" in msg
        or ("not found" in msg and "permission" not in msg)
    )


def _model_picker_hint() -> str:
    return (
        "Use the sidebar **“Image models for this API key”** button to list ids your "
        "account actually exposes, then set `GEMINI_IMAGE_MODEL` in `.env` to one of them."
    )


def _friendly_access(exc: BaseException) -> str:
    return (
        f"API access blocked ({exc}). Image generation often requires a normal "
        "consumer Google account (not a restricted Workspace), and billing enabled "
        "for the Generative Language API if Google prompts for it. "
        "Open https://aistudio.google.com/ → check API key and usage limits."
    )


def _iter_response_parts(response: Any) -> list[Any]:
    parts = getattr(response, "parts", None)
    if parts:
        return list(parts)
    return _response_image_parts(response)


def _response_image_parts(response: Any) -> list:
    if not response.candidates:
        return []
    cand = response.candidates[0]
    if not cand.content or not cand.content.parts:
        return []
    return list(cand.content.parts)


def mock_design_brief(inputs: UserProjectInputs) -> str:
    mp = (inputs.main_prompt or "").strip() or "(no primary prompt in demo)"
    return f"""## Overview
Demo package. **Primary client prompt:** {mp[:500]}{"…" if len(mp) > 500 else ""}

Form context: **{inputs.project_type}**, **{inputs.style}**, accent **{inputs.theme_hex}**, **{inputs.budget_range}**.

## Site goals
Align visualization with the primary prompt; use form selections as secondary cues only.

## Proposed work
- Reflect the primary prompt in the scene.
- Add-ons noted: {", ".join(inputs.add_ons) or "none"}.

## Materials & palette
Natural, residential-scale materials; theme color as subtle accent where appropriate.

## Assumptions
Demo data only; no site visit performed.

## Open questions
Confirm scope on site with a contractor.
"""


def mock_image_prompt(brief: str, main_prompt: str) -> str:
    """Demo LLM stand-in: short execution blurb (real run merges with main_prompt via compose)."""
    return (
        "Apply tasteful residential materials and keep the original camera angle and structure. "
        f"Brief excerpt:\n{brief[:600]}"
    )


def _friendly(exc: BaseException) -> str:
    msg = str(exc).lower()
    if "429" in msg or "quota" in msg or "resource exhausted" in msg:
        return "Rate limited — try again shortly or use Demo mode."
    if "404" in msg or "not found" in msg or "invalid model" in msg:
        return (
            "Every image model we tried returned “not found” for this key. "
            + _model_picker_hint()
            + " Common ids: `gemini-3.1-flash-image-preview`, `gemini-2.5-flash-image`."
        )
    return f"Request failed: {exc}"
