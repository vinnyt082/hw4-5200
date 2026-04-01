"""List models visible to the current API key (helps pick a valid image model id)."""

from __future__ import annotations

import logging

from google import genai

logger = logging.getLogger(__name__)


def short_model_id(api_name: str) -> str:
    """Turn ``models/gemini-2.5-flash`` or ``publishers/google/models/x`` into ``gemini-2.5-flash``."""
    n = (api_name or "").strip()
    if not n:
        return ""
    if "/" in n:
        n = n.split("/")[-1]
    if n.startswith("models/"):
        n = n[7:]
    return n


def list_all_model_ids(client: genai.Client) -> tuple[list[str], str | None]:
    """Return sorted unique model ids, or ``([], error)``."""
    try:
        found: list[str] = []
        for m in client.models.list():
            if m.name:
                sid = short_model_id(m.name)
                if sid:
                    found.append(sid)
        return sorted(set(found)), None
    except Exception as exc:  # noqa: BLE001
        logger.exception("models.list failed")
        return [], str(exc)


def filter_image_candidate_ids(all_ids: list[str]) -> list[str]:
    """Heuristic: ids that usually support image gen/edit in the Gemini API."""
    out: list[str] = []
    for mid in all_ids:
        low = mid.lower()
        if "image" in low or "imagen" in low:
            out.append(mid)
    return out
