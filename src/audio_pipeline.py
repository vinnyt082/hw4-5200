"""Speech-to-text: Gemini (primary) or optional local Whisper (starter-style)."""

from __future__ import annotations

import logging
from pathlib import Path

from google import genai
from google.genai import types

from src.config import get_settings

logger = logging.getLogger(__name__)


def transcribe_audio_bytes(
    client: genai.Client | None,
    audio_bytes: bytes,
    mime_type: str,
) -> tuple[str | None, str | None]:
    """
    Transcribe audio using Whisper (if configured) else Gemini.

    Returns (transcript, error_message).
    """
    s = get_settings()
    if s.use_whisper_transcription:
        return _transcribe_whisper(audio_bytes, mime_type)
    if client is None:
        return None, "No API key — enable Whisper fallback in `.env` or add GOOGLE_API_KEY."
    return _transcribe_gemini(client, audio_bytes, mime_type)


def _transcribe_gemini(
    client: genai.Client,
    audio_bytes: bytes,
    mime_type: str,
) -> tuple[str | None, str | None]:
    s = get_settings()
    try:
        response = client.models.generate_content(
            model=s.gemini_text_model,
            contents=[
                types.Content(
                    role="user",
                    parts=[
                        types.Part(
                            inline_data=types.Blob(
                                mime_type=mime_type or "audio/wav",
                                data=audio_bytes,
                            )
                        ),
                        types.Part.from_text(
                            text=(
                                "Transcribe the attached audio verbatim into plain English. "
                                "If there is no speech, respond with an empty string. "
                                "No preamble or labels — transcript only."
                            )
                        ),
                    ],
                )
            ],
        )
        text = (response.text or "").strip()
        return text, None
    except Exception as exc:  # noqa: BLE001 — user-facing prototype
        logger.exception("Gemini transcription failed")
        return None, _friendly_api_message(exc)


def _transcribe_whisper(
    audio_bytes: bytes,
    mime_type: str,
) -> tuple[str | None, str | None]:
    """Isolated path inspired by starter-code `voice-to-text-with-openai-whisper/demo.py`."""
    try:
        import whisper
    except ImportError:
        return (
            None,
            "Whisper not installed. Run: pip install openai-whisper torch "
            "(large download) or turn off USE_WHISPER_TRANSCRIPTION.",
        )

    from src.utils import write_temp_bytes

    suffix = ".wav"
    if "webm" in (mime_type or ""):
        suffix = ".webm"
    elif "mp4" in (mime_type or "") or "m4a" in (mime_type or ""):
        suffix = ".m4a"
    elif "mp3" in (mime_type or ""):
        suffix = ".mp3"

    tmp_dir = Path(get_settings().outputs_dir)
    try:
        with write_temp_bytes(audio_bytes, suffix=suffix, directory=tmp_dir) as tmp_path:
            model = whisper.load_model("base")
            result = model.transcribe(str(tmp_path))
            return (result.get("text") or "").strip(), None
    except Exception as exc:  # noqa: BLE001
        logger.exception("Whisper transcription failed")
        return None, f"Whisper error: {exc}"


def _friendly_api_message(exc: BaseException) -> str:
    msg = str(exc).lower()
    if "429" in msg or "resource exhausted" in msg or "quota" in msg:
        return "Rate limit or quota exceeded. Wait a moment or switch to Demo mode."
    if "403" in msg or "permission" in msg:
        return "API rejected the request — check GOOGLE_API_KEY and model access."
    if "404" in msg or "not found" in msg:
        return "Model not found — update GEMINI_TEXT_MODEL / GEMINI_IMAGE_MODEL in `.env`."
    return f"Transcription failed: {exc}"
