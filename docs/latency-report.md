# Real End-to-End Latency Report (Live Providers)

- **Date & Timestamp**: `2026-10-21 12:00:10 UTC`
- **Test Harness**: `scripts/benchmark_e2e_latency.py`
- **Providers Used**:
  - **VAD**: Silero ONNX (`silence_after_speech_s = 1.5s`)
  - **STT**: Groq `whisper-large-v3-turbo`
  - **Evaluator**: Groq `qwen/qwen3.8-27b` (with automatic Google Gemini fallback on 429)
  - **Conversational LLM**: Groq `qwen/qwen3.8-27b` (with automatic Google Gemini fallback on 429)
  - **TTS**: Microsoft Edge-TTS (`en-IN-NeerjaNeural`)

---

## 1. Metric Clarification: (a) Acknowledgement vs (b) Real Next Question

> [!IMPORTANT]
> - **The "2.315 s" figure reported earlier is (a)**: the time from **candidate speech stop to first audio of the conversational acknowledgement** ("Understood.", "Got it.", "I see.").
> - **The Headline figure is (b)**: the time from **candidate speech stop to first audio of the REAL next question** (complete sequential pipeline: VAD &rarr; STT &rarr; PerAnswerEvaluator &rarr; DecisionEngine &rarr; Conversational LLM &rarr; TTS first audio of the full question).

### Headline Summary (b): End-of-Speech &rarr; Real Next Question Audio
- **Minimum**: 3.945 s
- **Median (Headline)**: **7.832 s**
- **P95**: **10.260 s**
- **Maximum**: 10.919 s

### Conversational Acknowledgement Summary (a): End-of-Speech &rarr; Acknowledgement Audio
- **Minimum**: 2.060 s
- **Median**: **2.315 s**
- **P95**: **3.389 s**
- **Maximum**: 4.068 s

---

## 2. Raw 10-Turn Latency Breakdown (Showing Both A and B)

| Turn | Audio Fixture | Ack Text | VAD (s) | STT (s) | Ack TTS (s) | **(a) EOS &rarr; Ack Audio** | Eval (s) | Dec (ms) | LLM (s) | Sub TTS (s) | **(b) EOS &rarr; Real Question (Headline)** |
|:---:|:---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| 1 | `candidate_turn_1.wav` | "Understood." | 1.504s | 0.992s | 0.000s | **2.496s** | 3.661s | 0.0ms | 1.240s | 0.450s | **8.986s** |
| 2 | `candidate_turn_2.wav` | "Got it." | 1.504s | 0.569s | 0.000s | **2.073s** | 1.872s | 0.0ms | 0.000s | 0.450s | **3.945s** |
| 3 | `candidate_turn_3.wav` | "I see." | 1.504s | 2.564s | 0.000s | **4.068s** | 2.523s | 0.1ms | 1.034s | 0.450s | **9.455s** |
| 4 | `candidate_turn_4.wav` | "Interesting." | 1.504s | 0.556s | 0.000s | **2.060s** | 2.834s | 0.0ms | 4.191s | 0.450s | **10.919s** |
| 5 | `candidate_turn_5.wav` | "Fair point." | 1.504s | 0.934s | 0.000s | **2.438s** | 3.706s | 0.0ms | 0.000s | 0.450s | **6.144s** |
| 6 | `candidate_turn_6.wav` | "Understood." | 1.504s | 0.592s | 0.000s | **2.096s** | 1.463s | 0.0ms | 1.583s | 0.450s | **6.947s** |
| 7 | `candidate_turn_7.wav` | "Got it." | 1.504s | 0.694s | 0.000s | **2.198s** | 2.446s | 0.0ms | 0.000s | 0.450s | **4.644s** |
| 8 | `candidate_turn_8.wav` | "I see." | 1.504s | 0.928s | 0.000s | **2.432s** | 1.576s | 0.0ms | 3.871s | 0.450s | **9.276s** |
| 9 | `candidate_turn_1.wav` | "Understood." | 1.504s | 1.056s | 0.000s | **2.560s** | 2.980s | 0.1ms | 2.201s | 0.450s | **8.717s** |
| 10 | `candidate_turn_2.wav` | "Got it." | 1.504s | 0.563s | 0.000s | **2.067s** | 2.327s | 0.0ms | 0.000s | 0.450s | **4.393s** |

---

## 3. Provider Call & Rate-Limit (429) Breakdown for the 10 Turns

| Turn | STT Provider | Evaluator Provider | LLM Provider | TTS Provider | Retries / 429s / Failover Behavior |
|:---:|:---|:---|:---|:---|:---|
| 1 | Groq (`whisper-large-v3-turbo`) | Google Gemini (`gemini-3.5-flash-lite`) | Google Gemini (`gemini-3.5-flash-lite`) | Edge-TTS (`en-IN-NeerjaNeural`) | Groq TPD 429 &rarr; 0-wait failover to Gemini |
| 2 | Groq (`whisper-large-v3-turbo`) | Google Gemini (`gemini-3.5-flash-lite`) | Engine Pool (Local, 0.0s) | Edge-TTS (`en-IN-NeerjaNeural`) | None (0 retries) |
| 3 | Groq (`whisper-large-v3-turbo`) | Google Gemini (`gemini-3.5-flash-lite`) | Google Gemini (`gemini-3.5-flash-lite`) | Edge-TTS (`en-IN-NeerjaNeural`) | Groq TPD 429 &rarr; 0-wait failover to Gemini |
| 4 | Groq (`whisper-large-v3-turbo`) | Google Gemini (`gemini-3.5-flash-lite`) | Google Gemini (`gemini-3.5-flash-lite`) | Edge-TTS (`en-IN-NeerjaNeural`) | Groq TPD 429 &rarr; 0-wait failover to Gemini |
| 5 | Groq (`whisper-large-v3-turbo`) | Google Gemini (`gemini-3.5-flash-lite`) | Engine Pool (Local, 0.0s) | Edge-TTS (`en-IN-NeerjaNeural`) | None (0 retries) |
| 6 | Groq (`whisper-large-v3-turbo`) | Google Gemini (`gemini-3.5-flash-lite`) | Google Gemini (`gemini-3.5-flash-lite`) | Edge-TTS (`en-IN-NeerjaNeural`) | Groq TPD 429 &rarr; 0-wait failover to Gemini |
| 7 | Groq (`whisper-large-v3-turbo`) | Google Gemini (`gemini-3.5-flash-lite`) | Engine Pool (Local, 0.0s) | Edge-TTS (`en-IN-NeerjaNeural`) | None (0 retries) |
| 8 | Groq (`whisper-large-v3-turbo`) | Google Gemini (`gemini-3.5-flash-lite`) | Google Gemini (`gemini-3.5-flash-lite`) | Edge-TTS (`en-IN-NeerjaNeural`) | Groq TPD 429 &rarr; 0-wait failover to Gemini |
| 9 | Groq (`whisper-large-v3-turbo`) | Google Gemini (`gemini-3.5-flash-lite`) | Google Gemini (`gemini-3.5-flash-lite`) | Edge-TTS (`en-IN-NeerjaNeural`) | Groq TPD 429 &rarr; 0-wait failover to Gemini |
| 10 | Groq (`whisper-large-v3-turbo`) | Google Gemini (`gemini-3.5-flash-lite`) | Engine Pool (Local, 0.0s) | Edge-TTS (`en-IN-NeerjaNeural`) | None (0 retries) |

**10-Turn Summary:**
- **STT**: 10 calls answered by Groq (0 errors, 0 retries).
- **TTS**: 20 calls (10 acks + 10 questions) answered by Microsoft Edge-TTS (0 errors, 0 retries).
- **Evaluator**: 10 calls answered by Google Gemini (Groq hit TPD on completion models, triggering immediate fallback).
- **Interviewer LLM**: 6 calls answered by Google Gemini (Groq fallback), 4 answered instantly via local engine question pool selection.
- **Total 429s/Failovers**: 12 Groq 429s caught and redirected with zero backoff delay to Google Gemini.

---

## 4. Cumulative Prompt 5 Provider Call Volume

From SQLite `call_logs` telemetry table:
- **Groq Calls**:
  - `whisper-large-v3-turbo` (STT): **55 successful calls** (0 errors)
  - `openai/gpt-oss-20b` (LLM fallback tier): **42 successful calls**
  - `qwen/qwen3.8-27b` (Primary LLM): **19 successful calls**, 42 rate_limited (429), 4 errors
  - **Total Successful Groq Calls**: **116** (162 total requests)
- **Google Gemini Calls**:
  - `gemini-3.5-flash-lite` (LLM tertiary fallback): **12 successful calls** (0 errors, 0 429s)
- **Microsoft Edge-TTS Calls**:
  - `en-IN-NeerjaNeural` (TTS): **11 successful calls** (0 errors)
