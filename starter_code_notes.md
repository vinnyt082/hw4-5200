# Starter-code analysis

## `google-ai-studio/demo.ipynb`

**What it demonstrates:** Text generation with `google.genai.Client` and `models.generate_content`, loading the API key from `~/.api-keys.json`. Image editing by sending `[text_prompt, PIL.Image]` to `gemini-3.1-flash-image-preview` with `config={"response_modalities": ["IMAGE"]}`, then saving the first `inline_data` part via `part.as_image().save()`.

**Reused directly:** The same client pattern (`genai.Client(api_key=...)`, `generate_content` with image + modalities).

**Improved for this project:** API key comes from `.env` / `GOOGLE_API_KEY` (assignment-friendly). Model IDs are configurable. Image extraction is defensive (multiple candidates/parts, clear errors). Prompts moved to `prompts.py` with landscaping-specific constraints.

**Intentionally not used:** Hard-coded `~/.api-keys.json` path.

---

## `local-LLM-example/example-1-flux2-klein/`

**What it demonstrates:** Ollama `flux2-klein` image edit with a short creative prompt (“superhero cat”).

**Reused:** Only as a **reference** for “image + prompt → edited image” flow—not invoked by the app.

**Inspired:** Reinforces keeping the primary path on Gemini; local GPU/Ollama stays optional homework escape hatch, not default.

**Not used:** Shell `ollama run` commands, local model weights.

---

## `local-LLM-example/example-2-flux2-klein/` and `example-2-llama-3.2/`

**What they demonstrate:** House porch addition with realism language: “as similar to the original as possible,” “highly realistic,” “beautiful, stylish, and modern” (with typos in the original).

**Reused (ideas):** That phrasing is **systematized** in `prompts.py` as `IMAGE_EDIT_CONSTRAINTS` / negative constraints (corrected spelling, consistent templates).

**Not used:** Ollama CLI, llama3.2-vision paths.

---

## `voice-to-text-with-openai-whisper/demo.py`

**What it demonstrates:** Streamlit + `audio_recorder_streamlit` + `tempfile.NamedTemporaryFile` + `whisper.load_model("base").transcribe()` + explicit `os.remove` cleanup.

**Reused directly:** Temp-file pattern, cleanup in `finally`, optional recorder UX ideas.

**Improved:** Transcription is **primary** via Gemini multimodal audio when an API key is present; Whisper is **opt-in** (`USE_WHISPER_TRANSCRIPTION=true`) to avoid forcing a large `torch` install.

**Optional:** `audio-recorder-streamlit` in `requirements.txt` as optional comment; app uses file upload always and recorder when the package is installed.

---

## Summary table

| Starter asset              | Role in `landscape_ai_hw`                          |
|---------------------------|-----------------------------------------------------|
| Gemini notebook           | Primary provider wiring for text + image           |
| Flux / Llama shell examples | Prompt vocabulary + realism constraints only    |
| Whisper demo              | Optional local fallback + temp-file hygiene        |
