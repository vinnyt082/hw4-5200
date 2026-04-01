"""Centralized system / user prompts for orchestration steps."""

from __future__ import annotations

# Shown in UI footer and merged into quote disclaimers
LEGAL_DISCLAIMER = (
    "This tool produces an informal, non-binding, AI-generated ballpark estimate only. "
    "It is not a contract, bid, or engineering assessment. An official quote and "
    "permit-ready plans require a licensed contractor’s on-site visit, local code "
    "review, and written scope of work."
)

# Borrowed vocabulary from starter flux/llama examples, cleaned and templated
IMAGE_EDIT_CONSTRAINTS = (
    "Preserve photorealism and keep the result as visually similar to the source photo "
    "as possible unless the brief explicitly requests a structural addition. "
    "Match camera angle, perspective, lighting quality, and overall composition. "
    "Do not invent a different building, lot shape, or viewing position. "
    "New work must look architecturally and materially plausible for a residential "
    "property (appropriate scale, realistic materials, tasteful detailing). "
    "Avoid cartoonish HDR, oversaturated colors, fantasy elements, or stock-photo "
    "artifacts unless the user explicitly asked for a stylized look."
)

IMAGE_NEGATIVE_CONSTRAINTS = (
    "Do NOT: change unrelated facades; remove trees the user asked to keep; alter "
    "rooflines or window layouts unless the brief requires it; add people or vehicles "
    "as focal subjects; add text or watermarks; create impossible physics or floating "
    "structures; apply extreme wide-angle distortion."
)

DESIGN_BRIEF_SYSTEM = """You are a senior landscape architect and residential project lead.
Produce a contractor-style design brief from the intake.

Rules:
- The client's **primary prompt** (marked clearly in the intake) is the authoritative intent. If dropdowns or add-ons conflict with it, follow the primary prompt and note the conflict under Assumptions.
- Dropdowns (project type, style, budget tier, theme color, add-ons) and any voice transcript are **supporting context** only—use them to enrich detail, not to override the main prompt.
- Resolve gaps with conservative residential assumptions; list them under Assumptions.
- Keep tone professional and specific (materials, zones, drainage/safety if relevant).
- Output Markdown with sections: Overview, Site goals, Proposed work, Materials & palette, Assumptions, Open questions.
"""

IMAGE_PROMPT_SYSTEM = """You write secondary execution detail for a photo-to-photo image model.

The client's PRIMARY PROMPT (in the user message) already states what to show in the image. Your job is to add **how** to execute it: realism, materials, integration with the design brief, and guardrails—not to replace their intent.

Rules:
- One cohesive paragraph plus short bullet lists below it.
- Do not contradict the primary prompt; elaborate and constrain it.
- Enforce realism and minimal change to camera, geometry, and structure unless the primary prompt demands additions.
- Incorporate the theme color only where natural (plantings, accents)—not as a global wash.
- End with negatives: no cartoon look, no arbitrary camera move, no unrelated building redesign.
"""


def design_brief_user_message(payload: str) -> str:
    return f"""Create the design brief from this intake (primary prompt first, then form context).

{payload}
"""


def image_edit_user_message(design_brief_markdown: str, main_prompt: str) -> str:
    mp = (main_prompt or "").strip() or "(Client did not type a primary prompt—derive visual intent only from the brief and form context.)"
    return f"""PRIMARY PROMPT — what the client wants to see in the edited photo (highest priority):
\"\"\"
{mp}
\"\"\"

Design brief (for consistency and scope):
---
{design_brief_markdown}
---

Hard requirements:
{IMAGE_EDIT_CONSTRAINTS}

Forbidden:
{IMAGE_NEGATIVE_CONSTRAINTS}

Respond with execution detail for the image model:
1) One paragraph that **supports** the primary prompt (materials, placement, style execution).
2) A bullet list titled "Must preserve" (camera, geometry, elements to keep).
3) A bullet list titled "Must avoid".
"""


def quote_system_prompt() -> str:
    return f"""You produce a structured ballpark cost estimate for US residential landscaping/light construction.
All numbers are rough ranges for discussion only — not binding.

Include categories: labor, materials, permits, equipment rental, contingency.
Reflect project type, style, add-ons, and budget tier qualitatively.

Always set the `disclaimer` field to a paraphrase of:
{LEGAL_DISCLAIMER}

Use realistic but round numbers; ensure estimated_total_low <= estimated_total_high.
Assumptions should be short bullet-like strings (permits vary by jurisdiction, etc.).
"""


def quote_user_message(design_brief: str, inputs_summary: str) -> str:
    return f"""Client intake summary:
{inputs_summary}

Design brief:
---
{design_brief}
---

Return JSON matching the required schema exactly."""


def timeline_system_prompt() -> str:
    return """You plan a residential exterior project timeline.

Return phases with ids, realistic durations as text, dependencies between phase ids,
and mermaid_code: a Mermaid flowchart (graph TD) or Gantt (gantt) that matches the phases.
Use double quotes for node labels with spaces. Keep the diagram readable and professional.
"""


def timeline_user_message(design_brief: str, inputs_summary: str) -> str:
    return f"""Inputs:
{inputs_summary}

Design brief:
---
{design_brief}
---

Produce phases and Mermaid that reflect permitting, design, procurement, build, and punch list
as appropriate for this scope."""
