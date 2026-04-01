"""Streamlit styling helpers and small presentation components."""

from __future__ import annotations

import html
import json

import streamlit as st
import streamlit.components.v1 as components

from src.prompts import LEGAL_DISCLAIMER


def inject_global_style() -> None:
    """Dark green / stone / white theme, rounded panels."""
    st.markdown(
        """
<style>
    @import url('https://fonts.googleapis.com/css2?family=DM+Sans:ital,opsz,wght@0,9..40,400;0,9..40,600;0,9..40,700;1,9..40,400&display=swap');
    html, body, [class*="css"]  {
        font-family: 'DM Sans', system-ui, sans-serif;
    }
    .block-container {
        padding-top: 1.2rem;
        padding-bottom: 3rem;
        max-width: 1200px;
    }
    div[data-testid="stVerticalBlock"] > div:has(> .landscape-hero) {
        background: linear-gradient(135deg, #0f291f 0%, #1a3d2e 42%, #3d4f44 100%);
        border-radius: 20px;
        padding: 2.2rem 2rem 1.8rem 2rem;
        margin-bottom: 1.5rem;
        box-shadow: 0 12px 40px rgba(15, 41, 31, 0.35);
    }
    .landscape-hero h1 {
        color: #f7faf7 !important;
        font-weight: 700;
        letter-spacing: -0.02em;
        margin-bottom: 0.35rem;
    }
    .landscape-hero p {
        color: #d5e0d8 !important;
        font-size: 1.05rem;
        max-width: 52rem;
    }
    .landscape-badge {
        display: inline-block;
        background: rgba(255,255,255,0.12);
        color: #e8f0ea;
        padding: 0.25rem 0.75rem;
        border-radius: 999px;
        font-size: 0.78rem;
        margin-bottom: 0.75rem;
        border: 1px solid rgba(255,255,255,0.2);
    }
    .section-card {
        background: #f4f6f4;
        border: 1px solid #d9e0db;
        border-radius: 16px;
        padding: 1.25rem 1.35rem;
        margin-bottom: 1rem;
    }
    .section-title {
        color: #1a3d2e;
        font-weight: 700;
        font-size: 1.15rem;
        margin: 0 0 0.75rem 0;
        padding-bottom: 0.5rem;
        border-bottom: 2px solid #c5d1c8;
    }
    .disclaimer-box {
        background: #fff8e6;
        border: 1px solid #e8d4a8;
        border-radius: 12px;
        padding: 1rem 1.2rem;
        color: #5c4a1f;
        font-size: 0.92rem;
    }
    .quote-metric {
        background: white;
        border-radius: 12px;
        padding: 0.85rem 1rem;
        border: 1px solid #dce3de;
        margin-bottom: 0.5rem;
    }
    .mermaid-wrap {
        background: #fff;
        border-radius: 12px;
        border: 1px solid #dce3de;
        padding: 1rem;
    }
</style>
        """,
        unsafe_allow_html=True,
    )


def render_hero() -> None:
    st.markdown(
        """
<div class="landscape-hero">
  <div class="landscape-badge">AI orchestration prototype · non-binding estimates</div>
  <h1>Verdantline Studio</h1>
  <p>Upload your yard, describe the dream, and we orchestrate Gemini to refine the brief,
  visualize a realistic “after,” draft a ballpark quote, and map a sensible workflow.</p>
</div>
        """,
        unsafe_allow_html=True,
    )


def section_title(title: str) -> None:
    st.markdown(f'<p class="section-title">{html.escape(title)}</p>', unsafe_allow_html=True)


def render_disclaimer_footer() -> None:
    st.markdown(
        f'<div class="disclaimer-box"><strong>Important:</strong> {html.escape(LEGAL_DISCLAIMER)}</div>',
        unsafe_allow_html=True,
    )


def render_mermaid(mermaid_code: str, height: int = 420) -> None:
    """Embed Mermaid via CDN; diagram source is JSON-escaped for safe injection."""
    code_json = json.dumps(mermaid_code.strip())
    html_page = f"""
<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8"/>
  <script src="https://cdn.jsdelivr.net/npm/mermaid@10/dist/mermaid.min.js"></script>
</head>
<body style="margin:0;background:#fafbf9;">
  <div id="root" style="padding:12px;"></div>
  <script>
    (async function () {{
      const code = {code_json};
      const el = document.createElement('div');
      el.className = 'mermaid';
      el.textContent = code;
      document.getElementById('root').appendChild(el);
      mermaid.initialize({{ startOnLoad: false, theme: 'neutral', securityLevel: 'strict' }});
      await mermaid.run({{ nodes: [el] }});
    }})();
  </script>
</body>
</html>
"""
    components.html(html_page, height=height, scrolling=True)
