"""
Verdantline Studio — Streamlit shell for Gemini-orchestrated landscaping visualization.

Run from this directory:
    streamlit run app.py
"""

from __future__ import annotations

import html
import io
import logging

import streamlit as st
from PIL import Image

from src.audio_pipeline import transcribe_audio_bytes
from src.config import get_gemini_client, get_settings
from src.gemini_discovery import filter_image_candidate_ids, list_all_model_ids
from src.image_pipeline import (
    brief_to_image_prompt,
    compose_final_image_instruction,
    generate_edited_image,
    mock_design_brief,
    mock_image_prompt,
    refine_design_brief,
)
from src.prompts import LEGAL_DISCLAIMER
from src.quote_pipeline import generate_quote, mock_quote
from src.schemas import UserProjectInputs
from src.timeline_pipeline import generate_timeline, mock_timeline
from src.ui import inject_global_style, render_disclaimer_footer, render_hero, render_mermaid, section_title
from src.utils import build_placeholder_after_image, output_timestamped_path

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

try:
    from audio_recorder_streamlit import audio_recorder
except ImportError:
    audio_recorder = None

PROJECT_TYPES = [
    "Front yard curb appeal",
    "Backyard patio & entertaining",
    "Full property refresh",
    "Drainage & grading",
    "Native / low-water planting",
    "Outdoor lighting refresh",
    "Walkway & entry upgrade",
    "Deck or porch addition (light construction)",
]

STYLES = [
    "Modern minimalist",
    "Pacific Northwest natural",
    "Classic colonial tidy",
    "Mediterranean / warm stone",
    "Cottage garden",
    "Desert xeriscape",
    "Traditional East Coast",
]

BUDGETS = [
    "Starter ($5k–$15k)",
    "Mid-range ($15k–$40k)",
    "Premium ($40k–$90k)",
    "Luxury ($90k+)",
]

ADD_ONS = [
    "Landscape lighting",
    "Irrigation / drip",
    "Patio / pavers",
    "Covered porch",
    "Front walkway",
    "Retaining wall",
    "Fire pit / seating wall",
    "Privacy planting",
    "Rain garden / drainage swale",
]


def _init_session() -> None:
    s = get_settings()
    defaults = {
        "demo_mode": s.demo_mode,
        "transcript": "",
        "design_brief": "",
        "image_edit_prompt": "",
        "image_prompt_refined": "",
        "image_prompt_final": "",
        "quote": None,
        "timeline": None,
        "after_path": None,
        "after_image": None,
        "source_image": None,
        "last_status": "",
        "gen_error": "",
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v


def _demo_active() -> bool:
    return bool(st.session_state.demo_mode)


def _build_inputs(
    main_prompt: str,
    project_type: str,
    style: str,
    theme_hex: str,
    budget_range: str,
    add_ons: list[str],
) -> UserProjectInputs:
    return UserProjectInputs(
        main_prompt=main_prompt,
        voice_transcript=st.session_state.transcript or "",
        project_type=project_type,
        style=style,
        theme_hex=theme_hex,
        budget_range=budget_range,
        add_ons=add_ons,
    )


def main() -> None:
    st.set_page_config(
        page_title="Verdantline Studio",
        page_icon="🌿",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    _init_session()
    inject_global_style()
    render_hero()

    s = get_settings()
    client = get_gemini_client()

    with st.sidebar:
        st.markdown("### Session")
        st.session_state.demo_mode = st.toggle(
            "Demo mode (mock AI outputs)",
            value=st.session_state.demo_mode,
            help="Always works offline for screenshots; no API key required.",
        )
        if st.session_state.demo_mode:
            st.caption("Demo mode on — no API calls.")
        elif client is None:
            st.caption("No `GOOGLE_API_KEY` — add one to `.env` or use Demo mode.")
        else:
            st.caption("Live Gemini ready.")
        if s.use_whisper_transcription:
            st.info("Whisper transcription is enabled in `.env` (local).")
        st.markdown("---")
        st.markdown("### Models")
        st.caption(f"Text: `{s.gemini_text_model}`")
        st.caption(f"Image: `{s.gemini_image_model}`")
        with st.expander("Image models for this API key"):
            st.caption(
                "Calls the Gemini **ListModels** API and shows ids containing "
                "`image` or `imagen`. Copy one into `GEMINI_IMAGE_MODEL` in `.env`, then rerun."
            )
            if client is None:
                st.warning("Add an API key first.")
            elif st.button("Fetch model list", key="fetch_model_list"):
                all_ids, err = list_all_model_ids(client)
                if err:
                    st.error(err)
                else:
                    st.session_state["discovered_image_models"] = filter_image_candidate_ids(all_ids)
                    st.session_state["discovered_model_total"] = len(all_ids)
                    st.session_state["discovered_all_sample"] = all_ids[:50]
            if "discovered_image_models" in st.session_state:
                img_ids = st.session_state["discovered_image_models"]
                total = st.session_state.get("discovered_model_total", 0)
                st.caption(f"Image-like: **{len(img_ids)}** of **{total}** listed models.")
                st.code("\n".join(img_ids) if img_ids else "(no id contains 'image' or 'imagen')")
                sample = st.session_state.get("discovered_all_sample") or []
                if sample and not img_ids:
                    st.caption("Sample of other ids from your key (search for an image model manually):")
                    st.code("\n".join(sample))
        st.markdown("---")

    col_a, col_b = st.columns((1.1, 1), gap="large")

    with col_a:
        with st.container(border=True):
            section_title("Project intake")
            uploaded = st.file_uploader(
                "Site photo (before)",
                type=["png", "jpg", "jpeg", "webp"],
                help="A clear exterior photo works best.",
            )
            main_prompt = st.text_area(
                "Prompt",
                height=160,
                placeholder=(
                    "Describe what you want changed in the photo (main instruction). "
                    "Example: Replace the lawn with low pavers and native shrubs, keep the oak tree, "
                    "add warm path lighting along the walk…"
                ),
                help="This text + your image drive the visualization. Dropdowns below add context only.",
            )

            st.caption("**Additional context** (optional refiners — they do not override your prompt.)")
            c1, c2 = st.columns(2)
            with c1:
                project_type = st.selectbox("Project type", PROJECT_TYPES)
                style = st.selectbox("Style direction", STYLES)
            with c2:
                theme_hex = st.color_picker("Theme / accent color", value="#2d5a45")
                budget_range = st.selectbox("Budget range", BUDGETS)

            add_ons = st.multiselect("Add-ons", ADD_ONS, default=[])

            st.markdown("**Voice note** (optional)")
            audio_file = st.file_uploader(
                "Upload audio",
                type=["wav", "mp3", "webm", "m4a", "ogg"],
                help="Short clips work best.",
            )
            recorded = None
            if audio_recorder is not None:
                recorded = audio_recorder(
                    text="Record",
                    recording_color="#1a3d2e",
                    neutral_color="#95a5a6",
                )
            tcol1, tcol2 = st.columns(2)
            with tcol1:
                if st.button("Transcribe audio", width="stretch"):
                    _run_transcription(client, audio_file, recorded)
            with tcol2:
                if st.session_state.transcript:
                    st.success("Transcript ready")
            if st.session_state.transcript:
                st.text_area("Latest transcript", st.session_state.transcript, height=80, disabled=True)

            go = st.button(
                "Generate design package",
                type="primary",
                width="stretch",
            )

    with col_b:
        with st.container(border=True):
            section_title("Project summary")
            if uploaded:
                src = Image.open(io.BytesIO(uploaded.getvalue()))
                st.session_state.source_image = src
                st.image(src, caption="Original upload", width="stretch")
            else:
                st.info("Upload a photo to anchor the visualization.")

    if go:
        if not uploaded and st.session_state.source_image is None:
            st.error("Please upload a site photo first.")
        else:
            img = st.session_state.source_image
            if uploaded:
                img = Image.open(io.BytesIO(uploaded.getvalue()))
                st.session_state.source_image = img
            inputs = _build_inputs(
                main_prompt,
                project_type,
                style,
                theme_hex,
                budget_range,
                add_ons,
            )
            _run_full_pipeline(client, img, inputs, _demo_active())

    _render_outputs()


def _run_transcription(client, audio_file, recorded_bytes: bytes | None) -> None:
    st.session_state.gen_error = ""
    data: bytes | None = None
    mime = "audio/wav"
    if audio_file is not None:
        data = audio_file.getvalue()
        mime = audio_file.type or mime
    elif recorded_bytes:
        data = recorded_bytes
        mime = "audio/wav"
    if not data:
        st.warning("Provide an audio upload or recording first.")
        return
    with st.spinner("Transcribing…"):
        text, err = transcribe_audio_bytes(client, data, mime)
    if err:
        st.error(err)
        return
    st.session_state.transcript = text or ""
    st.success("Transcription updated.")


def _run_full_pipeline(client, source: Image.Image, inputs: UserProjectInputs, demo: bool) -> None:
    st.session_state.gen_error = ""
    st.session_state.last_status = "Working…"
    out_dir = get_settings().outputs_dir

    try:
        if demo:
            brief = mock_design_brief(inputs)
            refined = mock_image_prompt(brief, inputs.main_prompt)
            final_visual = compose_final_image_instruction(inputs.main_prompt, refined)
            st.session_state.design_brief = brief
            st.session_state.image_prompt_refined = refined
            st.session_state.image_prompt_final = final_visual
            st.session_state.image_edit_prompt = final_visual
            after_path = output_timestamped_path(out_dir, "after_demo", ".png")
            source.save(after_path, format="PNG")
            st.session_state.after_path = str(after_path)
            st.session_state.after_image = Image.open(after_path)
            st.session_state.quote = mock_quote(inputs)
            st.session_state.timeline = mock_timeline(inputs)
            st.session_state.last_status = "Demo package ready (after image is your upload)."
            st.success(st.session_state.last_status)
            return

        if client is None:
            st.error("No GOOGLE_API_KEY — enable Demo mode or add credentials.")
            return

        with st.spinner("Step 1/5 — refining design brief…"):
            brief, err = refine_design_brief(client, inputs)
        if err:
            st.session_state.gen_error = err
            st.error(err)
            return
        st.session_state.design_brief = brief or ""

        with st.spinner("Step 2/5 — building execution detail for the image model…"):
            refined, err = brief_to_image_prompt(
                client,
                st.session_state.design_brief,
                inputs.main_prompt,
            )
        if err:
            st.session_state.gen_error = err
            st.error(err)
            return
        st.session_state.image_prompt_refined = refined or ""
        final_visual = compose_final_image_instruction(inputs.main_prompt, refined or "")
        st.session_state.image_prompt_final = final_visual
        st.session_state.image_edit_prompt = final_visual

        with st.spinner("Step 3/5 — generating visualization…"):
            after_img, after_saved, err = generate_edited_image(
                client, source, final_visual
            )
        if err or after_img is None:
            st.warning(err or "Image generation failed — showing labeled fallback.")
            fb = output_timestamped_path(out_dir, "after_fallback", ".png")
            build_placeholder_after_image(
                source,
                "Preview unavailable — API returned no image. Tune model id or try Demo mode.",
                fb,
            )
            st.session_state.after_path = str(fb)
            st.session_state.after_image = Image.open(fb)
        else:
            st.session_state.after_path = after_saved
            st.session_state.after_image = after_img

        with st.spinner("Step 4/5 — estimating ballpark costs…"):
            quote, err = generate_quote(client, st.session_state.design_brief, inputs)
        if err or quote is None:
            st.session_state.gen_error = err or "Quote failed"
            st.warning(err or "Quote step failed — using mock quote for display.")
            st.session_state.quote = mock_quote(inputs)
        else:
            st.session_state.quote = quote

        with st.spinner("Step 5/5 — planning workflow…"):
            timeline, err = generate_timeline(client, st.session_state.design_brief, inputs)
        if err or timeline is None:
            st.warning(err or "Timeline failed — using mock timeline.")
            st.session_state.timeline = mock_timeline(inputs)
        else:
            st.session_state.timeline = timeline

        st.session_state.last_status = "Design package generated."
        st.success(st.session_state.last_status)
    except Exception as exc:  # noqa: BLE001
        logger.exception("Pipeline error")
        st.session_state.gen_error = str(exc)
        st.error(f"Something went wrong: {exc}")


def _render_outputs() -> None:
    if not st.session_state.design_brief and not st.session_state.quote:
        return

    st.markdown("---")
    st.markdown("### Orchestration & deliverables")

    with st.expander("AI-refined design brief", expanded=True):
        st.markdown(st.session_state.design_brief or "_No brief yet._")

    with st.expander("LLM execution detail (step 2 — supports your prompt)", expanded=False):
        st.markdown(st.session_state.get("image_prompt_refined") or "_Not generated._")
    with st.expander("Final instruction sent to the image model", expanded=True):
        st.markdown(st.session_state.get("image_prompt_final") or st.session_state.image_edit_prompt or "_Not generated._")

    if st.session_state.source_image and st.session_state.after_image:
        st.markdown("#### Before / after")
        c1, c2 = st.columns(2)
        with c1:
            st.image(st.session_state.source_image, caption="Before", width="stretch")
        with c2:
            cap = "After (AI)"
            if _demo_active():
                cap = "After (demo — same upload)"
            st.image(st.session_state.after_image, caption=cap, width="stretch")

    if st.session_state.quote is not None:
        q = st.session_state.quote
        st.markdown("#### Ballpark estimate")
        m1, m2 = st.columns(2)
        with m1:
            st.metric("Total low", f"${q.estimated_total_low:,.0f}")
        with m2:
            st.metric("Total high", f"${q.estimated_total_high:,.0f}")
        st.markdown(
            "<div class='quote-metric'><strong>Summary</strong><br/>"
            f"{html.escape(q.project_summary)}</div>",
            unsafe_allow_html=True,
        )
        pairs = [
            ("Labor", q.labor),
            ("Materials", q.materials),
            ("Permits", q.permits),
            ("Equipment", q.equipment),
            ("Contingency guidance", q.contingency),
        ]
        for title, body in pairs:
            st.markdown(
                "<div class='quote-metric'><strong>"
                f"{html.escape(title)}</strong><br/>{html.escape(body)}</div>",
                unsafe_allow_html=True,
            )
        st.markdown("**Assumptions**")
        for a in q.assumptions:
            st.markdown(f"- {a}")
        st.caption(q.disclaimer)
        st.caption(LEGAL_DISCLAIMER)

    if st.session_state.timeline is not None:
        tl = st.session_state.timeline
        st.markdown("#### Workflow & timeline")
        rows = []
        for p in tl.phases:
            dep = ", ".join(p.depends_on) if p.depends_on else "—"
            rows.append(
                {
                    "Phase": p.name,
                    "Duration": p.duration_text,
                    "Depends on": dep,
                    "Notes": p.description,
                }
            )
        st.dataframe(rows, width="stretch", hide_index=True)
        st.markdown("**Mermaid diagram** (embedded viewer; copy below if needed)")
        try:
            render_mermaid(tl.mermaid_code)
        except Exception as exc:  # noqa: BLE001
            st.warning(f"Mermaid embed failed ({exc}). Diagram source:")
        st.code(tl.mermaid_code, language="mermaid")

    st.markdown("---")
    render_disclaimer_footer()


if __name__ == "__main__":
    main()
