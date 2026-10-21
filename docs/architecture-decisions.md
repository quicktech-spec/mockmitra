# Architecture & Implementation Decisions

The following foundational decisions were established during setup verification and apply across all subsequent implementation phases:

---

### 1. Speech-to-Text (STT)
* **Primary Engine:** Cloud Groq `whisper-large-v3-turbo`.
* **Rationale:** Sub-second response time (~0.81s) and high transcription fidelity. Local CPU `faster-whisper` Silero VAD filtered out spoken input on the hardware microphone.
* **Flow Placement:** Local faster-whisper will not be in the primary conversational path.

---

### 2. LLM Runtimes & Roles
* **Dynamic Configuration:** Model names are strictly loaded from `.env` or application config; never hardcoded.
* **Live Conversational Interviewer:** `qwen/qwen3.8-27b` (via Groq).
  * Ultra-low latency (~536 ms).
  * Generates clean, conversational paragraphs ideal for voice synthesis.
  * **Thinking/Reasoning Guard:** If a reasoning model is engaged, thinking tags/deliberation traces must be disabled or stripped prior to TTS processing.
* **Post-Interview Feedback & Scoring:** `openai/gpt-oss-120b` (via Groq).
  * Deep reasoning capability for comprehensive evaluation rubrics and metrics.
* **Fallback Chain:**
  1. Primary Groq model (`qwen/qwen3.8-27b`).
  2. Next available Groq chat model (e.g. `openai/gpt-oss-20b`).
  3. Google Gemini (`gemini-3.8-flash` / `gemini-2.5-flash`).

---

### 3. Text-to-Speech (TTS)
* **Engine:** Microsoft `edge-tts`.
* **Voices:**
  * English: `en-IN-NeerjaNeural` (Indian-accent English).
  * Hindi / Hinglish: `hi-IN-SwaraNeural`.
* **Modular Wrapper:** Implement as a decoupled interface/adapter class to allow swapping engines (e.g., ElevenLabs, Bark, or local TTS) in the future without modifying core business logic.

---

### 4. Accent & Language Verification
* Early testing must include **Hinglish** (mixed Hindi-English) and **Indian-accent English** prompts and audio inputs to validate prompt adherence, phonetic recognition, and TTS inflection prior to final integration.

---

### 5. Repository & Security Invariants
* **Dependencies:** Keep `av==13.1.0` pinned in `requirements.txt`.
* **API Keys:** Never print, log, or commit API keys.
* **Git:** `.env` remains ignored by Git at all times.
