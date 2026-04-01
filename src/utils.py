"""Shared helpers: JSON parsing, placeholders, temp files."""

from __future__ import annotations

import json
import re
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any, Generator

from PIL import Image, ImageDraw, ImageFont


def parse_json_lenient(raw: str) -> dict[str, Any]:
    """Parse model output that may include markdown fences or preamble."""
    text = raw.strip()
    fence = re.search(r"```(?:json)?\s*([\s\S]*?)```", text)
    if fence:
        text = fence.group(1).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        start = text.find("{")
        end = text.rfind("}")
        if start >= 0 and end > start:
            return json.loads(text[start : end + 1])
        raise


def output_timestamped_path(directory: Path, prefix: str, suffix: str) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    return directory / f"{prefix}_{ts}{suffix}"


def build_placeholder_after_image(
    base_image: Image.Image,
    message: str,
    out_path: Path,
) -> Path:
    """Create a labeled fallback image when generation fails or demo mode uses a stub."""
    img = base_image.convert("RGB").copy()
    draw = ImageDraw.Draw(img, "RGBA")
    w, h = img.size
    overlay = Image.new("RGBA", (w, h), (26, 61, 46, 200))
    img.paste(overlay, (0, 0), overlay)
    try:
        font = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial.ttf", max(18, w // 35))
    except OSError:
        font = ImageFont.load_default()
    lines = _wrap_text(message, max_chars=36)
    y = h // 2 - len(lines) * 14
    for line in lines:
        bbox = draw.textbbox((0, 0), line, font=font)
        tw = bbox[2] - bbox[0]
        draw.text(((w - tw) // 2, y), line, fill=(255, 255, 255, 255), font=font)
        y += (bbox[3] - bbox[1]) + 6
    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.convert("RGB").save(out_path, format="PNG")
    return out_path


def _wrap_text(text: str, max_chars: int) -> list[str]:
    words = text.split()
    lines: list[str] = []
    cur: list[str] = []
    n = 0
    for w in words:
        if n + len(w) + len(cur) > max_chars and cur:
            lines.append(" ".join(cur))
            cur = [w]
            n = len(w)
        else:
            cur.append(w)
            n = sum(len(x) + 1 for x in cur)
    if cur:
        lines.append(" ".join(cur))
    return lines or [text]


@contextmanager
def write_temp_bytes(
    data: bytes,
    suffix: str,
    directory: Path | None = None,
) -> Generator[Path, None, None]:
    """Write bytes to a named temp file and delete after the block."""
    import tempfile
    import os

    dir_arg = str(directory) if directory else None
    fd, name = tempfile.mkstemp(suffix=suffix, dir=dir_arg)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
        yield Path(name)
    finally:
        try:
            os.unlink(name)
        except OSError:
            pass
