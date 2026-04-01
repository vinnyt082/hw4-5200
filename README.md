# Verdantline Studio — Landscape AI homework prototype

Polished single-page **Streamlit** app for a fictional low-cost landscaping / light-construction concept. It orchestrates **Google Gemini** (AI Studio) to:

1. Merge typed intake + optional voice into an **AI-refined design brief** (visible in the UI).
2. Turn that brief into a **constrained image-edit prompt** (second LLM step).
3. Generate an **“after” visualization** from the uploaded photo (primary path mirrors the course `google-ai-studio` notebook).
4. Produce a **structured ballpark quote** (labor, materials, permits, equipment, contingency, totals, assumptions).
5. Produce a **workflow table + Mermaid diagram** for phases and dependencies.

**This is a prototype.** Outputs are non-binding and require a real contractor visit for official pricing and permits.

---

## Quick start

```bash
cd landscape_ai_hw
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
# Edit .env — add GOOGLE_API_KEY for live mode
streamlit run app.py
```

Open the local URL Streamlit prints (usually http://localhost:8501).

---

## GitHub & deployment

### Create the repo

From this folder (`landscape_ai_hw`):

```bash
git init
git add .
git commit -m "Initial commit: Verdantline Studio Streamlit prototype"
```

Create an empty repository on [GitHub](https://github.com/new), then:

```bash
git remote add origin https://github.com/YOUR_USER/YOUR_REPO.git
git branch -M main
git push -u origin main
```

**Never push `.env`** — it is listed in `.gitignore`. Only `.env.example` belongs in git.

### Streamlit (recommended for this app)

This project is a **Streamlit** app, not a Posit **Shiny** app. The natural hosted target is **[Streamlit Community Cloud](https://streamlit.io/cloud)** (free tier):

1. Push this repo to GitHub.
2. In Cloud, **New app** → pick the repo, **Main file path:** `app.py`, **Python version** 3.11+.
3. Under **Secrets**, paste TOML matching your env vars, for example:

   ```toml
   GOOGLE_API_KEY = "your-key"
   GEMINI_TEXT_MODEL = "gemini-2.5-flash"
   GEMINI_IMAGE_MODEL = "gemini-3.1-flash-image-preview"
   ```

   Streamlit injects these as environment variables; `pydantic-settings` will pick them up like `.env` locally.

4. Deploy. Use **Demo mode** in the app if you omit keys for a public demo.

#### “Code is not connected to a remote GitHub repository”

That message comes from **Streamlit Community Cloud**, not from your local git. Your code is on GitHub if `main` is pushed (e.g. [vinnyt082/hw4-5200](https://github.com/vinnyt082/hw4-5200)). Fix the **Cloud ↔ GitHub** link:

1. **Deploy from GitHub, not a blank app** — In [share.streamlit.io](https://share.streamlit.io/), use **New app** → **Deploy from GitHub** (or the flow that asks you to **pick a repository**). Do not use a workspace-only / upload-only app for this.
2. **Grant the Streamlit GitHub App access to the repo** — On GitHub: **Settings → Applications → Installed GitHub Apps → Streamlit** (or “Configure” during deploy). Under repository access, include **`hw4-5200`** (or “All repositories” for testing).
3. **Same account** — The GitHub user that owns the repo should be the one authorizing Streamlit (or an org admin must approve the app for org repos).
4. **Branch** — Select **`main`** (this repo’s default). Ensure the latest commit is pushed: `git push origin main`.
5. **Paths** — **Main file path:** `app.py` (repo root). **App URL** subpath can be anything.
6. **Still stuck** — Remove the broken deployment and create a **new** app wired to the repo; see [Streamlit Cloud docs](https://docs.streamlit.io/streamlit-community-cloud/get-started).

### About “Shiny”

**[shinyapps.io](https://www.shinyapps.io/)** / Posit Connect host **Shiny** apps (R or Python *Shiny* framework). This codebase is **Streamlit**; deploying it there would require a full rewrite. If you specifically need Shiny, keep this repo as reference and rebuild the UI in Shiny, or use Streamlit Cloud for this project.

---

## Environment variables

| Variable | Purpose |
|----------|---------|
| `GOOGLE_API_KEY` | Gemini API key from [Google AI Studio](https://aistudio.google.com/apikey). |
| `GEMINI_TEXT_MODEL` | Model for brief, image-prompt, quote, timeline JSON. Default: **`gemini-2.5-flash`** (`gemini-2.0-flash` is not available to new keys). |
| `GEMINI_IMAGE_MODEL` | Default **`gemini-3.1-flash-image-preview`**. The app also queries **`models.list()`** for any id containing `image` or `imagen`, retries those, then static fallbacks. If everything 404s, use the sidebar **“Image models for this API key”** → **Fetch model list** and paste a listed id into `.env`. Some org / Workspace keys never expose image models — use a personal Google account’s AI Studio key if needed. |
| `DEMO_MODE` | If `true`, `.env` default loads with demo on; the in-app toggle still overrides per session. |
| `USE_WHISPER_TRANSCRIPTION` | If `true`, transcription uses **local Whisper** instead of Gemini (requires separate `pip install openai-whisper torch`). |
| `OPENAI_API_KEY` | Reserved for a future OpenAI swap; not used in the default path. |

Settings load `.env` from the **`landscape_ai_hw` folder** regardless of your shell working directory.

---

## Primary vs fallback paths

| Capability | Primary | Fallback / optional |
|------------|---------|---------------------|
| Transcription | Gemini multimodal audio | **Whisper** when `USE_WHISPER_TRANSCRIPTION=true` (starter `demo.py` pattern: temp file + cleanup). |
| Text / JSON | Gemini with `response_schema` where supported | Lenient JSON parse from raw text if `parsed` is empty. |
| Image edit | Gemini `generate_content` + `response_modalities=["IMAGE"]` (from starter notebook) | **Placeholder overlay** on failure; **Demo mode** copies the upload as a stand-in “after.” |
| Local Flux / Ollama | *Not wired* | Mentioned in `starter_code_notes.md` as reference-only realism phrasing. |

---

## Architecture (short)

- `app.py` — Streamlit layout, session state, button orchestration.
- `src/config.py` — Pydantic settings + `genai.Client` factory (swap-friendly).
- `src/prompts.py` — All system/user templates, legal disclaimer, realism constraints (inspired by starter Flux prompts, cleaned up).
- `src/schemas.py` — Pydantic models for quote + timeline JSON.
- `src/image_pipeline.py` — Brief → image prompt → Gemini image call.
- `src/audio_pipeline.py` — Gemini vs Whisper transcription.
- `src/quote_pipeline.py` / `src/timeline_pipeline.py` — Structured outputs + demo mocks.
- `src/ui.py` — Theme CSS, hero, Mermaid embed (CDN).
- `src/utils.py` — JSON lenient parse, temp writer, fallback image painter.
- `outputs/` — Timestamped generated PNGs.

---

## Starter-code reuse (see also `starter_code_notes.md`)

| Source | What we took |
|--------|----------------|
| `google-ai-studio/demo.ipynb` | `google.genai` client, `generate_content` with `[prompt, image]` and `response_modalities: ["IMAGE"]`, saving via `part.as_image()`. |
| `local-LLM-example/*/run.sh` | Wording for **realism / minimal deviation** — formalized in `prompts.py` (`IMAGE_EDIT_CONSTRAINTS`, negatives). |
| `voice-to-text-with-openai-whisper/demo.py` | Temp audio file + Whisper transcribe + delete; reproduced behind `USE_WHISPER_TRANSCRIPTION`. |

**Improvements vs demos:** env-based config, modular pipelines, structured quote/timeline schemas, polished UI, demo mode, graceful API failures, HTML-safe quote rendering, Mermaid viewer.

---

## Video walkthrough talking points (4–6 minutes)

1. **Hook** — “Verdantline Studio is a prototype that wraps Gemini for landscaping visualization and estimation—not production software.”
2. **Intake** — Show photo upload, text, structured controls (type, style, color, budget, add-ons, constraints), optional audio + **Transcribe**.
3. **Orchestration** — Toggle **Demo mode** off (if you have a key). Click **Generate design package**. Expand **AI-refined design brief** and **image-edit prompt** to show the two-step prompt engineering.
4. **Outputs** — Before/after, quote cards/table, timeline table, **Mermaid** diagram, read the **disclaimer** aloud.
5. **Failure modes** — Mention placeholder image on bad image response, optional Whisper path, and model ID tuning via `.env`.
6. **Close** — “Official quote still needs an on-site visit.”

---

## Optional: Whisper install

```bash
pip install openai-whisper torch
```

Set `USE_WHISPER_TRANSCRIPTION=true` in `.env`. First run downloads model weights.
