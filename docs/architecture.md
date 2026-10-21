# System Architecture & Technical Design

## 1. High-Level Architecture Overview

The AI Mock Interviewer is a real-time, voice-first interview simulation and evaluation platform tailored for Indian English and Hinglish speakers across arbitrary job roles. It provides low-latency conversational audio streaming, adaptive interview planning, objective fairness-enforced scoring, and multi-tenant isolation.

```
                      +---------------------------------------+
                      |       Web Browser / Frontend          |
                      |   (React + Vite + Web Audio API)      |
                      +---------------------------------------+
                                    |         ^
                16kHz Mono PCM Audio|         |Event JSON & TTS Chunks
                                    v         |
                      +---------------------------------------+
                      |    FastAPI WebSocket Controller       |
                      |     (/ws/interview/{session_id})      |
                      +---------------------------------------+
                                    |         |
      +-----------------------------+         +-------------------------------+
      |                                                                       |
      v                                                                       v
+-------------------------------+                               +-------------------------------+
|      Audio Pipeline           |                               |      Interview Brain          |
|-------------------------------|                               |-------------------------------|
| 1. Silero ONNX VAD            |                               | 1. Dynamic LLM Planner        |
|    - 1.5s thinking pause      |                               |    - ANY role + CV / JD       |
|    - 0.3s speech threshold    |                               |    - Overlap < 30%            |
| 2. Groq Whisper Large v3 STT  |                               | 2. Decision Engine            |
|    - Indian English / Hinglish|                               |    - Adaptive difficulty      |
|    - Auto retry & backoff     |                               |    - Follow-up branching      |
| 3. Edge-TTS Audio Streaming   |                               | 3. Per-Answer Evaluator       |
|    - en-IN neural voices      |                               |    - Content scoring (1-5)    |
|    - Barge-in interrupt <300ms|                               |    - Language coaching (free) |
+-------------------------------+                               +-------------------------------+
      |                                                                       |
      v                                                                       v
+-----------------------------------------------------------------------------------------------+
|                        Data Layer & Governance (SQLite + WAL)                                 |
|-----------------------------------------------------------------------------------------------|
| - Multi-Tenancy: Scoped by organization_id & user_id across all tables                        |
| - Telemetry & Call Logs: Provider, tokens, latency, cost USD (secrets & answers redacted)     |
| - Daily Cost Cap & Rate Limiter: Daily budget guard in config.yaml                            |
| - Full Data Purge: GDPR-compliant cascading deletion on demand                                |
+-----------------------------------------------------------------------------------------------+
```

---

## 2. Component Specifications

### 2.1 Frontend Client (`frontend/`)
* **Framework:** React 18, Vite, Tailwind CSS, Lucide Icons.
* **Audio Capture:** Standard `AudioContext` with `navigator.mediaDevices.getUserMedia`:
  * Mandatory constraints: `echoCancellation: true`, `noiseSuppression: true`, `autoGainControl: true`.
  * Downsampled to 16,000 Hz, 16-bit linear PCM little-endian.
  * Packaged into WebSocket binary frames sent directly to the backend.
* **Audio Playback & Speaking Wave:** Streamed PCM chunks decoded and scheduled via Web Audio API. Real-time amplitude drives the visual speaking wave.
* **Barge-in (Interruption):** If the user speaks for $\ge 250\text{ ms}$ while the AI interviewer is speaking, the client immediately pauses audio playback and transmits an `interrupt` command over the WebSocket.
* **State Machine:** 6 distinct states: `IDLE`, `CONNECTING`, `LISTENING`, `THINKING`, `SPEAKING`, `ERROR`, and `RESULTS`.

### 2.2 WebSocket Gateway & Session Handler (`backend/ws_handler.py`)
* **Protocol:** Full-duplex WebSocket connection per candidate session.
* **Session Management:** Tracks connection lifetime, authentication parameters (`organization_id`, `user_id`), candidate consent, and conversation turns.
* **Cost Cap Guard:** Enforces `daily_cost_cap_usd` prior to initializing any interview session.
* **Input Length Validation:** Rejects roles exceeding 100 characters and job descriptions exceeding 5,000 characters.

### 2.3 Audio Processing Subsystem (`backend/audio/`)
* **Voice Activity Detection (`vad.py`):**
  * Powered by Silero VAD v4 running on ONNX Runtime (zero PyTorch runtime dependency).
  * 1.5s silence threshold accommodates natural thinking pauses without prematurely cutting candidate speech.
  * 0.3s minimum speech threshold prevents false triggers from background clicks or breaths.
* **Speech-to-Text (`stt.py`):**
  * Cloud-based Groq Whisper Large v3 with prompt biasing for Indian English vocabulary and Hinglish transliteration.
  * Exponential backoff and retry handling on transient 429 and 503 network errors.
* **Text-to-Speech (`tts.py` & `streaming_tts.py`):**
  * Microsoft Edge-TTS neural engine utilizing Indian English voices (`en-IN-PrabhatNeural`, `en-IN-NeerjaNeural`).
  * Yields raw MP3/PCM audio chunks streamed directly to the client browser with $< 300\text{ ms}$ cancellation latency upon interruption.

### 2.4 Interview Intelligence & Evaluation Subsystem (`backend/interview/`)
* **Planner (`planner.py`):**
  * LLM-driven structured curriculum generation validated with strict Pydantic schemas.
  * Supports arbitrary free-text roles ("Staff Nurse", "Bank PO", "Delivery Manager").
  * Ingests previous 30 questions for the role to enforce $< 30\%$ semantic overlap.
  * Safe fallback to offline question bank (`data/questions/`).
* **Per-Answer Evaluator (`evaluator.py`):**
  * Sub-1.5s evaluation per turn across 4 content dimensions: Relevance, Depth & Evidence, Structure & Clarity, Professionalism.
  * Prompt injection isolation using `<candidate_response_data>` tags and delimiter sanitization.
  * Restatement protocol ensures Hinglish and non-standard grammar answers receive the exact same score as polished English answers with identical factual content.
  * Unscored language coaching tips isolated from numerical scoring.
* **Decision Engine (`engine.py`):**
  * Dynamically steers interview difficulty: scores $\ge 70$ trigger advanced follow-ups; scores $\le 49$ simplify technical depth.
  * Probes missing ideal points before progressing to the next scheduled topic.

### 2.5 Storage, Multi-Tenancy & Telemetry (`backend/db/`)
* **Database:** SQLite running in Write-Ahead Logging (`WAL`) mode with foreign key integrity.
* **Multi-Tenancy:**
  * Mandatory `organization_id` (and optional `user_id`) on all database tables: `interview_sessions`, `interview_turns`, `interview_evaluations`, `question_history`, `call_logs`.
  * All queries, updates, and cascading deletions are strictly scoped to the requesting organization.
* **Telemetry & Cost Logger (`call_logger.py`):**
  * Logs provider, model, input/output tokens, latency, cost USD, and status for every external API call.
  * Strictly strips API keys, candidate names, and full candidate answer text from telemetry tables.
* **Reporting (`scripts/usage_report.py`):**
  * Command-line utility providing aggregated cost breakdowns by organization and provider.
